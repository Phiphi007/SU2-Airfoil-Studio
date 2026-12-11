from pathlib import Path
import struct
from types import SimpleNamespace

import numpy as np
import pytest

from parametric_adjoint.config import Case, Constraints, Executables, Parameterization, StudyConfig
from parametric_adjoint.io import ordered_wall_ids
from parametric_adjoint.optimizer import AdjointOptimizer, DesignState, RejectedWall
from parametric_adjoint.parameterizations.adaptive_bce import BrushFeedback, BrushSearch, BrushStep, repeats_rejected
from parametric_adjoint.parameterizations.bce import compact_bump
from parametric_adjoint.parameterizations.curvature import WallCurvature
from parametric_adjoint.pressure_step import pressure_step, wall_flow
from parametric_adjoint.trim import LiftTrim


def wall():
    x = np.r_[np.linspace(1., 0., 81), np.linspace(.0125, .9875, 79)]
    sign = np.where(np.arange(len(x)) <= 80, 1, -1)
    y = .11 * np.sqrt(x) * (1.-x) * sign
    g = np.exp(-((x-.32)/.04)**2)
    return x, y, g


def optimizer(path, attempts=2):
    executable = Executables(*([path] * 4))
    case = Case(path, path, path, path)
    return AdjointOptimizer(StudyConfig(
        source=path, output=path.parent/"output", steps=attempts,
        executables=executable, case=case, constraints=Constraints(min_thickness=.0001),
        parameterization=Parameterization(mode="bce", bce_window=(.2,.45),
                                          bce_min_half_width=.02, bce_min_support_points=6),
    ))


def test_curvature_linearization_and_geometry_guard():
    x,y,g = wall()
    curvature = WallCurvature(x,y)
    direction = np.sin(2*np.pi*x)
    _, rates = curvature.rates(y,direction[:,None])
    fd = (curvature.values(y+1e-7*direction)-curvature.values(y-1e-7*direction))/2e-7
    np.testing.assert_allclose(rates[:,0],fd,atol=2e-6,rtol=1e-5)
    cfg = Parameterization(mode="bce",bce_window=(.2,.45),bce_min_half_width=.02,
                           bce_min_support_points=6,bce_max_curvature_change=.12)
    search = BrushSearch(x,y,g,cfg,curvature)
    step = search.propose(.0003)
    assert step is not None
    assert -g @ step.displacement > 0
    assert curvature.change(y+step.displacement) <= .120000001
    assert np.all(step.displacement[(x<=.2)|(x>=.45)] == 0)
    upper = np.flatnonzero((x>.2)&(x<.45)&(np.arange(len(x))<80))
    lower = [np.argmin(np.abs(x[81:] - x[i]))+81 for i in upper]
    np.testing.assert_allclose(step.displacement[upper],step.displacement[lower],atol=1e-14)


def test_repeated_candidate_switches_brush_or_scales(tmp_path):
    x,y,_ = wall()
    opt = optimizer(tmp_path/"mesh")
    delta = 2e-4 * np.exp(-((x-.31)/.03)**2)
    alternate = np.roll(delta, 2)

    def search(replacement):
        return SimpleNamespace(
            reference=None, cap=None,
            propose=lambda radius,seed: (
                BrushStep(delta if seed==0 else replacement,{},1.,.1)
                if seed == 0 or replacement is not None else None
            ),
        )

    surface = {"x":x, "y":y}
    for rejected, expected in (([delta], .5*delta), ([delta, .5*delta], alternate)):
        d, actual, _, _ = opt._brush_candidate(search(alternate), surface, .0002, rejected)
        assert d.details["duplicate_candidates_skipped"] == len(rejected)
        assert not repeats_rejected(actual, rejected, 1.)
        np.testing.assert_allclose(actual, expected)


def test_curvature_changes_brush_ranking(monkeypatch):
    x, y, _ = wall()
    narrow = compact_bump(x, .35, .03)
    wide = compact_bump(x, .35, .13)
    dictionary = np.column_stack((narrow, wide))
    metadata = [{"half_width": .03}, {"half_width": .13}]
    monkeypatch.setattr("parametric_adjoint.parameterizations.adaptive_bce.bce.dictionary",
                        lambda *a, **kw: (dictionary, metadata))
    for cap, selected in ((None, .03), (.15, .13)):
        cfg = Parameterization(mode="bce", bce_variables=1, bce_max_curvature_change=cap)
        reference = WallCurvature(x, y) if cap is not None else None
        step = BrushSearch(x, y, narrow, cfg, reference).propose(.0003)
        assert step.details["selected_brushes"][0]["half_width"] == selected


def test_response_model_shrinks_or_switches_after_increase(tmp_path):
    x, y, _ = wall()
    opt = optimizer(tmp_path/"mesh")
    main = 1e-4 * compact_bump(x, .30, .028)
    alternative = 1e-4 * compact_bump(x, .39, .03)
    gradient = -(main + .5 * alternative)
    linear = float(gradient @ main)
    feedback = [BrushFeedback(main, linear, .5 * linear)]
    shape = {"x": x, "y": y}

    def proposal(radius, seed):
        if seed == 0:
            return BrushStep(main, {"alternate_seed": 0}, 1., .1)
        if seed == 1:
            return BrushStep(alternative, {"alternate_seed": 1}, 1., .1)
        return None

    search = SimpleNamespace(gradient=gradient, reference=None, cap=None, propose=proposal)
    choice, delta, _, _ = opt._brush_candidate(search, shape, .0002, [main], feedback)
    assert choice.details["alternate_seed"] == 1
    np.testing.assert_array_equal(delta, alternative)
    search.propose = lambda radius, seed: proposal(radius, seed) if seed == 0 else None
    choice, delta, _, _ = opt._brush_candidate(search, shape, .0002, [main], feedback)
    np.testing.assert_allclose(delta, .5*main)
    assert choice.details["predicted_linear_delta"] < choice.details["predicted_response_delta"] < 0

    search.propose = proposal
    feedback = [BrushFeedback(main, linear, -linear, {"alternate_seed": 0})]
    choice, delta, _, _ = opt._brush_candidate(search, shape, .0002, [main], feedback)
    assert choice.details["response_strategy"] == "shorten_rejected_direction"
    np.testing.assert_allclose(delta, .25*main)


def test_fixed_lift_model_uses_only_resolved_secants():
    original = LiftTrim(.2, .045)
    assert original.secant((2., .4, .01), (2.+1e-8, .4, .01)) is original
    assert original.secant((2., .4, .01), (2.01, .399, .01)) is original
    update = original.secant((2., .4, .01), (2.01, .402, .0101))
    assert update.lift_per_degree == pytest.approx(.2)
    assert update.drag_per_lift == pytest.approx(.05)


def test_pressure_screen_requires_local_near_sonic_recovery_and_prior_mismatch(tmp_path):
    x, y, gradient = wall()
    ids = np.arange(len(x))[::-1]
    surface = {"x": x, "y": y, "id": ids}
    mach = np.where(x < .325, 1.10, .88)
    cp = np.where(x < .325, -.7, -.3)
    rows = np.column_stack((x, y, mach, cp))[::-1]
    path = tmp_path / "restart.dat"
    names = ("x", "y", "Mach", "Pressure_Coefficient")
    path.write_bytes(struct.pack("<5i", 535532, len(names), len(rows), 0, 0)
                     + b"".join(name.encode().ljust(33, b"\0") for name in names)
                     + rows.astype("<f8").tobytes())
    flow = wall_flow(path, surface)
    np.testing.assert_array_equal(flow, rows[::-1, 2:])
    assert wall_flow(path, {**surface, "y": y + .001}) is None

    opt = optimizer(tmp_path/"mesh")
    search = BrushSearch(x, y, gradient, opt.cfg.parameterization, WallCurvature(x, y))
    candidate = opt._brush_candidate(search, surface, .0002, [])
    significant = opt._screen_brush_trial(search, surface, candidate, path, .45)
    assert significant[0].details["pressure_recovery_delta_cp"] == pytest.approx(.4)
    assert 0 < significant[0].details["pressure_step_scale"] <= .25
    assert np.linalg.norm(significant[1]) < np.linalg.norm(candidate[1])
    assert opt._screen_brush_trial(search, surface, candidate, path, None) is candidate
    assert opt._screen_brush_trial(search, surface, candidate, path, .9) is candidate
    assert pressure_step(surface, flow, compact_bump(x, .65, .04), .45)[0] == 1.
    assert pressure_step(surface, flow, candidate[1], .30)[0] < significant[0].details["pressure_step_scale"]


def test_wall_is_ordered_by_marker_connectivity(tmp_path):
    path = tmp_path/"mesh.su2"
    path.write_text(
        "NPOIN= 4\n1 0 0\n.4 -.04 1\n0 0 2\n.6 .04 3\n"
        "NMARK= 1\nMARKER_TAG= airfoil\nMARKER_ELEMS= 4\n3 1 2\n3 3 0\n3 0 1\n3 2 3\n",
        encoding="ascii",
    )
    np.testing.assert_array_equal(ordered_wall_ids(path,"airfoil"),[0,3,2,1])


def test_rejected_shape_reuses_adjoint_and_distinct_trial(tmp_path, monkeypatch):
    x,y,g = wall()
    mesh = tmp_path/"mesh.su2"
    mesh.touch()
    opt = optimizer(mesh)
    state = DesignState(mesh,mesh,2.,.4,.01,.01)
    ids = np.arange(len(x))
    surface = {"x":x,"y":y,"id":ids}
    calls = {"gradient":0, "wall":[]}

    def gradients(*args):
        calls["gradient"] += 1
        return surface,g,None,1.,{}

    def trial(old, directory, wall, delta, *args, **kwargs):
        calls["wall"].append(delta.copy())
        return state, dict(accepted=False, acceptance_ratio=-1., cl_error=0.,
                           actual_surface_x=x, actual_surface_y=y+delta,
                           predicted_delta=g@delta, actual_delta=1.,
                           direct_quality={"passed":True}, deform_seconds=0.,
                           direct_seconds=0., corrections=[], aoa_constraint_active=False,
                           constraint_ok=True)

    monkeypatch.setattr("parametric_adjoint.optimizer.ordered_wall_ids",lambda *a:ids)
    monkeypatch.setattr(opt,"_initial_state",lambda:state)
    monkeypatch.setattr(opt,"_gradient",gradients)
    monkeypatch.setattr(opt,"_trial",trial)
    result = opt.run()
    assert calls["gradient"] == 1
    assert len(calls["wall"]) == 2
    assert not repeats_rejected(calls["wall"][1],calls["wall"][:1],1.)
    assert result["attempts"][1]["adjoint_reused"]


def test_duplicate_deformed_wall_stops_before_direct_cfd(tmp_path, monkeypatch):
    x, y, gradient = wall()
    mesh = tmp_path / "mesh.su2"
    mesh.touch()
    opt = optimizer(mesh)
    state = DesignState(mesh, mesh, 2., .4, .01, .01)
    surface = {"x": x, "y": y, "id": np.arange(len(x))}
    curvature = WallCurvature(x, y)
    search = BrushSearch(x, y, gradient, opt.cfg.parameterization, curvature)
    rejected = search.propose(.0002).displacement
    requested = .5 * rejected
    assert not repeats_rejected(requested, [rejected], 1.)
    monkeypatch.setattr("parametric_adjoint.optimizer.write_surface_positions", lambda *a: None)
    monkeypatch.setattr("parametric_adjoint.optimizer.read_mesh_points",
                        lambda *a: np.column_stack((x, y + rejected)))
    monkeypatch.setattr(opt.runner, "deform_config", lambda *a, **kw: mesh)
    monkeypatch.setattr(opt.runner, "run", lambda *a: .1)
    monkeypatch.setattr(opt, "_direct", lambda *a, **kw: pytest.fail("Repeated wall launched CFD"))

    with pytest.raises(RejectedWall, match="duplicate_deformed_wall"):
        opt._trial(
            state, tmp_path, surface, requested, float(gradient @ requested), 0.,
            wall_acceptance=lambda xx, yy: opt._brush_wall_check(search, surface, [rejected], xx, yy),
        )

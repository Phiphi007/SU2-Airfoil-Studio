import json
from unittest.mock import patch

import pytest

from core_modules import mesh_reuse
from core_modules.history_monitor import assess_convergence, assess_result_reliability, wall_resolution
from portable_api import RequestError, execute, parse_request


def test_verified_mesh_is_independent_and_case_specific(tmp_path):
    request = {"mode": "mesh", "output_dir": str(tmp_path / "preview"),
               "parameters": {"global_refinement": 0.05, "skip_report": True}}
    result, code = execute(request)
    assert code == 0, result
    source = tmp_path / "preview"
    data = (source / "mesh.su2").read_bytes()
    (source / "restart_flow.dat").write_bytes(b"stale")
    (source / "history.csv").write_bytes(b"stale")

    def solve(name, **params):
        dst = tmp_path / name
        payload = dict(request, mode="solve", reuse_mesh_from=str(source), output_dir=str(dst),
                       parameters={**request["parameters"], **params})
        with patch("main_pipeline.su2_driver.run_cfd_streaming"):
            result, code = execute(payload)
        assert code == 0, result
        assert not (dst / "restart_flow.dat").exists() and not (dst / "history.csv").exists()
        assert result["timings"]["mesh_s"] > 0
        return result["mesh"]

    with patch("main_pipeline.mesh_architect.generate_mesh", side_effect=AssertionError):
        assert solve("changed_flow", mach=0.16, aoa=4.04, low_mach_sa=True, cfl=900)["action"] == "reused"
    cfg = (tmp_path / "changed_flow" / "run.cfg").read_text(encoding="utf-8")
    assert "AOA= 4.04" in cfg and "LOW_MACH_CORR= YES" in cfg and "MGLEVEL= 2" in cfg
    (tmp_path / "changed_flow" / "mesh.su2").write_bytes(b"changed")
    assert (source / "mesh.su2").read_bytes() == data
    assert solve("changed_re", reynolds=6e6)["reason"] == "inputs_changed"
    assert solve("changed_grid", farfield=30.)["reason"] == "inputs_changed"
    (source / "mesh.su2").write_bytes(b"corrupt")
    assert solve("bad_file")["reason"] == "hash_mismatch"
    assert (tmp_path / "bad_file" / "mesh.su2").read_bytes() == data
    (source / mesh_reuse.MANIFEST).write_text("{")
    assert solve("bad_manifest")["reason"] == "unavailable"


def test_wake_profile_preserves_budget_and_cache(tmp_path):
    import numpy as np
    from tests.test_mesh_architect import _read_su2_mesh
    from core_modules.mesh_architect import _spread_wake_layers
    params = dict(low_mach_sa=True, aoa=4.04, reynolds=6e6, global_refinement=.16,
                  farfield=100., farfield_size=1.6, wake_refinement=1., y_plus=.75,
                  growth_ratio=1.17, leading_edge_size=.00055,
                  trailing_upper_size=.00055, trailing_lower_size=.00055)
    def case(profile, source=None):
        directory = tmp_path / profile
        request = dict(mode="solve", output_dir=str(directory),
                       parameters=dict(params, wake_profile=profile, skip_report=True))
        if source:
            request["reuse_mesh_from"] = str(tmp_path / source)
        with patch("main_pipeline.su2_driver.run_cfd_streaming"):
            result, code = execute(request)
        assert code == 0, result
        quality = json.loads((directory / "mesh_quality.json").read_text(encoding="utf8"))
        return quality, result["mesh"]

    old, _ = case("original")
    new, info = case("spread", "original")
    assert info["reason"] == "inputs_changed"
    assert new["wake_layer_spreading"] and not old["wake_layer_spreading"]
    assert new["maximum_aspect_ratio"] < old["maximum_aspect_ratio"] / 10
    assert new["minimum_angle_deg"] >= 30 and new["minimum_scaled_jacobian"] >= .4
    assert new["wake_outlet_first_spacing_pct"] > old["wake_outlet_first_spacing_pct"]
    elems, nodes, markers = _read_su2_mesh(tmp_path / "original" / "mesh.su2")
    other, moved, tags = _read_su2_mesh(tmp_path / "spread" / "mesh.su2")
    assert elems == other and markers == tags and nodes.shape == moved.shape
    ids = np.unique(markers["airfoil"])
    np.testing.assert_array_equal(nodes[ids], moved[ids])
    np.testing.assert_array_equal(nodes[:, 0], moved[:, 0])
    assert np.any(moved[:, 1] != nodes[:, 1])
    with patch("main_pipeline.mesh_architect.generate_mesh", side_effect=AssertionError):
        same, info = case("pressure", "spread")
    assert info["action"] == "reused" and same == new
    for profile, kappa in (("original", .5), ("spread", .5), ("pressure", .8)):
        cfg = (tmp_path / profile / "run.cfg").read_text(encoding="utf8")
        assert f"MUSCL_KAPPA_FLOW= {kappa}" in cfg

    # Force saturation on a deep stack, including the lower (negative-y) block.
    grid = np.stack(np.meshgrid(np.linspace(0., 100., 21),
                               np.linspace(0., -100., 501)), axis=-1)
    graded = _spread_wake_layers(grid, 1.)
    np.testing.assert_array_equal(graded[:, 0], grid[:, 0])
    np.testing.assert_array_equal(graded[[0, -1]], grid[[0, -1]])
    assert (np.diff(graded[:, :, 1], axis=0) < 0).all()
    np.testing.assert_allclose(_spread_wake_layers(3. * grid, 3.), 3. * graded)


def test_wall_force_uses_point_ids_and_rejects_stale_files(tmp_path):
    import numpy as np
    from core_modules.wall_forces import integrate_wall
    xy = np.array([[0., 0.], [1., 0.], [1., 1.], [0., 1.]])
    edges = np.array([[0, 1], [1, 2], [2, 3], [3, 0]])
    head = "PointID,x,y,Pressure_Coefficient,Skin_Friction_Coefficient_x,Skin_Friction_Coefficient_y\n"
    records = "1,1,0,1,0.1,0\n0,0,0,0,0.1,0\n3,0,1,0,0.1,0\n2,1,1,1,0.1,0\n"
    path = tmp_path / "surface_flow.csv"
    path.write_text(head + records)
    for order in (edges, edges[::-1, ::-1]):
        np.savez(tmp_path / "mesh_preview.npz", nodes=xy, wall_edges=order)
        result = integrate_wall(tmp_path, 0., {"CD": -.6, "CL": 0.})
        assert result["within_tolerance"]
        assert result["CD_pressure"] == pytest.approx(-1.)
        assert result["CD_shear"] == pytest.approx(.4)
        assert integrate_wall(tmp_path, 90., {"CD": 0., "CL": .6})["within_tolerance"]
        assert not integrate_wall(tmp_path, 0., {"CD": 0., "CL": 0.})["within_tolerance"]
    for broken in (records.replace("1,1,0,1", "1,2,0,1"), records.replace("2,1,1,1", "3,1,1,1")):
        path.write_text(head + broken)
        with pytest.raises(ValueError):
            integrate_wall(tmp_path, 0., {"CD": 0., "CL": 0.})


def test_geometry_and_profile_guards():
    with pytest.raises(RequestError, match="SST"):
        parse_request({"mode": "solve", "parameters": {"sst_scheme": "gg2"}})
    for changed in ({"turbulence": "SA"}, {"wake_profile": "spread"}, {"aoa": 8}):
        params = dict(low_mach_sst=True, turbulence="SST", wake_profile="pressure")
        with pytest.raises(RequestError, match="Low Mach SST"):
            parse_request({"mode": "solve", "parameters": {**params, **changed}})
    with pytest.raises(RequestError, match="Wake profiles"):
        parse_request({"mode": "mesh", "parameters": {"wake_profile": "spread"}})
    with pytest.raises(RequestError, match="wake_profile"):
        parse_request({"mode": "mesh", "parameters": {"wake_profile": "bad"}})
    key = mesh_reuse.fingerprint([0., 1.], [0., .1], 1e-5, {})
    assert key != mesh_reuse.fingerprint([0., 1.], [0., .11], 1e-5, {})
    assert mesh_reuse.fingerprint([0.], [.1], 1e-5, {"farfield_chords": 100}) == (
        mesh_reuse.fingerprint([0.], [.1], 1e-5, {"farfield_chords": 100.})
    )
    with pytest.raises(RequestError, match="Subsonic Euler"):
        parse_request({"mode": "solve", "parameters": {"solver": "EULER", "mach": .75,
                                                        "subsonic_euler": True}})
    for changed in ({"solver": "EULER"}, {"turbulence": "SST"}, {"mach": .95}, {"aoa": 12.}):
        with pytest.raises(RequestError, match="Low Mach SA"):
            parse_request({"mode": "solve", "parameters": {"low_mach_sa": True, **changed}})
    with pytest.raises(RequestError, match="reuse_mesh_from"):
        parse_request({"mode": "solve", "external_mesh": {}, "reuse_mesh_from": "p"})


def test_sst_comparison_keeps_mesh_and_flow_fixed(tmp_path):
    configs = []
    for scheme in ("baseline", "gg1", "gg2"):
        case = tmp_path / scheme
        request = dict(mode="solve", output_dir=str(case), parameters=dict(
            global_refinement=.16, solver="RANS", turbulence="SST", low_mach_sst=True,
            sst_scheme=scheme, wake_profile="pressure", skip_report=True, cfl=650.))
        if configs:
            request["reuse_mesh_from"] = str(tmp_path / "baseline")
        with patch("main_pipeline.su2_driver.run_cfd_streaming"):
            result, code = execute(request)
        assert code == 0, result
        if configs:
            assert result["mesh"]["action"] == "reused"
        config = dict(tuple(map(str.strip, s.split("=", 1))) for s in
                      (case / "run.cfg").read_text(encoding="utf8").splitlines()
                      if "=" in s and not s.startswith("%"))
        assert float(config["CONV_CAUCHY_EPS"]) == 2.e-7
        assert config["MUSCL_FLOW"] == "YES" and config["SLOPE_LIMITER_FLOW"] == "NONE"
        assert config["NUM_METHOD_GRAD_RECON"] == ("LEAST_SQUARES" if scheme == "baseline" else "GREEN_GAUSS")
        assert config["MUSCL_TURB"] == ("YES" if scheme == "gg2" else "NO")
        assert config["SLOPE_LIMITER_TURB"] == ("BARTH_JESPERSEN" if scheme == "gg2" else "NONE")
        configs.append(config)
    assert {k for k in configs[1] if configs[1][k] != configs[2][k]} == {"MUSCL_TURB", "SLOPE_LIMITER_TURB"}


def test_weak_decay_and_incomplete_output(tmp_path):
    history = tmp_path / "history.csv"
    history.write_text('Inner_Iter,rms[Rho],CL,CD\n' +
                       ''.join(f'{i},{-6-i*.0002},.45,.009\n' for i in range(200)))
    result = assess_convergence(history, -8)
    assert result["status"] == "slow_decay" and not result["passed"]
    result = assess_convergence(history, -6)
    verdict = assess_result_reliability(result, process_ok=True, run_status="completed",
                                        artifacts={"flow_field": False})
    assert not verdict["trusted_for_optimization"] and not verdict["trusted_for_comparison"]
    stopped = assess_result_reliability(result, process_ok=True, run_status="stopped_after_save")
    assert stopped["level"] == "provisional" and not stopped["trusted_for_optimization"]
    assert verdict["diagnostics"]["samples"] == 200
    json.dumps(verdict, allow_nan=False)
    history.write_text('Inner_Iter,rms[Rho],CL,CD\n' +
                       ''.join(f'{i},-6,.45,.009\n' for i in range(199)) + '199,-8.1,.45,.009\n')
    isolated = assess_convergence(history, -8)
    assert isolated["status"] == "isolated_crossing" and not isolated["passed"]


def test_actual_yplus_requires_valid_samples(tmp_path):
    surface = tmp_path / "surface_flow.csv"
    surface.write_text('"x","Y_Plus"\n0,0.8\n1,1.6\n')
    wall = wall_resolution(surface)
    assert wall["median"] == pytest.approx(1.2)
    assert wall["maximum"] == 1.6 and wall["fraction_above_one"] == 0.5
    surface.write_text('"x","Y_Plus"\n0,0.8\n1,nan\n')
    assert wall_resolution(surface) is None


def test_euler_te_profile(tmp_path):
    with pytest.raises(RequestError, match="euler_te"):
        parse_request({"mode": "mesh", "parameters": {"wake_profile": "euler_te"}})
    settings = dict(solver="EULER", mach=.4, aoa=2., subsonic_euler=True, global_refinement=.07,
                    wake_profile="euler_te", trailing_lower_size=.0005)
    dst = tmp_path / "euler_te"
    result, code = execute(dict(mode="mesh", output_dir=str(dst), parameters=settings))
    assert code == 0, result
    import json
    quality = json.loads((dst / "mesh_quality.json").read_text(encoding="utf-8"))
    assert quality["trailing_upper_target_size_pct"] == .0006
    assert quality["trailing_lower_target_size_pct"] == .0005
    assert "MUSCL_KAPPA_FLOW= 0.8" in (dst / "run.cfg").read_text(encoding="utf-8")
def test_euler_balance_profile(tmp_path):
    with pytest.raises(RequestError, match="euler_balance"):
        parse_request({"mode": "mesh", "parameters": {"wake_profile": "euler_balance"}})
    settings = dict(solver="EULER", mach=.4, aoa=2., subsonic_euler=True, global_refinement=.07,
                    wake_profile="euler_balance", trailing_upper_size=.0015, trailing_lower_size=.0015, wake_refinement=2.)
    dst = tmp_path / "balanced"
    result, code = execute(dict(mode="mesh", output_dir=str(dst), parameters=settings))
    assert code == 0, result
    import json
    quality = json.loads((dst / "mesh_quality.json").read_text(encoding="utf-8"))
    assert quality["trailing_upper_target_size_pct"] == quality["trailing_lower_target_size_pct"] == .0006
    assert quality["wake_refinement"] == pytest.approx(1.4)
    assert "MUSCL_KAPPA_FLOW= 0.9" in (dst / "run.cfg").read_text(encoding="utf-8")

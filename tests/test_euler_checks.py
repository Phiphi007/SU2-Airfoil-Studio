import pytest
from core_modules.history_monitor import assess_convergence, assess_result_reliability
from portable_api import execute


@pytest.mark.parametrize("cd", [-.00001, 0., .0001])
def test_drag_guard_does_not_relabel_residual(tmp_path, cd):
    path = tmp_path / "history.csv"
    path.write_text("Inner_Iter,rms[Rho],CL,CD\n" + "".join(
        f"{i},-9,.38,{cd}\n" for i in range(220)))
    evidence = assess_convergence(path, -8.)
    assert evidence["passed"]
    quality = assess_result_reliability(evidence, process_ok=True, run_status="completed")
    assert quality["trusted_for_optimization"] == (cd > 0)
    assert quality["trusted_for_comparison"] == (cd > 0)


def test_reconstruction_only_reuses_geometry(tmp_path):
    import json
    keys = []
    for mode, kappa in (("euler_balance", .9), ("euler_stable", .8)):
        dst = tmp_path / mode
        result, code = execute(dict(mode="mesh", output_dir=str(dst), parameters=dict(
            solver="EULER", mach=.4, aoa=2., subsonic_euler=True, global_refinement=.07,
            wake_profile=mode, trailing_upper_size=.0015, trailing_lower_size=.0015, wake_refinement=2.)))
        assert code == 0, result
        keys.append(json.loads((dst / "mesh_manifest.json").read_text(encoding="utf-8"))["inputs"])
        assert f"MUSCL_KAPPA_FLOW= {kappa}" in (dst / "run.cfg").read_text(encoding="utf-8")
    assert keys[0] == keys[1]

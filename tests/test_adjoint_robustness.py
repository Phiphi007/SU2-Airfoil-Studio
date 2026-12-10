from pathlib import Path

import pytest

from parametric_adjoint.config import Case, Executables, StudyConfig
from parametric_adjoint.io import read_adjoint_history
from parametric_adjoint.su2 import SU2Runner


@pytest.mark.parametrize("kind", ["short", "diverging", "nonfinite", "rebound", "stable"])
def test_adjoint_history_rejects_unreliable_residuals(tmp_path, kind):
    history = tmp_path / "adjoint.csv"
    values = [-3.0 - i / 30 for i in range(90)]
    if kind == "short":
        values = values[:10]
    elif kind == "diverging":
        values = [-3.0 + i / 10 for i in range(90)]
    elif kind == "nonfinite":
        values[-1] = float("nan")
    elif kind == "rebound":
        values[-10:] = [-2.0] * 10
    history.write_text(
        "Inner_Iter,rms[A_Rho]\n" + "".join(f"{i},{v}\n" for i, v in enumerate(values)),
        encoding="utf-8",
    )
    if kind == "stable":
        assert read_adjoint_history(history)["final_iteration"] == 89
    else:
        with pytest.raises(RuntimeError, match="Unreliable adjoint history"):
            read_adjoint_history(history)


@pytest.mark.parametrize("condition,value", [
    ("aoa_deg", 3.0), ("mach", 0.3), ("reynolds", 2e6),
    ("temperature", 300.0), ("temperature", 288.15),
])
def test_changed_conditions_force_freestream_baseline(tmp_path, condition, value):
    template = tmp_path / "run.cfg"
    template.write_text(
        "AOA= 2\nMACH_NUMBER= 0.15\nREYNOLDS_NUMBER= 3e6\nFREESTREAM_TEMPERATURE= 288.15\n",
        encoding="utf-8",
    )
    case = Case(Path("mesh.su2"), Path("restart.dat"), template, template, **{condition: value})
    runner = SU2Runner(StudyConfig(
        source=template, output=tmp_path, steps=1,
        executables=Executables(*(Path("su2"),) * 4), case=case,
    ))
    changed = runner.operating_conditions_changed()
    assert changed == (value != 288.15)
    cfg = runner.direct_config(
        tmp_path, name="baseline.cfg", mesh="mesh.su2", solution="restart_input",
        restart="restart_baseline", history="baseline", aoa=case.aoa_deg,
        iterations=6000, restart_solution=not changed,
    ).read_text(encoding="utf-8")
    assert f"RESTART_SOL= {'NO' if changed else 'YES'}" in cfg
    assert "CONV_FIELD= RMS_DENSITY" in cfg

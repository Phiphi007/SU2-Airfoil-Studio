from __future__ import annotations

from pathlib import Path

from parametric_adjoint.config import (
    Case,
    Executables,
    Parameterization,
    StudyConfig,
)
from parametric_adjoint.su2 import SU2Runner


def test_native_ffd_deformation_config(tmp_path: Path) -> None:
    template = tmp_path / "run.cfg"
    mesh = tmp_path / "mesh.su2"
    restart = tmp_path / "restart.dat"
    for path in (mesh, restart):
        path.write_text("test\n", encoding="utf-8")
    template.write_text(
        "MESH_FILENAME= old.su2\nDV_KIND= SURFACE_FILE\nDV_VALUE= 0.1\n",
        encoding="utf-8",
    )
    fake = tmp_path / "SU2_FAKE"
    fake.write_text("", encoding="utf-8")
    cfg = StudyConfig(
        source=tmp_path / "study.json",
        output=tmp_path / "out",
        steps=1,
        executables=Executables(fake, fake, fake, fake),
        case=Case(mesh, restart, template, template),
        parameterization=Parameterization(mode="ffd"),
    )
    path = SU2Runner(cfg, dry_run=True).ffd_deform_config(
        tmp_path,
        mesh_in="mesh_current.su2",
        mesh_out="mesh_trial.su2",
        box_data={
            "tag": "AIRFOIL_FFD", "x_min": -0.03, "x_max": 1.03,
            "y_min": -0.08, "y_max": 0.08, "degree_x": 7,
        },
        controls=[
            {"i": 2, "j": 0, "value": -1.5},
            {"i": 2, "j": 1, "value": 1.5},
        ],
        scale=2.0e-4,
    )
    text = path.read_text(encoding="utf-8")
    assert "DV_KIND= FFD_CONTROL_POINT_2D, FFD_CONTROL_POINT_2D" in text
    assert "DV_PARAM= ( AIRFOIL_FFD, 2, 0, 0.0, 1.0 ) ;" in text
    assert "DV_VALUE= -0.0003, 0.0003" in text
    assert "FFD_DEGREE= ( 7, 1, 0 )" in text
    assert "FFD_DEFINITION= ( AIRFOIL_FFD," in text

    init_path = SU2Runner(cfg, dry_run=True).ffd_initialize_config(
        tmp_path,
        mesh_in="mesh_current.su2",
        mesh_out_stem="mesh_ffd",
        box_data={
            "tag": "AIRFOIL_FFD", "x_min": -0.03, "x_max": 1.03,
            "y_min": -0.08, "y_max": 0.08, "degree_x": 7,
        },
    )
    init_text = init_path.read_text(encoding="utf-8")
    assert "DV_KIND= FFD_SETTING" in init_text
    assert "DV_VALUE= 0.0" in init_text
    assert "MESH_OUT_FILENAME= mesh_ffd" in init_text

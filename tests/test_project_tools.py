import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")

import pytest
pytest.importorskip("PySide6")
from pathlib import Path
from PySide6.QtWidgets import QApplication, QMessageBox, QTreeWidgetItem
from qt_app.main_window import MainWindow
from qt_app.project_tools import recommendation, diagnose, write_json

pytestmark = pytest.mark.usefixtures("studio_settings")


@pytest.fixture
def window(tmp_path):
    app=QApplication.instance() or QApplication([])
    w=MainWindow()
    w.workdir_edit.setText(str(tmp_path))
    yield w
    w.deleteLater()
    app.processEvents()


@pytest.mark.parametrize("solver,mach,turb,preset,profile",[
    ("EULER",.4,"SA",True,"euler_stable"),("EULER",.85,"SA",False,"original"),
    ("RANS",.15,"SA",True,"spread"),("RANS",.15,"SST",True,"pressure"),
    ("RANS",.8,"SST",False,"original")])
def test_rules(window,solver,mach,turb,preset,profile):
    w=window
    w.solver.setCurrentText(solver)
    w.turbulence.setCurrentText(turb)
    w.mach.setValue(mach)
    w._mark_mesh_current()
    old=w._parameters()
    w._set_controls(recommendation(old))
    assert w.wake_profile.currentData()==profile and w.subsonic_preset.isChecked()==preset
    assert w.mesh_update_button.isEnabled()
    assert all(w._parameters()[key]==old[key] for key in ("mach","aoa","reynolds","solver","turbulence"))
    assert "global_refinement" not in recommendation(old,True)


def test_bce_roundtrip(window,tmp_path):
    w=window
    w.editor.constraint_mode.setCurrentIndex(1)
    c=w.editor.canvas
    c.parameters[9]+=.12
    c.reset_view()
    w.parameterization.setCurrentIndex(3)
    w.aoa.setValue(3.25)
    w.language_combo.setCurrentIndex(1)
    doc=w._snapshot()
    f=tmp_path/"翼型.su2proj"
    write_json(f,doc)
    w.aoa.setValue(1.2)
    w.editor.constraint_mode.setCurrentIndex(0)
    c.reset()
    w.optimization_history.addTopLevelItem(QTreeWidgetItem(["previous case"]))
    w.optimization_output = tmp_path / "old_optimization"
    w._restore_project(f)
    assert w.optimization_history.topLevelItemCount() == 0
    assert w.optimization_output is None
    assert w._snapshot()==doc
    doc["arrays"]["x"]=[]
    write_json(f,doc)
    with pytest.raises(ValueError):
        w._restore_project(f)
    assert w.aoa.value()==3.25


def test_refit_survives_project_and_drives_backend_until_next_edit(window, tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(window.backend, "start_request", sent.append)
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    editor = window.editor
    c = editor.canvas
    c.parameters[9] += 1.5
    c.reset_view()
    initial = Path(editor.ensure_exported()).read_bytes()
    window._mark_mesh_current()
    editor.action_buttons["handoff"].click()
    refit_path = tmp_path / "airfoil_designs" / "qt_dbce_handoff.dat"
    fitted = refit_path.read_bytes()
    assert fitted.splitlines()[1:] != initial.splitlines()[1:]
    assert window.mesh_update_button.isEnabled()
    signature = window._geometry_signature
    assert signature == window._geometry_digest(*c.active_geometry())
    window._set_language("zh")
    c.reset_view()
    window._start_backend("mesh")
    assert Path(sent[-1]["airfoil"]) == refit_path
    assert window._pending_dat == fitted
    project = tmp_path / "refit.su2proj"
    write_json(project, window._snapshot())
    editor.action_buttons["direct"].click()
    assert Path(editor.ensure_exported()).read_bytes() == initial
    refit_path.unlink()
    window._restore_project(project)
    assert window._geometry_signature == signature
    window._start_backend("solve")
    assert Path(sent[-1]["airfoil"]) == refit_path
    assert refit_path.read_bytes() == fitted
    window._mark_mesh_current()
    c.parameters[9] += 0.1
    c.reset_view()
    assert window.mesh_update_button.isEnabled()
    assert Path(editor.ensure_exported()).name == "qt_current_airfoil.dat"
    assert window._snapshot()["refit"] is None


def test_incompatible_project_does_not_change_open_settings(window, tmp_path):
    saved = window._snapshot()
    path = tmp_path / "incompatible.su2proj"
    for modified in (dict(saved, controls={**saved["controls"], "unknown": True}),
                     dict(saved, refit=[[0.0], [1.0]])):
        write_json(path, modified)
        with pytest.raises(ValueError):
            window._restore_project(path)
        assert window._snapshot() == saved


def test_diagnosis(window):
    p=window._parameters()
    for status,fix in [("diverging","cfl"),("force_unstable","iterations"),("insufficient_history","iterations")]:
        assert fix in diagnose(p,{"convergence":{"status":status}})[2]
    assert not diagnose(p,{"error":"Errno 28"})[2]
    assert not diagnose(p,{"error":"marker mismatch"})[2]
    assert "Non-positive" in diagnose(p,{"last_values":{"CD":-.001}})[1]
    assert not diagnose(p,{"status":"stopped"})[2]

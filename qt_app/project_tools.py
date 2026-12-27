"""Local project snapshots, case browser and reviewable solver advice."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
    try:
        tmp.write_text(raw, encoding="utf8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def recommendation(p, external=False, thickness=.12):
    from main_pipeline import supports_low_mach_sa, supports_low_mach_sst, supports_subsonic_euler
    m, a, model, turb = p["mach"], p["aoa"], p["solver"], p["turbulence"]
    euler = supports_subsonic_euler(model, m, a)
    sa = supports_low_mach_sa(model, turb, m, a)
    sst = supports_low_mach_sst(model, turb, m, a) and not external
    hard = m >= .7 or abs(a) > 6.5
    changes = {}
    if not external:
        factor = .28 if euler else .4 if hard or thickness < .09 or p["reynolds"] > 6e6 else .32
        changes.update(global_refinement=factor,
                       surface_points=180 if hard or thickness < .09 else 100,
                       leading_edge_size=.001 if hard or thickness < .09 else .0015,
                       trailing_upper_size=.0015, trailing_lower_size=.0015,
                       wake_refinement=2., farfield=30. if hard else 20., domain_scale=1.,
                       growth_ratio=1.15, bl_thickness=.08, farfield_size=.4)
        if model == "RANS":
            changes["y_plus"] = .5 if p["reynolds"] > 6e6 else 1.
    changes.update(subsonic_preset=euler or sa or sst,
                   wake_profile="original" if external else "euler_stable" if euler else
                   "pressure" if sst else "spread" if sa else "original",
                   cfl=100. if euler else 650. if sst else 900. if sa else 2. if hard else 5.,
                   iterations=2600 if euler else 5000 if hard else 3500, residual_min=-8.)
    return changes


def diagnose(p, result, external=False):
    quality = result.get("result_quality") or {}
    d = quality.get("diagnostics") or result.get("convergence") or {}
    state = d.get("status")
    msg = str(result.get("error", "")).lower()
    if result.get("stop_mode") == "disk_low" or any(x in msg for x in ("no space", "disk full", "errno 28", "磁盘")):
        return "空间不足，请更换工作目录并检查重启文件。", "Low disk space. Change workspace and verify restart files.", {}
    if result.get("status") in ("stopped", "stopped_after_save"):
        return "人为停止，请检查最后保存步。", "Stopped by user. Check the last saved step.", {}
    if any(x in msg for x in ("marker", "boundary condition", "边界")):
        return "检查翼面闭合、远场分组及壁面类型。", "Check wall closure, farfield markers and wall type.", {}
    if any(x in msg for x in ("jacobian", "negative volume", "inverted", "网格质量")):
        return "检查后缘交叉与网格单元翻转。", "Inspect the trailing edge and inverted cells.", {} if external else {"growth_ratio":1.12}
    if (quality.get("checks") or {}).get("positive_drag") is False or (result.get("last_values") or {}).get("CD", 1) <= 0:
        fix = {}
        if not external and p["subsonic_euler"] and p["wake_profile"] != "euler_stable":
            fix["wake_profile"] = "euler_stable"
        return "阻力非正。检查力方向、后缘和网格敏感性，禁止用于优化。", "Non-positive drag. Check force direction, TE and grid sensitivity before optimization.", fix
    if state in ("diverging", "stagnated") or any(x in msg for x in ("diverg", "nan ", "floating point", "发散")):
        return "残差停滞或发散，降低 CFL 后从头重算。", "Stalled or divergent. Reduce CFL and rerun from scratch.", {"cfl":max(.1,round(p["cfl"]*.4,2))}
    if state in ("slow_decay","residual_not_met","insufficient_history","isolated_crossing","force_unstable"):
        return "残差或气动力窗口未达标。增加迭代，持续振荡时检查非定常效应。", "Residual or force window incomplete. Extend iterations. Check unsteadiness if oscillations persist.", {"iterations":min(100000,max(p["iterations"]*2,500))}
    if msg or quality.get("level") == "invalid":
        return "求解未完成，检查日志、路径和输入文件。", "Solve incomplete. Check logs, paths and input files.", {}
    if (quality.get("wall_y_plus") or {}).get("maximum",0) > 1:
        return "局部 y+ 超过 1，检查首层高度。", "Local y+ exceeds 1. Check first-layer height.", {} if external else {"y_plus":max(.01,p["y_plus"]*.5)}
    if quality.get("level") == "high":
        return "迭代达标，仍需复核网格敏感性。", "Iteration checks passed. Check grid sensitivity separately.", {}
    return "请查看收敛记录和边界条件。", "Review convergence history and boundary conditions.", {}


# Restore dependencies first. In particular, the preset changes CFL and iteration count.
CONTROLS = """solver turbulence mach aoa reynolds temperature subsonic_preset wake_profile sst_scheme
cfl iterations residual_min thread_mode threads live_contour
live_contour_interval surface_points global_refinement leading_edge_size trailing_upper_size
trailing_lower_size wake_refinement y_plus farfield domain_scale growth_ratio bl_thickness
farfield_size mesh_annotation_color parameterization objective deformation_mode min_thickness max_displacement
trust_radius optimization_steps cst_variables bce_variables bce_min_half_width bce_min_support_points
bce_curvature_change ffd_chordwise_points ffd_x_margin ffd_y_margin adjoint_iterations adjoint_cfl target_cl
auto_range range_min range_max show_axis overlay_position overlay_text_color axis_color colormap
overlay_airfoil overlay_mach overlay_aoa overlay_reynolds overlay_field show_result_mesh_edges
result_mesh_edge_color show_airfoil_outline airfoil_outline_color""".split()
ARRAYS = "x parameters baseline_parameters thickness_reference camber_reference target".split()


def value(widget):
    if isinstance(widget, QComboBox):
        return widget.currentData() if widget.currentData() is not None else widget.currentIndex()
    if isinstance(widget, QCheckBox):
        return widget.isChecked()
    return widget.value()


def assign(widget, val, check=False):
    if isinstance(widget, QComboBox):
        index = widget.findData(val) if widget.currentData() is not None else val
        if not isinstance(index, int) or not 0 <= index < widget.count():
            raise ValueError(str(val))
        if not check:
            widget.setCurrentIndex(index)
    elif isinstance(widget, QCheckBox):
        if type(val) is not bool:
            raise ValueError(str(val))
        if not check:
            widget.setChecked(val)
    else:
        if not widget.minimum() <= val <= widget.maximum():
            raise ValueError(str(val))
        if not check:
            widget.setValue(val)


class ProjectTools:
    def _t(self, zh, en):
        return zh if self.ui_language == "zh" else en

    def _workspace(self):
        if not self.workdir_edit.text().strip():
            raise ValueError("请选择工作目录 / Choose a workspace")
        return Path(self.workdir_edit.text()).expanduser().resolve()

    def _tools_panel(self):
        self._diagnosis_result = None
        self._diagnosis_inputs = None
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(3, 2, 3, 3)
        layout.addWidget(self.workflow_stepper, 1)
        for name, fn in (("Recommend settings", self._recommend), ("Diagnostics", self._diagnostics),
                         ("Case history", self._history), ("Save project", self._save_dialog),
                         ("Open project", self._open_dialog)):
            button = QPushButton(name)
            button.clicked.connect(lambda checked=False, callback=fn: self._guard(callback))
            layout.addWidget(button)
        return panel

    def _guard(self, callback):
        try:
            if self.backend.running or self.optimizer.running:
                raise ValueError("请先完成当前任务 / Wait for the current job")
            callback()
        except Exception as exc:
            QMessageBox.warning(self, "SU2 Airfoil Studio", str(exc))

    def _set_controls(self, changes):
        for name in CONTROLS:
            if name in changes:
                assign(getattr(self, name), changes[name])
        self._update_mesh_button_state()

    def _review(self, title, text, changes):
        labels = dict(global_refinement="全局加密", surface_points="每侧点数", leading_edge_size="前缘尺寸",
                      trailing_upper_size="上后缘尺寸", trailing_lower_size="下后缘尺寸", wake_refinement="尾迹加密",
                      farfield="远场", domain_scale="流场缩放", growth_ratio="增长率", bl_thickness="近壁层厚度",
                      farfield_size="远场尺寸", subsonic_preset="亚声速预设", wake_profile="尾迹格式",
                      iterations="迭代上限", residual_min="残差目标")
        lines = []
        for key, new in changes.items():
            widget = getattr(self, key)
            old = value(widget)
            if old != new:
                if isinstance(widget,QComboBox):
                    old, new = widget.currentText(), widget.itemText(widget.findData(new))
                lines.append(f"{self._t(labels.get(key,key),key.replace('_',' '))}    {old}  →  {new}")
        if not lines:
            QMessageBox.information(self,title,text+self._t(" 当前无自动调整项。"," No automatic changes."))
            return
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(text+"\n\n"+"\n".join(lines))
        apply = box.addButton(self._t("应用并检查", "Apply and review"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.exec()
        if box.clickedButton() == apply:
            self._set_controls(changes)
            self.tabs.setCurrentIndex(2)
            self._log(title+"\n"+"\n".join(lines))

    def _recommend(self):
        p = self._parameters()
        ext = self.external_mesh is not None
        _, u, l = self.editor.canvas.active_geometry()
        changes = recommendation(p, ext, float(max(u-l)))
        text = f"{p['solver']}  M {p['mach']:g}  α {p['aoa']:g}°  Re {p['reynolds']:g}\n"
        text += self._t("建议作为试算起点，保留工况。", "Starting values for a trial. Flow conditions are preserved.")
        if ext:
            text += self._t(" 保留外部网格及边界。", " External mesh and boundaries retained.")
        self._review(self._t("推荐配置", "Recommended settings"),text,changes)

    def _record_diagnostics(self, result, inputs):
        self._diagnosis_result, self._diagnosis_inputs = result, inputs
        zh,en,_ = diagnose(inputs, result, self.external_mesh is not None)
        self._log("诊断 / Diagnostics · "+zh+" "+en)
        self._diagnostic_state = self._case_signature()
        if any(self._parameters().get(k) != v for k,v in inputs.items() if k != "language"):
            self._diagnostic_state = None

    def _case_signature(self):
        return (self._geometry_signature, self._mesh_settings_signature(), self._flow_state())

    def _diagnostics(self):
        if not self._diagnosis_result:
            return QMessageBox.information(self,"SU2",self._t("请先运行或打开历史算例。","Run or open a case first."))
        res = self._diagnosis_result
        zh,en,fix = diagnose(self._diagnosis_inputs, res, self.external_mesh is not None)
        text = self._t(zh,en)
        if self._diagnostic_state != self._case_signature() or self._previous_conditions:
            fix = {}
            text += self._t(" 工况已变化或处于历史预览，请恢复算例后再应用。"," Inputs changed or preview only. Restore the case before applying.")
        self._review(self._t("求解诊断","Solver diagnostics"),text,fix)


    def _snapshot(self):
        c = self.editor.canvas
        external = None
        if self.external_mesh:
            if not self._external_request:
                raise ValueError("请先完成边界配置 / Complete the boundary setup first")
            external = dict(self._external_request, sha256=digest(self.external_mesh.path),
                            choice=value(self.external_wall_type))
        return dict(format="studio-1", language=self.ui_language, theme=value(self.theme_combo), workspace=str(self._workspace()),
                    controls={key:value(getattr(self,key)) for key in CONTROLS},
                    constraint=c.constraint_mode, gain=value(self.editor.sensitivity),
                    name=c.target_name, external=external,
                    arrays={key:np.asarray(getattr(c,key)).tolist() for key in ARRAYS},
                    refit=c.refitted_surfaces.tolist() if c.refitted_surfaces is not None else None,
                    tab=self.tabs.currentIndex(), field=self.field_combo.currentText(),
                    case=self.current_case.name if self.current_case and
                    self.current_case.parent.resolve()==self._workspace() else None)

    def _save_dialog(self):
        file,_ = QFileDialog.getSaveFileName(self,self._t("保存工程","Save project"),
                    str(self._workspace()/"Airfoil.su2proj"),"Studio (*.su2proj)")
        if file:
            path = Path(file)
            if not path.suffix:
                path = path.with_suffix(".su2proj")
            write_json(path,self._snapshot())
            self._set_status(f"已保存 / Saved · {path}")

    def _open_dialog(self):
        file,_ = QFileDialog.getOpenFileName(self,self._t("打开工程","Open project"),
                    str(self._workspace()),"Studio (*.su2proj)")
        if file:
            self._restore_project(Path(file))

    def _restore_project(self,path,case=False):
        doc = json.loads(path.read_text(encoding="utf-8-sig"))
        if doc.get("format") != "studio-1" or not 0 <= doc["tab"] < self.tabs.count():
            raise ValueError("工程格式错误 / Invalid project")
        c = self.editor.canvas
        arrays = {key:np.asarray(doc["arrays"][key],dtype=float) for key in ARRAYS}
        for key,a in arrays.items():
            if a.shape != np.shape(getattr(c,key)) or not np.isfinite(a).all():
                raise ValueError("Invalid BCE data: "+key)
        if not np.all(np.diff(arrays["x"]) > 0) or not np.array_equal(arrays["x"], arrays["target"][0]):
            raise ValueError("Invalid airfoil coordinates")
        refit = doc.get("refit")
        if refit is not None:
            from parametric_adjoint.legacy_deformation import validate_airfoil
            refit = np.asarray(refit, dtype=float)
            if refit.shape != (2, len(arrays["x"])) or not validate_airfoil(*refit)[0]:
                raise ValueError("重拟合翼型数据无效 / Invalid refitted airfoil")
        controls = doc["controls"]
        if not isinstance(controls, dict) or set(controls) != set(CONTROLS):
            raise ValueError("工程设置与此版本不兼容 / Incompatible project settings")
        for key in CONTROLS:
            assign(getattr(self,key),controls[key],True)
        assign(self.editor.constraint_mode, doc["constraint"],True)
        assign(self.editor.sensitivity,doc["gain"],True)
        ext = doc["external"]
        if ext:
            from core_modules.su2_mesh_import import read_mesh
            mesh_path = Path(ext["path"])
            if not mesh_path.is_file() or digest(mesh_path)!=ext["sha256"]:
                raise ValueError("外部网格缺失或已改变，请恢复原文件。 / External mesh missing or modified.")
            mesh = read_mesh(mesh_path)
            if not mesh.is_closed_wall(ext["wall_marker"]) or set(ext["farfield_markers"])!=set(mesh.markers)-{ext["wall_marker"]}:
                raise ValueError("Invalid marker assignment")
            assign(self.external_wall_type,ext["choice"],True)
            assign(self.external_wall_temperature,ext["wall_temperature"],True)
        root = path.parent.parent if case else Path(doc["workspace"])
        if not root.is_dir():
            root = path.parent
        language = doc.get("language",self.ui_language)
        theme = doc.get("theme",value(self.theme_combo))
        assign(self.language_combo,language,True)
        assign(self.theme_combo,theme,True)
        self._use_generated_mesh()
        assign(self.language_combo,language)
        self._set_language(language)
        assign(self.theme_combo,theme)
        self.current_case = self._diagnosis_result = None
        self._previous_conditions = False
        self._last_result_quality = None
        self._apply_result_quality(None)
        self.opt_case.clear()
        self.optimization_history.clear()
        self.optimization_output = None
        self.ffd_view.clear_comparison()
        self.result_viewer.clear()
        self.result_files.clear()
        self.result_image.clear()
        self.solver_monitor.start(root/".no_active_case"/"history.csv")
        self.workdir_edit.setText(str(root))
        assign(self.editor.constraint_mode,doc["constraint"])
        assign(self.editor.sensitivity,doc["gain"])
        for key,a in arrays.items():
            setattr(c,key,tuple(a) if key=="target" else a)
        c.select_refit(refit)
        c.history.clear()
        c.target_name = str(doc["name"])
        c.active = c.selected = None
        c.reset_view()
        self.current_airfoil = "project://"+c.target_name
        if ext:
            self._import_external_mesh(mesh_path)
            self.external_wall_marker.setCurrentIndex(self.external_wall_marker.findData(ext["wall_marker"]))
            assign(self.external_wall_type,ext["choice"])
            self.external_wall_temperature.setValue(ext["wall_temperature"])
        self._set_controls(controls)
        self._check_subsonic_preset()
        if ext:
            self._validate_external_boundaries()
        self.tabs.setCurrentIndex(doc["tab"])
        if not case and doc.get("case"):
            folder = (root/doc["case"]).resolve()
            if folder.parent == root.resolve() and (folder/"api_result.json").is_file():
                snap = folder / "studio.su2proj"
                matches = False
                if snap.is_file():
                    saved = json.loads(snap.read_text("utf8"))
                    matches = (saved.get("arrays")==doc["arrays"] and saved.get("constraint")==doc["constraint"]
                               and saved.get("refit")==doc.get("refit")
                               and set(saved.get("controls",{}))==set(CONTROLS)
                               and saved.get("external")==doc["external"] and all(
                                   saved.get("controls",{}).get(k)==controls[k]
                                   for k in CONTROLS[:CONTROLS.index("mesh_annotation_color")]))
                self._preview_case(folder,matched=matches)
                self.tabs.setCurrentIndex(doc["tab"])
                self.field_combo.setCurrentText(doc["field"])
                self._set_controls({k:controls[k] for k in ("auto_range","range_min","range_max")})
                if self.result_viewer.dataset is not None:
                    self._apply_result_field()
                self.tabs.setCurrentIndex(doc["tab"])
        self._set_status("工程已恢复 / Project restored · "+path.name)

    def _case_result(self,folder):
        data = json.loads((folder/"api_result.json").read_text(encoding="utf-8-sig"))
        data["output_dir"] = str(folder)
        data["files"] = {key:str(folder/key) for key in data.get("files",{})
                         if (folder/key).resolve().is_relative_to(folder.resolve()) and (folder/key).is_file()}
        return data

    def _preview_case(self,folder,restore=False,matched=False):
        data = self._case_result(folder)
        if restore:
            self._restore_project(folder/"studio.su2proj",case=True)
        restore = restore or matched
        self.current_case = folder
        self._diagnosis_result = None
        self._previous_conditions = not restore
        if not restore:
            self._invalidate_workflow_from(2)
            self._previous_conditions = True
        self._last_result_quality = data.get("result_quality")
        self._apply_result_quality(self._last_result_quality)
        self.result_viewer.clear()
        self.result_image.clear()
        if not restore:
            if data["mode"]=="solve":
                data["files"].pop("mesh.su2",None)
            elif not self.external_mesh:
                self._mesh_exists = False
                self._invalidate_workflow_from(1)
                self._update_mesh_button_state()
        self._populate_results(data)
        if restore and not self.external_mesh and (folder/"mesh.su2").is_file():
            self._generated_mesh_case = folder
            self._mark_mesh_current()
        if data["mode"]=="solve":
            self.solver_monitor.start(folder/"history.csv",residual_target=(data.get("convergence") or {}).get("target",-8.))
            self.solver_monitor.finish(data.get("last_values"),"History · "+folder.name,data.get("convergence"))
            self._record_diagnostics(data,self._parameters())
            if (restore and data.get("ok") and data.get("status")=="completed"
                    and (self._last_result_quality or {}).get("trusted_for_optimization")
                    and (folder/"restart_flow.dat").is_file() and (folder/"flow.vtu").is_file()
                    and (folder/"mesh.su2").is_file()):
                self._linked_solve = folder
                self.opt_case.setText(str(folder))
                self._set_workflow_completed(2,3)
            self.tabs.setCurrentIndex(3)
        else:
            self.tabs.setCurrentIndex(1 if not self.external_mesh else 3)
        self._set_status(("恢复 / Restored · " if restore else "历史预览 / Preview · ")+folder.name)

    def _history(self):
        root=self._workspace()
        dialog=QDialog(self)
        dialog.setWindowTitle(self._t("历史算例","Case history")+" · "+str(root))
        dialog.resize(920,480)
        layout=QVBoxLayout(dialog)
        query=QLineEdit()
        query.setPlaceholderText(self._t("搜索目录、标记、状态或工况","Filter folder, label, status or conditions"))
        layout.addWidget(query)
        tree=QTreeWidget()
        tree.setHeaderLabels([self._t("算例","Case"),self._t("标记","Label"),"Mach","α","CL","CD",self._t("状态","Status"),"s"])
        tree.setRootIsDecorated(False)
        tree.setSortingEnabled(True)
        tree.sortByColumn(0,Qt.SortOrder.DescendingOrder)
        tree.setColumnWidth(0,285)
        layout.addWidget(tree)
        for file in root.glob("*/api_result.json"):
            if file.parent.resolve().parent!=root:
                continue
            try:
                data=json.loads(file.read_text(encoding="utf-8-sig"))
                req=file.parent/"case_request.json"
                p=json.loads(req.read_text(encoding="utf-8-sig")).get("parameters",{}) if req.is_file() else {}
                v=data.get("last_values") or {}
                label=file.parent/"studio-label.json"
                status=(data.get("result_quality") or {}).get("level",data.get("status",""))
                cells=[file.parent.name,json.loads(label.read_text("utf8")) if label.exists() else "",
                       p.get("mach",""),p.get("aoa",""),v.get("CL",""),v.get("CD",""),status,
                       round((data.get("timings") or {}).get("total_s",0),2)]
                row=QTreeWidgetItem([str(t) for t in cells])
                tree.addTopLevelItem(row)
            except (OSError,ValueError,TypeError,AttributeError):
                self._log("无法读取 / Cannot read "+str(file))
        def filter_rows(text):
            for i in range(tree.topLevelItemCount()):
                row=tree.topLevelItem(i)
                row.setHidden(text.casefold() not in " ".join(row.text(j) for j in range(8)).casefold())
        query.textChanged.connect(filter_rows)
        layout.addWidget(QLabel(self._t("预览保留当前翼型。恢复会替换当前编辑，旧算例可能没有快照。",
                                        "Preview keeps edits. Restore replaces edits and requires a snapshot.")))
        bar=QHBoxLayout()
        layout.addLayout(bar)
        def command(action):
            row=tree.currentItem()
            if not row or row.isHidden():
                return
            folder=root/row.text(0)
            if action=="label":
                from PySide6.QtWidgets import QInputDialog
                label,ok=QInputDialog.getText(dialog,"SU2",self._t("算例标记","Case label"),text=row.text(1))
                if ok:
                    write_json(folder/"studio-label.json",label)
                    row.setText(1,label)
                return
            if action=="folder":
                from PySide6.QtCore import QUrl
                from PySide6.QtGui import QDesktopServices
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
                return
            if action=="restore" and not (folder/"studio.su2proj").is_file():
                return QMessageBox.information(dialog,"SU2",self._t("此算例无工程快照，可预览结果。","No snapshot. Use preview."))
            self._preview_case(folder,action=="restore")
            dialog.accept()
        for key,zh,en in (("preview","预览结果","Preview"),("restore","恢复算例","Restore"),("label","修改标记","Label"),("folder","打开目录","Folder")):
            button=QPushButton(self._t(zh,en))
            button.clicked.connect(lambda checked=False,k=key:self._guard(lambda:command(k)))
            bar.addWidget(button)
        tree.itemDoubleClicked.connect(lambda *_:self._guard(lambda:command("preview")))
        if tree.topLevelItemCount():
            tree.setCurrentItem(tree.topLevelItem(0))
        dialog.exec()


    def _persist_snapshot(self,folder):
        doc = getattr(self,"_pending_snapshot",None)
        if not doc or doc["case"]!=folder.name or not folder.is_dir():
            return
        try:
            write_json(folder/"studio.su2proj",doc)
            if self._pending_dat:
                (folder/"studio-input.dat").write_bytes(self._pending_dat)
        except OSError as exc:
            self._log("工程快照未保存 / Snapshot not saved · "+str(exc))
        self._pending_snapshot = None

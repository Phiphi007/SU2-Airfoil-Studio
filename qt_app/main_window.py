from __future__ import annotations

from datetime import datetime
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

from PySide6.QtCore import QSettings, QTimer, Qt, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QCheckBox,
    QComboBox,
    QDockWidget,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QTabWidget,
    QToolBar,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core_modules.runtime_paths import APP_VERSION, data_root
from core_modules.runtime_paths import resource_root
from core_modules.su2_mesh_import import ImportedMesh, read_mesh
from parametric_adjoint.bridge import prepare_case_config
from qt_app import QT_FRONTEND_VERSION
from qt_app.airfoil_editor import AirfoilEditor
from qt_app.backend import ApiProcess, OptimizerProcess
from qt_app.ffd_view import FFDComparisonView
from qt_app.solver_monitor import SolverConvergenceMonitor
from qt_app.theme import apply_industrial_theme
from qt_app.vtk_viewer import VTKView
from qt_app.workflow_stepper import WorkflowStepper


ZH_TEXT = {
    "Recommend settings": "推荐配置", "Diagnostics": "求解诊断", "Case history": "历史算例",
    "Save project": "保存工程", "Open project": "打开工程",
    "File": "文件", "Run": "运行", "View": "视图", "Help": "帮助", "About": "关于",
    "Open airfoil…": "打开翼型…", "Export airfoil…": "导出翼型…", "Open SU2 mesh…": "打开 SU2 网格…",
    "Open VTU result…": "打开 VTU 结果…", "Generate mesh": "生成网格", "Run CFD": "运行 CFD", "Stop": "停止",
    "Pause": "暂停", "Resume": "继续", "Stop now": "立即结束", "Stop after save": "保存周期结束",
    "Waiting for next saved output cycle": "等待下一保存周期完成",
    "Capture workspace": "截取工作区",
    "Reset layout": "重置布局", " Work directory ": " 工作目录 ", "Browse…": "浏览…",
    "Airfoil Adjustment": "翼型调整", "Mesh Generation": "网格生成", "Solver": "求解器",
    "Results": "结果", "Adjoint Optimization": "伴随优化",
    "Legacy BCE manual design → compact D-BCE": "旧 BCE 手动设计 → 紧支撑 D-BCE",
    "Drag gain": "拖动灵敏度", "Fine 0.35×": "精细 0.35×", "Standard 0.8×": "标准 0.8×",
    "Fast 1.5×": "快速 1.5×", "Import DAT": "导入 DAT", "Undo": "撤销", "Reset": "重置",
    "Export DAT": "导出 DAT", "Apply D-BCE": "应用 D-BCE",
    "Pipeline Browser": "流程浏览器", "Properties": "属性", "Output / Convergence Log": "输出 / 收敛日志",
    "SU2 Airfoil Project": "SU2 翼型工程",
    "BCE editor": "BCE 编辑器", "C-H structured mesh": "C-H 结构网格", "SU2 direct solver": "SU2 直接求解",
    "Display": "显示", "Adjoint optimization": "伴随优化", "State": "状态", "Geometry valid": "几何有效",
    "Surface points / side": "每侧表面点数", "Global refinement": "全局加密系数", "Leading-edge size": "前缘尺寸",
    "Upper TE size": "上表面后缘尺寸", "Lower TE size": "下表面后缘尺寸", "Wake refinement": "尾迹加密",
    "Target Y+": "目标 Y+", "Farfield / chord": "远场 / 弦长", "Domain scale": "流场域缩放",
    "BL growth ratio": "附面层增长率", "BL thickness / chord": "附面层厚度 / 弦长", "Farfield cell size": "远场单元尺寸",
    "Solver": "求解器", "Turbulence": "湍流模型", "Angle of attack": "攻角", "Reynolds": "雷诺数",
    "Temperature [K]": "温度 [K]", "Residual target": "残差目标", "Iterations": "迭代次数", "OpenMP threads": "OpenMP 线程数",
    "CPU mode": "CPU 模式", "Automatic": "自动", "Manual": "手动", "Live contour update": "求解中更新云图",
    "Contour interval [s]": "云图刷新间隔 [秒]", "Theme": "主题", "Industrial dark": "工业深色",
    "Engineering light": "工程浅色", "Deep blue": "深海蓝", "Graphite orange": "石墨橙",
    "Field": "场变量", "Automatic color range": "自动色阶", "Minimum": "最小值", "Maximum": "最大值",
    "Apply field / color range": "应用场变量 / 色阶", "Chord axis + AoA angle": "弦线 + 迎角标注",
    "Colormap": "云图配色", "Overlay text color": "标注文字颜色", "Axis / AoA color": "弦线 / 迎角颜色",
    "Mesh annotation color": "网格标注颜色", "Automatic contrast": "自动对比色",
    "Show mesh edges": "显示网格边线", "Mesh edge color": "网格边线颜色",
    "Show airfoil outline": "显示翼型轮廓线", "Airfoil outline color": "翼型轮廓线颜色",
    "Rose pink": "玫瑰粉", "Forest green": "森林绿", "Engineering violet": "工程紫",
    "Warm sand": "暖沙色",
    "White": "白色", "Black": "黑色", "Orange": "橙色", "Blue": "蓝色", "Green": "绿色", "Red": "红色", "Cyan": "青色",
    "Overlay position": "信息框位置", "Overlay: airfoil name": "显示：翼型名称", "Overlay: Mach": "显示：马赫数",
    "Overlay: angle of attack": "显示：攻角", "Overlay: Reynolds": "显示：雷诺数", "Overlay: field name": "显示：场变量",
    "Top center": "正上方居中", "Top left": "左上角", "Top right": "右上角",
    "Fit full domain": "完整流场", "Fit airfoil": "翼型近场",
    "Parameterization": "参数化方法", "Objective": "优化目标", "Shape variables": "形状变量",
    "Minimum thickness": "最小厚度", "Maximum displacement": "最大位移", "Initial trust radius": "初始信赖域半径",
    "Optimization attempts": "优化尝试次数", "Adjoint iterations": "伴随迭代次数", "Adjoint CFL": "伴随 CFL",
    "CST variables": "CST 变量数", "D-BCE variables": "D-BCE 变量数", "Target CL": "目标 CL",
    "SU2 native FFD": "SU2 原生 FFD", "FFD chordwise points": "FFD 弦向控制点数",
    "FFD chordwise margin": "FFD 弦向边距", "FFD vertical margin": "FFD 法向边距",
    "FFD control-box comparison": "FFD 控制框与翼型对比",
    "Direct-flow case": "直接流场算例", "SU2 AD bin": "SU2 AD 目录", "Select case…": "选择算例…",
    "Select SU2 bin…": "选择 SU2 目录…", "Start adjoint optimization": "开始伴随优化",
    "Minimum D-BCE half-width": "D-BCE 最小半宽", "Minimum brush support nodes": "笔刷最少支撑点",
    "2D mesh inspection": "二维网格检查", "Solver monitor": "求解监视器", "Discrete-adjoint workflow": "离散伴随工作流",
    "Generate mesh": "生成网格", "Airfoil changed — update mesh": "翼型已修改 — 更新网格",
    "Mesh settings changed — update mesh": "网格参数已修改 — 更新网格", "Mesh up to date": "网格已是最新",
    "Wheel: zoom  ·  Middle drag: pan": "滚轮：缩放  ·  中键拖动：平移",
    "No saved result image. Flow fields open in Results.": "尚无结果图像；流场云图在“结果”页显示。",
    "Run SU2 to display convergence and result files.": "运行 SU2 后显示收敛过程与结果文件。",
    "Recommended defaults": "推荐默认值",
    "Result file": "结果文件", "Size": "大小", "Attempt": "尝试", "Stage": "阶段", "Accepted": "接受",
    "Optimization history": "优化历史",
    "Objective": "目标值", "Trust radius": "信赖域半径", "Time (s)": "时间 (s)",
    "Flow field": "流场云图", "Reports / files": "报告 / 文件",
    "External SU2 mesh": "外部 SU2 网格", "Use generated mesh": "切换到生成网格",
    "Wing wall marker": "翼面标记", "Farfield markers": "远场标记",
    "Select the wing wall…": "请选择翼面标记…",
    "Wall condition": "壁面条件", "Wall temperature [K]": "壁温 [K]",
    "Automatic by solver": "按求解器自动设置", "Euler slip wall": "Euler 滑移壁面",
    "RANS adiabatic wall": "RANS 绝热壁面", "RANS isothermal wall": "RANS 等温壁面",
    "Mesh source": "网格来源", "Generated from current airfoil": "从当前翼型生成",
    "Verify and reuse generated mesh": "求解前校验并复用已有网格",
    "Subsonic preset · multigrid": "亚声速预设 · 多重网格",
    "Wake / MUSCL": "尾迹 / MUSCL",
    "SST scheme": "SST 离散",
    "LS · first order": "最小二乘 · 一阶",
    "GG · first order": "Green–Gauss · 一阶",
    "GG · second order (test)": "Green–Gauss · 二阶（试验）",
    "Euler TE redistribution · κ 0.8": "欧拉后缘重分配 · κ 0.8",
    "Euler TE redistribution · κ 0.9": "欧拉后缘重分配 · κ 0.9",
    "Euler TE ≤ 0.0006 · κ 0.8": "欧拉后缘 ≤ 0.0006 · κ 0.8",
    "Original · κ 0.5": "原网格 · κ 0.5",
    "Spread wake · κ 0.5": "尾迹扩张 · κ 0.5",
    "Spread + pressure · κ 0.8": "尾迹扩张 + 压力重构 · κ 0.8",
    "Inputs changed — remesh before solving": "输入已变更，求解前自动重建网格",
    "Boundary setup required": "需要设置边界",
    "External mesh ready": "外部网格已就绪",
    "Select a closed airfoil wall inside the domain.": "请选择流场域内闭合的翼面标记。",
    "Assign every remaining marker to the farfield.": "请将其余标记全部分配给远场。",
    "Choose a wall condition compatible with the selected solver.": "请选择与当前求解器兼容的壁面条件。",
    "Mesh source changed": "网格来源已更改",
    "Open SU2 mesh": "导入 SU2 网格", "Mesh import failed": "网格导入失败",
    "Reset boundary assignments": "恢复默认边界设置",
}


def _double(value: float, minimum: float, maximum: float, decimals: int = 5, step: float = 0.1) -> QDoubleSpinBox:
    widget = QDoubleSpinBox()
    widget.setRange(minimum, maximum)
    widget.setDecimals(decimals)
    widget.setSingleStep(step)
    widget.setValue(value)
    widget.setKeyboardTracking(False)
    return widget


def _integer(value: int, minimum: int, maximum: int, step: int = 1) -> QSpinBox:
    widget = QSpinBox()
    widget.setRange(minimum, maximum)
    widget.setSingleStep(step)
    widget.setValue(value)
    widget.setKeyboardTracking(False)
    return widget


from qt_app.project_tools import ProjectTools, write_json


class MainWindow(ProjectTools, QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("SU2AirfoilStudioQt")
        self.setWindowTitle(f"SU2 Airfoil Studio Community · V{APP_VERSION}")
        self.resize(1500, 930)
        self.setMinimumSize(1050, 650)
        self.setDockNestingEnabled(True)
        # Isolated diagnostics must not replace the user's last workspace.
        config = os.environ.get("SU2AUTOFOIL_SETTINGS_INI")
        self.settings = (QSettings(config, QSettings.Format.IniFormat) if config
                         else QSettings("Phiphi007", "SU2AirfoilStudioQt"))
        self.backend = ApiProcess(self)
        self.optimizer = OptimizerProcess(self)
        self.current_airfoil = "builtin://naca0012"
        self.current_case: Path | None = None
        self.optimization_output: Path | None = None
        self._geometry_signature: str | None = None
        self._meshed_geometry_signature: str | None = None
        self._meshed_settings_signature: tuple | None = None
        self._mesh_exists = False
        self._generated_mesh_case: Path | None = None
        self._submitted_mesh_state: tuple | None = None
        self._submitted_flow_state: tuple | None = None
        self._linked_solve: Path | None = None
        self._previous_conditions = False
        self.external_mesh: ImportedMesh | None = None
        self._external_request: dict | None = None
        self._active_backend_mode: str | None = None
        self._active_backend_output: Path | None = None
        self._solver_paused = False
        self._solver_stop_pending = False
        self._live_flow_signature: tuple[int, int] | None = None
        self._live_flow_failed_signature: tuple[int, int] | None = None
        self._workflow_completed: set[int] = set()
        self._last_result_quality: dict | None = None
        self.default_buttons: dict[str, QPushButton] = {}
        self._build_actions()
        self._build_menu_and_toolbar()
        self._build_central()
        self._build_pipeline_dock()
        self._build_properties_dock()
        self._build_output_dock()
        self._build_status_bar()
        self._connect_backend()
        self.convergence_timer = QTimer(self)
        self.convergence_timer.setInterval(750)
        self.convergence_timer.timeout.connect(self._refresh_convergence)
        self.live_flow_timer = QTimer(self)
        self.live_flow_timer.timeout.connect(self._refresh_live_flow)
        self._update_live_flow_timer()
        self._combo_sources: dict[int, list[str]] = {}
        self._tab_sources = [self.tabs.tabText(index) for index in range(self.tabs.count())]
        self._set_language("en")
        self._restore_state()
        self._log(f"Qt frontend {QT_FRONTEND_VERSION} | backend {APP_VERSION}")
        self._log("迭代收敛不代表网格无关 / Iterative convergence does not establish grid independence.")

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.backend.running:
            answer = QMessageBox.question(self, "Task running", "Terminate the active task and exit?")
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.backend.terminate()
        if self.optimizer.running:
            answer = QMessageBox.question(self, "Optimization running", "Terminate the active optimization and exit?")
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.optimizer.terminate()
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("state", self.saveState())
        self.settings.setValue("workdir", self.workdir_edit.text())
        self.settings.setValue("theme", self.theme_combo.currentData())
        self.settings.setValue("cpu_mode", self.thread_mode.currentData())
        self.settings.setValue("threads", self.threads.value())
        self.settings.setValue("live_contour", self.live_contour.isChecked())
        self.settings.setValue("live_contour_seconds", self.live_contour_interval.value())
        self.settings.setValue("mesh_annotation_color", self.mesh_annotation_color.currentData())
        self.settings.setValue("result_mesh_edges", self.show_result_mesh_edges.isChecked())
        self.settings.setValue("result_mesh_edge_color", self.result_mesh_edge_color.currentData())
        self.settings.setValue("show_airfoil_outline", self.show_airfoil_outline.isChecked())
        self.settings.setValue("airfoil_outline_color", self.airfoil_outline_color.currentData())
        super().closeEvent(event)

    def _build_actions(self) -> None:
        self.action_open_airfoil = QAction("Open airfoil…", self)
        self.action_open_airfoil.setShortcut("Ctrl+O")
        self.action_open_airfoil.triggered.connect(lambda: self.editor._import())
        self.action_export_airfoil = QAction("Export airfoil…", self)
        self.action_export_airfoil.setShortcut("Ctrl+Shift+S")
        self.action_export_airfoil.triggered.connect(lambda: self.editor._export())
        self.action_open_mesh = QAction("Open SU2 mesh…", self)
        self.action_open_mesh.triggered.connect(self._open_mesh_file)
        self.action_open_vtu = QAction("Open VTU result…", self)
        self.action_open_vtu.triggered.connect(self._open_vtu_file)
        self.action_mesh = QAction("Generate mesh", self)
        self.action_mesh.setShortcut("F5")
        self.action_mesh.triggered.connect(lambda: self._start_backend("mesh"))
        self.action_solve = QAction("Run CFD", self)
        self.action_solve.setShortcut("F6")
        self.action_solve.triggered.connect(lambda: self._start_backend("solve"))
        self.action_stop = QAction("Stop", self)
        self.action_stop.setEnabled(False)
        self.action_stop.triggered.connect(self._stop_tasks)
        self.action_reset_layout = QAction("Reset layout", self)
        self.action_reset_layout.triggered.connect(self._reset_layout)
        self.action_capture = QAction("Capture workspace", self)
        self.action_capture.setShortcut("Ctrl+Shift+P")
        self.action_capture.triggered.connect(self._capture_workspace)
        self.action_about = QAction("About", self)
        self.action_about.triggered.connect(self._about)

    def _build_menu_and_toolbar(self) -> None:
        file_menu = self.menuBar().addMenu("File")
        for label, callback, shortcut in (("Save project", self._save_dialog, "Ctrl+S"),
                                          ("Open project", self._open_dialog, "Ctrl+Shift+O"),
                                          ("Case history", self._history, "Ctrl+H")):
            action = file_menu.addAction(label)
            action.setShortcut(shortcut)
            action.triggered.connect(lambda checked=False, cb=callback: self._guard(cb))
        file_menu.addSeparator()
        file_menu.addAction(self.action_open_airfoil)
        file_menu.addAction(self.action_export_airfoil)
        file_menu.addAction(self.action_open_mesh)
        file_menu.addAction(self.action_open_vtu)
        file_menu.addSeparator()
        file_menu.addAction("Exit", self.close)
        run_menu = self.menuBar().addMenu("Run")
        run_menu.addAction(self.action_mesh)
        run_menu.addAction(self.action_solve)
        run_menu.addAction(self.action_stop)
        view_menu = self.menuBar().addMenu("View")
        view_menu.addAction(self.action_reset_layout)
        view_menu.addAction(self.action_capture)
        help_menu = self.menuBar().addMenu("Help")
        help_menu.addAction(self.action_about)

        toolbar = QToolBar("Main", self)
        toolbar.setObjectName("MainToolBar")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        toolbar.addAction(self.action_open_airfoil)
        toolbar.addAction(self.action_export_airfoil)
        toolbar.addSeparator()
        toolbar.addAction(self.action_mesh)
        toolbar.addAction(self.action_solve)
        toolbar.addAction(self.action_stop)
        toolbar.addAction(self.action_capture)
        toolbar.addSeparator()
        toolbar.addWidget(QLabel(" Work directory "))
        self.workdir_edit = QLineEdit(str(data_root() / "qt_cases"))
        self.workdir_edit.setMinimumWidth(340)
        toolbar.addWidget(self.workdir_edit)
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse_workdir)
        toolbar.addWidget(browse)
        toolbar.addSeparator()
        toolbar.addWidget(QLabel("Theme"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Industrial dark", "dark")
        self.theme_combo.addItem("Engineering light", "light")
        self.theme_combo.addItem("Deep blue", "deep_blue")
        self.theme_combo.addItem("Graphite orange", "graphite")
        self.theme_combo.addItem("Rose pink", "rose")
        self.theme_combo.addItem("Forest green", "forest")
        self.theme_combo.addItem("Engineering violet", "violet")
        self.theme_combo.addItem("Warm sand", "sand")
        self.theme_combo.setMinimumWidth(122)
        self.theme_combo.currentIndexChanged.connect(self._set_theme)
        toolbar.addWidget(self.theme_combo)
        toolbar.addSeparator()
        self.language_combo = QComboBox()
        self.language_combo.addItem("English", "en")
        self.language_combo.addItem("中文", "zh")
        self.language_combo.setMinimumWidth(92)
        self.language_combo.currentIndexChanged.connect(
            lambda: self._set_language(str(self.language_combo.currentData()))
        )
        toolbar.addWidget(self.language_combo)

    def _set_theme(self, *_args) -> None:
        theme = str(self.theme_combo.currentData() or "dark")
        app = QApplication.instance()
        if app is not None:
            theme = apply_industrial_theme(app, theme)
        for viewer_name in ("mesh_viewer", "result_viewer"):
            viewer = getattr(self, viewer_name, None)
            if viewer is not None:
                viewer.set_background(theme)
        self.settings.setValue("theme", theme)

    def _set_language(self, language: str) -> None:
        language = "zh" if language == "zh" else "en"
        self.ui_language = language

        def translated(source: str) -> str:
            return ZH_TEXT.get(source, source) if language == "zh" else source

        for widget in self.findChildren(QLabel):
            source = widget.property("i18n_source")
            if source is None:
                source = widget.text()
                widget.setProperty("i18n_source", source)
            widget.setText(translated(str(source)))
        for widget in self.findChildren(QAbstractButton):
            source = widget.property("i18n_source")
            if source is None:
                source = widget.text()
                widget.setProperty("i18n_source", source)
            widget.setText(translated(str(source)))
        for widget in self.findChildren(QGroupBox):
            source = widget.property("i18n_source")
            if source is None:
                source = widget.title()
                widget.setProperty("i18n_source", source)
            widget.setTitle(translated(str(source)))
        for widget in self.findChildren(QDockWidget):
            source = widget.property("i18n_source")
            if source is None:
                source = widget.windowTitle()
                widget.setProperty("i18n_source", source)
            widget.setWindowTitle(translated(str(source)))
        for action in self.findChildren(QAction):
            if action.isSeparator() or not action.text():
                continue
            source = action.property("i18n_source")
            if source is None:
                source = action.text()
                action.setProperty("i18n_source", source)
            action.setText(translated(str(source)))
        for combo in self.findChildren(QComboBox):
            if combo in (self.language_combo, self.external_wall_marker):
                continue
            sources = self._combo_sources.setdefault(
                id(combo), [combo.itemText(index) for index in range(combo.count())]
            )
            combo.blockSignals(True)
            for index, source in enumerate(sources):
                if index < combo.count():
                    combo.setItemText(index, translated(source))
            combo.blockSignals(False)
        for index, source in enumerate(self._tab_sources):
            self.tabs.setTabText(index, translated(source))
        if hasattr(self, "workflow_stepper"):
            self.workflow_stepper.setLabels(
                [translated(source) for source in self._workflow_sources]
            )
        if hasattr(self, "result_display_tabs"):
            self.result_display_tabs.setTabText(0, translated("Flow field"))
            self.result_display_tabs.setTabText(1, translated("Reports / files"))
        if hasattr(self, "ffd_view"):
            self.ffd_view.set_language(language)

        def translate_item(item: QTreeWidgetItem) -> None:
            source = item.data(0, Qt.ItemDataRole.UserRole + 10)
            if source is None:
                source = item.text(0)
                item.setData(0, Qt.ItemDataRole.UserRole + 10, source)
            item.setText(0, translated(str(source)))
            for child_index in range(item.childCount()):
                translate_item(item.child(child_index))

        for tree in self.findChildren(QTreeWidget):
            for index in range(tree.topLevelItemCount()):
                translate_item(tree.topLevelItem(index))
        if hasattr(self, "editor"):
            self.editor.set_language(language)
            self.bce_hint.setText("上下拖动控制点。双击下方任一曲线图，放大精调或输入数值。"
                                  if language == "zh" else
                                  "Drag points vertically. Double-click any lower plot to enlarge it or enter values.")
        if self._last_result_quality is not None:
            self._apply_result_quality(self._last_result_quality)
        self._validate_external_boundaries()
        self._update_solver_controls()

    def _build_central(self) -> None:
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setMovable(False)
        self.setCentralWidget(self.tabs)
        self.editor = AirfoilEditor(lambda: self.workdir_edit.text(), self)
        self.tabs.addTab(self.editor, "Airfoil Adjustment")
        self.mesh_viewer = VTKView(self, allow_rotation=False)
        self.mesh_viewer.status.connect(self._set_status)
        self.mesh_page = self._make_mesh_page(self.mesh_viewer)
        self.tabs.addTab(self.mesh_page, "Mesh Generation")
        self.solver_monitor = SolverConvergenceMonitor(self)
        self.solver_page = self._make_solver_page()
        self.tabs.addTab(self.solver_page, "Solver")
        self.results_page = self._build_results_page()
        self.tabs.addTab(self.results_page, "Results")
        self.optimization_page = self._build_optimization_page()
        self.tabs.addTab(self.optimization_page, "Adjoint Optimization")
        self.tabs.currentChanged.connect(self._tab_changed)
        self.editor.status.connect(self._set_status)
        self.editor.geometryChanged.connect(self._geometry_changed)
        self.editor.airfoilPathChanged.connect(self._airfoil_path_changed)
        x, upper, lower = self.editor.canvas.current_geometry()
        self._geometry_signature = self._geometry_digest(x, upper, lower)
        self.ffd_view.set_geometry(x, upper, lower)

    def _make_solver_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 4, 4)
        heading = QLabel("Solver monitor")
        heading.setProperty("heading", True)
        controls = QHBoxLayout()
        controls.addWidget(heading)
        controls.addStretch(1)
        self.solver_pause_button = QPushButton("Pause")
        self.solver_stop_now_button = QPushButton("Stop now")
        self.solver_stop_saved_button = QPushButton("Stop after save")
        self.solver_stop_now_button.setProperty("danger", True)
        self.solver_stop_saved_button.setProperty("accent", True)
        self.solver_pause_button.clicked.connect(self._toggle_solver_pause)
        self.solver_stop_now_button.clicked.connect(self._stop_solver_now)
        self.solver_stop_saved_button.clicked.connect(self._stop_solver_after_save)
        for button in (
            self.solver_pause_button,
            self.solver_stop_now_button,
            self.solver_stop_saved_button,
        ):
            button.setEnabled(False)
            controls.addWidget(button)
        layout.addLayout(controls)
        layout.addWidget(self.solver_monitor, 1)
        return page

    def _solver_is_active(self) -> bool:
        return self.backend.running and self._active_backend_mode == "solve"

    def _update_solver_controls(self) -> None:
        if not hasattr(self, "solver_pause_button"):
            return
        active = self._solver_is_active()
        pause_source = "Resume" if self._solver_paused else "Pause"
        if getattr(self, "ui_language", "en") == "zh":
            pause_source = ZH_TEXT.get(pause_source, pause_source)
        self.solver_pause_button.setText(pause_source)
        self.solver_pause_button.setEnabled(active and not self._solver_stop_pending)
        self.solver_stop_now_button.setEnabled(active)
        self.solver_stop_saved_button.setEnabled(active and not self._solver_stop_pending)

    def _send_solver_control(self, command: str) -> bool:
        if self.backend.send_control(command):
            return True
        self._log(f"Solver control not ready: {command}")
        self._set_status("Solver control channel is not ready yet")
        return False

    def _toggle_solver_pause(self) -> None:
        command = "resume" if self._solver_paused else "pause"
        if not self._send_solver_control(command):
            return
        self._solver_paused = not self._solver_paused
        self._set_status("Solver resumed" if not self._solver_paused else "Solver paused")
        self._update_solver_controls()

    def _stop_solver_now(self) -> None:
        if self._send_solver_control("stop_now"):
            self._solver_stop_pending = True
            self._solver_paused = False
            self._set_status("Stopping solver immediately")
            self._update_solver_controls()

    def _stop_solver_after_save(self) -> None:
        if self._send_solver_control("stop_after_save"):
            self._solver_stop_pending = True
            self._solver_paused = False
            source = "Waiting for next saved output cycle"
            self._set_status(ZH_TEXT.get(source, source) if self.ui_language == "zh" else source)
            self._update_solver_controls()

    def _make_mesh_page(self, viewer: VTKView) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 4, 4)
        top = QHBoxLayout()
        heading = QLabel("2D mesh inspection")
        heading.setProperty("heading", True)
        top.addWidget(heading)
        top.addStretch(1)
        self.mesh_import_button = QPushButton("Open SU2 mesh…")
        self.mesh_import_button.clicked.connect(self._open_mesh_file)
        top.addWidget(self.mesh_import_button)
        self.mesh_use_generated_button = QPushButton("Use generated mesh")
        self.mesh_use_generated_button.clicked.connect(self._use_generated_mesh)
        self.mesh_use_generated_button.hide()
        top.addWidget(self.mesh_use_generated_button)
        self.mesh_update_button = QPushButton("Generate mesh")
        self.mesh_update_button.setProperty("accent", True)
        self.mesh_update_button.clicked.connect(lambda: self._start_backend("mesh"))
        top.addWidget(self.mesh_update_button)
        top.addWidget(QLabel("Mesh annotation color"))
        self.mesh_annotation_color = QComboBox()
        self.mesh_annotation_color.addItem("Automatic contrast", "auto")
        for label, value in (
            ("White", "white"),
            ("Black", "black"),
            ("Orange", "orange"),
            ("Blue", "blue"),
            ("Green", "green"),
            ("Red", "red"),
            ("Cyan", "cyan"),
        ):
            self.mesh_annotation_color.addItem(label, value)
        self.mesh_annotation_color.currentIndexChanged.connect(
            lambda: self.mesh_viewer.set_annotations(
                text_color=str(self.mesh_annotation_color.currentData() or "auto")
            )
        )
        top.addWidget(self.mesh_annotation_color)
        layout.addLayout(top)
        layout.addWidget(viewer, 1)
        return page

    def _build_results_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 4, 4)
        self.result_quality_banner = QLabel(
            "Result reliability: waiting for a completed CFD case"
        )
        self.result_quality_banner.setWordWrap(True)
        self.result_quality_banner.setProperty("quality", "waiting")
        layout.addWidget(self.result_quality_banner)
        self.result_viewer = VTKView(self, allow_rotation=False)
        self.result_viewer.status.connect(self._set_status)
        self.result_viewer.fieldsChanged.connect(self._set_result_fields)
        self.result_viewer.rangeChanged.connect(self._result_range_changed)
        self.result_display_tabs = QTabWidget()
        self.result_display_tabs.addTab(self.result_viewer, "Flow field")
        report_page = QWidget()
        report_layout = QVBoxLayout(report_page)
        report_layout.setContentsMargins(0, 0, 0, 0)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.result_image = QLabel(
            "No saved report image. Flow fields open in this Results page."
        )
        self.result_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.result_image.setFrameShape(QFrame.Shape.StyledPanel)
        self.result_image.setMinimumSize(600, 400)
        self.result_image.setScaledContents(False)
        self.result_files = QTreeWidget()
        self.result_files.setHeaderLabels(["Result file", "Size"])
        self.result_files.itemDoubleClicked.connect(self._open_result_item)
        splitter.addWidget(self.result_image)
        splitter.addWidget(self.result_files)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 1)
        report_layout.addWidget(splitter, 1)
        self.result_display_tabs.addTab(report_page, "Reports / files")
        layout.addWidget(self.result_display_tabs, 1)
        return page

    def _build_optimization_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel("Discrete-adjoint workflow")
        heading.setProperty("heading", True)
        layout.addWidget(heading)
        message = QLabel(
            "The direct-flow case is handed to the existing SU2 discrete-adjoint backend. "
            "CST, compact D-BCE, hybrid, relay and SU2 native FFD modes share the same task monitor."
        )
        message.setWordWrap(True)
        message.setProperty("muted", True)
        layout.addWidget(message)
        self.ffd_view = FFDComparisonView(self)
        self.ffd_view.setMinimumHeight(260)
        layout.addWidget(self.ffd_view, 3)
        history_heading = QLabel("Optimization history")
        history_heading.setProperty("heading", True)
        layout.addWidget(history_heading)
        self.optimization_history = QTreeWidget()
        self.optimization_history.setHeaderLabels(
            ["Attempt", "Stage", "Accepted", "Objective", "Trust radius", "Time (s)"]
        )
        layout.addWidget(self.optimization_history, 2)
        action_row = QHBoxLayout()
        self.optimize_start = QPushButton("Start adjoint optimization")
        self.optimize_start.setProperty("accent", True)
        self.optimize_start.clicked.connect(self._start_optimization)
        self.optimize_stop = QPushButton("Stop")
        self.optimize_stop.setProperty("danger", True)
        self.optimize_stop.setEnabled(False)
        self.optimize_stop.clicked.connect(self.optimizer.terminate)
        action_row.addWidget(self.optimize_start)
        action_row.addWidget(self.optimize_stop)
        action_row.addStretch(1)
        layout.addLayout(action_row)
        return page

    def _build_pipeline_dock(self) -> None:
        dock = QDockWidget("Pipeline Browser", self)
        dock.setObjectName("PipelineDock")
        self._workflow_sources = [
            "Airfoil Adjustment",
            "Mesh Generation",
            "Solver",
            "Results",
            "Adjoint Optimization",
        ]
        self.workflow_stepper = WorkflowStepper(self._workflow_sources)
        self.workflow_stepper.stepClicked.connect(self.tabs.setCurrentIndex)
        dock.setWidget(self._tools_panel())
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)
        self.pipeline_dock = dock

    def _build_properties_dock(self) -> None:
        dock = QDockWidget("Properties", self)
        dock.setObjectName("PropertiesDock")
        self.properties = QStackedWidget()
        self.properties.addWidget(self._bce_properties())
        self.properties.addWidget(self._mesh_properties())
        self.properties.addWidget(self._solver_properties())
        self.properties.addWidget(self._results_properties())
        self.properties.addWidget(self._optimization_properties())
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self.properties)
        dock.setWidget(scroll)
        dock.setMinimumWidth(310)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
        self.properties_dock = dock

    def _panel(self, title: str) -> tuple[QWidget, QFormLayout]:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(4, 4, 4, 4)
        group = QGroupBox(title)
        form = QFormLayout(group)
        form.setContentsMargins(5, 7, 5, 5)
        form.setHorizontalSpacing(7)
        form.setVerticalSpacing(4)
        outer.addWidget(group)
        outer.addStretch(1)
        return page, form

    def _add_default_button(self, form: QFormLayout, key: str, callback) -> None:
        button = QPushButton("Recommended defaults")
        button.setToolTip(
            "Restore the recommended settings for this page without deleting case files."
        )
        button.clicked.connect(callback)
        self.default_buttons[key] = button
        form.addRow(button)

    def _bce_properties(self) -> QWidget:
        page, form = self._panel("BCE editor")
        self.bce_hint = label = QLabel()
        label.setWordWrap(True)
        label.setProperty("muted", True)
        form.addRow(label)
        self.geometry_valid_label = QLabel("Geometry valid")
        form.addRow("State", self.geometry_valid_label)
        self._add_default_button(form, "airfoil", self._reset_bce_defaults)
        return page

    def _mesh_properties(self) -> QWidget:
        page, form = self._panel("C-H structured mesh")
        self.generated_mesh_panel = form.parentWidget()
        self.external_mesh_panel = QGroupBox("External SU2 mesh")
        boundary_form = QFormLayout(self.external_mesh_panel)
        self.external_mesh_file = QLabel()
        self.external_mesh_file.setProperty("i18n_source", "")
        self.external_mesh_counts = QLabel()
        self.external_mesh_counts.setProperty("i18n_source", "")
        self.external_wall_marker = QComboBox()
        self.external_farfield = QListWidget()
        self.external_farfield.setMaximumHeight(145)
        self.external_wall_type = QComboBox()
        for label, value in (
            ("Automatic by solver", "AUTO"), ("Euler slip wall", "SLIP"),
            ("RANS adiabatic wall", "ADIABATIC"), ("RANS isothermal wall", "ISOTHERMAL"),
        ):
            self.external_wall_type.addItem(label, value)
        self.external_wall_temperature = _double(300.0, 1.0, 3000.0, 2, 1.0)
        self.external_mesh_feedback = QLabel()
        self.external_mesh_feedback.setProperty("i18n_source", "")
        self.external_mesh_feedback.setWordWrap(True)
        boundary_form.addRow(self.external_mesh_file)
        boundary_form.addRow(self.external_mesh_counts)
        boundary_form.addRow("Wing wall marker", self.external_wall_marker)
        boundary_form.addRow("Farfield markers", self.external_farfield)
        boundary_form.addRow("Wall condition", self.external_wall_type)
        boundary_form.addRow("Wall temperature [K]", self.external_wall_temperature)
        boundary_form.addRow(self.external_mesh_feedback)
        reset_boundaries = QPushButton("Reset boundary assignments")
        reset_boundaries.clicked.connect(self._reset_external_boundaries)
        boundary_form.addRow(reset_boundaries)
        self.external_wall_marker.currentIndexChanged.connect(self._external_wall_changed)
        self.external_farfield.itemChanged.connect(self._validate_external_boundaries)
        self.external_wall_type.currentIndexChanged.connect(self._validate_external_boundaries)
        self.external_wall_temperature.valueChanged.connect(self._validate_external_boundaries)
        page.layout().insertWidget(0, self.external_mesh_panel)
        self.external_mesh_panel.hide()
        self.surface_points = _integer(100, 50, 800, 10)
        self.global_refinement = _double(1.0, 0.05, 10.0, 2, 0.05)
        self.leading_edge_size = _double(0.0015, 0.0001, 0.05, 5, 0.0001)
        self.trailing_upper_size = _double(0.0015, 0.0001, 0.05, 5, 0.0001)
        self.trailing_lower_size = _double(0.0015, 0.0001, 0.05, 5, 0.0001)
        self.wake_refinement = _double(2.0, 1.0, 12.0, 2, 0.25)
        self.y_plus = _double(1.0, 0.01, 500.0, 2, 0.1)
        self.farfield = _double(20.0, 2.0, 200.0, 1, 1.0)
        self.domain_scale = _double(1.0, 0.25, 10.0, 2, 0.25)
        self.growth_ratio = _double(1.15, 1.01, 2.0, 3, 0.01)
        self.bl_thickness = _double(0.08, 0.005, 1.0, 3, 0.01)
        self.farfield_size = _double(0.4, 0.01, 5.0, 3, 0.05)
        for label, widget in (
            ("Surface points / side", self.surface_points),
            ("Global refinement", self.global_refinement),
            ("Leading-edge size", self.leading_edge_size),
            ("Upper TE size", self.trailing_upper_size),
            ("Lower TE size", self.trailing_lower_size),
            ("Wake refinement", self.wake_refinement),
            ("Target Y+", self.y_plus),
            ("Farfield / chord", self.farfield),
            ("Domain scale", self.domain_scale),
            ("BL growth ratio", self.growth_ratio),
            ("BL thickness / chord", self.bl_thickness),
            ("Farfield cell size", self.farfield_size),
        ):
            form.addRow(label, widget)
        self.mesh_generate_button = QPushButton("Generate mesh")
        self.mesh_generate_button.setProperty("accent", True)
        self.mesh_generate_button.clicked.connect(lambda: self._start_backend("mesh"))
        form.addRow(self.mesh_generate_button)
        for widget in (
            self.surface_points,
            self.global_refinement,
            self.leading_edge_size,
            self.trailing_upper_size,
            self.trailing_lower_size,
            self.wake_refinement,
            self.y_plus,
            self.farfield,
            self.domain_scale,
            self.growth_ratio,
            self.bl_thickness,
            self.farfield_size,
        ):
            widget.valueChanged.connect(self._update_mesh_button_state)
        self._add_default_button(form, "mesh", self._reset_mesh_defaults)
        return page

    def _solver_properties(self) -> QWidget:
        page, form = self._panel("SU2 direct solver")
        self.solver = QComboBox()
        self.solver.addItems(["RANS", "EULER"])
        self.solver.currentIndexChanged.connect(self._validate_external_boundaries)
        self.solver_mesh_source = QLabel()
        self.solver_mesh_source.setProperty("i18n_source", "")
        self.solver_mesh_source.setWordWrap(True)
        form.addRow("Mesh source", self.solver_mesh_source)
        self.turbulence = QComboBox()
        self.turbulence.addItems(["SA", "SST"])
        self.mach = _double(0.15, 0.001, 5.0, 4, 0.01)
        self.aoa = _double(2.0, -30.0, 30.0, 3, 0.25)
        self.reynolds = _double(3_000_000.0, 1_000.0, 1.0e9, 0, 100_000.0)
        self.reynolds.valueChanged.connect(self._update_mesh_button_state)
        self.workdir_edit.textChanged.connect(self._update_mesh_button_state)
        self.temperature = _double(288.15, 50.0, 2000.0, 2, 1.0)
        self.cfl = _double(5.0, 0.1, 1000.0, 2, 1.0)
        self.residual_min = _double(-8.0, -14.0, -1.0, 2, 0.5)
        self.iterations = _integer(1000, 1, 100000, 100)
        self.subsonic_preset = QCheckBox("Subsonic preset · multigrid")
        self.wake_profile = QComboBox()
        self.sst_scheme = QComboBox()
        self.sst_scheme.addItem("LS · first order", "baseline")
        self.sst_scheme.addItem("GG · first order", "gg1")
        self.sst_scheme.addItem("GG · second order (test)", "gg2")
        self.sst_scheme.setEnabled(False)
        self.sst_scheme.setToolTip(
            "阶数指湍流输运。GG 同时改变流场重构。二阶使用 Barth–Jespersen 限制器，请核对收敛。\n"
            "GG also changes flow reconstruction. Second-order turbulence uses Barth–Jespersen. Verify convergence.")
        self.sst_scheme.currentIndexChanged.connect(self._invalidate_solution)
        self.wake_profile.addItem("Original · κ 0.5", "original")
        self.wake_profile.addItem("Spread wake · κ 0.5", "spread")
        self.wake_profile.addItem("Spread + pressure · κ 0.8", "pressure")
        self.wake_profile.addItem("Euler TE ≤ 0.0006 · κ 0.8", "euler_te")
        self.wake_profile.addItem("Euler TE redistribution · κ 0.8", "euler_stable")
        self.wake_profile.addItem("Euler TE redistribution · κ 0.9", "euler_balance")
        self.wake_profile.setEnabled(False)
        self.wake_profile.setToolTip(
            "自建网格。欧拉试验选项限制上下后缘目标尺寸，保留更细设置。重分配最多降低尾迹加密系数 30%。请复核升力与网格收敛。\n"
            "Generated grids only. Experimental Euler option caps both TE sizes at 0.0006, retaining finer settings. "
            "Redistribution reduces wake refinement by up to 30%. Verify lift when changing κ. Avoid shocks and separated flow."
        )
        self.wake_profile.currentIndexChanged.connect(self._invalidate_solution)
        self.wake_profile.currentIndexChanged.connect(self._update_mesh_button_state)
        self.subsonic_preset.setToolTip(
            "限光滑附着流，启用时自动调整 CFL 和迭代上限。\n"
            "RANS/SA  0.10 ≤ Ma ≤ 0.20，|攻角| ≤ 6.5°，CFL 900。振荡时可降至 350。\n"
            "SST 试验模式，同 SA 范围。自建网格，尾迹扩张，κ 0.8，默认湍流一阶，CFL 650。\n"
            "Experimental SST · same range as SA, generated grid, κ 0.8, default first order, CFL 650.\n"
            "SST · Tu = 0.04%, μt/μ = 0.009.\n"
            "Euler  0.10 ≤ Ma ≤ 0.55，|攻角| ≤ 4°，CFL 100。自建网格改用无黏首层。\n"
            "Smooth attached flow only. Roe + V-cycle, unlimited reconstruction, ≥2600 steps.\n"
            "SA uses low Mach correction. Euler uses entropy correction and inviscid spacing.\n"
            "Imported meshes are kept unchanged."
        )
        self.subsonic_preset.toggled.connect(self._toggle_subsonic_preset)
        self.solver.currentIndexChanged.connect(self._check_subsonic_preset)
        self.turbulence.currentIndexChanged.connect(self._check_subsonic_preset)
        self.mach.valueChanged.connect(self._check_subsonic_preset)
        self.aoa.valueChanged.connect(self._check_subsonic_preset)
        for control in (self.mach, self.aoa, self.reynolds, self.temperature,
                        self.cfl, self.residual_min, self.iterations):
            control.valueChanged.connect(self._invalidate_solution)
        self.solver.currentIndexChanged.connect(self._invalidate_solution)
        self.turbulence.currentIndexChanged.connect(self._invalidate_solution)
        self.subsonic_preset.toggled.connect(self._invalidate_solution)
        self.auto_threads = max(1, min(8, max(1, (os.cpu_count() or 2) // 2)))
        self.thread_mode = QComboBox()
        self.thread_mode.addItem(f"Automatic ({self.auto_threads})", "auto")
        self.thread_mode.addItem("Manual", "manual")
        self.threads = _integer(self.auto_threads, 1, 64, 1)
        self.thread_mode.currentIndexChanged.connect(self._thread_mode_changed)
        self.live_contour = QCheckBox("Live contour update")
        self.live_contour.setChecked(True)
        self.live_contour_interval = _integer(15, 5, 300, 5)
        self.live_contour_interval.valueChanged.connect(self._update_live_flow_timer)
        for label, widget in (
            ("Solver", self.solver),
            ("Turbulence", self.turbulence),
            ("Mach", self.mach),
            ("Angle of attack", self.aoa),
            ("Reynolds", self.reynolds),
            ("Temperature [K]", self.temperature),
            ("CFL", self.cfl),
            ("Residual target", self.residual_min),
            ("Iterations", self.iterations),
            ("CPU mode", self.thread_mode),
            ("OpenMP threads", self.threads),
            ("Contour interval [s]", self.live_contour_interval),
        ):
            form.addRow(label, widget)
        form.addRow(self.subsonic_preset)
        form.addRow("Wake / MUSCL", self.wake_profile)
        form.addRow("SST scheme", self.sst_scheme)
        form.addRow(self.live_contour)
        self._thread_mode_changed()
        self.solver_run_button = QPushButton("Run CFD")
        self.solver_run_button.setProperty("accent", True)
        self.solver_run_button.clicked.connect(lambda: self._start_backend("solve"))
        form.addRow(self.solver_run_button)
        self._add_default_button(form, "solver", self._reset_solver_defaults)
        return page

    def _check_subsonic_preset(self, *_args) -> None:
        from main_pipeline import supports_low_mach_sa, supports_low_mach_sst, supports_subsonic_euler
        solver = self.solver.currentText()
        mach, aoa = self.mach.value(), self.aoa.value()
        eligible = (supports_low_mach_sa(solver, self.turbulence.currentText(), mach, aoa)
                    or (self.external_mesh is None and supports_low_mach_sst(
                        solver, self.turbulence.currentText(), mach, aoa))
                    or supports_subsonic_euler(solver, mach, aoa))
        if not eligible or self.sender() in (self.solver, self.turbulence):
            self.subsonic_preset.setChecked(False)
        self.subsonic_preset.setEnabled(eligible)

    def _sync_wake_profile(self) -> None:
        available = (self.external_mesh is None and self.subsonic_preset.isChecked()
                     and self.solver.currentText() == "RANS")
        euler = (self.external_mesh is None and self.subsonic_preset.isChecked()
                 and self.solver.currentText() == "EULER")
        for profile in ("spread", "pressure", "euler_te", "euler_balance", "euler_stable"):
            index = self.wake_profile.findData(profile)
            self.wake_profile.model().item(index).setEnabled(euler if profile in ("euler_te", "euler_balance", "euler_stable") else available)
        sst = available and self.turbulence.currentText() == "SST"
        self.sst_scheme.setEnabled(sst)
        if not sst:
            self.sst_scheme.setCurrentIndex(0)
        if sst:
            self.wake_profile.setCurrentIndex(self.wake_profile.findData("pressure"))
        elif not self.wake_profile.model().item(self.wake_profile.currentIndex()).isEnabled():
            self.wake_profile.setCurrentIndex(0)
        self.wake_profile.setEnabled(euler or (available and not sst))

    def _toggle_subsonic_preset(self, enabled: bool) -> None:
        self._sync_wake_profile()
        inviscid = enabled and self.solver.currentText() == "EULER"
        self.y_plus.setEnabled(not inviscid)
        if enabled:
            self._prior_solver_controls = (self.cfl.value(), self.iterations.value())
            self.cfl.setValue(100 if inviscid else 650 if self.turbulence.currentText() == "SST" else 900)
            self.iterations.setValue(max(2600, self.iterations.value()))
        else:
            cfl, iterations = self._prior_solver_controls
            self.cfl.setValue(cfl)
            self.iterations.setValue(iterations)
        self._update_mesh_button_state()

    def _thread_mode_changed(self, *_args) -> None:
        automatic = self.thread_mode.currentData() == "auto"
        self.threads.setEnabled(not automatic)
        if automatic:
            self.threads.setValue(self.auto_threads)

    def _effective_threads(self) -> int:
        return self.auto_threads if self.thread_mode.currentData() == "auto" else self.threads.value()

    def _update_live_flow_timer(self, *_args) -> None:
        self.live_flow_timer.setInterval(self.live_contour_interval.value() * 1000)

    def _results_properties(self) -> QWidget:
        page, form = self._panel("Display")
        self.field_combo = QComboBox()
        self.field_combo.addItems(["Mach", "Pressure", "Pressure_Coefficient", "Temperature", "Y_Plus"])
        self.auto_range = QCheckBox("Automatic color range")
        self.auto_range.setChecked(True)
        self.range_min = _double(0.0, -1.0e9, 1.0e9, 5, 0.1)
        self.range_max = _double(1.0, -1.0e9, 1.0e9, 5, 0.1)
        form.addRow("Field", self.field_combo)
        form.addRow(self.auto_range)
        form.addRow("Minimum", self.range_min)
        form.addRow("Maximum", self.range_max)
        apply_button = QPushButton("Apply field / color range")
        apply_button.setProperty("accent", True)
        apply_button.clicked.connect(self._apply_result_field)
        form.addRow(apply_button)
        self.show_axis = QCheckBox("Chord axis + AoA angle")
        self.show_axis.setChecked(True)
        form.addRow(self.show_axis)
        self.overlay_airfoil = QCheckBox("Overlay: airfoil name")
        self.overlay_mach = QCheckBox("Overlay: Mach")
        self.overlay_aoa = QCheckBox("Overlay: angle of attack")
        self.overlay_reynolds = QCheckBox("Overlay: Reynolds")
        self.overlay_field = QCheckBox("Overlay: field name")
        self.overlay_position = QComboBox()
        self.overlay_position.addItem("Top center", "top_center")
        self.overlay_position.addItem("Top left", "top_left")
        self.overlay_position.addItem("Top right", "top_right")
        self.overlay_position.setCurrentIndex(2)
        form.addRow("Overlay position", self.overlay_position)
        self.overlay_text_color = QComboBox()
        self.axis_color = QComboBox()
        for label, value in (
            ("White", "white"), ("Black", "black"), ("Orange", "orange"),
            ("Blue", "blue"), ("Green", "green"), ("Red", "red"), ("Cyan", "cyan"),
        ):
            self.overlay_text_color.addItem(label, value)
            self.axis_color.addItem(label, value)
        self.axis_color.setCurrentIndex(self.axis_color.findData("orange"))
        form.addRow("Overlay text color", self.overlay_text_color)
        form.addRow("Axis / AoA color", self.axis_color)
        self.overlay_text_color.currentIndexChanged.connect(self._update_result_annotations)
        self.axis_color.currentIndexChanged.connect(self._update_result_annotations)
        self.colormap = QComboBox()
        for label, value in (
            ("Jet", "jet"),
            ("Turbo", "turbo"),
            ("Viridis", "viridis"),
            ("Plasma", "plasma"),
            ("Coolwarm", "coolwarm"),
            ("Grayscale", "grayscale"),
        ):
            self.colormap.addItem(label, value)
        form.addRow("Colormap", self.colormap)
        self.colormap.currentIndexChanged.connect(self._update_colormap)
        self.show_result_mesh_edges = QCheckBox("Show mesh edges")
        self.result_mesh_edge_color = QComboBox()
        for label, value in (
            ("White", "white"), ("Black", "black"), ("Orange", "orange"),
            ("Blue", "blue"), ("Green", "green"), ("Red", "red"), ("Cyan", "cyan"),
        ):
            self.result_mesh_edge_color.addItem(label, value)
        self.result_mesh_edge_color.setCurrentIndex(
            self.result_mesh_edge_color.findData("black")
        )
        form.addRow(self.show_result_mesh_edges)
        form.addRow("Mesh edge color", self.result_mesh_edge_color)
        self.show_result_mesh_edges.toggled.connect(self._update_result_mesh_edges)
        self.result_mesh_edge_color.currentIndexChanged.connect(
            self._update_result_mesh_edges
        )
        self.show_airfoil_outline = QCheckBox("Show airfoil outline")
        self.show_airfoil_outline.setChecked(True)
        self.airfoil_outline_color = QComboBox()
        for label, value in (
            ("White", "white"), ("Black", "black"), ("Orange", "orange"),
            ("Blue", "blue"), ("Green", "green"), ("Red", "red"), ("Cyan", "cyan"),
        ):
            self.airfoil_outline_color.addItem(label, value)
        form.addRow(self.show_airfoil_outline)
        form.addRow("Airfoil outline color", self.airfoil_outline_color)
        self.show_airfoil_outline.toggled.connect(self._update_airfoil_outline)
        self.airfoil_outline_color.currentIndexChanged.connect(
            self._update_airfoil_outline
        )
        self.overlay_position.currentIndexChanged.connect(self._update_result_annotations)
        for widget, checked in (
            (self.overlay_airfoil, True),
            (self.overlay_mach, True),
            (self.overlay_aoa, True),
            (self.overlay_reynolds, False),
            (self.overlay_field, True),
        ):
            widget.setChecked(checked)
            form.addRow(widget)
            widget.toggled.connect(self._update_result_annotations)
        self.show_axis.toggled.connect(self._update_result_annotations)
        self.field_combo.currentTextChanged.connect(self._field_selection_changed)
        self.auto_range.toggled.connect(self._range_mode_changed)
        self._range_mode_changed(True)
        self._add_default_button(form, "results", self._reset_results_defaults)
        return page

    def _update_result_annotations(self, *_args) -> None:
        self.result_viewer.set_annotations(
            show_axis=self.show_axis.isChecked(),
            position=self.overlay_position.currentData(),
            text_color=self.overlay_text_color.currentData(),
            axis_color=self.axis_color.currentData(),
            airfoil=self.overlay_airfoil.isChecked(),
            mach=self.overlay_mach.isChecked(),
            aoa=self.overlay_aoa.isChecked(),
            reynolds=self.overlay_reynolds.isChecked(),
            field=self.overlay_field.isChecked(),
        )

    def _update_colormap(self, *_args) -> None:
        self.result_viewer.set_colormap(str(self.colormap.currentData()))

    def _update_result_mesh_edges(self, *_args) -> None:
        self.result_viewer.set_mesh_edges(
            self.show_result_mesh_edges.isChecked(),
            str(self.result_mesh_edge_color.currentData() or "black"),
        )

    def _update_airfoil_outline(self, *_args) -> None:
        self.result_viewer.set_airfoil_outline(
            self.show_airfoil_outline.isChecked(),
            str(self.airfoil_outline_color.currentData() or "white"),
        )

    def _optimization_properties(self) -> QWidget:
        page, form = self._panel("Adjoint optimization")
        self.opt_case = QLineEdit()
        self.opt_case.setPlaceholderText("Run a direct CFD case or select an existing case")
        case_browse = QPushButton("Select case…")
        case_browse.clicked.connect(self._browse_optimization_case)
        case_row = QWidget()
        case_layout = QHBoxLayout(case_row)
        case_layout.setContentsMargins(0, 0, 0, 0)
        case_layout.addWidget(self.opt_case, 1)
        case_layout.addWidget(case_browse)
        self.su2_bin = QLineEdit(str(self._discover_adjoint_bin() or ""))
        su2_browse = QPushButton("Select SU2 bin…")
        su2_browse.clicked.connect(self._browse_su2_bin)
        su2_row = QWidget()
        su2_layout = QHBoxLayout(su2_row)
        su2_layout.setContentsMargins(0, 0, 0, 0)
        su2_layout.addWidget(self.su2_bin, 1)
        su2_layout.addWidget(su2_browse)
        self.parameterization = QComboBox()
        self.parameterization.addItems([
            "CST → D-BCE relay", "D-BCE", "CST", "Hybrid", "SU2 native FFD"
        ])
        self.parameterization.currentIndexChanged.connect(self._ffd_settings_changed)
        self.objective = QComboBox()
        self.objective.addItems(["Fixed AoA: minimize CD", "Fixed CL: minimize CD"])
        self.deformation_mode = QComboBox()
        self.deformation_mode.addItems(["Camber + thickness", "Camber", "Thickness"])
        self.min_thickness = _double(0.005, 0.0001, 0.5, 5, 0.001)
        self.max_displacement = _double(0.01, 0.00001, 0.2, 5, 0.001)
        self.trust_radius = _double(0.0002, 0.000001, 0.01, 6, 0.00005)
        self.optimization_steps = _integer(6, 1, 100, 1)
        self.cst_variables = _integer(12, 2, 100, 1)
        self.bce_variables = _integer(6, 1, 100, 1)
        self.bce_min_half_width = _double(0.05, 0.01, 0.30, 3, 0.005)
        self.bce_min_support_points = _integer(12, 6, 200, 1)
        self.bce_curvature_change = _double(0.6, 0.0, 1000.0, 3, 0.1)
        self.bce_curvature_change.setSpecialValueText("Off / 关闭")
        self.ffd_chordwise_points = _integer(8, 4, 40, 1)
        self.ffd_x_margin = _double(0.03, 0.0, 0.5, 3, 0.01)
        self.ffd_y_margin = _double(0.05, 0.005, 0.5, 3, 0.01)
        for widget in (
            self.ffd_chordwise_points, self.ffd_x_margin, self.ffd_y_margin
        ):
            widget.valueChanged.connect(self._ffd_settings_changed)
        self.adjoint_iterations = _integer(800, 10, 100000, 100)
        self.adjoint_cfl = _double(50.0, 0.1, 1000.0, 2, 5.0)
        self.target_cl = _double(0.5, -5.0, 5.0, 5, 0.05)
        form.addRow("Direct-flow case", case_row)
        form.addRow("SU2 AD bin", su2_row)
        for label, widget in (
            ("Parameterization", self.parameterization),
            ("Objective", self.objective),
            ("Shape variables", self.deformation_mode),
            ("Minimum thickness", self.min_thickness),
            ("Maximum displacement", self.max_displacement),
            ("Initial trust radius", self.trust_radius),
            ("Optimization attempts", self.optimization_steps),
            ("CST variables", self.cst_variables),
            ("D-BCE variables", self.bce_variables),
            ("Minimum D-BCE half-width", self.bce_min_half_width),
            ("Minimum brush support nodes", self.bce_min_support_points),
            ("D-BCE curvature limit |c Δκ| / 曲率变化上限", self.bce_curvature_change),
            ("FFD chordwise points", self.ffd_chordwise_points),
            ("FFD chordwise margin", self.ffd_x_margin),
            ("FFD vertical margin", self.ffd_y_margin),
            ("Adjoint iterations", self.adjoint_iterations),
            ("Adjoint CFL", self.adjoint_cfl),
            ("Target CL", self.target_cl),
        ):
            form.addRow(label, widget)
        button = QPushButton("Start adjoint optimization")
        button.setProperty("accent", True)
        button.clicked.connect(self._start_optimization)
        form.addRow(button)
        self._add_default_button(
            form, "optimization", self._reset_optimization_defaults
        )
        self._ffd_settings_changed()
        return page

    def _ffd_settings_changed(self, *_args) -> None:
        if not hasattr(self, "ffd_view") or not hasattr(self, "parameterization"):
            return
        enabled = self.parameterization.currentIndex() == 4
        self.ffd_view.set_enabled(enabled)
        if all(hasattr(self, name) for name in (
            "ffd_chordwise_points", "ffd_x_margin", "ffd_y_margin"
        )):
            self.ffd_view.set_settings(
                self.ffd_chordwise_points.value(),
                self.ffd_x_margin.value(),
                self.ffd_y_margin.value(),
            )

    @staticmethod
    def _select_combo_data(combo: QComboBox, value: object) -> None:
        index = combo.findData(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _defaults_restored(self, page_zh: str, page_en: str) -> None:
        message = f"{page_zh}已恢复推荐默认值 / {page_en} recommended defaults restored"
        self._set_status(message)
        self._log(message)

    def _reset_bce_defaults(self) -> None:
        self._select_combo_data(self.editor.constraint_mode, "free")
        self._select_combo_data(self.editor.sensitivity, 0.8)
        self._defaults_restored("翼型调整", "Airfoil adjustment")

    def _reset_mesh_defaults(self) -> None:
        defaults = (
            (self.surface_points, 100),
            (self.global_refinement, 1.0),
            (self.leading_edge_size, 0.0015),
            (self.trailing_upper_size, 0.0015),
            (self.trailing_lower_size, 0.0015),
            (self.wake_refinement, 2.0),
            (self.y_plus, 1.0),
            (self.farfield, 20.0),
            (self.domain_scale, 1.0),
            (self.growth_ratio, 1.15),
            (self.bl_thickness, 0.08),
            (self.farfield_size, 0.4),
        )
        for widget, value in defaults:
            widget.setValue(value)
        self._update_mesh_button_state()
        self._defaults_restored("网格生成", "Mesh generation")

    def _reset_solver_defaults(self) -> None:
        self.subsonic_preset.setChecked(False)
        self.solver.setCurrentIndex(0)
        self.turbulence.setCurrentIndex(0)
        for widget, value in (
            (self.mach, 0.15),
            (self.aoa, 2.0),
            (self.reynolds, 3_000_000.0),
            (self.temperature, 288.15),
            (self.cfl, 5.0),
            (self.residual_min, -8.0),
            (self.iterations, 1000),
            (self.live_contour_interval, 15),
        ):
            widget.setValue(value)
        self._select_combo_data(self.thread_mode, "auto")
        self.threads.setValue(self.auto_threads)
        self.live_contour.setChecked(True)
        self._thread_mode_changed()
        self._update_live_flow_timer()
        self._defaults_restored("求解器", "Solver")

    def _reset_results_defaults(self) -> None:
        self.field_combo.setCurrentText("Mach")
        self.auto_range.setChecked(True)
        self.range_min.setValue(0.0)
        self.range_max.setValue(1.0)
        self.show_axis.setChecked(True)
        self._select_combo_data(self.overlay_position, "top_right")
        self._select_combo_data(self.overlay_text_color, "white")
        self._select_combo_data(self.axis_color, "orange")
        self._select_combo_data(self.colormap, "jet")
        self.show_result_mesh_edges.setChecked(False)
        self._select_combo_data(self.result_mesh_edge_color, "black")
        self.show_airfoil_outline.setChecked(True)
        self._select_combo_data(self.airfoil_outline_color, "white")
        for widget, checked in (
            (self.overlay_airfoil, True),
            (self.overlay_mach, True),
            (self.overlay_aoa, True),
            (self.overlay_reynolds, False),
            (self.overlay_field, True),
        ):
            widget.setChecked(checked)
        self._range_mode_changed(True)
        self._update_result_annotations()
        self._update_colormap()
        self._update_result_mesh_edges()
        self._update_airfoil_outline()
        self._defaults_restored("结果显示", "Results display")

    def _reset_optimization_defaults(self) -> None:
        self.parameterization.setCurrentIndex(0)
        self.objective.setCurrentIndex(0)
        self.deformation_mode.setCurrentIndex(0)
        for widget, value in (
            (self.min_thickness, 0.005),
            (self.max_displacement, 0.01),
            (self.trust_radius, 0.0002),
            (self.optimization_steps, 6),
            (self.cst_variables, 12),
            (self.bce_variables, 6),
            (self.bce_min_half_width, 0.05),
            (self.bce_min_support_points, 12),
            (self.bce_curvature_change, 0.6),
            (self.ffd_chordwise_points, 8),
            (self.ffd_x_margin, 0.03),
            (self.ffd_y_margin, 0.05),
            (self.adjoint_iterations, 800),
            (self.adjoint_cfl, 50.0),
            (self.target_cl, 0.5),
        ):
            widget.setValue(value)
        self._ffd_settings_changed()
        self._defaults_restored("伴随优化", "Adjoint optimization")

    def _build_output_dock(self) -> None:
        dock = QDockWidget("Output / Convergence Log", self)
        dock.setObjectName("OutputDock")
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(10000)
        dock.setWidget(self.log_view)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)
        self.output_dock = dock
        self.resizeDocks([dock], [190], Qt.Orientation.Vertical)

    def _build_status_bar(self) -> None:
        bar = QStatusBar(self)
        self.setStatusBar(bar)
        self.status_label = QLabel("Ready")
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFixedWidth(220)
        bar.addWidget(self.status_label, 1)
        bar.addPermanentWidget(self.progress)

    def _connect_backend(self) -> None:
        self.backend.log.connect(self._log)
        self.backend.started.connect(lambda: self._set_status("Backend task started"))
        self.backend.runningChanged.connect(self._running_changed)
        self.backend.finished.connect(self._backend_finished)
        self.backend.failed.connect(self._backend_failed)
        self.optimizer.log.connect(self._log)
        self.optimizer.runningChanged.connect(self._optimizer_running_changed)
        self.optimizer.finished.connect(self._optimizer_finished)

    def _restore_state(self) -> None:
        geometry = self.settings.value("geometry")
        state = self.settings.value("state")
        if geometry:
            self.restoreGeometry(geometry)
        if state:
            self.restoreState(state)
        workdir = self.settings.value("workdir")
        if workdir:
            saved = Path(str(workdir)).expanduser()
            lowered = str(saved).replace("/", "\\").lower()
            if "\\build\\pytest_" not in lowered:
                self.workdir_edit.setText(str(saved))
        theme = str(self.settings.value("theme", "dark"))
        theme_index = self.theme_combo.findData(theme)
        self.theme_combo.setCurrentIndex(max(0, theme_index))
        self._set_theme()
        cpu_mode = str(self.settings.value("cpu_mode", "auto"))
        cpu_index = self.thread_mode.findData(cpu_mode)
        self.thread_mode.setCurrentIndex(max(0, cpu_index))
        self.threads.setValue(int(self.settings.value("threads", self.auto_threads)))
        self._thread_mode_changed()
        self.live_contour.setChecked(
            str(self.settings.value("live_contour", "true")).lower() not in {"false", "0"}
        )
        self.live_contour_interval.setValue(
            int(self.settings.value("live_contour_seconds", 15))
        )
        self._update_live_flow_timer()
        mesh_text_color = str(self.settings.value("mesh_annotation_color", "auto"))
        mesh_text_index = self.mesh_annotation_color.findData(mesh_text_color)
        self.mesh_annotation_color.setCurrentIndex(max(0, mesh_text_index))
        self.mesh_viewer.set_annotations(
            text_color=str(self.mesh_annotation_color.currentData() or "auto")
        )
        self.show_result_mesh_edges.setChecked(
            str(self.settings.value("result_mesh_edges", "false")).lower()
            not in {"false", "0"}
        )
        edge_color = str(self.settings.value("result_mesh_edge_color", "black"))
        edge_index = self.result_mesh_edge_color.findData(edge_color)
        self.result_mesh_edge_color.setCurrentIndex(max(0, edge_index))
        self._update_result_mesh_edges()
        self.show_airfoil_outline.setChecked(
            str(self.settings.value("show_airfoil_outline", "true")).lower()
            not in {"false", "0"}
        )
        outline_color = str(self.settings.value("airfoil_outline_color", "white"))
        outline_index = self.airfoil_outline_color.findData(outline_color)
        self.airfoil_outline_color.setCurrentIndex(max(0, outline_index))
        self._update_airfoil_outline()

    def _reset_layout(self) -> None:
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.pipeline_dock)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.properties_dock)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.output_dock)
        for dock in (self.pipeline_dock, self.properties_dock, self.output_dock):
            dock.show()

    @staticmethod
    def _discover_adjoint_bin() -> Path | None:
        candidates: list[Path] = []
        if os.environ.get("SU2_PARAMETRIC_BIN"):
            candidates.append(Path(os.environ["SU2_PARAMETRIC_BIN"]))
        candidates.extend(
            (
                resource_root() / "solvers" / "SU2" / "bin",
                resource_root().parent / "solvers" / "SU2" / "bin",
            )
        )
        required = ("SU2_CFD.exe", "SU2_CFD_AD.exe", "SU2_DOT_AD.exe", "SU2_DEF.exe")
        return next((path.resolve() for path in candidates if all((path / name).is_file() for name in required)), None)

    @staticmethod
    def _runtime_bin(su2_bin: Path) -> Path | None:
        dlls = ("libgcc_s_seh-1.dll", "libstdc++-6.dll", "libwinpthread-1.dll")
        if all((su2_bin / name).is_file() for name in dlls):
            return su2_bin
        candidates = (
            resource_root() / "third_party" / "msys2-portable" / "msys64" / "ucrt64" / "bin",
            su2_bin.parent / "runtime",
        )
        return next((path.resolve() for path in candidates if all((path / name).is_file() for name in dlls)), None)

    def _suggest_adjoint_cfl(self, case: Path) -> None:
        # Only inherit the validated steady low-Mach SA preset on case handoff.
        try:
            params = json.loads((case / "case_request.json").read_text(encoding="utf-8"))["parameters"]
            match = (params.get("low_mach_sa") and params.get("cfl") == 900
                     and params.get("mach", 1) <= 0.3)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            match = False
        self.adjoint_cfl.setValue(900 if match else 50)

    def _browse_optimization_case(self) -> None:
        start = self.opt_case.text() or (str(self.current_case) if self.current_case else self.workdir_edit.text())
        path = QFileDialog.getExistingDirectory(self, "Select solved SU2 case", start)
        if path:
            self.opt_case.setText(path)
            self._suggest_adjoint_cfl(Path(path))

    def _browse_su2_bin(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Select SU2 AD bin", self.su2_bin.text())
        if path:
            self.su2_bin.setText(path)

    def _prepare_optimization(self) -> tuple[Path, Path]:
        case_text = self.opt_case.text().strip()
        case = Path(case_text).expanduser().resolve() if case_text else None
        if case is None:
            raise ValueError("Run direct CFD first or select a solved case directory.")
        free_gib = shutil.disk_usage(case).free / (1024 ** 3)
        if free_gib < 5.0:
            raise OSError(
                f"The optimization drive has only {free_gib:.2f} GiB free. "
                "Move the direct-flow case to a drive with at least 5 GiB free first."
            )
        su2_bin_text = self.su2_bin.text().strip()
        su2_bin = Path(su2_bin_text).expanduser().resolve() if su2_bin_text else self._discover_adjoint_bin()
        if su2_bin is None:
            raise FileNotFoundError("Select a SU2 bin containing CFD, CFD_AD, DOT_AD and DEF executables.")
        methods = ("relay", "bce", "cst", "hybrid", "ffd")
        shapes = ("both", "camber", "thickness")
        objective_mode = "fixed_aoa" if self.objective.currentIndex() == 0 else "fixed_lift"
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        config_path = case / "parametric_optimization" / f"qt_study_{stamp}.json"
        target_cl = self.target_cl.value() if objective_mode == "fixed_lift" else None
        prepare_case_config(
            case_dir=case,
            su2_bin=su2_bin,
            output_config=config_path,
            runtime_bin=self._runtime_bin(su2_bin),
            mode=methods[self.parameterization.currentIndex()],
            objective_mode=objective_mode,
            target_cl=target_cl,
            dcl_dalpha=0.1 if target_cl is not None else None,
            dcd_dcl=0.01 if target_cl is not None else None,
        )
        payload = json.loads(config_path.read_text(encoding="utf-8"))
        output = config_path.parent / stamp
        payload["output"] = str(output.resolve())
        payload["steps"] = self.optimization_steps.value()
        payload["parameterization"].update(
            {
                "shape_mode": shapes[self.deformation_mode.currentIndex()],
                "cst_variables": self.cst_variables.value(),
                "bce_variables": self.bce_variables.value(),
                "bce_min_half_width": self.bce_min_half_width.value(),
                "bce_min_support_points": self.bce_min_support_points.value(),
                "bce_max_curvature_change": self.bce_curvature_change.value() or None,
                "ffd_chordwise_points": self.ffd_chordwise_points.value(),
                "ffd_x_margin": self.ffd_x_margin.value(),
                "ffd_y_margin": self.ffd_y_margin.value(),
            }
        )
        payload["constraints"].update(
            {
                "min_thickness": self.min_thickness.value(),
                "max_displacement": self.max_displacement.value(),
            }
        )
        payload["trust_region"]["initial_radius"] = self.trust_radius.value()
        payload["trust_region"]["maximum_radius"] = max(
            payload["trust_region"]["maximum_radius"], self.trust_radius.value()
        )
        payload["solver"].update(
            {
                "adjoint_iterations": self.adjoint_iterations.value(),
                "adjoint_cfl": self.adjoint_cfl.value(),
                "direct_iterations": max(payload["solver"]["direct_iterations"], self.iterations.value()),
                "correction_iterations": max(payload["solver"]["correction_iterations"], self.iterations.value()),
                "threads": self._effective_threads(),
            }
        )
        payload["case"].update(
            {
                "mach": self.mach.value(), "reynolds": self.reynolds.value(),
                "aoa_deg": self.aoa.value(), "temperature": self.temperature.value(),
                "initial_cl": None, "initial_cd": None,
            }
        )
        config_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return config_path, output

    def _start_optimization(self) -> None:
        if self.backend.running or self.optimizer.running:
            QMessageBox.warning(self, "Busy", "Wait for or stop the current task first.")
            return
        try:
            config_path, output = self._prepare_optimization()
            output.mkdir(parents=True, exist_ok=True)
            self.optimization_output = output
            self.optimization_history.clear()
            self._invalidate_workflow_from(4)
            self.ffd_view.clear_comparison()
            self.optimizer.start(config_path)
        except Exception as exc:
            QMessageBox.critical(self, "Optimization start failed", str(exc))
            return
        self._log(f"OPTIMIZATION {config_path}")
        self.progress.setRange(0, 0)
        self.tabs.setCurrentIndex(4)

    def _optimizer_running_changed(self, running: bool) -> None:
        self.optimize_start.setEnabled(not running)
        self.optimize_stop.setEnabled(running)
        self.action_stop.setEnabled(running or self.backend.running)
        self._update_mesh_button_state()
        if not running:
            self.progress.setRange(0, 100)

    def _optimizer_finished(self, exit_code: int) -> None:
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        if self.optimizer.canceled:
            self._set_status("伴随优化已停止 / Adjoint optimization stopped")
            return
        if exit_code:
            self._set_status(f"Optimization failed (exit {exit_code})")
            QMessageBox.critical(self, "Optimization failed", "See Output / Convergence Log for details.")
            return
        self._load_optimization_history()
        try:
            if self.optimization_output is None:
                raise ValueError("Missing optimization output directory")
            summary_path = self.optimization_output / "optimization_summary.json"
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            accepted = summary["final"]["accepted_steps"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self._set_status("无法读取优化结果 / Optimization result unavailable")
            self._log(str(exc))
            return
        self.progress.setValue(100)
        if not accepted:
            self._invalidate_workflow_from(4)
            message = "本轮未接受任何候选 / No optimization step accepted"
            self._set_status(message)
            self._log(message)
            return
        self._set_status("伴随优化完成 / Adjoint optimization completed")
        self._set_workflow_completed(4)

    def _load_optimization_history(self) -> None:
        output = getattr(self, "optimization_output", None)
        history = output / "optimization_history.csv" if output else None
        self.optimization_history.clear()
        if history is None or not history.is_file():
            self._log("Optimization completed without optimization_history.csv")
            return
        with history.open("r", encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                elapsed = row.get("attempt_seconds") or row.get("total_seconds")
                values = [
                    row.get("attempt", row.get("step", "")),
                    row.get("stage", ""),
                    row.get("accepted", ""),
                    row.get("objective", row.get("cd", "")),
                    row.get("trust_radius", ""),
                    f"{float(elapsed):.2f}" if elapsed else "—",
                ]
                self.optimization_history.addTopLevelItem(QTreeWidgetItem(values))
        for column in range(self.optimization_history.columnCount()):
            self.optimization_history.resizeColumnToContents(column)
        final_airfoil = output / "final_airfoil.dat"
        if final_airfoil.is_file():
            self._log(f"Optimized airfoil: {final_airfoil}")
            initial_airfoil = output / "initial_airfoil.dat"
            if initial_airfoil.is_file():
                try:
                    self.ffd_view.load_comparison(initial_airfoil, final_airfoil)
                except Exception as exc:
                    self._log(f"FFD comparison display deferred: {exc}")

    def _stop_tasks(self) -> None:
        if self.backend.running:
            if self._active_backend_mode == "solve":
                self._stop_solver_now()
            else:
                self.backend.terminate()
        if self.optimizer.running:
            self.optimizer.terminate()

    def _browse_workdir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Select work directory", self.workdir_edit.text())
        if path:
            self.workdir_edit.setText(path)

    def _open_mesh_file(self) -> None:
        if self.backend.running or self.optimizer.running:
            return
        path, _ = QFileDialog.getOpenFileName(
            self, self._mesh_text("Open SU2 mesh"), self.workdir_edit.text(), "SU2 mesh (*.su2)"
        )
        if not path:
            return
        try:
            self._import_external_mesh(path)
        except Exception as exc:
            QMessageBox.critical(self, self._mesh_text("Mesh import failed"), str(exc))

    def _mesh_text(self, text: str) -> str:
        return ZH_TEXT.get(text, text) if self.ui_language == "zh" else text

    def _import_external_mesh(self, path: str | Path) -> None:
        mesh = read_mesh(path)
        self.mesh_viewer.load_mesh(mesh, case_metadata={"airfoil": mesh.path.stem})
        self.external_mesh = mesh
        self.external_mesh_file.setText(mesh.path.name)
        self.external_mesh_file.setToolTip(str(mesh.path))
        self._invalidate_workflow_from(1)
        self._reset_external_boundaries()
        self.tabs.setCurrentIndex(1)
        if self._external_request is not None:
            self.mesh_viewer.fit_airfoil()
        self._log(f"已导入外部网格 / Imported external mesh: {mesh.path}")

    def _reset_external_boundaries(self) -> None:
        mesh = self.external_mesh
        if mesh is None:
            return
        self.external_wall_marker.blockSignals(True)
        self.external_wall_marker.clear()
        self.external_wall_marker.addItem(self._mesh_text("Select the wing wall…"), None)
        self.external_farfield.blockSignals(True)
        self.external_farfield.clear()
        defaults = []
        for marker, edges in mesh.markers.items():
            self.external_wall_marker.addItem(marker, marker)
            item = QListWidgetItem(f"{marker}  ({len(edges):,})")
            item.setData(Qt.ItemDataRole.UserRole, marker)
            item.setCheckState(Qt.CheckState.Checked)
            self.external_farfield.addItem(item)
            if marker.casefold() in {"airfoil", "wing", "wall"} and mesh.is_closed_wall(marker):
                defaults.append(self.external_wall_marker.count() - 1)
        if len(defaults) == 1:
            self.external_wall_marker.setCurrentIndex(defaults[0])
        self.external_wall_marker.blockSignals(False)
        self.external_farfield.blockSignals(False)
        self.external_wall_type.setCurrentIndex(0)
        self.external_wall_temperature.setValue(300.0)
        self._external_wall_changed()

    def _external_wall_changed(self, *_args) -> None:
        if self.external_mesh is None:
            return
        marker = self.external_wall_marker.currentData()
        self.external_farfield.blockSignals(True)
        for index in range(self.external_farfield.count()):
            item = self.external_farfield.item(index)
            is_wall = item.data(Qt.ItemDataRole.UserRole) == marker
            item.setHidden(is_wall)
            item.setCheckState(Qt.CheckState.Unchecked if is_wall else Qt.CheckState.Checked)
        self.external_farfield.blockSignals(False)
        self.mesh_viewer.set_mesh_wall(
            self.external_mesh, marker if self.external_mesh.is_closed_wall(marker) else None
        )
        self._validate_external_boundaries()

    def _validate_external_boundaries(self, *_args) -> None:
        self._check_subsonic_preset()
        self._sync_wake_profile()
        mesh = self.external_mesh
        previous = self._external_request
        self._external_request = None
        self.external_mesh_panel.setVisible(mesh is not None)
        self.generated_mesh_panel.setVisible(mesh is None)
        self.mesh_use_generated_button.setVisible(mesh is not None)
        if mesh is None:
            self.solver_mesh_source.setText(self._mesh_text("Generated from current airfoil"))
        else:
            self.external_wall_marker.setItemText(0, self._mesh_text("Select the wing wall…"))
            self.external_mesh_counts.setText(
                f"{len(mesh.nodes):,} {'节点' if self.ui_language == 'zh' else 'nodes'}  /  "
                f"{len(mesh.cells):,} {'单元' if self.ui_language == 'zh' else 'cells'}"
            )
            wall = self.external_wall_marker.currentData()
            farfield = [
                item.data(Qt.ItemDataRole.UserRole)
                for item in (self.external_farfield.item(i) for i in range(self.external_farfield.count()))
                if item.checkState() == Qt.CheckState.Checked
            ]
            wall_type = self.external_wall_type.currentData()
            self.external_wall_temperature.setEnabled(wall_type == "ISOTHERMAL")
            effective_wall = wall_type
            if wall_type == "AUTO":
                effective_wall = "SLIP" if self.solver.currentText() == "EULER" else "ADIABATIC"
            temperature = self.external_wall_temperature.value()
            error = None
            if not mesh.is_closed_wall(wall):
                error = "Select a closed airfoil wall inside the domain."
            elif set(farfield) != set(mesh.markers) - {wall} or not farfield:
                error = "Assign every remaining marker to the farfield."
            elif (effective_wall == "SLIP") != (self.solver.currentText() == "EULER"):
                error = "Choose a wall condition compatible with the selected solver."
            state = "Boundary setup required" if error else "External mesh ready"
            self.external_mesh_feedback.setText(self._mesh_text(error or state))
            if error is None:
                self._external_request = {
                    "path": str(mesh.path), "stamp": list(mesh.stamp),
                    "wall_marker": wall, "farfield_markers": farfield,
                    "wall_type": effective_wall, "wall_temperature": temperature,
                }
            self.solver_mesh_source.setText(f"{mesh.path.name} — {self._mesh_text(state)}")
            if previous != self._external_request:
                self._invalidate_workflow_from(2)
            self._set_workflow_completed(1)
        self._update_mesh_button_state()

    def _use_generated_mesh(self) -> None:
        if self.backend.running or self.optimizer.running:
            return
        self.external_mesh = None
        self._mesh_exists = False
        self._generated_mesh_case = None
        self.mesh_viewer.clear()
        self._invalidate_workflow_from(1)
        self._validate_external_boundaries()
        self._set_status(self._mesh_text("Mesh source changed"))

    def _open_vtu_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Open VTU result", self.workdir_edit.text(), "VTK unstructured grid (*.vtu);;All files (*)"
        )
        if not path:
            return
        try:
            self.result_viewer.load_vtu(path)
            self.result_display_tabs.setCurrentIndex(0)
            self._set_workflow_completed(3)
            self.tabs.setCurrentIndex(3)
        except Exception as exc:
            QMessageBox.critical(self, "VTU display failed", str(exc))

    def _tab_changed(self, index: int) -> None:
        self.properties.setCurrentIndex(index)
        if hasattr(self, "workflow_stepper"):
            self.workflow_stepper.setCurrentStep(index)

    def _set_workflow_completed(self, *steps: int) -> None:
        self._workflow_completed.update(int(step) for step in steps)
        if hasattr(self, "workflow_stepper"):
            self.workflow_stepper.setCompletedSteps(self._workflow_completed)

    def _flow_state(self) -> tuple:
        # Record submitted conditions separately from the reusable grid.
        p = self._parameters()
        return (self._external_request, *(p[k] for k in (
            "solver", "turbulence", "mach", "aoa", "reynolds", "temperature", "cfl",
            "low_mach_sa", "low_mach_sst", "sst_scheme",
            "subsonic_euler", "wake_profile", "iterations", "residual_min",
        )))

    def _invalidate_solution(self, *_args) -> None:
        self._invalidate_workflow_from(2)

    def _invalidate_workflow_from(self, step: int) -> None:
        if step <= 2 and self._linked_solve is not None:
            if self.opt_case.text() == str(self._linked_solve):
                self.opt_case.clear()
            self._linked_solve = None
            self._previous_conditions = True
            self._apply_result_quality(self._last_result_quality)
        self._workflow_completed = {
            completed for completed in self._workflow_completed if completed < int(step)
        }
        if hasattr(self, "workflow_stepper"):
            self.workflow_stepper.setCompletedSteps(self._workflow_completed)

    @staticmethod
    def _geometry_digest(x, upper, lower) -> str:
        digest = hashlib.sha256()
        for values in (x, upper, lower):
            digest.update(memoryview(values.astype("<f8", copy=False)))
        return digest.hexdigest()

    def _mesh_settings_signature(self) -> tuple | None:
        if not hasattr(self, "surface_points"):
            return None
        parameters = self._parameters()
        wall = ("slip",) if parameters["subsonic_euler"] else (parameters["reynolds"], parameters["y_plus"])
        profile = parameters["wake_profile"]
        mesh_profile = {"pressure": "spread", "euler_stable": "euler_balance"}.get(profile, profile)
        return wall + (mesh_profile,) + tuple(parameters[name] for name in (
            "surface_points",
            "global_refinement",
            "leading_edge_size",
            "trailing_upper_size",
            "trailing_lower_size",
            "wake_refinement",
            "farfield",
            "domain_scale",
            "growth_ratio",
            "boundary_layer_thickness",
            "farfield_size",
        ))

    def _update_mesh_button_state(self, *_args) -> None:
        if not hasattr(self, "mesh_update_button") or not hasattr(self, "mesh_generate_button"):
            return
        geometry_stale = (
            self._mesh_exists
            and self._meshed_geometry_signature != self._geometry_signature
        )
        settings_stale = (
            self._mesh_exists
            and (self._meshed_settings_signature != self._mesh_settings_signature()
                 or (self._generated_mesh_case is not None and not self._reuse_candidate()))
        )
        if self.external_mesh is None:
            label = "Generated from current airfoil"
            if self._mesh_exists and (geometry_stale or settings_stale):
                label = "Inputs changed — remesh before solving"
            elif self._mesh_exists and self._generated_mesh_case:
                label = "Verify and reuse generated mesh"
            self.solver_mesh_source.setText(self._mesh_text(label))
        if self.external_mesh is None and (geometry_stale or settings_stale):
            self._invalidate_workflow_from(1)
        if self.external_mesh is not None:
            source = "External SU2 mesh"
            enabled = accent = False
        elif not self._mesh_exists:
            source = "Generate mesh"
            enabled = True
            accent = True
        elif geometry_stale:
            source = "Airfoil changed — update mesh"
            enabled = True
            accent = True
        elif settings_stale:
            source = "Mesh settings changed — update mesh"
            enabled = True
            accent = True
        else:
            source = "Mesh up to date"
            self._set_workflow_completed(1)
            enabled = False
            accent = False
        text = ZH_TEXT.get(source, source) if getattr(self, "ui_language", "en") == "zh" else source
        busy = self.backend.running or self.optimizer.running
        self.action_mesh.setEnabled(not busy and self.external_mesh is None)
        self.action_open_mesh.setEnabled(not busy)
        self.mesh_import_button.setEnabled(not busy)
        self.mesh_use_generated_button.setEnabled(not busy)
        self.external_mesh_panel.setEnabled(not busy)
        can_solve = not busy and (self.external_mesh is None or self._external_request is not None)
        self.action_solve.setEnabled(can_solve)
        self.solver_run_button.setEnabled(can_solve)
        for button in (self.mesh_update_button, self.mesh_generate_button):
            button.setText(text)
            button.setProperty("accent", accent)
            button.setEnabled(enabled and not busy)
            button.style().unpolish(button)
            button.style().polish(button)

    def _reuse_candidate(self) -> Path | None:
        case = self._generated_mesh_case
        if case is not None and self.external_mesh is None:
            try:
                if (case.parent == Path(self.workdir_edit.text()).expanduser().resolve()
                        and (case / "mesh_manifest.json").is_file()
                        and (case / "mesh.su2").is_file()):
                    return case
            except (OSError, ValueError, RuntimeError):
                pass
        return None

    def _mark_mesh_current(self, submitted=None) -> None:
        self._mesh_exists = True
        self._meshed_geometry_signature, self._meshed_settings_signature = (
            submitted or (self._geometry_signature, self._mesh_settings_signature())
        )
        self._set_workflow_completed(0, 1)
        self._update_mesh_button_state()

    def _geometry_changed(self, x, upper, lower) -> None:
        thickness = float((upper - lower).max())
        minimum = float((upper[2:-2] - lower[2:-2]).min())
        self.geometry_valid_label.setText(f"t/c max={thickness:.5f} | min={minimum:.5f}")
        signature = self._geometry_digest(x, upper, lower)
        self._set_workflow_completed(0)
        if signature != self._geometry_signature:
            self._geometry_signature = signature
            if self.external_mesh is None and self._mesh_exists and self._meshed_geometry_signature != signature:
                self._invalidate_workflow_from(1)
            self._update_mesh_button_state()
        if hasattr(self, "ffd_view"):
            self.ffd_view.set_geometry(x, upper, lower)

    def _airfoil_path_changed(self, path: str) -> None:
        self.current_airfoil = path
        self._log(f"Current airfoil: {path}")

    def _parameters(self) -> dict:
        return {
            "surface_points": self.surface_points.value(),
            "global_refinement": self.global_refinement.value(),
            "leading_edge_size": self.leading_edge_size.value(),
            "trailing_upper_size": self.trailing_upper_size.value(),
            "trailing_lower_size": self.trailing_lower_size.value(),
            "wake_refinement": self.wake_refinement.value(),
            "y_plus": self.y_plus.value(),
            "farfield": self.farfield.value(),
            "domain_scale": self.domain_scale.value(),
            "growth_ratio": self.growth_ratio.value(),
            "boundary_layer_thickness": self.bl_thickness.value(),
            "farfield_size": self.farfield_size.value(),
            "solver": self.solver.currentText(),
            "turbulence": self.turbulence.currentText(),
            "mach": self.mach.value(),
            "aoa": self.aoa.value(),
            "reynolds": self.reynolds.value(),
            "temperature": self.temperature.value(),
            "cfl": self.cfl.value(),
            "low_mach_sa": self.subsonic_preset.isChecked() and self.solver.currentText() == "RANS" and self.turbulence.currentText() == "SA",
            "low_mach_sst": self.subsonic_preset.isChecked() and self.solver.currentText() == "RANS" and self.turbulence.currentText() == "SST",
            "wake_profile": self.wake_profile.currentData(),
            "sst_scheme": self.sst_scheme.currentData(),
            "subsonic_euler": self.subsonic_preset.isChecked() and self.solver.currentText() == "EULER",
            "residual_min": self.residual_min.value(),
            "iterations": self.iterations.value(),
            "threads": self._effective_threads(),
            "language": self.ui_language,
        }

    def _start_backend(self, mode: str) -> None:
        if self.backend.running or self.optimizer.running:
            QMessageBox.warning(self, "Busy", "Wait for or stop the current task first.")
            return
        if self.external_mesh is not None and (mode != "solve" or self._external_request is None):
            return
        import tempfile
        try:
            if not self.workdir_edit.text().strip():
                raise ValueError("请选择工作目录 / Choose a work directory")
            workdir = Path(self.workdir_edit.text().strip()).expanduser().resolve()
            workdir.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryFile(dir=workdir):
                pass
            free_gib = shutil.disk_usage(workdir).free / (1024 ** 3)
        except (ValueError, OSError, RuntimeError) as exc:
            QMessageBox.warning(self, "工作目录不可写 / Unwritable workspace", str(exc))
            return
        required_gib = 0.6 if mode == "solve" else 0.5
        if free_gib < required_gib:
            QMessageBox.critical(
                self,
                "Insufficient disk space",
                f"{workdir.drive or workdir.anchor} has only {free_gib:.2f} GiB free. "
                f"Select a work directory with at least {required_gib:.1f} GiB free.",
            )
            return
        source = {}
        if self.external_mesh is not None:
            source["external_mesh"] = self._external_request
        else:
            try:
                source["airfoil"] = self.editor.ensure_exported()
                candidate = self._reuse_candidate()
                if mode == "solve" and candidate:
                    source["reuse_mesh_from"] = str(candidate)
            except Exception as exc:
                QMessageBox.critical(self, "Airfoil export failed", str(exc))
                return
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        output = workdir / f"Qt_{mode}_{stamp}"
        try:
            self._pending_snapshot = self._snapshot()
            self._pending_snapshot["case"] = output.name
            if "airfoil" in source:
                self._pending_dat = Path(source["airfoil"]).read_bytes()
            else:
                self._pending_dat = None
        except Exception as exc:
            QMessageBox.warning(self, "Project", str(exc))
            return
        self._submitted_inputs = self._parameters()
        self._active_backend_mode = mode
        self._active_backend_output = output
        self._submitted_mesh_state = (self._geometry_signature, self._mesh_settings_signature())
        self._submitted_flow_state = self._flow_state()
        self._invalidate_workflow_from(2)
        self._previous_conditions = False
        request = {
            "api_version": 1,
            "mode": mode,
            "output_dir": str(output),
            "parameters": self._parameters(),
            **source,
        }
        self._log("REQUEST " + json.dumps(request, ensure_ascii=False))
        self.progress.setRange(0, 0)
        if mode == "solve":
            self._solver_paused = False
            self._solver_stop_pending = False
            self._live_flow_signature = None
            self._live_flow_failed_signature = None
            self._last_result_quality = None
            self._apply_result_quality(None)
            self.solver_monitor.start(
                output / "history.csv", residual_target=self.residual_min.value(),
            )
            self.convergence_timer.start()
            if self.live_contour.isChecked():
                self._update_live_flow_timer()
                self.live_flow_timer.start()
            self.tabs.setCurrentIndex(2)
        try:
            self.backend.start_request(request)
        except Exception as exc:
            self.progress.setRange(0, 100)
            self.progress.setValue(0)
            QMessageBox.critical(self, "Backend start failed", str(exc))

    def _refresh_convergence(self):
        self.solver_monitor.refresh()

    def _refresh_live_flow(self) -> None:
        """Load a stable newly-written SU2 field without resetting the user's camera."""
        if self._active_backend_mode != "solve" or self._active_backend_output is None:
            return
        flow_path = self._active_backend_output / "flow.vtu"
        try:
            stat = flow_path.stat()
        except OSError:
            return
        signature = (stat.st_mtime_ns, stat.st_size)
        if signature == self._live_flow_signature or stat.st_size < 1024:
            return
        # SU2 replaces a large VTU over a short interval.  Waiting until the
        # timestamp is old enough avoids parsing a partially written XML file.
        if time.time() - stat.st_mtime < 1.5:
            return
        try:
            self.result_viewer.load_vtu(
                flow_path, preserve_view=self.result_viewer.dataset is not None
            )
        except Exception as exc:
            if signature != self._live_flow_failed_signature:
                self._log(f"Live contour update deferred: {exc}")
                self._live_flow_failed_signature = signature
            return
        self._live_flow_signature = signature
        self._live_flow_failed_signature = None
        self._set_status(
            f"Live contour updated · {stat.st_size / (1024 * 1024):.1f} MiB · "
            f"{self._effective_threads()} OpenMP threads"
        )

    def _running_changed(self, running: bool) -> None:
        self.action_stop.setEnabled(running or self.optimizer.running)
        self._update_mesh_button_state()
        self._update_solver_controls()
        if not running:
            self.progress.setRange(0, 100)

    def _backend_finished(self, result: dict) -> None:
        self.live_flow_timer.stop()
        self.progress.setRange(0, 100)
        self.progress.setValue(100)
        self.current_case = Path(result["output_dir"])
        self._persist_snapshot(self.current_case)
        if result.get("mode") == "solve":
            self._record_diagnostics(result,getattr(self,"_submitted_inputs",self._parameters()))
        status = result.get("status", "completed")
        if result.get("stop_mode") == "disk_low":
            self._set_status("磁盘余量低于 512 MiB，已停止 / Stopped due to low disk space")
            QMessageBox.warning(self,"SU2","请释放空间后检查重启文件。 / Free disk space and check restart files.")
        elif status == "stopped_after_save":
            self._set_status(f"Stopped after saved output cycle: {self.current_case.name}")
        elif status == "stopped":
            self._set_status(f"Stopped immediately: {self.current_case.name}")
        else:
            self._set_status(f"Completed: {self.current_case.name}")
        self._log(json.dumps(result.get("last_values", {}), ensure_ascii=False, indent=2))
        self._last_result_quality = result.get("result_quality")
        self._apply_result_quality(self._last_result_quality)
        self._populate_results(result)
        mode = result.get("mode")
        if (mode in {"mesh", "solve"} and self.external_mesh is None
                and (self.current_case / "mesh.su2").is_file()):
            self._generated_mesh_case = self.current_case.resolve()
            self._mark_mesh_current(self._submitted_mesh_state)
        self._submitted_mesh_state = None
        timings = result.get("timings", {})
        if "mesh_s" in timings:
            self._log(f"网格 / Mesh {timings['mesh_s']:.2f} s · "
                      f"求解 / Solver {timings.get('solver_s', 0):.2f} s · "
                      f"总计 / Total {timings['total_s']:.2f} s")
        if mode == "solve":
            self.convergence_timer.stop()
            monitor_state = {
                "stopped_after_save": "Stopped after saved output cycle",
                "stopped": "Stopped immediately",
            }.get(status, "Completed")
            self.solver_monitor.finish(
                result.get("last_values", {}),
                monitor_state,
                result.get("convergence"),
            )
            trusted = bool(
                result.get("result_quality", {}).get("trusted_for_comparison")
            )
            current = (1 in self._workflow_completed and
                       self._submitted_flow_state == self._flow_state())
            if trusted and current and result.get("result_quality", {}).get("trusted_for_optimization", True):
                self._linked_solve = self.current_case
                self.opt_case.setText(str(self.current_case))
                self._suggest_adjoint_cfl(self.current_case)
                self._set_workflow_completed(2)
                if result.get("files"):
                    self._set_workflow_completed(3)
                self._set_status(f"迭代收敛 / Iteratively converged · {self.current_case.name}")
            elif not current:
                self._invalidate_solution()
                self._previous_conditions = True
                self._apply_result_quality(self._last_result_quality)
                self._set_status("输入已改变，请重新求解 / Inputs changed. Run CFD again.")
            else:
                self._invalidate_workflow_from(2)
                level = result.get("result_quality", {}).get("level", "unknown")
                self._set_status(f"CFD finished · result reliability {level}: {self.current_case.name}")
            if self.tabs.currentIndex() == 2:
                self.tabs.setCurrentIndex(3)
        else:
            self.tabs.setCurrentIndex(1)
        if status in {"stopped", "stopped_after_save"}:
            reason = {"disk_low":"磁盘空间不足 / Low disk space", "after_save":"已保存并停止 / Stopped after save"}.get(
                result.get("stop_mode"), "已停止 / Stopped")
            self._set_status(f"{reason} · {self.current_case.name}")
        self._active_backend_mode = None
        self._solver_paused = False
        self._solver_stop_pending = False
        self._update_solver_controls()

    def _apply_result_quality(self, quality: dict | None) -> None:
        if not hasattr(self, "result_quality_banner"):
            return
        quality = quality or {}
        level = str(quality.get("level", "waiting"))
        summary = str(
            quality.get("summary", "Waiting for a completed CFD convergence assessment.")
        )
        labels_en = {
            "high": "HIGH",
            "provisional": "PROVISIONAL",
            "low": "LOW",
            "invalid": "INVALID",
            "waiting": "WAITING",
        }
        labels_zh = {
            "high": "高",
            "provisional": "暂定",
            "low": "低",
            "invalid": "无效",
            "waiting": "等待",
        }
        summaries_zh = {
            "high": "残差与连续气动力稳定性检查均已通过。",
            "provisional": "残差已达标，但连续气动力稳定窗口尚不完整。",
            "low": "迭代收敛检查未通过，不建议用于性能对比或优化。",
            "invalid": "求解未形成可用的完整保存状态。",
            "waiting": "等待 CFD 求解完成并进行自动判定。",
        }
        if self.ui_language == "zh":
            if level == "provisional" and quality.get("checks", {}).get("iterative_convergence"):
                summaries_zh["provisional"] = "按保存周期停止，请确认保存步与收敛记录一致。"
            text = f"结果可信度：{labels_zh.get(level, level)}（迭代） · {summaries_zh.get(level, summary)}"
        else:
            text = f"Iterative reliability: {labels_en.get(level, level.upper())} · {summary}"
        diag = quality.get("diagnostics", {})
        if level != "invalid" and quality.get("checks", {}).get("positive_drag") is False:
            text = ("阻力非正 · 已禁用本次结果优化，请复核网格与离散格式" if self.ui_language == "zh"
                    else "Non-positive drag · Optimization blocked. Check mesh and numerics.")
            if diag.get("cd_final") is not None:
                text += f"  CD {diag['cd_final']:.7f}"
        wake = quality.get("euler_wake")
        if wake:
            text += ("  ·  欧拉尾迹峰值总压亏损" if self.ui_language == "zh"
                     else "  ·  Euler peak total pressure loss")
            text += f" (x/c=1.2) {wake['peak_loss_pct']:.3f}%  ·  M_TE {wake['te_mach']:.5f}"
            text += ("  无黏结果不含摩擦阻力。" if self.ui_language == "zh"
                     else "  Inviscid results exclude skin friction.")
        residual = (diag.get("residual_final") or {}).get("rms[Rho]")
        if residual is not None:
            text += (f"  log10 RMS(ρ) {residual:.3f} / {diag['target']:g}  ·  "
                     f"ΔCL {diag['cl_range']:.2g} / {diag['cl_tolerance']:.0e}  ·  "
                     f"ΔCD {diag['cd_range']:.2g} / {diag['cd_tolerance']:.0e}  ·  "
                     f"N {diag['samples']}/{diag['window']}")
            tips = {
                "converged": ("网格无关性与实验误差需另行验证。", "Check grid independence and experimental errors separately."),
                "insufficient_history": ("需要更多连续迭代记录。", "More contiguous iterations are required."),
                "slow_decay": ("残差缓慢下降，建议增加迭代上限。", "Slow decay. Increase the iteration budget."),
                "residual_not_met": ("残差仍在下降，建议增加迭代上限。", "Residual decreasing. Allow more iterations."),
                "stagnated": ("残差停滞，请检查网格、CFL 和离散格式。", "Stalled. Check the mesh, CFL and discretization."),
                "diverging": ("残差上升，请检查边界并降低 CFL。", "Residual rising. Check boundaries and reduce CFL."),
                "isolated_crossing": ("只有末步达标，近期中位数仍偏高。", "Recent median residual remains too high."),
                "force_unstable": ("气动力仍在变化，检查是否存在非定常流动。", "Forces unstable. Check for unsteady flow."),
            }
            if diag.get("status") in tips and level != "invalid":
                text += "  " + tips[diag["status"]][0 if self.ui_language == "zh" else 1]
            peak = diag.get("density_tail_peak")
            if peak is not None and residual <= diag["target"] and peak > diag["target"] + 0.5:
                text += (f"  近期残差峰值 {peak:.3f}，建议复算。" if self.ui_language == "zh"
                         else f"  Recent residual spike {peak:.3f}. Recheck convergence.")
        wall = quality.get("wall_y_plus")
        split = quality.get("wall_forces")
        if split:
            text += ("  ·  末步压差 / 摩擦 CD " if self.ui_language == "zh"
                     else "  ·  Final pressure / friction CD ")
            text += f"{split['CD_pressure']:.7f} / {split['CD_shear']:.7f}"
            if not split["within_tolerance"]:
                text += ("  翼面积分与历史值不符，请复核。" if self.ui_language == "zh"
                         else "  Check wall integration against history.")
        if wall:
            text += ("  ·  实算 y+ 中位 / 最大 " if self.ui_language == "zh" else "  ·  y+ median / max ")
            text += f"{wall['median']:.2f} / {wall['maximum']:.2f}"
            if wall["maximum"] > 1:
                text += f"  ({wall['fraction_above_one']:.1%} > 1)"
        warnings = quality.get("warnings") or []
        scope_note = str(quality.get("scope_note", ""))
        tooltip = "\n".join(str(item) for item in warnings)
        if scope_note:
            tooltip = (tooltip + "\n\n" + scope_note).strip()
        if self._previous_conditions and quality:
            text = ("上次算例 · 当前输入需重新求解" if self.ui_language == "zh"
                    else "Previous case · rerun with current inputs") + "  |  " + text
            level = "provisional"
        self.result_quality_banner.setText(text)
        self.result_quality_banner.setToolTip(tooltip)
        self.result_quality_banner.setProperty("quality", level)
        self.result_quality_banner.style().unpolish(self.result_quality_banner)
        self.result_quality_banner.style().polish(self.result_quality_banner)

    def _backend_failed(self, message: str) -> None:
        self.live_flow_timer.stop()
        self.convergence_timer.stop()
        self.solver_monitor.refresh()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self._set_status("Task failed")
        if self._active_backend_mode == "solve":
            self._last_result_quality = {
                "level": "invalid",
                "summary": "The solver task failed before a trustworthy result was produced.",
                "warnings": [message],
            }
            self._apply_result_quality(self._last_result_quality)
            self._invalidate_workflow_from(2)
        if self._active_backend_output:
            self._persist_snapshot(self._active_backend_output)
        self._record_diagnostics({"error":message},getattr(self,"_submitted_inputs",self._parameters()))
        self._log("ERROR: " + message)
        self._active_backend_mode = None
        self._solver_paused = False
        self._solver_stop_pending = False
        self._update_solver_controls()
        from qt_app.project_tools import diagnose
        zh, en, _ = diagnose(self._parameters(), {"error":message}, self.external_mesh is not None)
        QMessageBox.critical(self, "Task failed", self._t(zh,en)+"\n"+message)

    def _populate_results(self, result: dict) -> None:
        self.result_files.clear()
        images: list[Path] = []
        mesh_path: Path | None = None
        flow_path: Path | None = None
        for relative, absolute in sorted(result.get("files", {}).items()):
            path = Path(absolute)
            size = path.stat().st_size if path.is_file() else 0
            item = QTreeWidgetItem([relative, f"{size / 1024:.1f} KiB"])
            item.setData(0, Qt.ItemDataRole.UserRole, str(path))
            self.result_files.addTopLevelItem(item)
            if path.suffix.lower() == ".png":
                images.append(path)
            if path.name.lower() == "mesh.su2":
                mesh_path = path
            if path.name.lower() == "flow.vtu":
                flow_path = path
        if mesh_path is not None and self.external_mesh is None:
            try:
                previous = self._generated_mesh_case
                reuse = (result.get("mesh") or {}).get("action") == "reused"
                if (reuse and previous and self.mesh_viewer.dataset is not None
                        and self.mesh_viewer.source_path == previous / "mesh.su2"):
                    self.mesh_viewer.refresh_mesh_metadata(mesh_path)
                else:
                    self.mesh_viewer.load_su2(mesh_path)
            except Exception as exc:
                self._log(f"VTK mesh display failed: {exc}")
        if flow_path is not None:
            try:
                self.result_viewer.load_vtu(flow_path)
                self.result_display_tabs.setCurrentIndex(0)
            except Exception as exc:
                self._log(f"VTK field display failed: {exc}")
        preferred = next((p for p in images if "Contour" in p.name), None)
        preferred = preferred or next((p for p in images if "Convergence" in p.name), None)
        preferred = preferred or (images[0] if images else None)
        if preferred:
            self._show_image(preferred, switch=flow_path is None)

    def _show_image(self, path: Path, *, switch: bool = True) -> None:
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            return
        margins = self.result_image.contentsMargins()
        target = self.result_image.size()
        target.setWidth(max(1, target.width() - margins.left() - margins.right()))
        target.setHeight(max(1, target.height() - margins.top() - margins.bottom()))
        self.result_image.setPixmap(pixmap.scaled(target, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        self.result_image.setToolTip(str(path))
        if switch:
            self.result_display_tabs.setCurrentIndex(1)
            self.tabs.setCurrentIndex(3)

    def _open_result_item(self, item: QTreeWidgetItem) -> None:
        path = Path(item.data(0, Qt.ItemDataRole.UserRole))
        if path.suffix.lower() == ".png":
            self._show_image(path)
        elif path.suffix.lower() == ".vtu":
            try:
                self.result_viewer.load_vtu(path)
                self.result_display_tabs.setCurrentIndex(0)
                self._set_workflow_completed(3)
                self.tabs.setCurrentIndex(3)
            except Exception as exc:
                QMessageBox.critical(self, "VTU display failed", str(exc))
        elif path.suffix.lower() == ".su2":
            try:
                self.mesh_viewer.load_su2(path)
                # Viewing an old result cannot certify it against today's geometry.
                if self.external_mesh is None and path.parent.resolve() != self._generated_mesh_case:
                    self._mesh_exists = False
                    self._generated_mesh_case = None
                    self._invalidate_workflow_from(1)
                    self._update_mesh_button_state()
                self.tabs.setCurrentIndex(1)
            except Exception as exc:
                QMessageBox.critical(self, "Mesh display failed", str(exc))
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _set_result_fields(self, fields: list[str]) -> None:
        selected = self.result_viewer.current_field
        self.field_combo.blockSignals(True)
        self.field_combo.clear()
        self.field_combo.addItems(fields)
        if selected in fields:
            self.field_combo.setCurrentText(selected)
        self.field_combo.blockSignals(False)

    def _result_range_changed(self, lower: float, upper: float) -> None:
        self.range_min.setValue(lower)
        self.range_max.setValue(upper)

    def _range_mode_changed(self, automatic: bool) -> None:
        self.range_min.setEnabled(not automatic)
        self.range_max.setEnabled(not automatic)

    def _field_selection_changed(self, name: str) -> None:
        if name and self.result_viewer.dataset is not None and self.auto_range.isChecked():
            try:
                self.result_viewer.set_field(name, auto=True)
            except Exception as exc:
                self._log(f"Field selection failed: {exc}")

    def _apply_result_field(self) -> None:
        name = self.field_combo.currentText()
        if not name:
            QMessageBox.information(self, "No field", "Load a flow.vtu result first.")
            return
        try:
            limits = None if self.auto_range.isChecked() else (self.range_min.value(), self.range_max.value())
            self.result_viewer.set_field(name, auto=self.auto_range.isChecked(), limits=limits)
            self.result_display_tabs.setCurrentIndex(0)
            self.tabs.setCurrentIndex(3)
        except Exception as exc:
            QMessageBox.critical(self, "Color range failed", str(exc))

    def _log(self, text: str) -> None:
        if text:
            rendered: list[str] = []
            for line in text.splitlines() or [text]:
                if line.startswith("MESH_PROGRESS|"):
                    parts = line.split("|", 2)
                    if len(parts) == 3:
                        line = f"网格进度 / Mesh progress {parts[1]}% · {parts[2]}"
                rendered.append(line)
            self.log_view.appendPlainText("\n".join(rendered))
            scrollbar = self.log_view.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)
        self.statusBar().showMessage(text, 5000)

    def _capture_workspace(self) -> None:
        """Save a lossless, full-window UI capture for reports and support."""
        labels = ("airfoil", "mesh", "solver", "results", "adjoint")
        page = labels[self.tabs.currentIndex()] if self.tabs.currentIndex() < len(labels) else "workspace"
        language = str(self.language_combo.currentData() or "en")
        directory = Path(self.workdir_edit.text()).expanduser() / "screenshots"
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        path = directory / f"{page}_{language}_{stamp}.png"
        if not self.grab().save(str(path), "PNG"):
            QMessageBox.critical(self, "Capture failed", str(path))
            return
        self._log(f"Workspace capture: {path}")
        self._set_status(f"Saved: {path.name}")

    def _about(self) -> None:
        QMessageBox.about(
            self,
            "About SU2 Airfoil Studio Qt",
            f"SU2 Airfoil Studio\nQt frontend {QT_FRONTEND_VERSION}\nValidated backend {APP_VERSION}\n\n"
            "Qt 6 dock-based migration inspired by ParaView's desktop interaction model.",
        )

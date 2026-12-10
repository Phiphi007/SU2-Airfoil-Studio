"""Embedded comparison view for SU2's native two-dimensional FFD lattice."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from parametric_adjoint.parameterizations.ffd import FFDBox, make_box


def _split_selig(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rows: list[tuple[float, float]] = []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        fields = line.replace(",", " ").split()
        if len(fields) < 2:
            continue
        try:
            rows.append((float(fields[0]), float(fields[1])))
        except ValueError:
            continue
    data = np.asarray(rows, dtype=float)
    if len(data) < 6:
        raise ValueError(f"Invalid airfoil DAT: {path}")
    leading = int(np.argmin(data[:, 0]))
    first, second = data[: leading + 1], data[leading:]
    upper, lower = (first, second) if np.mean(first[:, 1]) >= np.mean(second[:, 1]) else (second, first)
    grid = np.unique(np.concatenate((upper[:, 0], lower[:, 0])))
    upper = upper[np.argsort(upper[:, 0])]
    lower = lower[np.argsort(lower[:, 0])]
    return grid, np.interp(grid, upper[:, 0], upper[:, 1]), np.interp(grid, lower[:, 0], lower[:, 1])


class FFDComparisonView(FigureCanvasQTAgg):
    def __init__(self, parent=None) -> None:
        self.figure = Figure(figsize=(9.0, 4.2), dpi=100, facecolor="#1e1e1e")
        super().__init__(self.figure)
        self.setParent(parent)
        self.axis = self.figure.add_subplot(111)
        self.language = "en"
        self.enabled = False
        self.chordwise_points = 8
        self.x_margin = 0.03
        self.y_margin = 0.05
        self.geometry: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None
        self.optimized: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None
        self._draw()

    def set_language(self, language: str) -> None:
        self.language = "zh" if language == "zh" else "en"
        self._draw()

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = bool(enabled)
        self._draw()

    def set_settings(self, chordwise_points: int, x_margin: float, y_margin: float) -> None:
        self.chordwise_points = int(chordwise_points)
        self.x_margin = float(x_margin)
        self.y_margin = float(y_margin)
        self._draw()

    def set_geometry(self, x, upper, lower) -> None:
        self.geometry = (
            np.asarray(x, dtype=float).copy(),
            np.asarray(upper, dtype=float).copy(),
            np.asarray(lower, dtype=float).copy(),
        )
        self.optimized = None
        self._draw()

    def load_comparison(self, initial: Path, final: Path) -> None:
        self.geometry = _split_selig(initial)
        self.optimized = _split_selig(final)
        self._draw()

    def clear_comparison(self) -> None:
        self.optimized = None
        self._draw()

    @staticmethod
    def _style(axis) -> None:
        axis.set_facecolor("#1e1e1e")
        axis.tick_params(colors="#c8c8c8", labelsize=8)
        for spine in axis.spines.values():
            spine.set_color("#4a4a4a")
        axis.grid(True, color="#383838", linewidth=0.55, alpha=0.75)
        axis.xaxis.label.set_color("#d8d8d8")
        axis.yaxis.label.set_color("#d8d8d8")
        axis.title.set_color("#efefef")

    def _box(self, x: np.ndarray, upper: np.ndarray, lower: np.ndarray) -> FFDBox:
        return make_box(
            np.concatenate((x, x)),
            np.concatenate((upper, lower)),
            self.chordwise_points,
            self.x_margin,
            self.y_margin,
        )

    def _draw(self) -> None:
        self.axis.clear()
        self._style(self.axis)
        if not self.enabled:
            message = "选择“SU2 原生 FFD”以显示控制框" if self.language == "zh" else "Select SU2 native FFD to display its control lattice"
            self.axis.text(0.5, 0.5, message, ha="center", va="center", color="#9a9a9a", transform=self.axis.transAxes)
            self.axis.set_xticks([])
            self.axis.set_yticks([])
            self.draw_idle()
            return
        if self.geometry is None:
            self.axis.text(0.5, 0.5, "等待翼型 / Waiting for airfoil", ha="center", va="center", color="#9a9a9a", transform=self.axis.transAxes)
            self.draw_idle()
            return
        x, upper, lower = self.geometry
        box = self._box(x, upper, lower)
        initial_label = "基准翼型" if self.language == "zh" else "Baseline airfoil"
        self.axis.plot(x, upper, color="#4db8ff", linewidth=1.8, label=initial_label)
        self.axis.plot(x, lower, color="#4db8ff", linewidth=1.8)
        self.axis.fill_between(x, lower, upper, color="#1672a3", alpha=0.10)
        if self.optimized is not None:
            ox, ou, ol = self.optimized
            label = "FFD 优化翼型" if self.language == "zh" else "FFD optimized airfoil"
            self.axis.plot(ox, ou, color="#68d391", linewidth=1.8, label=label)
            self.axis.plot(ox, ol, color="#68d391", linewidth=1.8)
        control_points = box.control_points
        for j in (0, 1):
            row = [point for point in control_points if int(point["j"]) == j]
            self.axis.plot(
                [float(point["x"]) for point in row],
                [float(point["y"]) for point in row],
                color="#f39c32", linewidth=1.0,
                label=("SU2 FFD 控制框" if self.language == "zh" else "SU2 FFD lattice") if j == 0 else None,
            )
        for i in range(box.degree_x + 1):
            column = [point for point in control_points if int(point["i"]) == i]
            self.axis.plot(
                [float(point["x"]) for point in column],
                [float(point["y"]) for point in column],
                color="#f39c32", linewidth=0.75, alpha=0.75,
            )
        active = [point for point in control_points if 0 < int(point["i"]) < box.degree_x]
        self.axis.scatter(
            [float(point["x"]) for point in active],
            [float(point["y"]) for point in active],
            s=28, color="#ffb000", edgecolors="#f3f3f3", linewidths=0.65, zorder=5,
        )
        fixed = [point for point in control_points if int(point["i"]) in (0, box.degree_x)]
        self.axis.scatter(
            [float(point["x"]) for point in fixed],
            [float(point["y"]) for point in fixed],
            s=24, marker="s", color="#777777", edgecolors="#d0d0d0", linewidths=0.6, zorder=5,
        )
        self.axis.set_xlabel("x/c")
        self.axis.set_ylabel("y/c")
        self.axis.set_aspect("equal", adjustable="datalim")
        title = (
            f"SU2 原生 FFD：{box.degree_x + 1}×2 控制点（端点列固定）"
            if self.language == "zh"
            else f"SU2 native FFD: {box.degree_x + 1}×2 control points (end columns fixed)"
        )
        self.axis.set_title(title, fontsize=10, fontweight="bold")
        legend = self.axis.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), frameon=True, fontsize=8)
        if legend:
            legend.get_frame().set_facecolor("#252526")
            legend.get_frame().set_edgecolor("#505050")
            for text in legend.get_texts():
                text.set_color("#dddddd")
        self.figure.subplots_adjust(left=0.08, right=0.80, top=0.88, bottom=0.15)
        self.draw_idle()

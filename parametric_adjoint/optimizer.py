"""Trust-region SU2 discrete-adjoint optimizer."""

from __future__ import annotations

import csv
from dataclasses import dataclass
import json
import math
from pathlib import Path
import shutil
import time
from typing import Any, Callable

import numpy as np
from core_modules.history_monitor import assess_convergence

from .config import StudyConfig
from .constraints import check_geometry
from .io import (
    json_ready,
    ordered_wall_ids,
    read_adjoint_history,
    read_history,
    read_mesh_points,
    read_sensitivity,
    write_surface_positions,
)
from .parameterizations import DirectionResult, build_direction
from .parameterizations.adaptive_bce import BrushFeedback, BrushSearch, repeats_rejected
from .parameterizations.curvature import WallCurvature
from .parameterizations.common import surface_sides
from .pressure_step import pressure_step, wall_flow
from .su2 import DIRECT_HISTORY_WINDOW, SU2Runner
from .trim import LiftTrim


class RejectedWall(RuntimeError):
    """SU2_DEF produced an inadmissible or previously rejected wall."""

    def __init__(self, geometry: dict, deform_seconds: float):
        super().__init__(str(geometry["reason"]))
        self.geometry = geometry
        self.deform_seconds = deform_seconds


@dataclass
class DesignState:
    mesh: Path
    restart: Path
    aoa_deg: float
    cl: float
    cd: float
    objective: float
    accepted_steps: int = 0


class AdjointOptimizer:
    def __init__(
        self,
        config: StudyConfig,
        *,
        dry_run: bool = False,
        progress: Callable[[str], None] | None = None,
    ):
        self.cfg = config
        self.runner = SU2Runner(config, dry_run=dry_run)
        self.progress = progress

    def _emit(self, message: str) -> None:
        if self.progress:
            self.progress(message)

    def _direct(
        self,
        work: Path,
        *,
        mesh: str,
        solution: str,
        restart: str,
        history: str,
        aoa: float,
        iterations: int,
        label: str,
        restart_solution: bool = True,
    ) -> tuple[dict[str, Any], float]:
        cfg = self.runner.direct_config(
            work,
            name=f"{label}.cfg",
            mesh=mesh,
            solution=solution,
            restart=restart,
            history=history,
            aoa=aoa,
            iterations=iterations,
            restart_solution=restart_solution,
        )
        self._emit(f"正问题开始：{label}，AoA={aoa:.7f}°，ITER={iterations}")
        seconds = self.runner.run(self.cfg.executables.cfd, cfg, work, f"{label}.log")
        path = work / f"{history}.csv"
        segments = []
        remaining = iterations
        while True:
            quality = assess_convergence(
                path, self.cfg.solver.direct_residual_target, window=DIRECT_HISTORY_WINDOW,
            )
            used = int(quality.get("valid_rows", 0))
            remaining -= used
            segments.append({"iterations": used, "status": quality["status"],
                             "seconds": seconds - sum(s["seconds"] for s in segments)})
            checkpoint = work / f"{restart}.dat"
            if (quality["status"] not in {"force_unstable", "isolated_crossing"}
                    or quality.get("invalid_rows") or quality.get("discontinuities")
                    or not quality["checks"].get("positive_drag")
                    or used < DIRECT_HISTORY_WINDOW or remaining < DIRECT_HISTORY_WINDOW
                    or not checkpoint.is_file() or not checkpoint.stat().st_size):
                break
            # Keep the final filenames canonical for trim corrections and subsequent AD.
            # Each restart has its own continuous force window, excluding startup.
            tag = f"{label}_resume_{len(segments)}"
            previous = f"{restart}_previous"
            checkpoint.replace(work / f"{previous}.dat")
            path.replace(work / f"{history}_part_{len(segments)}.csv")
            cfg = self.runner.direct_config(
                work, name=f"{tag}.cfg", mesh=mesh, solution=previous,
                restart=restart, history=history, aoa=aoa, iterations=remaining,
                restart_solution=True,
            )
            self._emit(f"收敛窗口不足，自动续算 / Resuming CFD: {tag}, budget={remaining}")
            seconds += self.runner.run(self.cfg.executables.cfd, cfg, work, f"{tag}.log")
        quality.update(segments=segments, total_iterations=iterations - remaining)
        self._emit(f"正问题完成 / Direct solve complete: {label}, {seconds:.2f} s")
        quality["passed"] = quality["passed"] and quality["trend"] != "diverging"
        if quality["checks"].get("positive_drag") is False:
            quality.update(passed=False, status="nonpositive_drag")
            quality["reasons"].append("阻力非正，拒绝此设计 / Non-positive CD; design rejected.")
        if not quality["passed"]:
            self._emit(
                f"正问题未收敛 / Direct solve did not converge: {label}. "
                + " ".join(quality["reasons"])
            )
        result = read_history(path) if quality["checks"]["history_readable"] else {}
        return {**result, "quality": quality}, seconds

    def _initial_state(self) -> DesignState:
        work = self.cfg.output / "baseline"
        work.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.cfg.case.mesh, work / "mesh.su2")
        changed = self.runner.operating_conditions_changed()
        if changed:
            self._emit("工况已变，从自由来流重算基线 / Operating conditions changed. Recomputing baseline from freestream.")
        else:
            shutil.copy2(self.cfg.case.restart, work / "restart_input.dat")
        history, _ = self._direct(
            work,
            mesh="mesh.su2",
            solution="restart_input",
            restart="restart_baseline",
            history="history_baseline",
            aoa=self.cfg.case.aoa_deg,
            iterations=self.cfg.solver.direct_iterations,
            label="direct_baseline",
            restart_solution=not changed,
        )
        if not history["quality"]["passed"]:
            raise RuntimeError(f"基线正问题未收敛 / Baseline direct solve did not converge: {work}")
        cd, cl = float(history["cd"]), float(history["cl"])
        return DesignState(
            work / "mesh.su2",
            work / "restart_baseline.dat",
            self.cfg.case.aoa_deg,
            cl,
            cd,
            self._objective(cd, cl),
        )

    def _objective(self, cd: float, cl: float) -> float:
        if self.cfg.objective.mode == "fixed_aoa":
            return cd
        assert self.cfg.objective.target_cl is not None
        assert self.cfg.objective.dcd_dcl is not None
        return cd - self.cfg.objective.dcd_dcl * (cl - self.cfg.objective.target_cl)

    @staticmethod
    def _trim_slope(
        configured: float,
        aoa: float,
        cl: float,
        previous: tuple[float, float] | None,
    ) -> float:
        """Return a stable local lift slope for fixed-lift AoA correction.

        The first correction uses the measured baseline slope.  Later
        corrections use a bounded secant estimate from the deformed airfoil,
        preventing slow convergence when its lift curve differs from the
        baseline while rejecting sign flips and near-zero numerical slopes.
        """
        if previous is None:
            return configured
        previous_aoa, previous_cl = previous
        delta_aoa = aoa - previous_aoa
        if abs(delta_aoa) <= 1.0e-12:
            return configured
        secant = (cl - previous_cl) / delta_aoa
        if not math.isfinite(secant) or secant * configured <= 0.0:
            return configured
        magnitude = float(np.clip(
            abs(secant), 0.25 * abs(configured), 4.0 * abs(configured)
        ))
        return math.copysign(magnitude, configured)

    @staticmethod
    def _surface_curves(
        x: np.ndarray, y: np.ndarray, reference_y: np.ndarray | None = None
    ) -> tuple[tuple[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]:
        reference = np.asarray(y if reference_y is None else reference_y, dtype=float)
        side = surface_sides(np.asarray(x, dtype=float), reference)

        def curve(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            xs = np.asarray(x, dtype=float)[mask]
            ys = np.asarray(y, dtype=float)[mask]
            order = np.argsort(xs)
            xs, ys = xs[order], ys[order]
            unique, inverse = np.unique(xs, return_inverse=True)
            sums = np.zeros_like(unique)
            counts = np.zeros_like(unique)
            np.add.at(sums, inverse, ys)
            np.add.at(counts, inverse, 1.0)
            return unique, sums / counts

        return curve(side >= 0.0), curve(side <= 0.0)

    @staticmethod
    def _write_airfoil_dat(
        path: Path,
        x: np.ndarray,
        y: np.ndarray,
        displacement: np.ndarray,
        title: str = "SU2_adjoint_optimized",
    ) -> None:
        """Write the accepted wall shape as a reusable Selig DAT file."""
        moved_y = np.asarray(y, dtype=float) + np.asarray(displacement, dtype=float)
        (upper_x, upper_y), (lower_x, lower_y) = AdjointOptimizer._surface_curves(
            np.asarray(x, dtype=float), moved_y, np.asarray(y, dtype=float)
        )
        lines = [title]
        lines.extend(
            f" {xi:.10f}  {yi:.10f}" for xi, yi in zip(upper_x[::-1], upper_y[::-1])
        )
        lines.extend(
            f" {xi:.10f}  {yi:.10f}" for xi, yi in zip(lower_x[1:], lower_y[1:])
        )
        path.write_text("\n".join(lines) + "\n", encoding="ascii")

    @staticmethod
    def _write_airfoil_comparison(
        path: Path,
        initial_x: np.ndarray,
        initial_y: np.ndarray,
        final_x: np.ndarray,
        final_y: np.ndarray,
        initial: dict[str, Any],
        final: DesignState,
    ) -> None:
        """Create an actual-scale overlay plus upper/lower displacement plot."""
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure

        (ixu, iyu), (ixl, iyl) = AdjointOptimizer._surface_curves(initial_x, initial_y)
        (fxu, fyu), (fxl, fyl) = AdjointOptimizer._surface_curves(
            final_x, final_y, initial_y
        )
        low = max(float(ixu.min()), float(ixl.min()), float(fxu.min()), float(fxl.min()))
        high = min(float(ixu.max()), float(ixl.max()), float(fxu.max()), float(fxl.max()))
        grid = np.linspace(low, high, 501)
        chord = max(high - low, 1.0e-12)
        upper_delta = (
            np.interp(grid, fxu, fyu) - np.interp(grid, ixu, iyu)
        ) / chord
        lower_delta = (
            np.interp(grid, fxl, fyl) - np.interp(grid, ixl, iyl)
        ) / chord

        figure = Figure(figsize=(10.4, 7.0), dpi=140, facecolor="white")
        FigureCanvasAgg(figure)
        shape_axis = figure.add_subplot(211)
        delta_axis = figure.add_subplot(212)
        shape_axis.plot(ixu, iyu, "--", color="#7b8794", linewidth=1.5, label="Initial")
        shape_axis.plot(ixl, iyl, "--", color="#7b8794", linewidth=1.5)
        shape_axis.plot(fxu, fyu, color="#087f6d", linewidth=2.0, label="Optimized")
        shape_axis.plot(fxl, fyl, color="#087f6d", linewidth=2.0)
        shape_axis.fill_between(
            grid,
            np.interp(grid, fxl, fyl),
            np.interp(grid, fxu, fyu),
            color="#087f6d",
            alpha=0.07,
        )
        shape_axis.set_aspect("equal", adjustable="datalim")
        shape_axis.set_ylabel("y / c")
        shape_axis.grid(True, linestyle=":", linewidth=0.6, alpha=0.65)
        shape_axis.legend(frameon=False, loc="best")
        shape_axis.set_title(
            "Airfoil geometry before / after adjoint optimization\n"
            f"CD {float(initial['cd']):.7f} → {final.cd:.7f}   |   "
            f"CL {float(initial['cl']):.7f} → {final.cl:.7f}   |   "
            f"AoA {float(initial['aoa_deg']):.4f}° → {final.aoa_deg:.4f}°"
        )
        delta_axis.axhline(0.0, color="#8796a3", linewidth=0.8)
        delta_axis.plot((grid - low) / chord, upper_delta, color="#0f6fba", label="Upper Δy/c")
        delta_axis.plot((grid - low) / chord, lower_delta, color="#d9822b", label="Lower Δy/c")
        delta_axis.set_xlabel("x / c")
        delta_axis.set_ylabel("Δy / c")
        delta_axis.grid(True, linestyle=":", linewidth=0.6, alpha=0.65)
        delta_axis.legend(frameon=False, loc="best")
        figure.tight_layout(pad=1.4)
        figure.savefig(path, dpi=140, bbox_inches="tight")

    def _adjoint(
        self, objective: str, state: DesignState, step_dir: Path
    ) -> tuple[dict[str, np.ndarray], float, dict[str, float | int]]:
        work = step_dir / f"adjoint_{objective.lower()}"
        work.mkdir(parents=True, exist_ok=True)
        shutil.copy2(state.mesh, work / "mesh.su2")
        shutil.copy2(state.restart, work / "restart_flow_current.dat")
        cfg = self.runner.adjoint_config(
            work,
            objective=objective,
            mesh="mesh.su2",
            solution="restart_flow_current",
            aoa=state.aoa_deg,
        )
        self._emit(f"{objective} 离散伴随开始")
        cfd_seconds = self.runner.run(
            self.cfg.executables.cfd_ad, cfg, work, f"cfd_ad_{objective.lower()}.log"
        )
        convergence = read_adjoint_history(work / f"history_adj_{objective.lower()}.csv")
        from .bridge import config_number
        target = config_number(cfg, "CONV_RESIDUAL_MINVAL", None)
        if target is not None and convergence["final_density_residual"] > target:
            raise RuntimeError(
                f"{objective} 伴随未达目标 / Adjoint residual above target "
                f"({convergence['final_density_residual']:.3g} > {target:g}). "
                "请调整伴随 CFL 或增加迭代 / Adjust adjoint CFL or increase iterations."
            )
        dot_seconds = self.runner.run(
            self.cfg.executables.dot_ad, cfg, work, f"dot_ad_{objective.lower()}.log"
        )
        self._emit(
            f"{objective} 伴随完成：AD {cfd_seconds:.2f} s，DOT {dot_seconds:.2f} s"
        )
        convergence.update({
            "cfd_ad_seconds": cfd_seconds,
            "dot_ad_seconds": dot_seconds,
            "total_seconds": cfd_seconds + dot_seconds,
        })
        sensitivity = read_sensitivity(work / "surface_sens.csv")
        if not all(np.isfinite(values).all() for values in sensitivity.values()):
            raise RuntimeError(f"Nonfinite adjoint sensitivity: {work}")
        return (
            sensitivity,
            cfd_seconds + dot_seconds,
            convergence,
        )

    @staticmethod
    def _same_surface(first: dict[str, np.ndarray], second: dict[str, np.ndarray]) -> None:
        if not np.array_equal(first["id"], second["id"]):
            raise RuntimeError("DRAG and LIFT adjoints returned different surface ordering")

    def _gradient(
        self, state: DesignState, step_dir: Path
    ) -> tuple[
        dict[str, np.ndarray], np.ndarray, np.ndarray | None, float,
        dict[str, dict[str, float | int]],
    ]:
        drag, seconds, drag_convergence = self._adjoint("DRAG", state, step_dir)
        convergence = {"drag": drag_convergence}
        lift_gradient: np.ndarray | None = None
        gradient = drag["gy"].copy()
        if self.cfg.objective.mode == "fixed_lift":
            lift, lift_seconds, lift_convergence = self._adjoint("LIFT", state, step_dir)
            self._same_surface(drag, lift)
            lift_gradient = lift["gy"].copy()
            assert self.cfg.objective.dcd_dcl is not None
            gradient -= self.cfg.objective.dcd_dcl * lift_gradient
            seconds += lift_seconds
            convergence["lift"] = lift_convergence
        return drag, gradient, lift_gradient, seconds, convergence

    def _trial(
        self,
        state: DesignState,
        step_dir: Path,
        surface: dict[str, np.ndarray],
        displacement: np.ndarray,
        predicted_delta: float,
        lift_slope: float,
        direction_details: dict[str, Any] | None = None,
        direction_scale: float | None = None,
        *,
        wall_acceptance: Callable[[np.ndarray, np.ndarray], dict] | None = None,
        trim_model: LiftTrim | None = None,
    ) -> tuple[DesignState, dict[str, Any]]:
        work = step_dir / "trial"
        work.mkdir(parents=True, exist_ok=True)
        shutil.copy2(state.mesh, work / "mesh_current.su2")
        shutil.copy2(state.restart, work / "restart_flow_current.dat")
        native_ffd = bool(direction_details and direction_details.get("ffd_box"))
        if native_ffd:
            if direction_scale is None:
                raise ValueError("Native FFD deformation requires a direction scale")
            initialize_cfg = self.runner.ffd_initialize_config(
                work,
                mesh_in="mesh_current.su2",
                mesh_out_stem="mesh_ffd",
                box_data=direction_details["ffd_box"],
            )
            self._emit("SU2_DEF FFD_SETTING：向网格写入原生控制框")
            initialize_seconds = self.runner.run(
                self.cfg.executables.deform,
                initialize_cfg,
                work,
                "initialize_ffd.log",
            )
            if not (work / "mesh_ffd.su2").is_file():
                raise RuntimeError("SU2 FFD_SETTING did not create mesh_ffd.su2")
            deform_cfg = self.runner.ffd_deform_config(
                work,
                mesh_in="mesh_ffd.su2",
                mesh_out="mesh_trial.su2",
                box_data=direction_details["ffd_box"],
                controls=direction_details["native_controls"],
                scale=direction_scale,
            )
            self._emit("SU2_DEF 原生 FFD_CONTROL_POINT_2D 网格形变开始")
        else:
            initialize_seconds = 0.0
            write_surface_positions(
                work / "surface_positions.dat",
                work / "mesh_current.su2",
                surface,
                displacement,
            )
            deform_cfg = self.runner.deform_config(
                work, mesh_in="mesh_current.su2", mesh_out="mesh_trial.su2"
            )
            self._emit("SU2_DEF SURFACE_FILE 网格形变开始")
        deform_seconds = initialize_seconds + self.runner.run(
            self.cfg.executables.deform, deform_cfg, work, "deform.log"
        )
        self._emit(
            f"SU2_DEF {'原生 FFD' if native_ffd else '表面位移'}完成，"
            f"耗时 {deform_seconds:.2f} s"
        )
        deformed_points = read_mesh_points(work / "mesh_trial.su2")
        actual_surface_x = deformed_points[surface["id"], 0]
        actual_surface_y = deformed_points[surface["id"], 1]
        actual_displacement = actual_surface_y - surface["y"]
        wall_check = wall_acceptance(actual_surface_x, actual_surface_y) if wall_acceptance else {}
        if wall_check.get("reason", "ok") != "ok":
            raise RejectedWall(wall_check, deform_seconds)
        aoa = state.aoa_deg
        aoa_limited = False
        if self.cfg.objective.mode == "fixed_lift":
            assert self.cfg.objective.dcl_dalpha is not None
            if trim_model is None:
                aoa -= lift_slope / self.cfg.objective.dcl_dalpha
            else:
                assert self.cfg.objective.target_cl is not None
                aoa -= (state.cl - self.cfg.objective.target_cl + lift_slope) / trim_model.lift_per_degree
            bounded = float(np.clip(
                aoa, self.cfg.constraints.aoa_min_deg, self.cfg.constraints.aoa_max_deg
            ))
            aoa_limited = aoa_limited or bounded != aoa
            aoa = bounded
        history, direct_seconds = self._direct(
            work,
            mesh="mesh_trial.su2",
            solution="restart_flow_current",
            restart="restart_trial",
            history="history_trial",
            aoa=aoa,
            iterations=self.cfg.solver.direct_iterations,
            label="direct_trial",
        )
        solution = "restart_trial"
        corrections: list[dict[str, float | int]] = []
        total_direct = direct_seconds
        previous_trim_point: tuple[float, float] | None = None
        trial_trim_model = trim_model
        first_trim_point = None
        if self.cfg.objective.mode == "fixed_lift" and history["quality"]["passed"]:
            assert self.cfg.objective.target_cl is not None
            assert self.cfg.objective.dcl_dalpha is not None
            first_trim_point = (aoa, float(history["cl"]), float(history["cd"]))
            for index in range(1, self.cfg.solver.max_cl_corrections + 1):
                error = float(history["cl"]) - self.cfg.objective.target_cl
                if abs(error) <= self.cfg.solver.cl_tolerance:
                    break
                current_cl = float(history["cl"])
                slope = self._trim_slope(
                    trim_model.lift_per_degree if trim_model is not None else self.cfg.objective.dcl_dalpha,
                    aoa,
                    current_cl,
                    previous_trim_point,
                )
                previous_trim_point = (aoa, current_cl)
                aoa -= error / slope
                bounded = float(np.clip(
                    aoa, self.cfg.constraints.aoa_min_deg, self.cfg.constraints.aoa_max_deg
                ))
                aoa_limited = aoa_limited or bounded != aoa
                aoa = bounded
                next_solution = f"restart_correct_{index}"
                history, seconds = self._direct(
                    work,
                    mesh="mesh_trial.su2",
                    solution=solution,
                    restart=next_solution,
                    history=f"history_correct_{index}",
                    aoa=aoa,
                    iterations=self.cfg.solver.correction_iterations,
                    label=f"direct_correct_{index}",
                )
                total_direct += seconds
                solution = next_solution
                corrections.append({
                    "index": index,
                    "aoa_deg": aoa,
                    "dcl_dalpha_used": slope,
                    "seconds": seconds,
                })
                if not history["quality"]["passed"]:
                    break
                if trim_model is not None:
                    trial_trim_model = trim_model.secant(
                        first_trim_point, (aoa, float(history["cl"]), float(history["cd"])),
                    )
        cd, cl = float(history.get("cd", math.nan)), float(history.get("cl", math.nan))
        objective = self._objective(cd, cl)
        actual_delta = (
            (cd - state.cd) - trim_model.drag_per_lift * (cl - state.cl)
            if trim_model is not None else objective - state.objective
        )
        ratio = actual_delta / predicted_delta if predicted_delta < 0.0 else -math.inf
        cl_error = (
            abs(cl - float(self.cfg.objective.target_cl))
            if self.cfg.objective.mode == "fixed_lift"
            else 0.0
        )
        constraint_ok = cl_error <= self.cfg.solver.cl_tolerance
        accepted = bool(
            history["quality"]["passed"]
            and math.isfinite(actual_delta)
            and actual_delta < 0.0
            and ratio >= self.cfg.trust_region.accept_ratio
            and constraint_ok
        )
        trial = DesignState(
            work / "mesh_trial.su2",
            work / f"{solution}.dat",
            aoa,
            cl,
            cd,
            objective,
            state.accepted_steps + (1 if accepted else 0),
        )
        return trial, {
            "accepted": accepted,
            "predicted_delta": predicted_delta,
            "actual_delta": actual_delta,
            "acceptance_ratio": ratio if math.isfinite(ratio) else 0.0,
            "deform_seconds": deform_seconds,
            "direct_seconds": total_direct,
            "corrections": corrections,
            "density_residual": history.get("density_residual"),
            "direct_quality": history["quality"],
            "cl_error": cl_error,
            "aoa_constraint_active": aoa_limited,
            "constraint_ok": constraint_ok,
            # Kept out of the flat/JSON history; used to export the exact wall
            # written by SU2_DEF (which may differ slightly from the analytic
            # FFD prediction after SU2 continuity handling).
            "actual_surface_x": actual_surface_x,
            "actual_surface_y": actual_surface_y,
            "actual_displacement": actual_displacement,
            "wall_check": wall_check,
            "trim_model": trial_trim_model,
        }

    def _brush_wall_check(
        self, search: BrushSearch, surface: dict[str, np.ndarray],
        rejected_actual: list[np.ndarray], actual_x: np.ndarray, actual_y: np.ndarray,
    ) -> dict[str, float | str]:
        x, y = surface["x"], surface["y"]
        chord = float(np.ptp(x))
        actual = actual_y - y
        if not np.isfinite(actual_x).all() or not np.isfinite(actual_y).all():
            return {"reason": "nonfinite_deformed_wall"}
        _, geometry = check_geometry(x, y, actual, self.cfg.constraints)
        if np.sqrt(np.mean(actual**2)) < .1 * self.cfg.trust_region.minimum_radius:
            geometry["reason"] = "deformed_wall_step_too_small"
        if np.max(np.abs(actual_x - x)) > 1e-10*chord:
            geometry["reason"] = "deformed_wall_chordwise_shift"
        if search.reference is not None:
            change = search.reference.change(actual_y)
            geometry["actual_max_curvature_change"] = change
            if change > search.cap + 1e-8:
                geometry["reason"] = "deformed_wall_curvature"
        if search.window is not None:
            normalized = (x - x.min()) / chord
            left, right = search.window
            frozen = (normalized <= left) | (normalized >= right)
            frozen_delta = float(np.max(np.abs(actual[frozen])))
            geometry["actual_frozen_displacement"] = frozen_delta
            if frozen_delta > 1e-10*chord:
                geometry["reason"] = "deformed_wall_frozen_displacement"
        if repeats_rejected(actual, rejected_actual, chord):
            geometry["reason"] = "duplicate_deformed_wall"
        return geometry

    def _brush_candidate(
        self, search: BrushSearch, surface: dict[str, np.ndarray], radius: float,
        rejected: list[np.ndarray],
        feedback: list[BrushFeedback] | None = None,
    ) -> tuple[DirectionResult, np.ndarray, float, dict[str, float | str]] | None:
        """Find a geometrically distinct brush candidate before starting SU2."""
        trust = self.cfg.trust_region
        x, y = surface["x"], surface["y"]
        chord = float(np.ptp(x))
        skips = 0
        while radius >= trust.minimum_radius:
            primary = search.propose(radius, 0)
            primary_repeats = primary is not None and repeats_rejected(
                primary.displacement, rejected, chord,
            )
            # A curvature-limited step can stay unchanged as the trust radius
            # contracts. First halve that actual move. When the half step also
            # repeats or fails geometry checks, try a different brush set.
            attempts = [(0, 1.)]
            if primary_repeats:
                attempts.append((0, .5))
            attempts.extend((seed, 1.) for seed in range(1, 5))
            if rejected:
                attempts.extend((0, scale) for scale in ((.25, .125) if primary_repeats
                                                        else (.5, .25, .125)))
            proposals = {}
            best = None
            # A sign reversal at a converged, feasible step is evidence that
            # the linear model was used too far along that direction. Retest
            # the same ray before trusting unmeasured directions.
            failed = feedback[-1] if feedback and feedback[-1].actual >= 0. else None
            if failed is not None:
                linear = float(search.gradient @ failed.displacement)
                penalty = max(item.penalty(failed.displacement) for item in feedback)
                rms = float(np.sqrt(np.mean(failed.displacement**2)))
                if linear < 0. and rms > 0. and penalty > 0.:
                    scale = min(.25, radius / rms, -linear / (2 * penalty))
                    delta = scale * failed.displacement
                    corrected = scale * linear + scale**2 * penalty
                    feasible, geometry = check_geometry(x, y, delta, self.cfg.constraints)
                    if search.reference is not None:
                        change = search.reference.change(y + delta)
                        geometry["max_curvature_change"] = change
                        feasible = feasible and change <= search.cap + 1e-10
                    if (feasible and corrected < -1e-12
                            and scale * rms >= .1 * trust.minimum_radius
                            and not repeats_rejected(delta, rejected, chord)):
                        details = {**failed.details, "alternate_seed": failed.details.get("alternate_seed", 0),
                                   "requested_mode": self.cfg.parameterization.mode,
                                   "curvature_step_scale": scale,
                                   "response_strategy": "shorten_rejected_direction",
                                   "predicted_linear_delta": scale * linear,
                                   "predicted_response_delta": corrected,
                                   "response_observations": len(feedback),
                                   "duplicate_candidates_skipped": skips}
                        direction = DirectionResult(delta/radius, "bce",
                            failed.capture, failed.condition, details)
                        return direction, delta, radius, geometry
            for alternate, scale in attempts:
                if alternate not in proposals:
                    proposals[alternate] = search.propose(radius, alternate) if alternate else primary
                step = proposals[alternate]
                if step is None:
                    continue
                linear = None
                corrected = None
                if feedback:
                    linear = float(search.gradient @ step.displacement)
                    penalty = max(item.penalty(step.displacement) for item in feedback)
                    if penalty > 0.:
                        scale = min(scale, max(0., -linear / (2 * penalty)))
                    corrected = scale * linear + scale**2 * penalty
                    if corrected >= -1e-12:
                        continue
                delta = scale * step.displacement
                if np.sqrt(np.mean(delta**2)) < .1 * trust.minimum_radius:
                    continue
                if repeats_rejected(delta, rejected, chord):
                    skips += 1
                    continue
                ok, geometry = check_geometry(x, y, delta, self.cfg.constraints)
                if search.reference is not None:
                    change = search.reference.change(y + delta)
                    geometry["max_curvature_change"] = change
                    ok = ok and change <= search.cap + 1e-10
                if ok:
                    details = {**step.details,
                               "curvature_step_scale": scale,
                               "requested_mode": self.cfg.parameterization.mode}
                    direction = DirectionResult(delta/radius, "bce", step.capture, step.condition, details)
                    candidate = direction, delta, radius, geometry
                    if not feedback:
                        details["duplicate_candidates_skipped"] = skips
                        return candidate
                    if best is None or corrected < best[0]:
                        details["predicted_linear_delta"] = scale * linear
                        details["predicted_response_delta"] = corrected
                        details["response_observations"] = len(feedback)
                        details["response_strategy"] = "compare_brush_sets"
                        best = corrected, candidate
            if best is not None:
                best[1][0].details["duplicate_candidates_skipped"] = skips
                return best[1]
            next_radius = radius * trust.shrink_factor
            if next_radius < trust.minimum_radius <= radius and radius != trust.minimum_radius:
                radius = trust.minimum_radius
            else:
                radius = next_radius
        return None

    def _initial_brush_trim(self) -> LiftTrim | None:
        objective = self.cfg.objective
        if (objective.mode == "fixed_lift"
                and objective.dcl_dalpha is not None and objective.dcd_dcl is not None):
            return LiftTrim(objective.dcl_dalpha, objective.dcd_dcl)
        return None

    def _screen_brush_trial(
        self, search: BrushSearch, surface: dict[str, np.ndarray],
        candidate: tuple[DirectionResult, np.ndarray, float, dict],
        restart: Path, previous_agreement: float | None,
    ) -> tuple[DirectionResult, np.ndarray, float, dict]:
        """Shorten the first trial at an accepted design, before SU2_DEF."""
        if previous_agreement is None or previous_agreement >= self.cfg.trust_region.expand_ratio:
            return candidate
        flow = wall_flow(restart, surface)
        if flow is None:
            return candidate
        direction, displacement, radius, _ = candidate
        scale, details = pressure_step(surface, flow, displacement, previous_agreement)
        if scale >= 1.:
            return candidate
        delta = scale * displacement
        if np.sqrt(np.mean(delta**2)) < .1 * self.cfg.trust_region.minimum_radius:
            return candidate
        feasible, geometry = check_geometry(surface["x"], surface["y"], delta, self.cfg.constraints)
        if search.reference is not None:
            change = search.reference.change(surface["y"] + delta)
            geometry["max_curvature_change"] = change
            feasible = feasible and change <= search.cap + 1e-10
        if not feasible:
            return candidate
        direction = DirectionResult(delta/radius, direction.stage, direction.capture_fraction,
            direction.condition, {**direction.details, **details})
        return direction, delta, radius, geometry

    def _brush_gradient(
        self, gradient: np.ndarray, lift: np.ndarray | None, trim: LiftTrim | None,
    ) -> np.ndarray:
        if trim is None or lift is None:
            return gradient
        return gradient + (self.cfg.objective.dcd_dcl - trim.drag_per_lift) * lift

    @staticmethod
    def _brush_feedback(
        displacement: np.ndarray, linear: float, result: dict, direction: DirectionResult | None = None,
    ) -> BrushFeedback | None:
        actual = result["actual_delta"]
        if (result["direct_quality"]["passed"] and result["constraint_ok"]
                and math.isfinite(actual) and actual > linear):
            actual_displacement = result.get("actual_displacement", displacement)
            if np.linalg.norm(actual_displacement) > 0.:
                return BrushFeedback(actual_displacement.copy(), linear, actual,
                    details=direction.details if direction is not None else {},
                    capture=direction.capture_fraction if direction is not None else 0.,
                    condition=direction.condition if direction is not None else 1.)
        return None

    def _next_radius(self, radius: float, ratio: float, accepted: bool) -> float:
        trust = self.cfg.trust_region
        if not accepted or ratio < trust.shrink_ratio:
            return max(trust.minimum_radius, radius * trust.shrink_factor)
        if ratio >= trust.expand_ratio:
            return min(trust.maximum_radius, radius * trust.expand_factor)
        return radius

    def run(self) -> dict[str, Any]:
        self.runner.validate_executables()
        self.cfg.output.mkdir(parents=True, exist_ok=True)
        self._emit(f"输出目录：{self.cfg.output}")
        self._emit(
            f"参数化={self.cfg.parameterization.mode}，目标={self.cfg.objective.mode}，"
            f"计划尝试={self.cfg.steps}"
        )
        started = time.perf_counter()
        state = self._initial_state()
        baseline_seconds = time.perf_counter() - started
        radius = self.cfg.trust_region.initial_radius
        rows: list[dict[str, Any]] = []
        initial_wall: tuple[np.ndarray, np.ndarray] | None = None
        wall_order = None
        reference_curvature = None
        cached_gradient = None
        brush_search = None
        rejected: list[np.ndarray] = []
        rejected_actual: list[np.ndarray] = []
        feedback: list[BrushFeedback] = []
        trim_model = self._initial_brush_trim()
        previous_agreement = None
        termination_reason = "attempt_budget"
        initial = {
            "mesh": state.mesh,
            "restart": state.restart,
            "aoa_deg": state.aoa_deg,
            "cl": state.cl,
            "cd": state.cd,
            "objective": state.objective,
            "baseline_seconds": baseline_seconds,
        }
        for attempt in range(1, self.cfg.steps + 1):
            self._emit(
                f"===== 尝试 {attempt}/{self.cfg.steps}，当前信赖域 {radius:.3e} ====="
            )
            step_started = time.perf_counter()
            step_dir = self.cfg.output / f"step_{attempt:03d}"
            step_dir.mkdir(parents=True, exist_ok=True)
            parameterization = self.cfg.parameterization
            brush_stage = parameterization.mode == "bce" or (
                parameterization.mode == "relay" and state.accepted_steps >= parameterization.relay_cst_steps
            )
            reused = brush_stage and cached_gradient is not None
            if not reused:
                surface, gradient, lift_gradient, adjoint_seconds, adjoint_convergence = self._gradient(state, step_dir)
                if brush_stage:
                    if wall_order is None:
                        wall_order = ordered_wall_ids(state.mesh, self.cfg.case.marker)
                    positions = {int(point): i for i, point in enumerate(surface["id"])}
                    if set(positions) != set(wall_order):
                        raise RuntimeError("SU2 sensitivity IDs differ from wall marker nodes")
                    order = np.array([positions[int(point)] for point in wall_order])
                    surface = {key: values[order] for key, values in surface.items()}
                    gradient = gradient[order]
                    if lift_gradient is not None:
                        lift_gradient = lift_gradient[order]
                    cached_gradient = surface, gradient, lift_gradient, adjoint_convergence
            else:
                surface, gradient, lift_gradient, adjoint_convergence = cached_gradient
                adjoint_seconds = 0.0
                self._emit("基准未变，复用伴随 / Reusing adjoints at the unchanged design")
            if initial_wall is None:
                initial_wall = (surface["x"].copy(), surface["y"].copy())
                self._write_airfoil_dat(
                    self.cfg.output / "initial_airfoil.dat",
                    initial_wall[0], initial_wall[1], np.zeros_like(initial_wall[1]),
                    title="SU2_adjoint_initial",
                )
            selection_started = time.perf_counter()
            if brush_stage:
                if parameterization.bce_max_curvature_change is not None and reference_curvature is None:
                    # In relay mode the first D-BCE shape is the local
                    # reference. The earlier global CST phase can change it.
                    reference_curvature = WallCurvature(surface["x"], surface["y"])
                if brush_search is None:
                    model_gradient = self._brush_gradient(gradient, lift_gradient, trim_model)
                    brush_search = BrushSearch(surface["x"], surface["y"], model_gradient,
                                               parameterization, reference_curvature)
                candidate = self._brush_candidate(brush_search, surface, radius, rejected, feedback)
                if candidate is None:
                    termination_reason = "no_distinct_feasible_brush"
                    self._emit("无不同的可行笔刷候选 / No distinct feasible brush candidate")
                    break
                if not rejected:
                    candidate = self._screen_brush_trial(
                        brush_search, surface, candidate, state.restart, previous_agreement,
                    )
                direction, displacement, trial_radius, geometry = candidate
                if "pressure_step_scale" in direction.details:
                    self._emit(
                        "局部压力恢复限制首次试算步长 / Pressure recovery limited first trial: "
                        f"{direction.details['pressure_step_scale']:.3f}"
                    )
                if direction.details["duplicate_candidates_skipped"]:
                    self._emit(
                        f"跳过重复形变 / Skipped repeated wall shapes: "
                        f"{direction.details['duplicate_candidates_skipped']}"
                    )
            else:
                direction = build_direction(surface["x"], surface["y"], gradient,
                                            parameterization, state.accepted_steps + 1)
                trial_radius = radius
                while True:
                    displacement = trial_radius * direction.values
                    feasible, geometry = check_geometry(surface["x"], surface["y"], displacement,
                                                        self.cfg.constraints)
                    if feasible:
                        break
                    trial_radius *= self.cfg.trust_region.shrink_factor
                    if trial_radius < self.cfg.trust_region.minimum_radius:
                        raise RuntimeError("No feasible geometry step above minimum trust radius: " + str(geometry))
            self._emit(
                f"几何方向：{direction.stage}，捕获率={direction.capture_fraction:.4f}，"
                f"条件数={direction.condition:.3e}"
            )
            selection_seconds = time.perf_counter() - selection_started
            lift_slope = float(lift_gradient @ displacement) if lift_gradient is not None else 0.0
            model_gradient = brush_search.gradient if brush_stage else gradient
            linear_delta = float(model_gradient @ displacement)
            predicted_delta = float(direction.details.get("predicted_response_delta", linear_delta))
            prediction_trim = trim_model if brush_stage else None
            if predicted_delta >= 0.0:
                raise RuntimeError("Selected direction is not a descent direction")
            try:
                trial, result = self._trial(
                    state, step_dir, surface, displacement, predicted_delta, lift_slope,
                    direction.details, trial_radius,
                    wall_acceptance=(
                        lambda x, y: self._brush_wall_check(brush_search, surface, rejected_actual, x, y)
                    ) if brush_stage else None,
                    trim_model=prediction_trim,
                )
                geometry.update(result.get("wall_check", {}))
            except RejectedWall as exc:
                geometry.update(exc.geometry)
                self._emit(f"跳过正问题 / Skipped direct CFD: {exc}")
                trial = state
                result = dict(accepted=False, predicted_delta=predicted_delta,
                              actual_delta=0., acceptance_ratio=0., corrections=[],
                              deform_seconds=exc.deform_seconds, direct_seconds=0.,
                              direct_quality={"passed":False,"status":"skipped_wall_check"},
                              cl_error=0., aoa_constraint_active=False, constraint_ok=False)
            accepted = bool(result["accepted"])
            if brush_stage:
                if accepted:
                    previous_agreement = float(result["actual_delta"]) / linear_delta
                    cached_gradient = None
                    brush_search = None
                    rejected.clear()
                    rejected_actual.clear()
                    feedback.clear()
                    trim_model = result.get("trim_model", trim_model)
                else:
                    rejected.append(displacement.copy())
                    observation = self._brush_feedback(displacement, linear_delta, result, direction)
                    if observation is not None:
                        feedback.append(observation)
                    if "actual_displacement" in result:
                        rejected_actual.append(result["actual_displacement"].copy())
            if accepted:
                state = trial
                accepted_x = np.asarray(result["actual_surface_x"], dtype=float)
                accepted_y = np.asarray(result["actual_surface_y"], dtype=float)
                self._write_airfoil_dat(
                    self.cfg.output / "final_airfoil.dat",
                    accepted_x,
                    accepted_y,
                    np.zeros_like(accepted_y),
                )
                assert initial_wall is not None
                self._write_airfoil_comparison(
                    self.cfg.output / "airfoil_comparison.png",
                    initial_wall[0], initial_wall[1],
                    accepted_x, accepted_y,
                    initial, trial,
                )
            ratio = float(result["acceptance_ratio"])
            radius = self._next_radius(trial_radius, ratio, accepted)
            row: dict[str, Any] = {
                "attempt": attempt,
                "accepted_step": state.accepted_steps,
                "accepted": accepted,
                "stage": direction.stage,
                "trust_radius": trial_radius,
                "next_radius": radius,
                "cl": trial.cl,
                "cd": trial.cd,
                "objective": trial.objective,
                "predicted_delta": result["predicted_delta"],
                "predicted_linear_delta": linear_delta,
                "actual_delta": result["actual_delta"],
                "acceptance_ratio": ratio,
                "capture_fraction": direction.capture_fraction,
                "geometry_condition": direction.condition,
                "adjoint_seconds": adjoint_seconds,
                "adjoint_reused": reused,
                "adjoint_convergence": adjoint_convergence,
                "direct_quality": result["direct_quality"],
                "selection_seconds": selection_seconds,
                "deform_seconds": result["deform_seconds"],
                "direct_seconds": result["direct_seconds"],
                "attempt_seconds": time.perf_counter() - step_started,
                "geometry": geometry,
                "parameterization": direction.details,
                "corrections": result["corrections"],
                "cl_error": result["cl_error"],
                "aoa_constraint_active": result["aoa_constraint_active"],
                "constraint_ok": result["constraint_ok"],
                "lift_per_degree": prediction_trim.lift_per_degree if prediction_trim else None,
                "drag_per_lift": prediction_trim.drag_per_lift if prediction_trim else None,
            }
            rows.append(row)
            detail = (
                "，正问题未收敛 / direct solve did not converge"
                if not result["direct_quality"]["passed"]
                and result["direct_quality"].get("status") != "skipped_wall_check" else ""
            )
            self._emit(
                f"{'接受' if accepted else '拒绝'}：CD={trial.cd:.9f}，CL={trial.cl:.9f}，"
                f"实际变化={float(result['actual_delta']):+.6e}，rho={ratio:.3f}{detail}"
            )
            (step_dir / "result.json").write_text(
                json.dumps(json_ready(row), ensure_ascii=False, indent=2), encoding="utf-8"
            )
            self._write_summary(initial, state, rows, time.perf_counter() - started)
        summary = self._write_summary(initial, state, rows, time.perf_counter() - started,
                                      termination_reason=termination_reason)
        self._emit(
            f"优化结束：接受 {state.accepted_steps} 步，总耗时 {summary['total_seconds']:.2f} s"
        )
        return summary

    def _write_summary(
        self,
        initial: dict[str, Any],
        state: DesignState,
        rows: list[dict[str, Any]],
        seconds: float,
        *,
        termination_reason: str = "in_progress",
    ) -> dict[str, Any]:
        payload = {
            "configuration": str(self.cfg.source),
            "parameterization": self.cfg.parameterization.mode,
            "objective_mode": self.cfg.objective.mode,
            "status": "accepted" if state.accepted_steps else "no_accepted_step",
            "termination_reason": termination_reason,
            "initial": initial,
            "final": {
                "mesh": state.mesh,
                "restart": state.restart,
                "aoa_deg": state.aoa_deg,
                "cl": state.cl,
                "cd": state.cd,
                "objective": state.objective,
                "accepted_steps": state.accepted_steps,
                "airfoil_dat": (
                    self.cfg.output / "final_airfoil.dat"
                    if (self.cfg.output / "final_airfoil.dat").is_file()
                    else None
                ),
                "comparison_plot": (
                    self.cfg.output / "airfoil_comparison.png"
                    if (self.cfg.output / "airfoil_comparison.png").is_file()
                    else None
                ),
            },
            "total_seconds": seconds,
            "attempts": rows,
        }
        ready = json_ready(payload)
        (self.cfg.output / "optimization_summary.json").write_text(
            json.dumps(ready, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        flat_keys = [
            "attempt", "accepted_step", "accepted", "stage", "trust_radius",
            "next_radius", "cl", "cd", "objective", "predicted_delta",
            "actual_delta", "acceptance_ratio", "capture_fraction",
            "geometry_condition", "adjoint_seconds", "selection_seconds",
            "deform_seconds", "direct_seconds", "attempt_seconds",
        ]
        with (self.cfg.output / "optimization_history.csv").open(
            "w", newline="", encoding="utf-8-sig"
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=flat_keys, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        return ready

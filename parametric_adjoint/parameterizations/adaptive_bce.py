"""Curvature-aware sparse brush selection and backtracking without CFD."""
from __future__ import annotations

from dataclasses import dataclass, field
import math

import numpy as np

from ..config import Parameterization
from . import bce
from .common import condition_number, surface_sides
from .curvature import WallCurvature, bounded_amplitudes


@dataclass(frozen=True)
class BrushStep:
    displacement: np.ndarray
    details: dict
    condition: float
    capture: float


@dataclass(frozen=True)
class BrushFeedback:
    """Observed fixed-lift response along a converged rejected wall step."""
    displacement: np.ndarray
    predicted: float
    actual: float
    details: dict = field(default_factory=dict)
    capture: float = 0.
    condition: float = 1.

    def penalty(self, displacement: np.ndarray) -> float:
        fraction = float(self.displacement @ displacement) / float(self.displacement @ self.displacement)
        return max(0., self.actual - self.predicted) * fraction**2


class BrushSearch:
    def __init__(
        self, x: np.ndarray, y: np.ndarray, gradient: np.ndarray,
        cfg: Parameterization, reference: WallCurvature | None,
    ):
        self.y = y
        self.gradient = gradient
        self.cfg = cfg
        self.reference = reference
        self.cap = cfg.bce_max_curvature_change
        chord = float(np.ptp(x))
        normalized_x = (x - x.min()) / chord
        side = surface_sides(x, y)
        window = cfg.bce_window
        if window is not None:
            stations = normalized_x[(normalized_x > window[0]) & (normalized_x < window[1])]
            if not len(stations) or np.ptp(stations) <= 0:
                raise ValueError("The D-BCE window has no resolved interior")
            window = (float(stations.min()), float(stations.max()))
        self.window = window
        modes = ("camber", "thickness") if cfg.shape_mode == "both" else (cfg.shape_mode,)
        self.linearization = reference.linearize(y) if reference is not None else None
        self.blocks = []
        for mode in modes:
            B, meta = bce.dictionary(
                normalized_x, side, candidates=cfg.bce_candidates,
                endpoint_margin=cfg.endpoint_margin, endpoint_taper=cfg.endpoint_taper,
                mode=mode, min_half_width=cfg.bce_min_half_width,
                min_support_points=cfg.bce_min_support_points, window=window,
            )
            norms = np.linalg.norm(B, axis=0)
            resolved = norms > 1e-14
            if not np.any(resolved):
                continue
            unit = B[:, resolved] / norms[resolved]
            meta = [item for item, keep in zip(meta, resolved) if keep]
            if self.linearization is not None:
                _, jacobian = self.linearization
                rates = np.einsum("ij,ijk->ik", jacobian, unit[reference.ids])
            else:
                rates = None
            derivative = self.gradient @ unit
            self.blocks.append((mode, unit, meta, rates, derivative))

    def propose(self, radius: float, alternate: int = 0) -> BrushStep | None:
        """Score each brush by feasible predicted gain, then fit a sparse step.

        For brush direction b and amplitude a, k(a) is linearized as k + a Jb.
        The score uses the gain at the smaller of the remaining RMS budget and
        the amplitude allowed by the curvature box. Exact sampled curvature
        is then checked before retaining each incremental brush addition.
        """
        n = len(self.y)
        step = np.zeros(n)
        length = radius * math.sqrt(n)
        selected = []
        active = []
        if self.linearization is not None:
            offset, jacobian = self.linearization
        for block_index, (mode, unit, meta, rates, correlation) in enumerate(self.blocks):
            requested = self.cfg.bce_variables // len(self.blocks)
            requested += int(block_index < self.cfg.bce_variables % len(self.blocks))
            chosen: set[int] = set()
            block_length = length * math.sqrt((block_index + 1) / len(self.blocks))
            for _ in range(requested):
                signs = np.where(correlation > 0, -1.0, 1.0)
                projection = (step @ unit) * signs
                disc = projection**2 + block_length**2 - step @ step
                root = -projection + np.sqrt(np.maximum(disc, 0))
                amplitude = np.where(disc >= 0, np.maximum(root, 0), 0)
                if rates is not None:
                    drift = np.sum(jacobian * step[self.reference.ids], axis=1)
                    limits = bounded_amplitudes(
                        offset + drift, rates * signs, self.cap * (1 - 1e-7),
                    )
                    amplitude = np.minimum(amplitude, limits)
                score = np.abs(correlation) * amplitude
                if chosen:
                    score[list(chosen)] = -1
                order = np.argsort(-score, kind="stable")
                if not selected and alternate:
                    order = order[alternate:]
                added = False
                for j in order[:12]:
                    if score[j] <= 1e-12:
                        break
                    delta = signs[j] * amplitude[j] * unit[:, j]
                    update = step + delta
                    if self.reference is not None:
                        # The exact function protects against linearization
                        # error, including for previously curved baselines.
                        for _ in range(16):
                            if self.reference.change(self.y + update) <= self.cap + 1e-10:
                                break
                            delta *= .5
                            update = step + delta
                        else:
                            continue
                    if -(self.gradient @ delta) <= 1e-12:
                        continue
                    step = update
                    chosen.add(int(j))
                    active.append(unit[:, j])
                    selected.append({"mode": mode, **meta[j],
                                     "amplitude": signs[j]*float(np.linalg.norm(delta))})
                    added = True
                    break
                if not added:
                    break
        if not active:
            return None
        matrix = np.column_stack(active)
        q, singular, _ = np.linalg.svd(matrix, full_matrices=False)
        q = q[:, singular > singular[0] * 1e-10]
        capture = np.linalg.norm(q.T @ self.gradient) / max(np.linalg.norm(self.gradient), 1e-30)
        return BrushStep(step, {
            "selected_brushes": selected, "active_columns": len(selected),
            "curvature_limit": self.cap, "window": self.cfg.bce_window,
            "resolved_window": self.window, "alternate_seed": alternate,
        }, condition_number(matrix), float(capture))


def repeats_rejected(
    displacement: np.ndarray, rejected: list[np.ndarray], chord: float,
) -> bool:
    tolerance = 1e-9 * chord
    return any(np.max(np.abs(displacement - previous)) <= tolerance for previous in rejected)

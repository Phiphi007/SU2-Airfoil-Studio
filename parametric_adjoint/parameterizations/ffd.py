"""Two-dimensional SU2 FFD control lattice and surface basis utilities."""

from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np


@dataclass(frozen=True)
class FFDBox:
    tag: str
    x_min: float
    x_max: float
    y_min: float
    y_max: float
    degree_x: int

    @property
    def control_points(self) -> list[dict[str, float | int]]:
        points: list[dict[str, float | int]] = []
        for j, y in enumerate((self.y_min, self.y_max)):
            for i in range(self.degree_x + 1):
                fraction = i / max(self.degree_x, 1)
                points.append({
                    "i": i,
                    "j": j,
                    "x": self.x_min + fraction * (self.x_max - self.x_min),
                    "y": y,
                })
        return points


def make_box(
    x: np.ndarray,
    y: np.ndarray,
    chordwise_points: int,
    x_margin: float,
    y_margin: float,
    tag: str = "AIRFOIL_FFD",
) -> FFDBox:
    """Return a rectangular box with margins expressed in local chord units."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    chord = max(float(np.ptp(x)), 1.0e-12)
    padding_y = max(float(y_margin) * chord, 0.05 * float(np.ptp(y)), 1.0e-4 * chord)
    return FFDBox(
        tag=tag,
        x_min=float(np.min(x)) - float(x_margin) * chord,
        x_max=float(np.max(x)) + float(x_margin) * chord,
        y_min=float(np.min(y)) - padding_y,
        y_max=float(np.max(y)) + padding_y,
        degree_x=max(3, int(chordwise_points) - 1),
    )


def _bernstein(degree: int, index: int, value: np.ndarray) -> np.ndarray:
    return math.comb(degree, index) * value**index * (1.0 - value) ** (degree - index)


def surface_basis(
    x: np.ndarray,
    y: np.ndarray,
    box: FFDBox,
    shape_mode: str,
) -> tuple[np.ndarray, list[list[dict[str, float | int]]]]:
    """Build surface displacement columns and their native SU2 CP operations.

    Each operation contains an FFD lattice index and a multiplier.  Camber and
    thickness variables are coupled pairs; ``both`` exposes upper and lower
    control points independently.  The end columns remain fixed so the leading
    and trailing edges do not drift.
    """
    u = np.clip(
        (np.asarray(x, dtype=float) - box.x_min) / (box.x_max - box.x_min),
        0.0,
        1.0,
    )
    v = np.clip(
        (np.asarray(y, dtype=float) - box.y_min) / (box.y_max - box.y_min),
        0.0,
        1.0,
    )
    columns: list[np.ndarray] = []
    operations: list[list[dict[str, float | int]]] = []
    for i in range(1, box.degree_x):
        bx = _bernstein(box.degree_x, i, u)
        lower = bx * (1.0 - v)
        upper = bx * v
        if shape_mode == "camber":
            columns.append(lower + upper)
            operations.append([
                {"i": i, "j": 0, "multiplier": 1.0},
                {"i": i, "j": 1, "multiplier": 1.0},
            ])
        elif shape_mode == "thickness":
            columns.append(upper - lower)
            operations.append([
                {"i": i, "j": 0, "multiplier": -1.0},
                {"i": i, "j": 1, "multiplier": 1.0},
            ])
        elif shape_mode == "both":
            columns.extend((lower, upper))
            operations.extend((
                [{"i": i, "j": 0, "multiplier": 1.0}],
                [{"i": i, "j": 1, "multiplier": 1.0}],
            ))
        else:
            raise ValueError(f"Unknown FFD shape mode: {shape_mode}")
    if not columns:
        raise RuntimeError("FFD box has no active interior control points")
    return np.column_stack(columns), operations


def su2_definition(box: FFDBox) -> str:
    """Serialize the eight-corner, zero-span 2-D box accepted by SU2 8.x."""
    corners = (
        (box.x_min, box.y_min, 0.0),
        (box.x_max, box.y_min, 0.0),
        (box.x_max, box.y_max, 0.0),
        (box.x_min, box.y_max, 0.0),
        (0.0, 0.0, 0.0),
        (0.0, 0.0, 0.0),
        (0.0, 0.0, 0.0),
        (0.0, 0.0, 0.0),
    )
    values = ", ".join(f"{value:.16g}" for point in corners for value in point)
    return f"( {box.tag}, {values} )"

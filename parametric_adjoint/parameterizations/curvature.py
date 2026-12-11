"""Discrete wall curvature measured on each ordered surface branch."""

from __future__ import annotations

import numpy as np


class WallCurvature:
    def __init__(self, x: np.ndarray, reference_y: np.ndarray):
        self.chord = float(np.ptp(x))
        if self.chord <= 0:
            raise ValueError("Curvature requires a nonzero chord")
        # A closed wall traversal starts at the trailing edge. Close each
        # branch onto its shared LE/TE before taking centered differences.
        nose = int(np.argmin(x))
        upper = np.arange(nose + 1)
        lower = np.arange(nose, len(x))
        if x[-1] < x[0] - 1e-12 * self.chord:
            lower = np.r_[lower, 0]
        triples = []
        spacings = []
        for branch in (upper, lower):
            ids = branch[np.argsort(x[branch], kind="stable")]
            if len(ids) < 3:
                continue
            neighbors = np.column_stack((ids[:-2], ids[1:-1], ids[2:]))
            spacing = np.diff(x[neighbors], axis=1) / self.chord
            # Very small chordwise separations do not resolve graph curvature.
            valid = np.min(spacing, axis=1) > 1e-7
            triples.append(neighbors[valid])
            spacings.append(spacing[valid])
        if not triples or not any(len(t) for t in triples):
            raise ValueError("No resolved surface curvature stations")
        self.ids = np.concatenate(triples)
        h0, h1 = np.concatenate(spacings).T
        self.first = np.column_stack((-h1/(h0*(h0+h1)), (h1-h0)/(h0*h1), h0/(h1*(h0+h1))))
        self.second = np.column_stack((2/(h0*(h0+h1)), -2/(h0*h1), 2/(h1*(h0+h1))))
        self.reference = self.values(reference_y)

    def _derivatives(self, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        values = y[self.ids] / self.chord
        return (np.sum(self.first * values, axis=1), np.sum(self.second * values, axis=1))

    def values(self, y: np.ndarray) -> np.ndarray:
        first, second = self._derivatives(y)
        return second / (1 + first**2)**1.5

    def change(self, y: np.ndarray) -> float:
        return float(np.max(np.abs(self.values(y) - self.reference)))

    def linearize(self, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        first, second = self._derivatives(y)
        denom = 1 + first**2
        jacobian = self.second / denom[:, None]**1.5
        jacobian -= 3 * (first * second / denom**2.5)[:, None] * self.first
        return self.values(y) - self.reference, jacobian / self.chord

    def rates(self, y: np.ndarray, directions: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        offset, jacobian = self.linearize(y)
        return offset, np.einsum("ij,ijk->ik", jacobian, directions[self.ids])


def bounded_amplitudes(
    offset: np.ndarray, rates: np.ndarray, cap: float,
) -> np.ndarray:
    """Largest positive amplitude inside the linearized curvature box."""
    result = np.full(rates.shape, np.inf)
    margins = cap - np.where(rates > 0, offset[:, None], -offset[:, None])
    np.divide(np.maximum(margins, 0), np.abs(rates), out=result, where=np.abs(rates) > 1e-12)
    return np.min(result, axis=0)

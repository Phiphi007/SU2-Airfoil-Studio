"""Local fixed-lift model learned from converged CFD at the same shape."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class LiftTrim:
    lift_per_degree: float
    drag_per_lift: float

    def secant(
        self, first: tuple[float, float, float], second: tuple[float, float, float],
    ) -> "LiftTrim":
        angle, lift, drag = (b - a for a, b in zip(first, second))
        if not all(map(math.isfinite, (angle, lift, drag))):
            return self
        if abs(angle) < 1e-5 or abs(lift) < 2e-5:
            return self
        slope = lift / angle
        relative = slope / self.lift_per_degree
        if not 0.25 <= relative <= 4.0:
            return self
        return LiftTrim(slope, drag / lift)

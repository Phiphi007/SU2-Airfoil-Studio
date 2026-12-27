"""Read flushed SU2 history and independently judge iterative convergence."""
import csv
import math
from statistics import median
from collections import deque
from pathlib import Path


def _linear_slope(points: list[tuple[int, float]]) -> float | None:
    """Return a least-squares slope without adding a NumPy dependency."""
    if len(points) < 2:
        return None
    x_mean = sum(point[0] for point in points) / len(points)
    y_mean = sum(point[1] for point in points) / len(points)
    denominator = sum((point[0] - x_mean) ** 2 for point in points)
    if denominator <= 0.0:
        return None
    return sum(
        (iteration - x_mean) * (value - y_mean)
        for iteration, value in points
    ) / denominator


def assess_convergence(path: Path, target: float, window: int = 200, *, all_residuals=False) -> dict:
    """Evaluate the final residual and a contiguous force-stability window.

    A residual target is an end-state threshold, not a requirement that every
    sample in the preceding force window already be below that threshold.
    Requiring the latter adds up to ``window`` unnecessary iterations after a
    monotone residual first reaches its target and disagrees with SU2's native
    stopping semantics.  CL/CD still use the full window so an oscillatory
    force history cannot be reported as converged from one fortunate sample.
    """
    samples = deque(maxlen=window)
    valid_rows = 0
    invalid_rows = 0
    discontinuities = 0
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, skipinitialspace=True)
            for row in reader:
                fields = {key.strip().strip('"'): value for key, value in row.items() if key}
                try:
                    step = int(fields["Inner_Iter"])
                    values = {key: float(fields[key]) for key in ("rms[Rho]", "CL", "CD")}
                    residuals = {key: float(value) for key, value in fields.items()
                                 if key.startswith("rms[")}
                    if not residuals or not all(
                        math.isfinite(value)
                        for value in (*values.values(), *residuals.values())
                    ):
                        invalid_rows += 1
                        samples.clear()
                        continue
                except (TypeError, ValueError, KeyError):
                    invalid_rows += 1
                    samples.clear()
                    continue
                if samples and step != samples[-1][0] + 1:
                    discontinuities += 1
                    samples.clear()
                samples.append((step, values, residuals))
                valid_rows += 1
    except (OSError, UnicodeError, csv.Error):
        samples.clear()
    result = {
        "window": window,
        "samples": len(samples),
        "valid_rows": valid_rows,
        "invalid_rows": invalid_rows,
        "discontinuities": discontinuities,
        "target": target,
        "cl_tolerance": 1e-4,
        "cd_tolerance": 1e-5,
        "passed": False,
        "status": "no_valid_history",
        "trend": "unknown",
        "checks": {
            "history_readable": False,
            "finite_contiguous_window": False,
            "residual_target_met": False,
            "force_stable": False,
        },
        "reasons": ["No readable finite SU2 history rows were found."],
    }
    if not samples:
        return result
    result["checks"]["history_readable"] = True
    result["cd_final"] = samples[-1][1]["CD"]
    result["cd_mean"] = sum(row["CD"] for _, row, _ in samples) / len(samples)
    result["checks"]["positive_drag"] = min(result["cd_final"], result["cd_mean"]) > 0
    result["last_iteration"] = samples[-1][0]
    for name in ("CL", "CD"):
        coefficients = [values[name] for _, values, _ in samples]
        result[name.lower() + "_range"] = max(coefficients) - min(coefficients)
    result["residual_max"] = {name: max(residuals[name] for _, _, residuals in samples)
                              for name in samples[-1][2]
                              if all(name in residuals for _, _, residuals in samples)}
    result["residual_final"] = dict(samples[-1][2])
    if all_residuals:
        checked_names = list(result["residual_final"])
    elif "rms[Rho]" in result["residual_final"]:
        checked_names = ["rms[Rho]"]
    else:
        checked_names = [next(iter(result["residual_final"]))]
    checked = [result["residual_final"][name] for name in checked_names]
    full_window = len(samples) == window
    residual_target_met = bool(checked) and max(checked) <= target
    force_stable = (
        full_window
        and result["cl_range"] <= result["cl_tolerance"]
        and result["cd_range"] <= result["cd_tolerance"]
    )
    density_name = "rms[Rho]" if "rms[Rho]" in samples[-1][2] else checked_names[0]
    trend_points = [(step, residuals[density_name]) for step, _, residuals in samples]
    slope = _linear_slope(trend_points)
    slope_per_100 = None if slope is None else 100.0 * slope
    residual_change = trend_points[-1][1] - trend_points[0][1]
    # A single unusually low sample must not qualify a noisy plateau. This
    # short-window check is independent of the full CL/CD stability window.
    tail = [value for _, value in trend_points[-10:]]
    tail_median = median(tail)
    tail_supported = tail_median <= target + 0.25
    result["density_tail_median"] = tail_median
    result["density_tail_peak"] = max(tail)
    result["density_tail_samples"] = len(tail)
    result["density_tail_supported"] = tail_supported
    if slope_per_100 is None:
        trend = "unknown"
    elif slope_per_100 > 0.05:
        trend = "diverging"
    elif slope_per_100 < -0.05:
        trend = "improving"
    elif slope_per_100 < -0.005 and residual_change < -0.01:
        trend = "slow_decay"
    else:
        trend = "stalled"
    result["all_residuals_checked"] = all_residuals
    result["checked_residuals"] = checked_names
    result["residual_change"] = residual_change
    result["residual_slope_per_100"] = slope_per_100
    result["trend"] = trend
    result["checks"].update(
        finite_contiguous_window=full_window,
        residual_target_met=residual_target_met,
        force_stable=force_stable,
    )
    result["passed"] = (full_window and residual_target_met and force_stable
                        and tail_supported and trend != "diverging")
    reasons: list[str] = []
    if result["passed"]:
        result["status"] = "converged"
        reasons.append(
            f"Residual target {target:g} was met and CL/CD stayed stable for "
            f"{window} contiguous iterations."
        )
    elif not full_window:
        result["status"] = "insufficient_history"
        reasons.append(
            f"Only {len(samples)} of {window} required contiguous finite iterations are available."
        )
    elif trend == "diverging":
        result["status"] = "diverging"
        reasons.append("The residual is increasing over the final stability window.")
    elif not residual_target_met and trend == "stalled":
        result["status"] = "stagnated"
        reasons.append("The residual is above target and has stalled over the final window.")
    elif not residual_target_met and trend == "slow_decay":
        result["status"] = "slow_decay"
        reasons.append("Density residual is still decreasing slowly. Check the iteration budget.")
    elif not residual_target_met:
        result["status"] = "residual_not_met"
        reasons.append(f"The final checked residual is above target {target:g}.")
    elif not tail_supported:
        result["status"] = "isolated_crossing"
        reasons.append(f"Last {len(tail)} density residuals have median {tail_median:.3f}, "
                       f"above the sustained approach limit {target + 0.25:g}.")
    else:
        result["status"] = "force_unstable"
        reasons.append("The residual target is met, but CL or CD is not stable.")
    if residual_target_met and max(tail) > target + 0.5:
        reasons.append("A recent density residual spike exceeds the target by over 0.5 decades.")
    if full_window and not force_stable:
        reasons.append(
            f"CL range={result['cl_range']:.3g} (limit {result['cl_tolerance']:.3g}); "
            f"CD range={result['cd_range']:.3g} (limit {result['cd_tolerance']:.3g})."
        )
    if invalid_rows:
        reasons.append(f"Ignored {invalid_rows} incomplete or non-finite history rows.")
    if discontinuities:
        reasons.append(f"Detected {discontinuities} iteration discontinuities.")
    result["reasons"] = reasons
    return result


def wall_resolution(path: Path) -> dict | None:
    """Summarize SU2 surface samples, not the flat-plate design estimate."""
    values = []
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream, skipinitialspace=True):
                value = float(row["Y_Plus"])
                if not math.isfinite(value) or value < 0:
                    return None
                values.append(value)
    except (OSError, KeyError, TypeError, ValueError, csv.Error):
        return None
    if not values:
        return None
    return {"samples": len(values), "median": median(values), "maximum": max(values),
            "fraction_above_one": sum(v > 1 for v in values) / len(values)}


def assess_result_reliability(
    convergence: dict,
    *,
    process_ok: bool,
    run_status: str,
    artifacts: dict[str, bool] | None = None,
) -> dict:
    """Convert iterative evidence into a conservative, UI-friendly verdict.

    This intentionally evaluates *iterative* reliability only.  A high verdict
    does not replace mesh-independence, turbulence-model, or experimental
    validation studies.
    """
    artifacts = dict(artifacts or {})
    process_complete = bool(process_ok) and run_status in {"completed", "stopped_after_save"}
    converged = bool(convergence.get("passed"))
    residual_met = bool(convergence.get("checks", {}).get("residual_target_met"))
    enough_history = bool(
        convergence.get("checks", {}).get("finite_contiguous_window")
    )
    missing = [name for name, present in artifacts.items() if not present]
    if not process_complete or (converged and missing):
        level = "invalid"
        summary = "The solver did not complete a usable saved state."
    elif run_status == "stopped_after_save" and converged:
        level = "provisional"
        summary = "Stopped after a save. Confirm convergence at the saved iteration before comparing."
    elif converged:
        level = "high"
        summary = "Residual and aerodynamic-force stability checks passed."
    elif residual_met and not enough_history:
        level = "provisional"
        summary = "Residual target met, but the force-stability window is incomplete."
    else:
        level = "low"
        summary = "The iterative convergence checks did not pass."
    warnings = list(convergence.get("reasons", []))
    if missing:
        warnings.append("Missing result artifacts: " + ", ".join(missing) + ".")
    if convergence.get("checks", {}).get("positive_drag") is False:
        warnings.append("Non-positive drag. Check the mesh and numerical dissipation before optimization.")
        if level != "invalid":
            level = "low"
            summary = warnings[-1]
    return {
        "level": level,
        "summary": summary,
        "trusted_for_comparison": level == "high",
        "trusted_for_optimization": level == "high",
        "diagnostics": {key: convergence.get(key) for key in (
            "cd_final", "cd_mean", "status", "trend", "samples", "window", "residual_final", "target",
            "residual_slope_per_100", "cl_range", "cd_range", "cl_tolerance", "cd_tolerance",
            "density_tail_median", "density_tail_peak", "density_tail_samples",
        )},
        "checks": {
            "process_complete": process_complete,
            "iterative_convergence": converged,
            "positive_drag": convergence.get("checks", {}).get("positive_drag"),
            **{f"artifact_{name}": present for name, present in artifacts.items()},
        },
        "warnings": warnings,
        "scope_note": (
            "This verdict covers iterative convergence only; mesh independence, "
            "model-form uncertainty, and experimental validation are separate checks."
        ),
    }


def read_history_points(path: Path, after_iteration: int = -1):
    """Return complete finite rows from the recent history tail in file order."""
    try:
        with path.open('rb') as stream:
            header = stream.readline().decode('utf-8-sig')
            start = stream.tell()
            stream.seek(0, 2)
            size = stream.tell()
            stream.seek(max(start, size - 131072))
            if stream.tell() > start:
                stream.readline()  # discard a possibly partial first tail row
            content = stream.read()
        # SU2 can be in the middle of writing the last row.
        if content and not content.endswith(b'\n'):
            content = content[:content.rfind(b'\n')+1]
        reader = csv.DictReader([header] + content.decode('utf-8').splitlines(),
                                skipinitialspace=True)
        points = []
        for row in reader:
            normalized = {key.strip().strip('"'): value for key, value in row.items() if key}
            try:
                point = tuple(float(normalized[key]) for key in ('Inner_Iter', 'rms[Rho]', 'CL', 'CD'))
                if all(math.isfinite(value) for value in point) and point[0] > after_iteration:
                    points.append((int(point[0]), *point[1:]))
            except (KeyError, ValueError, TypeError):
                continue
        return points
    except (OSError, UnicodeError, csv.Error):
        return []

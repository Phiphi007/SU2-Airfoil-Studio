"""Screen a brush trial using the accepted flow's near-sonic wall recovery."""
from __future__ import annotations

import csv
import math
from pathlib import Path
import struct

import numpy as np

from .parameterizations.common import surface_sides


_WALL_FIELDS = ("x", "y", "Mach", "Pressure_Coefficient")


def wall_flow(restart: Path, surface: dict[str, np.ndarray]) -> np.ndarray | None:
    """Read wall Cp and Mach from a matching SU2 restart, or omit the screen."""
    ids = surface["id"]
    if not ids.size or ids.min() < 0:
        return None
    try:
        with restart.open("rb") as stream:
            signature = stream.read(4)
            byte_order = next((order for order in ("<", ">")
                               if signature == struct.pack(f"{order}i", 535532)), None)
            if byte_order is not None:
                nfields, npoints, _, _ = struct.unpack(f"{byte_order}4i", stream.read(16))
                if not 4 <= nfields <= 512 or ids.max() >= npoints:
                    return None
                names = [stream.read(33).partition(b"\0")[0].decode("ascii").strip()
                         for _ in range(nfields)]
                columns = [names.index(name) for name in _WALL_FIELDS]
                offset = stream.tell()
                if restart.stat().st_size < offset + nfields * npoints * 8:
                    return None
                values = np.memmap(restart, dtype=f"{byte_order}f8", mode="r",
                                   offset=offset, shape=(npoints, nfields))
                wall = values[np.ix_(ids, columns)]
            else:
                with restart.open(encoding="utf-8-sig", newline="") as table:
                    rows = csv.reader(table)
                    names = [name.strip() for name in next(rows)]
                    columns = [names.index(name) for name in _WALL_FIELDS]
                    point_column = names.index("PointID")
                    last_column = max(point_column, *columns)
                    wanted = {int(point): i for i, point in enumerate(ids)}
                    wall = np.full((len(ids), 4), np.nan)
                    for row in rows:
                        if len(row) <= last_column:
                            continue
                        index = wanted.pop(int(row[point_column]), None)
                        if index is not None:
                            wall[index] = [float(row[column]) for column in columns]
                            if not wanted:
                                break
    except (OSError, ValueError, IndexError, struct.error, StopIteration):
        return None
    chord = float(np.ptp(surface["x"]))
    expected = np.column_stack((surface["x"], surface["y"]))
    if not np.isfinite(wall).all() or np.max(np.abs(wall[:, :2] - expected)) > 1e-8 * chord:
        return None
    return wall[:, 2:]


def pressure_step(
    surface: dict[str, np.ndarray], flow: np.ndarray, displacement: np.ndarray,
    previous_agreement: float,
) -> tuple[float, dict]:
    """Estimate a first trial scale from nearby pressure recovery and agreement."""
    x = surface["x"]
    chord = float(np.ptp(x))
    if chord <= 0 or not math.isfinite(previous_agreement):
        return 1., {}
    normal_x = (x - x.min()) / chord
    sides = surface_sides(x, surface["y"])
    magnitude = np.abs(displacement)
    if not np.any(magnitude):
        return 1., {}
    active = magnitude >= 0.005 * magnitude.max()
    peak_jump = 0.
    peak_x = None
    for sign in (-1, 1):
        branch = np.flatnonzero(sign * sides >= 0)
        if not np.any(active[branch]):
            continue
        stations, unique = np.unique(normal_x[branch], return_index=True)
        indices = branch[unique]
        if len(stations) < 3:
            continue
        center = (stations[:-1] + stations[1:]) / 2
        low, high = center - .01, center + .01
        in_support = normal_x[branch[active[branch]]]
        nearby = (center >= in_support.min() - .025) & (center <= in_support.max() + .025)
        mach = flow[indices, 0]
        cp = flow[indices, 1]
        mach_before = np.interp(low, stations, mach)
        mach_after = np.interp(high, stations, mach)
        jump = np.interp(high, stations, cp) - np.interp(low, stations, cp)
        recovery = nearby & (low >= stations[0]) & (high <= stations[-1])
        recovery &= (mach_before >= .95) & (mach_after <= 1.05) & (mach_before > mach_after)
        index = int(np.argmax(np.where(recovery, jump, 0.)))
        if recovery[index] and jump[index] > peak_jump:
            peak_jump = float(jump[index])
            peak_x = float(center[index])
    if peak_jump < .12:
        return 1., {}
    # At poor agreement use a quarter step in a near-sonic recovery zone.
    # Stronger recovery and weaker prior agreement further limit this trial.
    recovery_factor = min(1., math.sqrt(.33 / peak_jump))
    agreement_factor = math.sqrt(min(1., max(.25, previous_agreement) / .45))
    scale = .25 * recovery_factor * agreement_factor
    return scale, {"pressure_recovery_x": peak_x, "pressure_recovery_delta_cp": peak_jump,
                   "previous_actual_over_linear": previous_agreement, "pressure_step_scale": scale}

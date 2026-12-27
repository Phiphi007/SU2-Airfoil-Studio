"""Cross-check SU2 final forces on a single generated 2-D C-H wall."""
from pathlib import Path

import numpy as np


def _ordered_samples(case: Path, quantities: tuple[str, ...]):
    """Use connectivity, never the CSV row order or a sort by x-coordinate.

    Generated cases use unit reference area, span one, and airfoil edges
    ordered along the perimeter. The validation script independently reads
    the SU2 text mesh. Here the preview contains the same zero-based edges.
    """
    with np.load(case / "mesh_preview.npz", allow_pickle=False) as preview:
        edges = preview["wall_edges"]
        wall = preview["nodes"][edges[:, 0], :2]
    if len(edges) < 3 or not np.array_equal(edges[:, 1], np.roll(edges[:, 0], -1)):
        raise ValueError("Generated airfoil wall is not a closed loop")
    fields = ("PointID", "x", "y", *quantities)
    rows = np.genfromtxt(case / "surface_flow.csv", delimiter=",", names=True,
                         usecols=fields, ndmin=1, encoding="utf-8-sig")
    order = np.argsort(rows["PointID"])
    ids = rows["PointID"][order]
    index = np.searchsorted(ids, edges[:, 0])
    if (len(ids) != len(edges) or np.any(index == len(ids)) or
            np.any(np.diff(ids) <= 0) or not np.array_equal(ids[index], edges[:, 0])):
        raise ValueError("Surface output and mesh point IDs differ")
    points = np.column_stack([rows[k][order[index]] for k in fields[1:]])
    if not np.isfinite(points).all() or not np.allclose(points[:, :2], wall, rtol=1.e-8, atol=1.e-10):
        raise ValueError("Invalid surface values or stale coordinates")
    return wall, points[:, 2:]


def integrate_wall(case: Path, alpha: float, final: dict) -> dict:
    wall, values = _ordered_samples(case, ("Pressure_Coefficient", "Skin_Friction_Coefficient_x",
                                             "Skin_Friction_Coefficient_y"))
    x, y = wall.T
    dx, dy = (np.roll(wall, -1, axis=0) - wall).T
    direction = np.sign(x @ dy - y @ dx)
    ds = np.hypot(dx, dy)
    if not direction or np.min(ds) <= 0:
        raise ValueError("Degenerate airfoil wall")
    cp, sx, sy = (0.5 * (values + np.roll(values, -1, axis=0))).T
    angle = np.deg2rad(alpha)
    c, s = np.cos(angle), np.sin(angle)
    cdp = direction * (cp @ (s * dx - c * dy))
    cdf = ds @ (c * sx + s * sy)
    cl = direction * (cp @ (c * dx + s * dy)) + ds @ (c * sy - s * sx)
    error = np.array([cdp + cdf - final["CD"], cl - final["CL"]])
    if not np.isfinite([cdp, cdf, *error]).all():
        raise ValueError("Invalid wall integral")
    return dict(CD_pressure=float(cdp), CD_shear=float(cdf), CD_delta=float(error[0]),
                CL_delta=float(error[1]), within_tolerance=bool(np.max(np.abs(error)) <= 1.e-5))

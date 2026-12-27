"""Diagnostic only: no modification of SU2 output or displayed fields."""
import csv
from pathlib import Path

import numpy as np


def wake_section(folder: Path) -> dict:
    """Sample a generated, chord-aligned C-H mesh, using native quad edges."""
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkIOXML import vtkXMLUnstructuredGridReader

    cfg = {}
    for line in (folder / "run.cfg").read_text(encoding="utf8").splitlines():
        key, sep, value = line.partition("%")[0].partition("=")
        if sep:
            cfg[key.strip()] = value.strip()
    mach = float(cfg["MACH_NUMBER"])
    reference = float(cfg["FREESTREAM_PRESSURE"]) * (1 + .2 * mach**2)**3.5
    with (folder / "surface_flow.csv").open(encoding="utf-8-sig") as stream:
        wall = list(csv.DictReader(stream, skipinitialspace=True))
    te = max(wall, key=lambda row: float(row["x"]))
    xte, yte = float(te["x"]), float(te["y"])
    chord = xte - min(float(row["x"]) for row in wall)
    if not chord > 0 or not reference > 0:
        raise ValueError("Invalid chord or stagnation pressure")
    reader = vtkXMLUnstructuredGridReader()
    reader.SetFileName(str(folder / "flow.vtu"))
    reader.Update()
    grid = reader.GetOutput()
    if not grid.GetNumberOfCells() or not grid.IsHomogeneous() or grid.GetCellType(0) != 9:
        raise ValueError("Expected a structured quad mesh")
    def field(key):
        return vtk_to_numpy(grid.GetPointData().GetArray(key)).astype(float)
    p0 = field("Pressure") * (1 + .2 * field("Mach")**2)**3.5
    x, y = vtk_to_numpy(grid.GetPoints().GetData())[:, :2].astype(float).T
    x = (x - xte) / chord
    y = (y - yte) / chord
    q = vtk_to_numpy(grid.GetCells().GetConnectivityArray()).reshape(-1, 4)
    a, b = q.ravel(), np.roll(q, -1, axis=1).ravel()
    keep = (x[a] <= .2) & (x[b] > .2)
    a, b = a[keep], b[keep]
    w = (.2 - x[a]) / (x[b] - x[a])
    z, indices = np.unique(y[a] + w * (y[b] - y[a]), return_index=True)
    pt = (p0[a] + w * (p0[b] - p0[a]))[indices]
    inside = abs(z) <= .04
    if not inside.any() or z[0] > -.04 or z[-1] < .04 or not np.isfinite(pt).all():
        raise ValueError("Incomplete wake section")
    return dict(x_over_c=1.2, half_width=.04, samples=int(inside.sum()),
                peak_loss_pct=float(100 * (1 - min(pt[inside]) / reference)),
                te_mach=float(te["Mach"]))

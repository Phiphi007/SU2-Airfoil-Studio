<div align="center">

# SU2 Airfoil Studio Community · V1.0.5

**2D airfoil design, SU2 flow simulation and discrete-adjoint optimization**

[简体中文](README.zh-CN.md)　·　[Windows x64 download](https://github.com/Phiphi007/SU2-Airfoil-Studio/releases/tag/v1.0.5)　·　[User manual](docs/MANUAL.en.md)　·　[Release checks](docs/V1.0.5.md)

</div>

![Flow field with the chord and angle of attack in Results](docs/images/v1.0.5/en/04_results.png)

Design a section and follow it through meshing, simulation and a lift-matched drag comparison in one Qt window. Start with the built-in NACA0012, bring in a DAT file for editing, or solve directly on a Pointwise `.su2` export.

## First run

1. Download `SU2_Airfoil_Studio_V1.0.5_Windows_x64.zip` and its `.sha256` file from the [V1.0.5 release](https://github.com/Phiphi007/SU2-Airfoil-Studio/releases/tag/v1.0.5). In the download folder, run this PowerShell command and compare the hash with the supplied value.

   ```powershell
   Get-FileHash .\SU2_Airfoil_Studio_V1.0.5_Windows_x64.zip -Algorithm SHA256
   ```

2. On Windows 10/11 x64, extract the entire ZIP and open `SU2_Airfoil_Studio_Qt.exe`. The package includes Qt, VTK, Gmsh and SU2 tools. Keep `_internal` and `solvers` in place.
3. Choose a writable work directory in the top toolbar. In **Solver**, select RANS, SA, Mach 0.15, an angle of attack of 2° and a Reynolds number of 3,000,000. Select **Recommend settings** on the left. Review and apply the changes, then press `F5` to generate the grid.
4. Inspect the spacing near the nose and in the wake. Press `F6` to run CFD. Check the residual, CL and CD histories alongside the reliability verdict. Once the trial finishes, press `Ctrl+H` to label the baseline in Case history.

[Full walkthrough and troubleshooting](docs/MANUAL.en.md) · [External mesh test](docs/POINTWISE_VALIDATION.md)

## A tour of the workspace

| Airfoil adjustment | Double-click for detail |
|:---:|:---:|
| ![Airfoil and three control curves](docs/images/v1.0.5/en/01_airfoil.png) | ![Camber detail editor](docs/images/v1.0.5/en/06_detail.png) |

**Refine the section.** Double-click the thickness, camber or fullness plot. Drag a point or enter a precise value and compare the shape with the dashed original. Use the edit directly, export DAT coordinates, or inspect the D-BCE fit error before moving on.

| Recommended settings | Mesh inspection |
|:---:|:---:|
| ![Proposed parameter changes](docs/images/v1.0.5/en/07_recommend.png) | ![Embedded two-dimensional C-H grid](docs/images/v1.0.5/en/02_mesh.png) |

**Choose a grid for the operating point.** Review the proposed changes before applying them. On the built-in C-H grid, control edge spacing, target Y+, growth and farfield extent. Reuse a grid when its inputs and files pass verification. On an external grid, assign wall and farfield markers and choose a wall condition to solve on the original mesh.

| Convergence monitor | Case history |
|:---:|:---:|
| ![Density residual, lift and drag histories](docs/images/v1.0.5/en/03_solver.png) | ![Search and restore cases](docs/images/v1.0.5/en/08_history.png) |

**Review the evidence.** Open **Diagnostics** to investigate stalled residuals, drifting forces or mesh problems. Switch fields or fix the color range for a side-by-side comparison. Save a `.su2proj` file with `Ctrl+S` and open it with `Ctrl+Shift+O`. Keep case folders and the original external mesh with your project.

## Choose a shape parameterization

![Airfoil and native SU2 FFD lattice](docs/images/v1.0.5/en/05_adjoint.png)

| Design goal | Choose in Adjoint Optimization |
|---|---|
| Change the overall shape with a few coefficients | CST |
| Refine camber or thickness locally | D-BCE |
| Use global and local variables in the same step | Hybrid |
| Start with a global search and finish with local adjustments | CST → D-BCE relay |
| Inspect the control lattice and use SU2 free-form deformation | SU2 native FFD |

Select a converged direct-flow case. To preserve lift, choose **Fixed CL** and use the measured baseline CL as the target. Check accepted steps, actual lift error and geometric limits. Keep the baseline if all trials are rejected. A reduction in drag at fixed incidence can come with a loss of lift.

## How BCE and D-BCE work

The manual BCE editor uses three Bézier curves for thickness scale, camber and fullness. Each center X defines a local ellipse with upper and lower arcs y₊ and y₋. The two envelopes form the section.

```math
q(t)=\sum_{i=0}^n \binom{n}{i}(1-t)^{n-i}t^i q_i,\qquad q\in\{h,\alpha,\beta\}.
```

```math
y_u(x)=\sup_X y_+(x;X),\qquad y_l(x)=\inf_X y_-(x;X).
```

The ellipse that defines the envelope can change, causing jumps in local derivatives. D-BCE describes displacements with smooth brushes. For center ξ and half-width w, define `s = (x − ξ) / w`. The displacement vanishes when `|s| ≥ 1`. Inside the support the brush is

```math
\phi(x)=\exp\left(1-\frac{1}{1-s^2}\right) \quad (|s| < 1).
```

Moving both surfaces together changes camber. Moving them in opposite directions changes half-thickness. Narrower brushes require finer wall resolution. See the [mathematical notes](docs/MATHEMATICS.md).

## V1.0.2 adjoint validation

This archived example shows how to verify drag reduction at matched lift. Native FFD accepted one step on NACA0012 with Euler flow, Mach 0.75, an initial angle of 2° and 5,846 quadrilaterals.

| Metric | Baseline | Accepted candidate |
|---|---:|---:|
| CL | 0.3722045985 | 0.3722051727 |
| CD | 0.0113959066 | 0.0100474708 |

Target CL was 0.372204423 with a tolerance of 0.00002. CD fell by 11.83% in 63.91 seconds including the baseline solve. Euler excludes skin friction, and the gain depends on the operating point, mesh and settings. This example illustrates the acceptance check. See [V1.0.5 checks](docs/V1.0.5.md) for the current release.

[Archived FFD setup](docs/V1.0.2.md) · [Serial D-BCE comparison](docs/V1.0.3.md) · [NACA0012 fixed-lift walkthrough](examples/case_studies/naca0012_dbce_fixed_lift/CASE_STUDY.md)

## Run and test from source

Portable users can skip this section. With Python 3.11 or 3.12 installed and the SU2 binary directory on PATH, run the following in the repository root. The second block runs local regression tests.

```powershell
.\Setup_Windows.bat
.\Launch_SU2_Airfoil_Qt.bat
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest tests/test_qt_frontend.py tests/test_project_tools.py -q
```

[MIT license](LICENSE)　·　[Third-party notices](THIRD_PARTY_NOTICES.md)　·　[Home](README.md)

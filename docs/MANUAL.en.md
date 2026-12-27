# SU2 Airfoil Studio Community user manual

**V1.0.5**　·　Windows x64　·　[简体中文](MANUAL.zh-CN.md)　·　[Overview](../README.en.md)　·　[Release checks](V1.0.5.md)

This walkthrough takes NACA0012 from a shape edit to a comparison of lift and drag. If you have a Pointwise grid, start at [Import an external mesh](#external). To inspect a saved field, choose **File → Open VTU result**.

[Launch](#start) · [Airfoil](#design) · [Settings and mesh](#mesh) · [Solver](#solver) · [Results](#results) · [Adjoint](#adjoint) · [Projects and history](#history) · [Files and troubleshooting](#files)

<a id="start"></a>
## 1　Launch and choose a workspace

1. Download the Windows x64 ZIP from [GitHub V1.0.5](https://github.com/Phiphi007/SU2-Airfoil-Studio/releases/tag/v1.0.5). Extract the entire archive locally. Keep `_internal`, `solvers` and `AutoFoilCLI.exe` beside the main executable. The portable package includes the runtime and solver tools.
2. Open `SU2_Airfoil_Studio_Qt.exe`. Choose **Browse** on the toolbar and select a writable folder such as `D:\AirfoilCases`. Keeping cases outside the installation folder makes future upgrades easier.
3. Choose English or Chinese and a theme in the toolbar. Navigate with the circles on the left or the tabs above the workspace. The right panel shows settings for the current page. The bottom panel shows logs and progress. To recover a missing panel, select **View → Reset layout**.

| Task | Free space checked at startup |
|---|---:|
| Mesh generation | 0.5 GiB on the workspace drive |
| Direct flow solution | 0.6 GiB on the workspace drive |
| Adjoint optimization | 5 GiB on the drive holding the direct-flow case |

These are minimum startup checks. Actual storage use depends on mesh size, output frequency and the number of optimization trials. Allow extra space for long runs, especially when comparing several designs.

<a id="design"></a>
## 2　Adjust the airfoil

![Airfoil adjustment with three control plots](images/v1.0.5/en/01_airfoil.png)

**Save a baseline first.** Keep the default sharp-trailing-edge NACA0012 and click **Export manual DAT**. Save it as `baseline.dat`. For a different section, select **Import & fit DAT**. The recommended Selig order starts at the trailing edge, follows the upper surface to the nose and returns along the lower surface. Check both edges and the maximum thickness ratio after import.

### Change camber while preserving thickness

1. In **Constraint mode**, select **Lock thickness**. The plots control thickness scale `h(x)`, camber `α(x)` and fullness `β(x)`. The camber control α is distinct from the freestream angle of attack set in Solver.
2. Exit pan and zoom modes on the plot toolbar. Double-click the center camber plot and maximize **Bézier detail**. The dashed curve shows the section as it was when the dialog opened.
3. Pick a point near the middle, such as P4. Note its current **Value**, add 0.5 and confirm the edit. Alternatively, set the drag gain to `0.35×` and move it slightly. Watch the entire section and check for unwanted bulges near both edges.
4. The vertical scale expands near the plot boundary. Choose **Fit view** to recenter or **Revert edits** to return to the opening state. **Apply and close** commits the edits as one undoable change. **Cancel** or `Esc` discards them. Locked curves are read-only.
5. In the main window, **Undo last drag** reverses the last edit. **Restore initial fit** resets the shape. **Reset view** only resets the axes. Export the edited design as `camber_test.dat`.

![Editing a camber control point in the enlarged view](images/v1.0.5/en/06_detail.png)

### Choose the shape to mesh

- **Use edited shape directly** keeps the current coordinates. The file `airfoil_designs/qt_current_airfoil.dat` is updated on subsequent exports of the current geometry. Export a separate copy to keep a particular design.
- **Refit with D-BCE & continue** writes `airfoil_designs/qt_dbce_handoff.dat` and passes the fitted shape to the next mesh generation. Review the root mean square error (RMSE) and variable count in the dialog. Fitting is approximate. Compare the edges and surface curvature on both versions.

The fitted shape stays active for the preview, FFD and CFD until you edit a control point or select **Use edited shape directly**. Saving the project preserves the fitted coordinates. **Export manual DAT** always writes the manual shape. To share the refit, copy `qt_dbce_handoff.dat` before the next refit.

[Mathematics of the control curves and brushes](MATHEMATICS.md)

<a id="mesh"></a>
## 3　Review recommended settings and inspect the mesh

### Built-in C-H grid

1. Open **Solver** and set the trial conditions below. For your first comparison, run the unmodified NACA0012 first, then repeat with the edited section.

   | Parameter | Practice setting |
   |---|---|
   | Solver and turbulence model | RANS, SA |
   | Mach and angle of attack | 0.15, 2° |
   | Reynolds number and temperature | 3,000,000, 288.15 K |
   | Density residual target | −8 on a base-10 logarithmic scale |

2. Click **Recommend settings** below the workflow. Review each old and proposed value and choose **Apply and review**. The tool preserves the operating point and may suggest mesh density, near-wall resolution, CFL and iteration limits. A message tells you when no changes are needed. Start meshing or CFD separately after applying the settings.

   ![Recommended changes before application](images/v1.0.5/en/07_recommend.png)

3. Switch to **Mesh Generation** and press `F5`. Review cell count, minimum cell angle and scaled Jacobian in the log. Choose **Fit airfoil** to see how spacing changes from the nose through the wake. Use **Fit full domain** to inspect the farfield. Scroll to zoom and middle-drag to pan. With a light theme, choose **Automatic contrast** or a dark mesh annotation color.

   ![Embedded mesh and near-airfoil inspection](images/v1.0.5/en/02_mesh.png)

4. Run a first case and then refine the grid. The global refinement factor ranges from 0.05 to 10. Values below 1 allow a coarse trial. When comparing grids, keep the geometry, flow model and operating point fixed and record the actual cell count.

| Region | Parameters to inspect |
|---|---|
| Leading edge | Points per side and leading-edge size |
| Trailing edge and wake | Upper and lower trailing-edge sizes and wake refinement |
| Viscous wall region | Target Y+, growth and boundary-layer thickness. Check measured Y+ after solving |
| Outer boundary | Farfield distance, domain scale and farfield cell size |

**When should I remesh?** When an update button reports changes to the airfoil or mesh settings, regenerate and inspect the grid. An existing grid in the same workspace can be copied into a new case if the inputs, first-cell height and file hashes match. Otherwise, check the log for a rebuild. A new operating point requires a new flow solution even when the grid can be reused.

<a id="external"></a>
### Import an external mesh from Pointwise or another tool

1. Export a single-zone 2D ASCII `.su2` file with triangles, quadrilaterals or both. The solver interprets coordinates in metres with the chord along x. Assign the complete closed airfoil loop inside the domain to one marker, such as `airfoil`. Give the farfield one or more separate markers.
2. Choose **File → Open SU2 mesh**. In the right-hand **External SU2 mesh** panel, select the **Wing wall marker** and assign all remaining markers under **Farfield markers**. If your grid uses other physical boundaries such as inlets, outlets or symmetry planes, check whether this single-airfoil setup applies before assigning them.
3. **Wall condition** can follow the solver automatically. Euler uses a slip wall. RANS defaults to an adiabatic no-slip wall. For a RANS isothermal wall, enter the temperature in kelvin.
4. Wait for **External mesh ready**. In Solver, verify that **Mesh source** names the file you imported. Press `F6` directly. The case stores an exact copy as `mesh.su2` and records boundary assignments in `run.cfg`.
5. Reimport a file after replacing it. To switch back to your edited airfoil, click **Use generated mesh** and regenerate the grid.

The [Pointwise NACA2412 test](POINTWISE_VALIDATION.md) used 27,200 quadrilaterals. It checks mesh handling, markers and result loading. The archived runs missed their residual targets, so their forces are unsuitable as performance references.

<a id="solver"></a>
## 4　Run SU2 and judge the solution

![Density residual, drag and lift monitor](images/v1.0.5/en/03_solver.png)

Press `F6` or click **Run CFD**. Euler provides an inviscid solution without skin friction. For RANS, check Reynolds number, turbulence model and wall resolution. Choose automatic or manual CPU mode. Actual threading depends on the SU2 build. Check the startup log.

- **Pause / Resume** keeps the running process alive.
- **Stop now** ends the job immediately. Unsaved data may be lost.
- **Stop after save** waits for the next output cycle to complete, resuming a paused job if necessary. Keep the whole case and check the last saved iteration and convergence.
- **Live contour update** checks for new fields at the selected interval. The first update requires a readable VTU file from SU2.

### Read the convergence plot

Check the final density residual against the target, then look for drift in CL and CD. The default stability check uses 200 contiguous samples. The maximum permitted ranges are 0.0001 for CL and 0.00001 for CD. The range is the largest value minus the smallest in the window. A short run can test the workflow, but its final sample is poor evidence of a performance change.

| Iterative reliability | Next step |
|---|---|
| HIGH | Iteration checks passed. Check grid sensitivity, model suitability and relevant reference data before quantitative use |
| PROVISIONAL | Check whether the force window is complete or confirm the iteration saved by a requested stop |
| LOW | Open **Diagnostics** and review the residual, forces, mesh and operating conditions |
| INVALID | Check logs, missing files and interruptions before rerunning |

**Diagnostics** uses the latest result. If it suggests changes, review the values and choose **Apply and review** before starting another run. If inputs changed or you are only previewing a past result, restore the matching case before applying a suggestion.

<a id="results"></a>
## 5　Review fields and export images

![Embedded field, color bar and angle annotation](images/v1.0.5/en/04_results.png)

1. Under **Results → Flow field**, choose a variable available in the VTU file, such as Mach, Pressure or Pressure_Coefficient, and a color map. For one case, try **Automatic color range**. To compare cases, clear that option, set identical limits for the same field and click **Apply field / color range**.
2. Toggle **Show mesh edges**, **Show airfoil outline** or **Chord axis + AoA angle**. Adjust their colors for contrast. Position the information block at top left, center or right and select which values to show from airfoil name, Mach, incidence, Reynolds number and field.
3. Zoom into the trailing edge and middle-drag to the wake. Toggle mesh edges to check whether bands align with the grid. Consult the raw field and convergence history to investigate.
4. Open **Reports / files** for plots and case output. Press `Ctrl+Shift+P` to save a PNG of the entire window under `screenshots` in the workspace. Check visible paths and logs before sharing.

<a id="adjoint"></a>
## 6　Try adjoint optimization at fixed lift

![Native FFD lattice over the airfoil](images/v1.0.5/en/05_adjoint.png)

1. Record the converged baseline CL, CD, incidence and grid size. Check the **Direct-flow case** in **Adjoint Optimization**. If selecting it manually, choose the directory containing `run.cfg`, `mesh.su2` and `restart_flow.dat`. The SU2 AD bin should contain the CFD, CFD_AD, DOT_AD and DEF tools.
2. Select **Fixed CL** and enter the measured baseline CL to the precision allowed by the field. The software can adjust incidence to reach the target. **Fixed AoA** holds incidence constant and permits lift to change. Check the new baseline after changing incidence, Mach, Reynolds number or temperature.
3. For a first exercise, select **SU2 native FFD**, eight chordwise points and **Camber + thickness**. Inspect the lattice against the airfoil. Set minimum thickness, maximum displacement, initial trust radius and the number of optimization attempts. Start with a few trials to check the workflow. Retain the same target and geometry constraints when comparing methods.
4. Click **Start adjoint optimization**. Check the stage, acceptance, objective, trust radius and time for each attempt. If a direct or adjoint check failed, identify the stage first. Keep the baseline if zero steps were accepted.
5. Under `parametric_optimization/<run folder>/` inspect `optimization_history.csv`, `optimization_summary.json`, `airfoil_comparison.png` and `final_airfoil.dat`. Reimport the accepted DAT and run an independent check with the same model, comparable grid resolution and identical convergence criteria. Start from the accepted incidence and verify matched CL before comparing CD.

| Method | When to use it |
|---|---|
| CST | Adjust the entire profile using a small number of variables |
| D-BCE | Adjust local camber or thickness. Check wall resolution for narrow brushes or insufficient support nodes |
| Hybrid | Combine global and local variables in a single step |
| CST → D-BCE relay | Search globally, then refine with local brushes |
| SU2 native FFD | Inspect and configure the control lattice, chordwise points and margins |

**How do I verify a gain?** In the [V1.0.2 FFD example](V1.0.2.md), NACA0012 was run in Euler flow at Mach 0.75 with 2° initial incidence. The target CL was 0.372204423. The accepted CL of 0.3722051727 missed it by about 0.00000075, within the 0.00002 tolerance. CD dropped from 0.0113959066 to 0.0100474708. Using `100 × (baseline CD − candidate CD) / baseline CD` gives an 11.83% reduction. That archived run used a specific grid and trim settings. Use your own converged baseline and constraints for the exercise.

<a id="history"></a>
## 7　Save projects and manage past cases

![Case history showing operating points, status and time](images/v1.0.5/en/08_history.png)

- **Save project** `Ctrl+S` stores airfoil controls, constraints, workspace, settings and display choices in a `.su2proj` file. Use **Open project** `Ctrl+Shift+O` to restore it. The file references external meshes and case folders. Archive them together and check paths after moving files.
- **Case history** `Ctrl+H` scans immediate subdirectories of the current workspace for `api_result.json`. Filter by folder, label, status or operating point. Use **Label** to distinguish baseline, trial and candidate cases and **Folder** to inspect the files.
- **Preview** or double-click to review a case while keeping current edits. **Restore** needs a `studio.su2proj` snapshot and replaces your edits. Save first. Older cases without a snapshot may still support preview.
- Restoration checks external mesh files and hashes. If a referenced mesh changed, recover the original or start a separate project and reimport it with the correct boundaries. Reopening a project restores inputs and the interface. It does not resume a solver at an arbitrary iteration.

<a id="files"></a>
## 8　Files and troubleshooting

| What to inspect | Files in the case directory |
|---|---|
| Inputs and run status | `case_request.json`, `api_result.json`, `run.cfg` |
| Generated mesh and reuse checks | `mesh.su2`, `mesh_quality.json`, `mesh_manifest.json` |
| Iterations and surface data | `history.csv`, `surface_flow.csv` |
| Flow field, restart and reports | `flow.vtu`, `restart_flow.dat`, `Aerodynamic_Report/` |

Available files depend on the task, output cycle and completion status.

| Symptom | Suggested checks |
|---|---|
| Application fails to start | Extract the entire ZIP and run `.\AutoFoilCLI.exe doctor` in PowerShell from the application directory |
| Run CFD is disabled | Check for an active job and unassigned external markers |
| Residual stalls or diverges | Verify the inputs, grid and model. Reduce CFL as suggested and restart from freestream |
| CL or CD keeps drifting | Extend the iteration limit, then check the mesh and steady-flow assumption if oscillations persist |
| Non-positive drag or odd surface curves | Check the coordinates, wall marker, force direction, trailing edge and grid sensitivity before optimizing |
| Insufficient disk space | Choose a drive with more room. For optimization, move the entire direct-flow case as well |
| No new contour | Check for a complete `flow.vtu` and verify that the chosen field is present |

[Release checks](V1.0.5.md) · [Archived fixed-lift case](V1.0.2.md) · [D-BCE comparison](V1.0.3.md) · [Overview](../README.en.md)

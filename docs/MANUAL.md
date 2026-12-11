# SU2 Airfoil Studio 使用说明书 / User Manual

**V1.0.4 · Windows x64 · Qt 6 / VTK**

本说明书从首次启动讲到翼型导出。应用面向二维翼型的手动设计、C–H 结构网格、SU2 流场求解和离散伴随优化。

This manual covers the workflow from first launch to airfoil export. The application supports manual 2D airfoil design, structured C–H meshing, SU2 flow simulation, and discrete-adjoint optimization.

V1.0.4 的 Qt 便携版与源码版均可使用外部网格直接求解。 / Direct external-mesh solving is available in both the V1.0.4 Qt portable and source builds.

## 1. 启动与工作区 / Launch and workspace

1. 从 [GitHub Releases](https://github.com/Phiphi007/SU2-Airfoil-Studio/releases/tag/v1.0.4) 下载 Windows x64 ZIP，完整解压，再双击 `SU2_Airfoil_Studio_Qt.exe`。保留同目录的 `_internal` 和 `solvers`。便携版已带 Qt、VTK、Gmsh 和 SU2 8.5.0。

   Download the Windows x64 ZIP from GitHub Releases, extract the entire folder, and open `SU2_Airfoil_Studio_Qt.exe`. Keep `_internal` and `solvers` beside the executable. Qt, VTK, Gmsh, and SU2 8.5.0 are included.

2. 在顶部 **工作目录 / Work directory** 选择可写文件夹。程序生成网格、求解和伴随优化的启动检查分别要求至少 0.5、2 和 5 GiB 可用空间。优化输出写在所选直接流算例下面。

   Choose a writable work directory in the toolbar. Startup checks require at least 0.5 GiB for meshing, 2 GiB for a direct solve, and 5 GiB for adjoint optimization. Optimization output goes under the selected direct-flow case.

3. 通过顶栏选择中文或 English，并切换主题。左侧竖向流程栏和上方标签都可以切页。已完成的圆点会亮起。右侧显示当前页设置，底部显示日志与进度。用各页的 **默认 / Defaults** 复位参数。

   Select Chinese or English and a theme in the toolbar. Use either the vertical workflow or the tab strip to navigate. Completed stages light up. The right dock holds page settings, and the bottom dock shows logs and progress. Use **Defaults** on a page to restore its recommended settings.

## 2. 翼型调整 / Airfoil design

![手调 BCE 的翼型与三条控制曲线 / Manual BCE airfoil and three control curves](images/v1.0.1/01_airfoil_design.png)

*界面示意取自较早的 Qt 版。以本说明书中的控件名称为准。 / Interface illustration from an earlier Qt build. Follow the control names in this manual.*

1. 保留启动时的尖后缘 NACA0012，或用 **导入并拟合 DAT / Import DAT** 载入自己的翼型。常用 DAT 排列从后缘经上表面到前缘，再沿下表面回到后缘。

   Keep the default sharp-trailing-edge NACA0012, or use **Import DAT** to load your own airfoil. A common DAT order runs from the trailing edge along the upper surface to the leading edge, then back along the lower surface.

2. 拖动下方三条贝塞尔曲线的控制点。`h(x)` 控制厚度尺度，`α(x)` 主要改变弯度，`β(x)` 调节饱满度。可选 **锁定厚度 / Lock thickness** 或 **锁定弯度 / Lock camber**。微调时选 **精细 0.35× / Fine 0.35×**。拖动后检查上下表面和状态栏，必要时撤销或恢复初始拟合。

   Drag control points on the three Bézier curves. The `h(x)` curve sets thickness scale, `α(x)` mainly controls camber, and `β(x)` adjusts fullness. Select **Lock thickness** or **Lock camber** as needed. Use **Fine 0.35×** for small edits. Check both surfaces and the status after dragging, then undo or restore the fit if needed.

3. 用 **导出手调 DAT / Export manual DAT** 保存坐标。选择 **直接使用手调翼型 / Use edited shape directly** 可保留当前坐标。选择 **D‑BCE 重拟合并继续 / Refit with D-BCE & continue** 可生成重拟合几何。进入网格前查看拟合误差及前后缘形状，尤其是变形较大时。

   Use **Export manual DAT** to save the coordinates. **Use edited shape directly** carries the current geometry forward. **Refit with D-BCE & continue** builds a refitted shape. Check the fit error and both edges before meshing, especially after large edits.

## 3. 网格生成 / Mesh generation

![内嵌 C–H 网格视图 / Embedded C–H mesh view](images/v1.0.1/02_structured_mesh.png)

1. 在 **网格生成 / Mesh Generation** 先用默认值生成。全局加密系数可在 0.05–10.0 之间调整。低于 1 可用于粗网格试跑。需要提高前缘分辨率时，检查每侧点数和前缘尺寸。分别调整上下表面后缘尺寸、尾迹加密、远场距离和流场域缩放。

   Start with the defaults in **Mesh Generation**. Global refinement ranges from 0.05 to 10.0. Values below 1 can be used for a coarse trial. To resolve the leading edge, check points per side and leading-edge size. Adjust the two trailing-edge sizes, wake refinement, farfield distance, and domain scale as needed.

2. RANS 求解还要检查目标 Y+、附面层增长率和厚度。生成后查看节点与单元总量、最小单元角和缩放 Jacobian。切换 **完整流场 / Fit full domain** 与 **翼型近场 / Fit airfoil**。滚轮缩放，中键拖动平移。修改翼型或网格设置后，重新生成到当前状态。

   For RANS, check target Y+, boundary-layer growth, and thickness. After meshing, review node and cell counts, minimum cell angle, and scaled Jacobian. Switch between full-domain and near-airfoil views. Scroll to zoom and middle-drag to pan. Regenerate after changing geometry or mesh settings.

### 使用 Pointwise 导出的网格 / Use a Pointwise export

1. 在 Pointwise 选择 SU2 求解器格式和二维导出。将完整翼型轮廓分配到一个边界标记，例如 `airfoil`。给远场分配一个或多个独立标记。导出 ASCII `.su2`。Qt 支持单区二维三角形、四边形或两者混合网格。

   Select the SU2 solver format and export a 2D ASCII `.su2` file from Pointwise. Assign the complete airfoil loop to one marker, such as `airfoil`. Give the farfield one or more separate markers. Qt accepts single-zone 2D meshes with triangles, quadrilaterals, or both.

2. 在 Qt 中选择 **文件 → 打开 SU2 网格 / File → Open SU2 mesh**。在 **网格生成 / Mesh Generation** 右侧的 **外部 SU2 网格 / External SU2 mesh** 中选择 **翼面标记 / Wing wall marker**，并勾选其余 **远场标记 / Farfield markers**。翼面需为域内的一个闭合轮廓。每个标记都要有明确的边界角色。

   Choose **File → Open SU2 mesh**. In the **External SU2 mesh** panel on **Mesh Generation**, select the **Wing wall marker** and check the remaining **Farfield markers**. The wall must form one closed airfoil loop inside the domain. Assign a role to every marker.

3. **壁面条件 / Wall condition** 默认随求解器选择。Euler 使用滑移壁面，RANS 默认使用绝热无滑移壁面。若需 RANS 等温壁面，选对应选项并输入 K 为单位的壁温。确认状态显示 **外部网格已就绪 / External mesh ready**。

   The default **Wall condition** follows the solver. Euler uses a slip wall. RANS defaults to an adiabatic no-slip wall. For a RANS isothermal wall, select that option and enter the wall temperature in kelvin. Confirm **External mesh ready**.

4. 在 **求解器 / Solver** 检查 **网格来源 / Mesh source** 显示导入的文件名。设置 Mach、攻角、雷诺数、CFL 和迭代上限后，点击 **运行 CFD / Run CFD**。算例目录保留原始网格的逐字节副本 `mesh.su2`，`run.cfg` 记录翼面和远场映射。网格坐标按米解释，弦向沿 x 轴。点击 **切换到生成网格 / Use generated mesh** 可返回内置 C–H 网格工作流。

   In **Solver**, check that **Mesh source** shows the imported filename. Set Mach, AoA, Reynolds number, CFL and the iteration limit, then click **Run CFD**. The case stores a byte-for-byte mesh copy as `mesh.su2` and the boundary assignments in `run.cfg`. Coordinates are interpreted in metres with the chord along x. Choose **Use generated mesh** to return to the built-in C–H workflow.

5. 在 **结果 / Results** 查看 VTU 云图、翼面轮廓和收敛判定。若网格重导出并覆盖了原文件，先重新导入再运行。Qt 的边界面板覆盖单翼型外流场的翼面和远场条件。

   In **Results**, review the VTU contour, airfoil outline, and convergence verdict. If you overwrite the source mesh with a new export, import it again before solving. The Qt boundary panel supports wall and farfield conditions for external flow over one airfoil.

[NACA2412 Pointwise 实算 / Pointwise NACA2412 validation](POINTWISE_VALIDATION.md)

## 4. 求解器与收敛 / Solver and convergence

![实时密度残差、阻力和升力曲线 / Live density residual, drag, and lift](images/v1.0.1/03_solver_monitor.png)

1. 在 **求解器 / Solver** 选择 Euler 或 RANS。RANS 选择 SA 或 SST，并指定雷诺数。输入 Mach、攻角、温度、CFL、迭代上限及密度残差目标。CPU 模式可选自动或手动。随包 SU2 为单线程构建。线程设置需要支持 OpenMP 的 SU2 构建才会生效。

   In **Solver**, choose Euler or RANS. For RANS, select SA or SST and enter Reynolds number. Set Mach, angle of attack, temperature, CFL, iteration limit, and density-residual target. CPU mode can be automatic or manual. The bundled SU2 is a serial build. Thread settings take effect with an OpenMP-enabled SU2 build.

2. 点击 **运行 CFD / Run CFD**。同时观察密度残差、`CL`、`CD` 和底部日志。启用 **实时云图 / Live contour update** 后，结果页会按设置间隔检查新写出的流场。开启云图后仍需等待 SU2 写出可读的 VTU。

   Click **Run CFD** and watch the density residual, `CL`, `CD`, and the log. With **Live contour update** enabled, Results checks for new flow files at the configured interval. The first update requires a readable VTU checkpoint.

3. 用 **暂停 / Pause** 和 **继续 / Resume** 控制运行。**立即结束 / Stop now** 会立即终止任务。**保存周期结束 / Stop after save** 会等待下一次文件写出并完成保存，若处于暂停状态会先恢复。

   Use **Pause** and **Resume** to control the run. **Stop now** terminates it immediately. **Stop after save** waits for the next completed checkpoint and resumes a paused run so it can reach that checkpoint.

4. 查看结果可信度时同时检查最终残差和末段 `CL/CD` 波动。若达到迭代上限但气动力仍在漂移，可增加迭代、检查网格和远场，或调整 CFL 后重算。有工程精度要求时，比较多档网格和适用的参考数据。

   Review both the final residual and late-window `CL/CD` stability. If forces are still drifting at the iteration limit, increase iterations, review the mesh and farfield, or adjust CFL and rerun. For quantitative work, compare several mesh levels and relevant reference data.

## 5. 结果、云图和导出 / Results, contours, and exports

![结果页的马赫数云图 / Mach contour on the Results page](images/v1.0.1/04_flow_contour.png)

- **流场云图 / Flow Contour**。选择 Mach、压力、压力系数等实际可用场变量。选择配色，使用自动色阶或输入最小、最大值，再点击 **应用场变量 / 色阶**。切换近场和全域，并用滚轮及中键定位。可以显示网格边线、翼型轮廓、弦线及攻角标注，按背景调整颜色。信息可放在左上、居中或右上，按需勾选翼型、Mach、攻角、雷诺数和场变量。

  **Flow Contour.** Choose an available field, such as Mach, pressure, or pressure coefficient. Select a color map and use auto range or enter custom limits, then apply the field and range. Switch views and use wheel zoom or middle-drag. Show mesh edges, the airfoil outline, or chord and AoA annotations as needed. Select overlay colors and place the selected case information left, center, or right.

- **报告 / 文件 · Reports / Files**。查看气动报告和算例输出。定量分析读取 `history.csv`、`surface_flow.csv` 或 `flow.vtu`。可通过 **文件 → 打开 VTU 结果** 查看以前保存的流场。用 **截取工作区 / Capture workspace** 保存界面图像。

  **Reports / Files.** Open generated reports and case outputs. Use `history.csv`, `surface_flow.csv`, or `flow.vtu` for quantitative analysis. **File → Open VTU result** opens an existing flow field. Use **Capture workspace** to save a screenshot.

## 6. 伴随优化 / Adjoint optimization

### 选择基准和目标 / Choose a baseline and objective

1. 运行可信的直接流算例，然后在 **伴随优化 / Adjoint Optimization** 确认该目录。使用附带的 SU2 AD 目录，或选择含 `SU2_CFD`、`SU2_CFD_AD`、`SU2_DOT_AD`、`SU2_DEF` 的兼容目录。工况来自求解器页。改攻角、Mach、雷诺数或温度后程序会从自由来流重算基准。

   Run a converged direct-flow case and confirm its directory in **Adjoint Optimization**. Use the bundled SU2 AD folder or select a compatible folder with the four solver tools. The operating point comes from the Solver page. Changing AoA, Mach, Reynolds number, or temperature triggers a new baseline from freestream.

2. **固定攻角 / Fixed AoA** 保持攻角减阻，升力可能变化。**固定升力 / Fixed CL** 通过配平攻角减阻。若想保持原翼型升力，目标 CL 填写已收敛基线的 CL。

   **Fixed AoA** minimizes drag at the specified incidence and allows lift to change. **Fixed CL** trims incidence to minimize drag at the target lift. To preserve the baseline lift, enter the converged baseline CL.

### 选择参数化 / Choose the parameterization

| 方法 / Method | 用途 / Use |
|---|---|
| CST | 全局低维形状搜索。 / Low-dimensional global shape search. |
| D‑BCE | 用紧支撑光滑笔刷局部调整弯度和厚度。 / Local camber and thickness refinement with smooth compact brushes. |
| Hybrid | 同一步组合 CST 与 D‑BCE 基底。 / Combine CST and D‑BCE in one step. |
| CST → D‑BCE | 先做 CST 搜索，再用 D‑BCE 微调。 / Start with CST, then refine with D‑BCE. |
| SU2 native FFD | 用 SU2 原生二维自由形变。切换方法后可预览控制框，调整弦向控制点数和边距。 / Use native SU2 2D free-form deformation. Preview the control lattice and adjust chordwise point count and margins. |

选择弯度、厚度或联合变量。设置最小厚度、位移上限、信赖域初值和候选次数。D‑BCE 使用最大激活笔刷数、最小半宽和最少支撑节点。默认无量纲曲率变化上限为 0.6，以进入 D‑BCE 阶段时的壁面为基准。命令行配置可为独立 D‑BCE 增加 `bce_window`，例如 `[0.30, 0.45]`，以冻结窗外位移。

Choose camber, thickness, or combined variables. Set minimum thickness, displacement limit, initial trust radius, and attempt budget. D‑BCE also uses a brush limit, minimum half-width, and minimum support-node count. Its default dimensionless curvature-change limit is 0.6 relative to the wall at the start of the D‑BCE stage. In the CLI configuration, a standalone D‑BCE study can set `bce_window`, for example `[0.30, 0.45]`, to freeze displacement outside the interval.

### 执行、检查并输出 / Run, inspect, and export

1. 点击 **开始伴随优化 / Start adjoint optimization**。查看每次尝试的阶段、接受状态、目标值、信赖域和用时。程序用正问题和伴随历史检查候选。D‑BCE 会避开重复失败形变。在已有接受步时，可依据局部压力恢复和上一步实算收益，在发起新试算前缩步。

   Click **Start adjoint optimization**. Review the stage, acceptance, objective, trust radius, and time for each attempt. The solver checks direct and adjoint histories. D‑BCE avoids repeated rejected shapes and can shorten a new trial using local pressure recovery and the previous accepted result.

2. 完成后看优化前后翼型叠图、`CL`、`CD` 和约束。若零步接受，继续使用原翼型。接受结果保存在 `parametric_optimization/<运行目录>/final_airfoil.dat`。需要继续网格或 CFD 时，在翼型页重新导入该 DAT。停止优化会结束工作进程及 SU2 子进程。

   Review the before/after overlay, `CL`, `CD`, and constraints. If zero steps are accepted, retain the original airfoil. Accepted geometry is available as `final_airfoil.dat` under the study folder in `parametric_optimization`. Reimport that DAT to continue meshing or CFD. Stopping optimization ends the worker and its SU2 children.

## 7. 第一次完整练习 / First end-to-end exercise

1. **建基准 / Build a baseline.** 选择空工作目录，保留默认 NACA0012。生成网格后，设 Euler、Mach 0.75、初始攻角 2°。网格和迭代数可按收敛曲线调整。求解完成后记录实际 `CL`、`CD`、网格规模和残差。

   Select an empty workspace and keep NACA0012. Generate a mesh, then select Euler, Mach 0.75, and an initial AoA of 2°. Adjust the mesh and iteration limit as needed. Record the converged `CL`, `CD`, mesh size, and residual.

2. **做定升力优化 / Run fixed-lift optimization.** 在伴随页选择直接流算例、原生 FFD 和固定 CL，填写实测基线 CL。用默认 8 个弦向控制点和弯度加厚度模式，先运行少量尝试，查看接受状态。用同一套约束切换到 D‑BCE，可练习笔刷微调。

   Select the direct-flow case, native FFD, and fixed CL. Enter the measured baseline CL. Start with the default eight chordwise points and combined camber/thickness, then inspect the first few attempts. Repeat with D‑BCE under the same constraints to practice brush refinement.

3. **核对结果 / Verify the result.** 保存接受的 DAT 和优化历史。若独立复算，从接受步记录里读取最终攻角。使用相同物理模型、网格分辨率和收敛门槛，确认升力达到同一目标，再比较阻力。真实 FFD 实测与设置见 [V1.0.2 定升力案例](V1.0.2.md)。D‑BCE 的同门槛串行对比见 [V1.0.3 验证记录](V1.0.3.md)。

   Save the accepted DAT and optimization history. For independent confirmation, take the accepted AoA from the study history. Use the same physical model, mesh resolution, and convergence criteria. Confirm matched lift before comparing drag. The linked V1.0.2 and V1.0.3 studies give measured FFD and D‑BCE examples.

## 8. 文件与排查 / Files and troubleshooting

| 文件 / File | 内容 / Contents |
|---|---|
| `processed_airfoil.dat` | 经过处理的翼型坐标 / Processed airfoil coordinates |
| `mesh.su2`, `mesh_quality.json`, `run.cfg` | 网格、质量指标、SU2 配置 / Mesh, quality metrics, and SU2 settings |
| `history.csv`, `surface_flow.csv`, `flow.vtu` | 收敛、壁面与场数据 / Convergence, wall, and flow-field data |
| `Aerodynamic_Report/` | 气动图表 / Aerodynamic plots |
| `optimization_summary.json`, `optimization_history.csv` | 优化验收、每步与总耗时 / Acceptance, iteration and total timing |
| `airfoil_comparison.png`, `final_airfoil.dat` | 叠图及接受方案坐标 / Overlay and accepted geometry |

- **磁盘不足 / Low disk space.** 将工作目录和已有直接流算例迁移到空间充足的磁盘，保留整个算例目录。 / Move the workspace and the complete direct-flow case to a drive with sufficient space.
- **前缘条带或压力曲线振荡 / Leading-edge bands or oscillating pressure.** 查看原始壁面坐标和 VTU，再检查前缘密度、网格质量和 CFD 收敛。 / Inspect raw coordinates and VTU, then check leading-edge resolution, mesh quality, and convergence.
- **基准未收敛或伴随被拒绝 / Baseline or adjoint failed.** 从日志识别阶段，检查残差、连续升阻历史和网格。调整迭代上限、CFL 或几何约束后，再次运行。 / Identify the failing stage in the log. Review residuals, contiguous force history, and grid quality. Adjust the iteration limit, CFL, or geometry constraints as appropriate, then retry.
- **启动失败 / Startup failed.** 重新完整解压，用 PowerShell 执行 `.\AutoFoilCLI.exe doctor` 检查运行时。可查看 `%LOCALAPPDATA%/SU2AutoFoilStudio/` 下的 Qt 启动日志。 / Re-extract the full archive and run `.\AutoFoilCLI.exe doctor` in PowerShell. Check the Qt startup log under `%LOCALAPPDATA%/SU2AutoFoilStudio/`.

## 9. 源码与批处理 / Source and batch use

源码版在 PowerShell 运行 `.\Setup_Windows.bat`，然后运行 `.\Launch_SU2_Airfoil_Qt.bat`。使用 `AutoFoilCLI.exe info` 检查版本和 SU2 路径，`AutoFoilCLI.exe schema` 查看 JSON 请求参数。使用源码中的 `python_api/example.py` 作为批处理示例。伴随命令行可用 `python -m parametric_adjoint.cli --help` 查看 `prepare-case`、`check`、`optimize` 参数。

For a source installation, run `.\Setup_Windows.bat` and then `.\Launch_SU2_Airfoil_Qt.bat` in PowerShell. Use `AutoFoilCLI.exe info` for the version and solver path, and `AutoFoilCLI.exe schema` for JSON request parameters. See `python_api/example.py` in the repository for batch use. Run `python -m parametric_adjoint.cli --help` for the `prepare-case`, `check`, and `optimize` commands.

# 发布说明 / Release Notes

## V1.0.5 · Community

[中文说明书](docs/MANUAL.zh-CN.md) · [English manual](docs/MANUAL.en.md) · [实测记录 / Release checks](docs/V1.0.5.md)

- 双击贝塞尔曲线打开精调窗口。选择 D-BCE 重拟合后，预览、网格和求解沿用确认的翼型。重新编辑控制点会切回手调几何。
- 可按工况预览推荐设置，复用通过核验的网格，并在求解前检查可用磁盘空间。结合残差和升阻力变化查看诊断建议。
- 保存和恢复 `.su2proj` 工程，在历史中查找、标记和重新打开算例。保存工程后仍须保留原始外部网格及算例目录。
- 命令行单独重建报告会写入 `report_result.json`，保留 `api_result.json` 中的原始求解结果和收敛判定。
- 双语说明书包含 16 张界面截图。便携包附带 Qt、VTK、Gmsh 和 SU2，完整解压后运行。

- Double-click a Bézier curve for detailed edits. After accepting a D-BCE refit, preview, meshing and CFD use the same section. Editing control points again returns to the manual shape.
- Review suggested settings for the operating point, reuse verified grids and check free space before solving. Inspect diagnostics based on residual and lift/drag histories.
- Save and restore `.su2proj` files, find and label previous cases, and reopen their results. Keep external meshes and case folders alongside the project.
- Report-only runs now write `report_result.json` and preserve the original solver results and convergence verdict in `api_result.json`.
- The online manuals include 16 screenshots in Chinese and English. Extract the complete Windows package to use the bundled Qt, VTK, Gmsh and SU2 tools.

## V1.0.4

- Qt 支持导入单区二维 `.su2` 网格，在界面中指定翼面和远场标记，并保留原始网格直接运行 SU2。The Qt app imports single-zone 2D `.su2` meshes, assigns wall and farfield markers in the UI, and runs SU2 on an exact copy of the input mesh.
- 壁面支持按求解器自动设置，以及 Euler 滑移、RANS 绝热和 RANS 等温条件。Wall choices include solver defaults, Euler slip, RANS adiabatic, and RANS isothermal conditions.
- 附中英双语说明书和 NACA2412 Pointwise 实测。三组试算均完成，末段密度残差未达到 −8。Includes the bilingual manual and Pointwise NACA2412 results. All three validation runs completed, with final density residuals above −8.

[中英双语说明书 / Bilingual manual](docs/MANUAL.md) · [Pointwise 实测 / Validation](docs/POINTWISE_VALIDATION.md)

## V1.0.3

- Qt/VTK Windows x64 便携版与完整中英双语说明书。Qt/VTK portable build for Windows x64 with a complete Chinese/English manual.
- 附带的 SU2 8.5.0 为单线程构建。Qt 的线程设置适用于支持 OpenMP 的 SU2。The bundled SU2 8.5.0 is a serial build. Qt thread settings apply to an OpenMP-enabled SU2 build.
- D‑BCE 新增曲率感知笔刷选择、重复候选检测、定升力配平斜率更新和基于压力恢复的试算前缩步。D‑BCE adds curvature-aware brush selection, duplicate-trial checks, adaptive fixed-lift trim slopes, and pressure-recovery screening before a trial solve.
- 三个局部窗口的真实 SU2 串行对照。中窗达到补充目标 0.90 个阻力计数时，D‑BCE 用时 403.3 秒，预条件 CST 和 B 样条分别为 591.5 和 649.6 秒，均从公共数据就绪后计时。Serial SU2 tests cover three local windows. At the supplemental middle-window target of 0.90 drag counts, elapsed time after common setup was 403.3 s for D‑BCE, 591.5 s for preconditioned CST, and 649.6 s for preconditioned B-spline.

[使用说明书 / User manual](docs/MANUAL.md) · [验证记录 / Validation](docs/V1.0.3.md)

## V1.0.2 · 2026-12-10

- 基线、候选和定升力配平使用直接流收敛检查。发散的伴随结果在梯度投影前拦截。Baseline, trial, and lift-trim solves pass a direct-flow convergence gate. Diverging adjoints stop before gradient projection.
- 改变工况后从自由来流重算基线。零接受步有单独提示，停止伴随优化会结束 SU2 子进程。Operating-point changes trigger a fresh baseline from freestream. Qt reports zero accepted steps and stops SU2 descendants on cancellation.
- Windows x64 便携版含 Qt/VTK、Gmsh 和 SU2 8.5.0。实跑 NACA0012 定升力原生 FFD，含基线耗时 63.91 秒，减阻 11.83%，绝对升力误差 7.50×10⁻⁷。The Windows x64 package includes Qt/VTK, Gmsh, and SU2 8.5.0. The fixed-lift NACA0012 FFD case reduced drag by 11.83% in 63.91 s including the baseline, with an absolute lift error of 7.50×10⁻⁷.

[中文实测与使用步骤](README.zh-CN.md#v102-伴随优化实测) · [English validation and walkthrough](README.en.md#v102-adjoint-validation)

## V1.0.1

发布日期 / Release date: **2026-11-23**

## 2026-11-26 native FFD update

- 新增第五种伴随参数化：SU2 原生二维 FFD。Qt 页面叠加显示基准/优化翼型和控制框，可调弦向控制点数及包络边距；普通网格先由 `FFD_SETTING` 写入元数据，再由 `SU2_DEF` 的 `FFD_CONTROL_POINT_2D` 真实变形，并沿用 CST/D-BCE 的信赖域与几何约束。Added a fifth adjoint parameterization: native SU2 2-D FFD. The Qt page overlays baseline/optimized airfoils with the FFD lattice and exposes chordwise point count and box margins. Standard meshes are initialized with `FFD_SETTING`, then deformed with `FFD_CONTROL_POINT_2D` in `SU2_DEF`; trust-region and geometry checks remain shared with CST/D-BCE.

## 2026-11-23 Qt-only production update

- 求解器新增直接作用于 SU2 子进程的暂停/继续、立即结束和“保存周期结束”；后者等待下一次 100 步输出周期及流场/重启文件稳定落盘后停止。Solver controls now act on the actual SU2 child process: pause/resume, immediate stop, and stop after the next saved output cycle; the last mode waits for the next 100-iteration write and stable flow/restart files.
- 五个工作页统一为“翼型调整、网格生成、求解器、结果、伴随优化”；网格与云图使用独立 VTK 视图，网格禁用旋转并加入几何/参数版本感知的更新按钮，求解器恢复残差/CD/CL 实时曲线，结果页新增六种色图与黑白标注文字。The five workflow pages are now Airfoil Adjustment, Mesh Generation, Solver, Results and Adjoint Optimization; mesh and contours use separate VTK views, mesh rotation is disabled with a geometry/settings-aware update button, live residual/CD/CL curves return to Solver, and Results adds six color maps plus black/white overlay text.
- Qt 手调 BCE 默认改为解析尖后缘 NACA0012，并以“精确目标 + BCE 增量”方式变形，消除启动/复位时的拟合形状偏差；约束后的实际几何也统一用于显示、导出和下游流程。The Qt manual BCE editor now starts from an analytic sharp-trailing-edge NACA0012 and applies BCE increments to that exact target, eliminating fitted-shape drift at startup/reset; the constrained geometry is consistently used for display, export and downstream workflows.
- Qt 手调 BCE 补齐最新约束交互：自由变形、锁定厚度、锁定弯度、红色控制点、固定预览范围、无效几何拦截，以及直接使用/D-BCE 重拟合双出口。The Qt BCE editor restores the latest constraint workflow: free, lock-thickness and lock-camber modes, red control points, stable view limits, invalid-geometry blocking and separate direct/D-BCE exits.
- 移除旧 Tk 启动/打包入口和 V1/V2 图标；生产入口统一为 `SU2_Airfoil_Studio_Qt.exe`。Removed obsolete Tk launch/package entry points and V1/V2 branding assets; the production entry is now the Qt executable.
- D-BCE 优化笔刷新增最小半宽与 CFD 壁面最少支撑点门槛。Added minimum half-width and CFD support-node gates for D-BCE optimization brushes.
- 新增可复现 NACA0012 固定升力案例：充分收敛基准上 CD 降低 0.603%，CL 误差 1.05×10⁻⁵，优化耗时 544.58 s；同时撤销由未收敛基准造成的 3.078% 初步结论。Added a reproducible fixed-lift NACA0012 case with CD −0.603%, CL error 1.05×10⁻⁵ and 544.58 s optimization time on a converged baseline; the preliminary 3.078% claim from an unconverged baseline is explicitly invalidated.
- 固定升力配平在首步后使用带符号和幅值保护的局部割线斜率，减少变形翼型与基准升力曲线不同导致的慢收敛。Fixed-lift trim now uses a sign- and magnitude-bounded local secant slope after the first correction, reducing slow convergence when the deformed lift curve differs from the baseline.
- README、案例教程和便携版构建说明全部更新为中英双语 Qt/VTK 工作流。Rewrote the README, case tutorial and portable-build guide for the bilingual Qt/VTK workflow.

## 主要修复 / Key fixes

- 大弯度翼型的上下表面按连续壁面拓扑拆分，修复几何图和 Cp 图的假高频震荡。Strongly cambered surfaces are split by continuous wall topology, removing false high-frequency oscillation in geometry and Cp plots.
- 已经闭合的用户/手调尖后缘保持原形，不再二次尾段拟合。Closed imported or manually edited sharp trailing edges are preserved without a second tail reconstruction.
- D-BCE 交接使用重叠紧支撑笔刷和曲率正则，零手调保持机器零误差。D-BCE handoff uses overlapping compact brushes and curvature regularization; zero edits remain exact.
- 网格、云图和翼型显示内嵌于工业深色界面；云图支持自动或自定义色阶。Mesh, contour and geometry views are embedded in the industrial dark UI; contour limits may be automatic or manual.
- 实时日志与实时收敛合并显示；网格生成显示进度，求解支持暂停/继续及两种结束模式。Logs and convergence share one view; meshing reports progress, while solving supports pause/resume and both immediate/checkpoint stop modes.
- 可导入带外部边界标记的 `.su2` 网格。External `.su2` meshes with pre-defined markers can be imported.

## 验证 / Validation

- 关键几何、D-BCE 和报告回归 17/17 通过。Focused geometry, D-BCE and report regressions: 17/17 passed.
- NACA6409 强弯度结构化网格回归通过，实际耗时 274.611 s。Real NACA6409 structured-mesh regression passed in 274.611 s.
- 冻结版 GUI、Gmsh 4.15.2 和 SU2 8.5.0 自检通过。Frozen GUI, Gmsh 4.15.2 and SU2 8.5.0 doctor passed.
- 手调翼型冷启动与暖启动 RANS 代表算例通过所述残差/气动力窗口。Representative cold and warm RANS cases passed the stated residual/force windows.

完整条件和限制见 [`docs/TESTING.md`](docs/TESTING.md)。See [`docs/TESTING.md`](docs/TESTING.md) for conditions and limitations.

## 兼容性 / Compatibility

- Windows 10/11 x64;
- 便携版内置 Python 运行时、Gmsh 与 SU2 8.5.0 OpenMP；the portable build bundles the runtime, Gmsh and SU2;
- 源码模式支持 Python 3.11/3.12，并需要外部 SU2 8.x。Source mode supports Python 3.11/3.12 and requires external SU2 8.x.

## 发布文件 / Release assets

- `SU2_AutoFoil_Optimizer_Studio_Windows_x64_v285.zip` — 139.16 MiB;
- SHA-256: `ac2d0a045bdaf2342b82cacbf93172c481eeed6335f1b831a7f256b712b3a811`;
- 同名 `.sha256` 文件可用于下载后核对。Use the matching `.sha256` file to verify the download.

## 升级提醒 / Upgrade note

必须用新版完整文件夹替换旧版，不能只替换 EXE。旧算例目录可继续读取，但建议用 V1.0.1 重新生成报告以获得正确的强弯度表面拆分。Replace the complete application folder, not only the EXE. Old cases remain readable, but regenerate reports with V1.0.1 to obtain the corrected strong-camber surface split.

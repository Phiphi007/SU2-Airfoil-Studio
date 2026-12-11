<div align="center">

<img src="assets/branding/su2_airfoil_studio_icon_v3.png" alt="SU2 Airfoil Studio" width="96">

# SU2 Airfoil Studio

### 二维翼型设计、结构化网格、SU2 求解与离散伴随优化桌面环境

**[简体中文](README.zh-CN.md) | [English](README.en.md) | [语言主页](README.md)**

[![Release](https://img.shields.io/github/v/release/Phiphi007/SU2-Airfoil-Studio?display_name=tag&style=flat-square&color=007ACC)](https://github.com/Phiphi007/SU2-Airfoil-Studio/releases/latest)
[![Tests](https://img.shields.io/github/actions/workflow/status/Phiphi007/SU2-Airfoil-Studio/tests.yml?branch=main&style=flat-square&label=tests)](https://github.com/Phiphi007/SU2-Airfoil-Studio/actions/workflows/tests.yml)
[![License](https://img.shields.io/badge/License-MIT-555555.svg?style=flat-square)](LICENSE)

</div>

![V1.0.1 云图界面](docs/images/v1.0.1/04_flow_contour.png)

## 下载与启动

[中英双语使用说明书](docs/MANUAL.md) · [下载 PDF](https://github.com/Phiphi007/SU2-Airfoil-Studio/releases/download/v1.0.4/SU2_Airfoil_Studio_User_Manual_V1.0.4.pdf) · [Pointwise 实测](docs/POINTWISE_VALIDATION.md) · [D‑BCE 串行验证](docs/V1.0.3.md)

从 [GitHub Releases](https://github.com/Phiphi007/SU2-Airfoil-Studio/releases/tag/v1.0.4) 下载 `SU2_Airfoil_Studio_V1.0.4_Windows_x64.zip` 和 SHA-256 校验文件。在 PowerShell 中用 `Get-FileHash .\SU2_Airfoil_Studio_V1.0.4_Windows_x64.zip -Algorithm SHA256` 比对哈希，再完整解压并运行 `SU2_Airfoil_Studio_Qt.exe`。

- 支持 Windows 10/11 x64。
- 已包含 SU2 8.5.0 正问题、离散伴随及变形工具和 Gmsh。
- 不需要安装 Python。
- 不要单独复制主 EXE；`_internal`、`solvers`、`assets` 与文档目录均属于运行时。

## 软件简介

SU2 Airfoil Studio 是面向二维翼型设计和气动优化的专业桌面程序。界面采用 PySide6 + VTK 工业深色布局，保留旧 BCE 三条 Bézier 曲线的拖点设计方式，并将几何无跳变地交给 D-BCE、CST、混合或 CST→D-BCE 接力优化。网格、求解、日志、收敛曲线和结果云图均内嵌显示，不反复弹出控制台窗口。

核心能力：

- 旧 BCE 三曲线手调、约束模式、撤销与 DAT 导出。
- 网格分辨率约束的紧支撑 D-BCE 局部笔刷。
- CST、D-BCE、混合、接力和 SU2 原生二维 FFD 参数化。
- Pointwise 风格全四边形 C-H 结构化网格。
- SU2 正问题、实时残差/CL/CD 和两种安全结束模式。
- 可配置 VTK 云图、压力分布、气动报告和离散伴随优化。

## 界面一览

| 翼型调整 | C-H 结构化网格 |
|---|---|
| ![BCE 翼型调整](docs/images/v1.0.1/01_airfoil_design.png) | ![C-H 网格](docs/images/v1.0.1/02_structured_mesh.png) |
| **实时求解监视** | **结果与云图** |
| ![残差与气动力](docs/images/v1.0.1/03_solver_monitor.png) | ![VTK 云图](docs/images/v1.0.1/04_flow_contour.png) |

> 求解器截图用于展示实时监视能力；其中的跨声速试算没有满足本项目的收敛判据，不能作为验证数据。

## V1.0.2 伴随优化实测

Windows 便携版使用 SU2 8.5.0 运行 NACA0012 定升力算例，采用 Euler 模型、Mach 0.75、基线攻角 2° 和 5,846 个四边形网格。SU2 原生二维 FFD 接受了一步。

| 指标 | 基线 | 接受的 FFD 候选 |
|---|---:|---:|
| CD | 0.0113959066 | 0.0100474708（**−11.83%**） |
| CL | 0.3722045985 | 0.3722051727 |
| 目标 CL 与容差 | 0.372204423 | 绝对误差 7.50×10⁻⁷，小于 2×10⁻⁵ |
| 含基线重算的墙钟耗时 | — | **63.91 秒** |

压力测试中，Mach 1.6 的 RANS 伴随发散后在梯度投影前被拦截。另一个候选满足升力容差和信赖域条件，因 10 次迭代的配平正问题未收敛而被拒绝。将基线攻角改为 2.1° 后，程序从自由来流重算至密度对数残差目标 −8。Qt 会明确提示零接受步，停止运行中的优化后没有残留 SU2 子进程。49 项相关测试和 20 个子测试通过。表中减阻幅度对应本次 Euler 工况和网格。

操作见[伴随优化](#7-伴随优化)和 [V1.0.2 使用说明](docs/V1.0.2.md)。

## 早期 D-BCE 端到端实测

2026-11-23 使用 SU2 8.5.0 完成 NACA0012 固定升力流程：基准继续求解 2400 步至气动力窗口稳定，然后计算局部极曲线、DRAG/LIFT 离散伴随、DOT、四变量 D-BCE、SU2_DEF 和三次攻角配平。工况为 Mach 0.15、Re=3×10⁶，目标 `CL=0.21585257`。

| 指标 | 基线 | 优化后 | 变化 |
|---|---:|---:|---:|
| CD | 0.02112409 | 0.02099670 | **−0.6031%** |
| CL | 0.21585257 | 0.21584208 | −0.00486% |
| 绝对 CL 误差 | — | 1.0485×10⁻⁵ | 通过 |
| CL/CD | 10.21831 | 10.27981 | **+0.6018%** |
| 密度残差 log10 | −6.7034 | −7.7034 | 更低 |
| 优化时间（校准后） | — | **544.58 s** | 实测 |
| 全流程 | — | **856.04 s** | 实测 |

![实测性能对比](examples/case_studies/naca0012_dbce_fixed_lift/performance_comparison.png)

完整配置、SU2 历史、优化前后 DAT、复现脚本以及“未收敛基准曾造成虚假 3.078% 降阻”的审计见[操作案例](examples/case_studies/naca0012_dbce_fixed_lift/CASE_STUDY.md)。该结果只证明当前工况约 0.60% 的同升力改进，不代表 D-BCE 在所有任务中优于 CST。

## 使用流程

### 1. 工作目录与翼型

启动后先选择工作目录。可以使用内置 NACA 翼型、导入 Selig 顺序 `.dat`，或使用已有 `.su2` 网格作为求解输入。生成文件写入当前算例目录，源 DAT 不会被覆盖。

### 2. 旧 BCE 手调

默认从解析尖后缘 NACA0012 开始，保留 `h(x)`、`α(x)`、`β(x)` 三条 Bézier 曲线的红色控制点。BCE 只施加相对于拟合基线的增量，因此启动和复位严格保持目标翼型。支持自由变形、锁定厚度、锁定弯度、拖动灵敏度、撤销、恢复、固定预览范围和无效几何拦截。结果可以直接进入网格，也可经 D-BCE 重拟合后继续。

### 3. D-BCE 交接与局部笔刷

手调翼型作为精确下游基准，紧支撑笔刷只定义后续优化方向，不替换手调曲线。字典要求最小笔刷半宽和最少 CFD 壁面支撑节点，避免连续函数离散后出现折线或高频波浪。

### 4. 网格生成

设置每侧采样点、全局加密、前后缘尺寸、Y+、附面层增长率和流场域缩放。网格视图固定为二维，只允许缩放和平移。翼型或网格参数改变时，更新按钮会高亮提示重新生成。生成后应检查前缘分辨率、第一层高度、增长率、块接口、最小 Jacobian 和最大纵横比。

在 Qt 中使用「文件 → 打开 SU2 网格」导入 Pointwise/Gmsh 外部网格，再选择翼面和远场标记即可直接求解。详见[中英双语说明书](docs/MANUAL.md)。

### 5. 求解器

输入 Mach、Reynolds、攻角、湍流模型、CFL、迭代数和残差目标。求解器页面同时显示日志、密度残差、CD 和 CL。

- **暂停/继续**：直接挂起或恢复 SU2 子进程。
- **立即结束**：马上终止，保留此前已经写入的文件。
- **保存周期结束**：等待下一输出周期，并确认流场/重启文件稳定写入后结束。

软件不会仅凭进程正常退出宣布收敛；必须检查最终残差和末段气动力窗口。

### 6. 结果与云图

结果页可显示 Mach、Pressure、Cp、Temperature、Y+ 等场量，支持 Jet、Turbo、Viridis、Plasma、Coolwarm 和灰度配色，以及自动/自定义色阶。可以打开弦线和攻角标注，选择信息框位置及黑白文字。

### 7. 伴随优化

1. 在「求解器」设置工况并运行直接流求解。保留含 `mesh.su2`、`run.cfg` 和流场重启文件的算例目录。
2. 在「伴随优化」选择该算例，再选 CST、D-BCE、混合、CST→D-BCE 接力或「SU2 原生 FFD」。按上述定升力案例操作时，填写目标 CL `0.372204423`，使用 8×2 FFD 控制框。设置几何约束后开始优化。
3. 查看日志和每次尝试的结果。软件会重新求解基线，Mach、攻角、雷诺数或温度改变时从自由来流启动。正问题达到上限但未收敛时，在「求解器」提高迭代次数后重试。
4. 接受候选后，在本轮目录查看 `airfoil_comparison.png` 和 `final_airfoil.dat`。FFD 还能在 Qt 页面查看翼型和控制框叠加图。若所有候选被拒绝，程序保留基线并提示零接受步。「停止」会结束优化工作进程及 SU2 子进程。

## BCE 与 D-BCE 数学

### 原始 BCE

对任意 `q∈{h,α,β}`，控制函数为 Bézier 曲线：

$$
q(t)=\sum_{i=0}^{n}\binom{n}{i}(1-t)^{n-i}t^i q_i.
$$

最终翼型由局部椭圆族的上下包络形成：

$$
y_u(x)=\sup_{X}\,y_+(x;X),
\qquad
y_l(x)=\inf_{X}\,y_-(x;X).
$$

旧 BCE 对人工设计直观，但三角函数耦合、接近 `D=0` 的敏感放大以及包络控制椭圆切换会恶化高维 Jacobian 条件，因此主要保留为交互式设计器。

### D-BCE

对中心 `c` 和半宽 `w`，令 `s=(x-c)/w`：

$$
\phi_{c,w}(x)=
\begin{cases}
\exp\!\left(1-\dfrac{1}{1-s^2}\right), & |s|<1,\\
0, & |s|\ge1.
\end{cases}
$$

它是严格局部的 $C^\infty$ 笔刷。弯度列 `[φ;φ]` 与厚度列 `[φ;−φ]` 天然解耦。候选列经过支撑点门槛、尺度归一化、QR 正交化和信赖域控制。完整推导见[数学说明](docs/MATHEMATICS.md)。

## 源码运行与测试

```powershell
.\Setup_Windows.bat
.\Launch_SU2_Airfoil_Qt.bat
```

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest tests/test_qt_frontend.py -v
```

## 工程边界

- 一次优化成功不能替代网格无关性研究。
- 固定攻角减阻不等于固定升力减阻。
- 平滑显示不能修复欠分辨几何或 CFD 误差。

## 许可证

本项目采用 [MIT License](LICENSE)。打包组件遵循各自许可证，详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

---

**[English](README.en.md) | [返回语言主页](README.md)**

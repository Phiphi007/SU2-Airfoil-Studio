<div align="center">

# SU2 Airfoil Studio Community · V1.0.5

**二维翼型设计、SU2 求解与离散伴随优化**

[English](README.en.md)　·　[下载 Windows x64 便携版](https://github.com/Phiphi007/SU2-Airfoil-Studio/releases/tag/v1.0.5)　·　[中文使用说明书](docs/MANUAL.zh-CN.md)　·　[本版验证](docs/V1.0.5.md)

</div>

![在结果页查看翼型附近的流场和迎角](docs/images/v1.0.5/zh/04_results.png)

从一条翼型曲线到一组可复查的升阻力结果，整个流程都可以在 Qt 桌面窗口中操作。初次使用可从内置 NACA0012 开始。已有设计时，导入 DAT 调整形状，或直接用 Pointwise 导出的 `.su2` 网格计算。

## 第一次运行

1. 在 [V1.0.5 发行页](https://github.com/Phiphi007/SU2-Airfoil-Studio/releases/tag/v1.0.5) 下载 `SU2_Airfoil_Studio_V1.0.5_Windows_x64.zip` 和同名 `.sha256`。在下载目录中用 PowerShell 核对摘要。

   ```powershell
   Get-FileHash .\SU2_Airfoil_Studio_V1.0.5_Windows_x64.zip -Algorithm SHA256
   ```

2. 在 Windows 10/11 x64 完整解压并运行 `SU2_Airfoil_Studio_Qt.exe`。便携版包含 Qt、VTK、Gmsh 和 SU2 工具，保留 `_internal` 和 `solvers` 目录。
3. 在上方选择可写的工作目录。在**求解器**设置 RANS、SA、Mach 0.15、攻角 2°、雷诺数 3,000,000，点击左侧**推荐配置**。审阅建议后应用，再按 `F5` 生成网格。
4. 查看前缘和尾迹的网格过渡。按 `F6` 运行 CFD，对照残差、CL 和 CD 曲线查看结果可信度。试算结束后用 `Ctrl+H` 打开历史算例，给基准结果加上标记。

[完整练习与排查](docs/MANUAL.zh-CN.md) · [外部网格导入实测](docs/POINTWISE_VALIDATION.md)

## 这一版可以怎样用

| 调整翼型 | 双击放大控制曲线 |
|:---:|:---:|
| ![翼型与三条控制曲线](docs/images/v1.0.5/zh/01_airfoil.png) | ![弯度精调](docs/images/v1.0.5/zh/06_detail.png) |

**局部精调。** 双击厚度、弯度或饱满度图，选择控制点拖动或输入数值。用虚线对照编辑前形状。可直接使用手调翼型、导出 DAT，或检查 D-BCE 重拟合的误差后再送入后续流程。

| 推荐配置 | 网格检查 |
|:---:|:---:|
| ![推荐设置对照](docs/images/v1.0.5/zh/07_recommend.png) | ![内嵌二维 C-H 结构化网格](docs/images/v1.0.5/zh/02_mesh.png) |

**从工况选网格。** 推荐配置会列出拟调整的参数。内置 C-H 网格支持调整前后缘尺寸、首层目标 Y+、增长率和远场范围。输入与文件校验匹配时可复用网格。导入外部网格时，指定翼面、远场和壁面条件即可使用原网格求解。

| 实时收敛 | 历史算例 |
|:---:|:---:|
| ![残差与升阻监视](docs/images/v1.0.5/zh/03_solver.png) | ![搜索和恢复既往算例](docs/images/v1.0.5/zh/08_history.png) |

**复查结果。** 用**求解诊断**检查残差停滞、升阻力漂移或网格问题。切换云图场变量，固定色阶后比较不同工况。`Ctrl+S` 保存 `.su2proj`，`Ctrl+Shift+O` 打开工程。分享时保留算例目录和原始外部网格。

## 选一种形状优化方法

![SU2 原生 FFD 控制框与翼型](docs/images/v1.0.5/zh/05_adjoint.png)

| 目的 | 在伴随优化页选择 |
|---|---|
| 用少量变量调整整体形状 | CST |
| 细调局部弯度或厚度 | D-BCE |
| 在同一步组合整体和局部变量 | Hybrid |
| 先整体搜索，再局部微调 | CST → D-BCE relay |
| 检查控制框并用 SU2 原生自由变形 | SU2 native FFD |

选择已收敛的直接流场算例。需要保持原翼型升力时，选择 **Fixed CL**，将目标填为本算例的基准 CL。检查接受步数、实际升力偏差和几何约束。若没有候选通过，请保留基准。固定攻角下的阻力下降也可能伴随升力下降。

## BCE 与 D-BCE 的关系

手调 BCE 用三条 Bézier 曲线控制厚度尺度、弯度和饱满度。每个中心 X 定义一个局部椭圆，其上下弧分别记为 y₊ 和 y₋。取上下包络得到翼型。

```math
q(t)=\sum_{i=0}^n \binom{n}{i}(1-t)^{n-i}t^i q_i,\qquad q\in\{h,\alpha,\beta\}.
```

```math
y_u(x)=\sup_X y_+(x;X),\qquad y_l(x)=\inf_X y_-(x;X).
```

包络的控制椭圆会随形状改变，局部导数也可能跳变。D-BCE 用平滑笔刷描述位移。令中心为 ξ，半宽为 w，归一化距离为 `s = (x − ξ) / w`。在 `|s| ≥ 1` 处位移为零，支撑区内使用

```math
\phi(x)=\exp\left(1-\frac{1}{1-s^2}\right) \quad (|s| < 1).
```

上下表面同向移动可调弯度，反向移动可调半厚度。笔刷越窄，对翼面离散点数的要求越高。详见[数学说明](docs/MATHEMATICS.md)。

## V1.0.2 伴随优化实测

这组历史算例演示如何核对同升力减阻。使用 NACA0012、Euler、Mach 0.75、初始攻角 2° 和 5,846 个四边形，原生 FFD 接受一步。

| 指标 | 基准 | 通过验收的候选 |
|---|---:|---:|
| CL | 0.3722045985 | 0.3722051727 |
| CD | 0.0113959066 | 0.0100474708 |

目标 CL 为 0.372204423，允许偏差 0.00002。这次 CD 降低 11.83%，含基准重算的耗时为 63.91 秒。Euler 忽略黏性摩擦，结果取决于工况、网格和求解设置。本例仅用于解释验收步骤。当前版本的实测见 [V1.0.5 验证](docs/V1.0.5.md)。

[历史 FFD 配置](docs/V1.0.2.md) · [D-BCE 串行对照](docs/V1.0.3.md) · [NACA0012 定升力操作案例](examples/case_studies/naca0012_dbce_fixed_lift/CASE_STUDY.md)

## 从源码运行与测试

便携版用户可跳过本节。在源码根目录使用 Python 3.11 或 3.12，将 SU2 可执行文件目录加入 PATH 后运行以下命令。第二组命令用于本地回归测试。

```powershell
.\Setup_Windows.bat
.\Launch_SU2_Airfoil_Qt.bat
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest tests/test_qt_frontend.py tests/test_project_tools.py -q
```

[MIT 许可证](LICENSE)　·　[第三方组件](THIRD_PARTY_NOTICES.md)　·　[返回主页](README.md)

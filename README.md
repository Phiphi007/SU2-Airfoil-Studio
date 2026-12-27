<div align="center">

<img src="assets/branding/su2_airfoil_studio_icon_v3.png" width="92" alt="SU2 Airfoil Studio">

# SU2 Airfoil Studio Community

**V1.0.5**　·　Windows x64　·　Qt 6 + VTK　·　SU2 8.5.0

### [简体中文](README.zh-CN.md)　/　[English](README.en.md)

[下载便携版 · Download ZIP](https://github.com/Phiphi007/SU2-Airfoil-Studio/releases/download/v1.0.5/SU2_Airfoil_Studio_V1.0.5_Windows_x64.zip)　·　[使用说明书](docs/MANUAL.zh-CN.md)　·　[User manual](docs/MANUAL.en.md)　·　[发行说明 · Release notes](RELEASE_NOTES.md)

</div>

[![V1.0.5 · 流场云图与迎角标注 / Flow field with chord and angle of attack](docs/images/v1.0.5/en/04_results.png)](docs/V1.0.5.md)

在一个桌面窗口中调整二维翼型、检查结构化网格、运行 SU2 并比较优化前后的升阻力。也可以直接导入 Pointwise 导出的 `.su2` 网格。

Edit a 2D airfoil, inspect a structured mesh, run SU2 and compare lift and drag before and after optimization in one desktop window. You can also start from a Pointwise `.su2` export.

| 贝塞尔精调 · Bézier detail | 网格检查 · Mesh inspection |
|:---:|:---:|
| [![曲线精调](docs/images/v1.0.5/zh/06_detail.png)](docs/MANUAL.zh-CN.md) | [![2D mesh](docs/images/v1.0.5/en/02_mesh.png)](docs/MANUAL.en.md) |
| **收敛监视 · Solver monitor** | **伴随优化 · Adjoint optimization** |
| [![残差与升阻力](docs/images/v1.0.5/zh/03_solver.png)](README.zh-CN.md) | [![FFD lattice and airfoil](docs/images/v1.0.5/en/05_adjoint.png)](README.en.md) |

**首次运行**　完整解压 Windows ZIP，双击 `SU2_Airfoil_Studio_Qt.exe`，选择可写的工作目录。无需安装 Python。

**First run**　Extract the whole Windows ZIP, open `SU2_Airfoil_Studio_Qt.exe` and choose a writable workspace. Python is bundled.

[本版验证 · V1.0.5 checks](docs/V1.0.5.md)　·　[Pointwise](docs/POINTWISE_VALIDATION.md)　·　[BCE 数学原理 · Mathematics](docs/MATHEMATICS.md)　·　[License](LICENSE)　·　[Third-party notices](THIRD_PARTY_NOTICES.md)

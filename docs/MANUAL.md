# SU2 Airfoil Studio Community · V1.0.5

## [简体中文说明书](MANUAL.zh-CN.md)　/　[English manual](MANUAL.en.md)

从 NACA0012 开始，练习手调、推荐配置、网格检查、直接求解、收敛诊断和定升力优化。若已有 Pointwise 网格，可直接前往[导入外部网格](MANUAL.zh-CN.md#external)。

Start with NACA0012 and follow the illustrated walkthrough from shape editing to a fixed-lift comparison. Already have a Pointwise grid? Jump to [Import an external mesh](MANUAL.en.md#external).

[双语 PDF · Bilingual PDF](https://github.com/Phiphi007/SU2-Airfoil-Studio/releases/download/v1.0.5/SU2_Airfoil_Studio_User_Manual_V1.0.5.pdf)　·　[Word](https://github.com/Phiphi007/SU2-Airfoil-Studio/releases/download/v1.0.5/SU2_Airfoil_Studio_User_Manual_V1.0.5.docx)　·　[本版验证 · Release checks](V1.0.5.md)

![放大编辑弯度曲线 / Camber detail](images/v1.0.5/zh/06_detail.png)

## 源码与批处理 / Source and batch use

源码版在 PowerShell 运行 `.\Setup_Windows.bat`，然后运行 `.\Launch_SU2_Airfoil_Qt.bat`。使用 `AutoFoilCLI.exe info` 检查版本和 SU2 路径，`AutoFoilCLI.exe schema` 查看 JSON 请求参数。使用源码中的 `python_api/example.py` 作为批处理示例。伴随命令行可用 `python -m parametric_adjoint.cli --help` 查看 `prepare-case`、`check`、`optimize` 参数。

For a source installation, run `.\Setup_Windows.bat` and then `.\Launch_SU2_Airfoil_Qt.bat` in PowerShell. Use `AutoFoilCLI.exe info` for the version and solver path, and `AutoFoilCLI.exe schema` for JSON request parameters. See `python_api/example.py` in the repository for batch use. Run `python -m parametric_adjoint.cli --help` for the `prepare-case`, `check`, and `optimize` commands.

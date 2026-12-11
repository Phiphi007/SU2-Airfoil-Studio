# Pointwise 网格验证 / Pointwise mesh validation

使用 Travis Carrigan 发布的 NACA2412 C 型网格，原仓库同时提供 Pointwise 工程和 SU2 导出文件。网格有 27,500 个节点、27,200 个四边形单元，翼面 `airfoil` 有 100 条边，远场 `farfield` 有 500 条边。下载后使用原始坐标、连通性和标记。 [原网格与工程](https://github.com/traviscarrigan/SU2-NACA2412-CGrid/tree/bbc12666222100a6892e456112ff8a14df6350a1)

The test uses the NACA2412 C-grid published by Travis Carrigan with its Pointwise project and SU2 export. The file contains 27,500 nodes and 27,200 quadrilaterals, with 100 edges on `airfoil` and 500 on `farfield`. The test uses the original coordinates, connectivity, and marker names. [Source mesh and project](https://github.com/traviscarrigan/SU2-NACA2412-CGrid/tree/bbc12666222100a6892e456112ff8a14df6350a1)

`naca2412.su2` SHA‑256

```text
8d09ff5a40a10d8e74eeea2bdae206a401af7380cd609f3df26779afac3d4044
```

选择 `airfoil` 作为翼面，`farfield` 作为远场。Euler 用 `MARKER_EULER`，RANS/SA 用 `MARKER_HEATFLUX` 并设热通量为零。两者都把翼面设为监控和表面输出标记。SU2 8.5.0 启动后读取算例目录中的 `mesh.su2`。SHA‑256 与原文件一致，Qt 从直接流结果载入 VTU 和同一壁面轮廓。 [操作说明](MANUAL.md)

Assign `airfoil` to the wall and `farfield` to the farfield. Euler uses `MARKER_EULER`, and RANS/SA uses `MARKER_HEATFLUX` at zero wall heat flux. Both use the wall for force monitoring and surface output. SU2 8.5.0 reads the case-local `mesh.su2`. Its SHA‑256 matched the source, and Qt loaded the VTU and the same wall outline. [Instructions](MANUAL.md)

## 试算记录 / Run results

工况为本次 Qt 功能验证所设，原作者旧版配置用于识别标记和网格来源。表中密度残差为 SU2 最后一步的对数 RMS。各组均要求残差 ≤ −8，且最近 200 步的 CL 和 CD 极差分别 ≤ 10⁻⁴ 和 10⁻⁵。

The operating points were chosen for this Qt workflow check. The original case identifies the markers and mesh provenance. Residuals are the final log RMS density residual. Each run required a residual ≤ −8 and a 200-iteration CL and CD range ≤ 10⁻⁴ and ≤ 10⁻⁵, respectively.

| 工况 / Case | Mach | AoA | CFL | 迭代 / Iterations | log RMS ρ | CL | CD | 墙钟秒 / Wall s | 通过 / Pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| RANS/SA 后端 / Backend | 0.15 | 4° | 5 | 3500 | −5.4908 | 0.678661 | 0.0171584 | 262.4 | 否 / No |
| Euler Qt | 0.30 | 2° | 4 | 6200 | −4.4530 | 0.487755 | 0.0022902 | 411.6 | 否 / No |
| Euler Qt 复跑 / Rerun | 0.50 | 2° | 25 | 10000 | −5.4196 | 0.592407 | 0.0016551 | 1090.4 | 否 / No |

Euler 复跑的末段升力和阻力极差分别为 7.66×10⁻⁵ 和 1.87×10⁻⁶，均达标。密度残差仍波动，软件给出的可信度判定未通过。三次试算仅用于验证外部网格接入流程。

The Euler rerun passed both force-window limits, with CL and CD ranges of 7.66×10⁻⁵ and 1.87×10⁻⁶. The density residual continued to fluctuate, and the software withheld a passing result. These three runs verify the external-mesh workflow.

Qt 检查包含中英文边界界面、禁止无效映射提交、外部网格复制、VTU 单元与节点计数，以及切回生成网格。网格与求解流程得到验证。气动量的用途仍取决于收敛、网格敏感性和模型适用性。

The Qt checks cover both languages, blocking invalid assignments, exact mesh staging, VTU cell and node counts, and switching back to built-in meshing. The checks verify the import and solve workflow. Use of the aerodynamic coefficients depends on convergence, grid sensitivity, and model suitability.

[完整数值与收敛判据 / Numerical results and convergence checks](validation/v1.0.4/pointwise_naca2412_results.json)

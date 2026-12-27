"""SU2_AutoFoil 顶层命令行入口：只负责参数解析和模块调度。"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from core_modules.runtime_paths import resource_root, data_root

from core_modules import (
    airfoil_processor,
    mesh_architect,
    mesh_reuse,
    post_analyzer,
    su2_driver,
    su2_mesh_import,
    yplus_calc,
)

PROJECT_ROOT = resource_root()


def _positive_float(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed) or parsed <= 0.0:
        raise argparse.ArgumentTypeError("该参数必须大于 0。")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="从翼型 DAT 自动生成全结构化二维网格、运行 SU2 并输出气动报告。"
    )
    parser.add_argument(
        "airfoil",
        nargs="?",
        default=airfoil_processor.BUILTIN_NACA0012,
        help="Selig 顺序的翼型 .dat 文件；省略时使用内置解析 NACA0012。",
    )
    parser.add_argument(
        "--surface-points", type=int, default=100, help="上下表面共同点数（每侧）。"
    )
    parser.add_argument(
        "--global-refinement",
        type=_positive_float,
        default=1.0,
        help="全局网格加密系数，范围 0.05 到 10.0；小于 1 生成粗网格。",
    )
    parser.add_argument(
        "--leading-edge-size",
        type=_positive_float,
        default=0.0015,
        help="连续前缘控制点目标尺寸/弦长。",
    )
    parser.add_argument(
        "--trailing-upper-size",
        type=_positive_float,
        default=0.0015,
        help="后缘上控制点目标尺寸/弦长。",
    )
    parser.add_argument(
        "--trailing-lower-size",
        type=_positive_float,
        default=0.0015,
        help="后缘下控制点目标尺寸/弦长。",
    )
    parser.add_argument(
        "--wake-refinement",
        type=_positive_float,
        default=2.0,
        help="后缘尾迹块加密系数，范围 1 到 12。",
    )
    parser.add_argument("--mach", type=_positive_float, default=0.15)
    parser.add_argument("--aoa", type=float, default=2.0, help="攻角，单位为度。")
    parser.add_argument("--reynolds", type=_positive_float, default=3.0e6)
    parser.add_argument("--temperature", type=_positive_float, default=288.15, help="自由来流温度 K。")
    parser.add_argument(
        "--velocity",
        type=_positive_float,
        help="来流速度 m/s；省略时由 Mach 和温度计算。",
    )
    parser.add_argument(
        "--nu",
        type=_positive_float,
        help="运动黏度 m^2/s；省略时由 Re=VL/nu 反算。",
    )
    parser.add_argument("--y-plus", type=_positive_float, default=1.0, dest="y_plus")
    parser.add_argument("--iterations", type=int, default=1000)
    parser.add_argument("--threads", type=int, default=1, help="SU2 OpenMP threads (no MPI required).")
    parser.add_argument("--solver", choices=("RANS", "EULER"), default="RANS")
    parser.add_argument("--turbulence", choices=("SA", "SST"), default="SA")
    parser.add_argument("--cfl", type=_positive_float, default=5.0)
    parser.add_argument("--low-mach-sa", action="store_true",
                        help="Low Mach attached-flow RANS/SA preset. Set CFL and iterations explicitly.")
    parser.add_argument("--low-mach-sst", action="store_true",
                        help="Experimental low Mach SST. Requires pressure wake. Use CFL 650.")
    parser.add_argument("--sst-scheme", choices=("baseline", "gg1", "gg2", "gg2_venkat"), default="baseline",
                        help="SST control (least squares, first order) or matched Green-Gauss tests.")
    parser.add_argument("--wake-profile", choices=("original", "spread", "pressure", "euler_te", "euler_balance", "euler_stable"), default="original",
                        help="Generated grids: spread/pressure for RANS, euler_te / euler_balance / euler_stable for subsonic Euler (TE cap 0.0006, kappa 0.8 / 0.9).")
    parser.add_argument("--subsonic-euler", action="store_true",
                        help="Smooth subsonic Euler flow. Generated meshes use inviscid wall spacing.")
    parser.add_argument("--residual-min", type=float, default=-8.0)
    parser.add_argument("--farfield", type=_positive_float, default=20.0, help="远场半径/弦长。")
    parser.add_argument(
        "--domain-scale",
        type=_positive_float,
        default=1.0,
        help="流场域缩放系数，范围 0.25 到 10.0；与远场半径相乘。",
    )
    parser.add_argument("--growth-ratio", type=_positive_float, default=1.15)
    parser.add_argument(
        "--boundary-layer-thickness",
        type=_positive_float,
        default=0.08,
        help="附面层结构块总厚度/弦长，默认 0.08。",
    )
    parser.add_argument(
        "--wall-size",
        type=_positive_float,
        default=0.008,
        help="兼容旧版参数；全结构网格中由全局加密系数接管。",
    )
    parser.add_argument(
        "--farfield-size",
        type=_positive_float,
        default=0.4,
        help="远场目标单元尺寸/弦长。",
    )
    parser.add_argument("--output-dir", default=str(data_root()))
    parser.add_argument("--show-gmsh", action="store_true", help="划分网格后打开 Gmsh GUI。")
    parser.add_argument("--mesh-only", action="store_true", help="生成网格和 run.cfg，但不启动 SU2。")
    parser.add_argument("--post-only", action="store_true", help="只读取已有 CSV 并重新生成报告。")
    parser.add_argument("--skip-report", action="store_true", help="求解后不生成 PNG 报告。")
    parser.add_argument(
        "--language", choices=("zh", "en"), default="zh", help="报告语言：zh 或 en。"
    )
    return parser


def run_pipeline(args: argparse.Namespace, process_control=None) -> Path | None:
    started = time.perf_counter()
    args.timings = {}
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.post_only:
        print("[1/1] 正在从已有 SU2 CSV 生成报告 / Building report from existing SU2 CSV...")
        return post_analyzer.generate_report(output_dir, language=args.language)

    external = getattr(args, "external_mesh", None)
    imported_parameters = {}
    if external:
        args.mesh_info = {"action": "external"}
        print("[1/5] 正在检查外部 SU2 网格 / Validating the external SU2 mesh...")
        mesh = su2_mesh_import.read_mesh(external["path"])
        if external.get("stamp") is not None and tuple(external["stamp"]) != mesh.stamp:
            raise ValueError("导入后网格已更改，请重新导入。 / Mesh changed on disk. Import it again.")
        marker = external["wall_marker"]
        wall_type = external.get("wall_type", "AUTO")
        if wall_type == "AUTO":
            wall_type = "SLIP" if args.solver == "EULER" else "ADIABATIC"
        print("[2/5] 正在验证翼面及外边界映射 / Validating wall and outer boundary mappings...")
        boundary = su2_mesh_import.boundary_config(
            mesh, marker, ",".join(external.get("farfield_markers", [])),
            wall_type=wall_type,
            temperature=external.get("wall_temperature", 300.0), solver=args.solver,
        )
        wall_points, _ = mesh.wall(marker)
        left = float(wall_points[:, 0].min())
        chord = float(wall_points[:, 0].max()) - left
        imported_parameters = {
            "IMPORTED_BOUNDARY_CONFIG": boundary,
            "REFERENCE_AREA": chord,
            "REFERENCE_ORIGIN_X": left + 0.25 * chord,
        }
        print("[3/5] 直接使用导入网格 / Using the imported mesh without remeshing...")
        su2_mesh_import.stage_mesh(mesh, output_dir, marker)
        mesh_path = output_dir / "mesh.su2"
        (output_dir / "case_settings.json").write_text(json.dumps({
            "case_name": mesh.path.stem,
            "mach": args.mach,
            "aoa": args.aoa,
            "reynolds": args.reynolds,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        mesh_path, chord = _generate_airfoil_mesh(args, output_dir)
    args.timings["mesh_s"] = time.perf_counter() - started
    print(f"      网格 / Mesh: {mesh_path}")

    parameters = {
        "SOLVER": args.solver,
        "TURBULENCE_MODEL": args.turbulence if args.solver == "RANS" else "NONE",
        "TURBULENCE_OPTIONS": (
            "SA_OPTIONS= NEGATIVE, EXPERIMENTAL"
            if args.solver == "RANS" and args.turbulence == "SA"
            else ""
        ),
        "AIRFOIL_BOUNDARY": ("MARKER_HEATFLUX= ( airfoil, 0.0 )" if args.solver == "RANS"
                             else "MARKER_EULER= ( airfoil )"),
        "CFL_NUMBER": args.cfl,
        "RESIDUAL_MIN": args.residual_min,
        "MACH": args.mach,
        "AOA": args.aoa,
        "REYNOLDS": args.reynolds,
        "REYNOLDS_LENGTH": chord,
        "TEMPERATURE": args.temperature,
        "ITERATIONS": args.iterations,
        "MUSCL_TURB": "YES" if args.solver == "RANS" else "NO",
        **imported_parameters,
    }
    if args.low_mach_sa or args.low_mach_sst or args.subsonic_euler:
        label = (f"低速 SST / Low Mach SST · {args.sst_scheme}" if args.low_mach_sst
                 else "低速 SA / Low Mach SA" if args.low_mach_sa else "亚声速欧拉 / Subsonic Euler")
        cycle = "V(2)"
        print(f"{label} · Roe · {cycle} · CFL {args.cfl:g}")
        correction = ("LOW_MACH_CORR= YES\nFREESTREAM_NU_FACTOR= 3.0"
                      if args.low_mach_sa else "ENTROPY_FIX_COEFF= 0.1")
        if args.low_mach_sst:
            correction = "LOW_MACH_CORR= YES"
            # EPS is a Cauchy stopping criterion. Keep the independent force range check.
            limiter = {"gg2": "BARTH_JESPERSEN", "gg2_venkat": "VENKATAKRISHNAN"}.get(args.sst_scheme)
            parameters.update(MUSCL_TURB="YES" if limiter else "NO",
                              RECONSTRUCTION_GRADIENT="LEAST_SQUARES" if args.sst_scheme == "baseline" else "GREEN_GAUSS",
                              TURB_LIMITER=limiter or "NONE",
                              CAUCHY_EPS=2e-7, TURBULENCE_OPTIONS=(
                f"FREESTREAM_TURBULENCEINTENSITY= 0.0004\n"
                f"FREESTREAM_TURB2LAMVISCRATIO= 0.009"))
        kappa = 0.8 if args.wake_profile in ("pressure", "euler_te") else 0.5
        if args.wake_profile in ("euler_balance", "euler_stable"):
            kappa = 0.8 if args.wake_profile == "euler_stable" else 0.9
            print(f"试验性后缘重分配 / Euler TE redistribution · MUSCL κ = {kappa}")
        elif args.wake_profile == "euler_te":
            print("试验性后缘加密 / Experimental Euler TE cap 0.0006 · MUSCL κ = 0.8")
        elif args.wake_profile != "original":
            print(f"尾迹逐层扩张 / Graded wake · MUSCL κ = {kappa}")
        parameters.update(
            ADDITIONAL_NUMERICS=f"MUSCL_KAPPA_FLOW= {kappa}\n{correction}\nMGLEVEL= 2\nMGCYCLE= V_CYCLE",
            SLOPE_LIMITER="NONE", LINEAR_SOLVER_ITER=8, LINEAR_SOLVER_ERROR=0.001,
        )
    run_config = su2_driver.generate_config(
        parameters,
        template_path=PROJECT_ROOT / "config_template.cfg",
        output_dir=output_dir,
    )
    print(f"[4/5] SU2 配置已生成 / SU2 configuration created: {run_config}")
    if args.mesh_only:
        print("      --mesh-only 已启用，跳过求解与报告 / Skipping solver and report.")
        return None

    from core_modules.checkpoints import budget
    budget(output_dir)
    solve_start = time.perf_counter()
    try:
        su2_driver.run_cfd_streaming(
            parameters,
            template_path=PROJECT_ROOT / "config_template.cfg",
            output_dir=output_dir,
            threads=args.threads,
            log_callback=print,
            process_control=process_control,
        )
    finally:
        args.timings["solver_s"] = time.perf_counter() - solve_start
    if args.skip_report:
        print("[5/5] --skip-report 已启用，流程结束 / Report skipped; workflow complete.")
        return None

    print("[5/5] 正在生成 SU2 气动报告 / Generating SU2 aerodynamic report...")
    return post_analyzer.generate_report(output_dir, language=args.language)


def _generate_airfoil_mesh(args: argparse.Namespace, output_dir: Path) -> tuple[Path, float]:
    print("[1/5] 正在清洗翼型并统一为尖后缘 / Cleaning airfoil and enforcing a sharp trailing edge...")
    processed = airfoil_processor.process_airfoil(args.airfoil, surface_point_count=args.surface_points)
    chord = float(processed.x.max() - processed.x.min())
    velocity = args.velocity or args.mach * math.sqrt(1.4 * 287.05 * args.temperature)
    kinematic_viscosity = args.nu or velocity * chord / args.reynolds
    if args.subsonic_euler:
        # A slip wall does not require viscous y+ resolution. This also removes
        # the thin streamwise strips extending all the way to the wake outlet.
        first_height = chord * min(0.00085 / max(1., args.global_refinement),
                                   0.1 * args.boundary_layer_thickness)
        print(f"[2/5] 无黏滑移壁首层 / Inviscid slip-wall spacing {first_height:.5g} m")
    else:
        print("[2/5] 正在计算目标 Y+ 对应的第一层高度 / Computing first-layer height for target Y+...")
        wall = yplus_calc.estimate_wall_spacing(velocity, chord, kinematic_viscosity, args.y_plus)
        first_height = wall.first_layer_height
        print(f"      Re={wall.reynolds_number:.6g}, Cf={wall.skin_friction_coefficient:.4e}, "
              f"delta_y={first_height:.4e} m")
    settings = dict(
        farfield_chords=args.farfield, domain_scale=args.domain_scale,
        boundary_layer_thickness_pct=args.boundary_layer_thickness, growth_ratio=args.growth_ratio,
        wall_size_pct=args.wall_size, farfield_size_pct=args.farfield_size,
        global_refinement=args.global_refinement, leading_edge_size_pct=args.leading_edge_size,
        trailing_upper_size_pct=args.trailing_upper_size, trailing_lower_size_pct=args.trailing_lower_size,
        wake_refinement=args.wake_refinement,
    )
    # Keep old manifests valid in original mode. The two new profiles share
    # identical geometry, so changing reconstruction alone does not remesh.
    if args.wake_profile in ("euler_te", "euler_balance", "euler_stable"):
        # Trade streamwise wake cells for surface resolution only when tightening
        # the TE. Scale continuously for an already refined input (no abrupt switch).
        if args.wake_profile in ("euler_balance", "euler_stable"):
            ratio = min(args.trailing_upper_size, args.trailing_lower_size) / 0.0006
            fraction = min(1., max(0., (ratio - 1.) / 1.5))
            settings["wake_refinement"] = max(1., args.wake_refinement * (1. - .30 * fraction))
            print(f"尾迹加密系数 / Effective wake refinement: {settings['wake_refinement']:.5g}")
        # Use effective sizes in the mesh fingerprint. Never coarsen a finer user setting.
        for key in ("trailing_upper_size_pct", "trailing_lower_size_pct"):
            settings[key] = min(settings[key], 0.0006)
    elif args.wake_profile != "original":
        settings["spread_wake"] = True
    key = mesh_reuse.fingerprint(processed.x, processed.y, first_height, settings)
    previous = getattr(args, "reuse_mesh_from", None)
    reason = "not_requested"
    if previous and not args.mesh_only and not args.show_gmsh:
        reason = mesh_reuse.try_reuse(Path(previous), output_dir, key)
    args.mesh_info = {"action": "reused" if reason == "verified" else "generated",
                      "reason": reason, "inputs": key, "first_height": first_height}
    if reason == "verified":
        print("[3/5] 复用已校验网格 / Verified mesh reused")
        return output_dir / "mesh.su2", chord
    print(f"[3/5] 正在生成多块 C-H 四边形网格 / Generating multi-block C-H mesh ({reason})...")
    path = mesh_architect.generate_mesh(
        processed.x, processed.y, first_height,
        output_dir=output_dir, show_gui=args.show_gmsh, **settings,
    )
    mesh_reuse.record_mesh(output_dir, key)
    return path, chord


def supports_low_mach_sa(solver, turbulence, mach, aoa) -> bool:
    # Conservative applicability range for the unlimited reconstruction.
    return solver == "RANS" and turbulence == "SA" and 0.10 <= mach <= 0.20 and abs(aoa) <= 6.5


def supports_low_mach_sst(solver, turbulence, mach, aoa) -> bool:
    return solver == "RANS" and turbulence == "SST" and 0.10 <= mach <= 0.20 and abs(aoa) <= 6.5


def supports_subsonic_euler(solver, mach, aoa) -> bool:
    return solver == "EULER" and 0.1 <= mach <= 0.55 and abs(aoa) <= 4.


def validate_args(args: argparse.Namespace) -> None:
    def error(message: str) -> None:
        raise ValueError(message)
    if args.threads < 1:
        error("--threads must be at least 1.")
    if args.sst_scheme != "baseline" and not args.low_mach_sst:
        error("SST reconstruction experiments require the low Mach SST preset.")
    if args.low_mach_sst and (args.wake_profile != "pressure" or
                              not supports_low_mach_sst(args.solver, args.turbulence, args.mach, args.aoa)):
        error("Low Mach SST requires RANS/SST, pressure wake, Mach 0.10–0.20 and |AoA| ≤ 6.5°.")
    if args.wake_profile in ("euler_te", "euler_balance", "euler_stable"):
        if not args.subsonic_euler or getattr(args, "external_mesh", None):
            error("euler_te / euler_balance / euler_stable requires the subsonic Euler preset and a generated C-H mesh.")
    elif args.wake_profile != "original" and (not (args.low_mach_sa or args.low_mach_sst) or getattr(args, "external_mesh", None)):
        error("Wake profiles require low Mach SA or SST and a generated C-H grid.")
    if args.low_mach_sa and not supports_low_mach_sa(args.solver, args.turbulence, args.mach, args.aoa):
        error("Low Mach SA requires RANS/SA, Mach 0.10–0.20 and |AoA| ≤ 6.5°.")
    if args.subsonic_euler and not supports_subsonic_euler(args.solver, args.mach, args.aoa):
        error("Subsonic Euler requires EULER, Mach 0.10–0.55 and |AoA| ≤ 4°.")
    if not math.isfinite(args.aoa) or not math.isfinite(args.residual_min):
        error("aoa and residual_min must be finite.")
    if args.iterations <= 0:
        error("--iterations 必须大于 0。")
    if args.surface_points < 8:
        error("--surface-points 不能小于 8。")
    if not (
        mesh_architect.GLOBAL_REFINEMENT_MIN
        <= args.global_refinement
        <= mesh_architect.GLOBAL_REFINEMENT_MAX
    ):
        error(
            f"--global-refinement 必须处于 {mesh_architect.GLOBAL_REFINEMENT_MIN} "
            f"到 {mesh_architect.GLOBAL_REFINEMENT_MAX}。"
        )
    if not (
        mesh_architect.DOMAIN_SCALE_MIN
        <= args.domain_scale
        <= mesh_architect.DOMAIN_SCALE_MAX
    ):
        error(
            f"--domain-scale 必须处于 {mesh_architect.DOMAIN_SCALE_MIN} "
            f"到 {mesh_architect.DOMAIN_SCALE_MAX}。"
        )
    if args.farfield * args.domain_scale < 5.0:
        error("--farfield 与 --domain-scale 的乘积不能小于 5。")
    control_sizes = (
        args.leading_edge_size,
        args.trailing_upper_size,
        args.trailing_lower_size,
    )
    if any(size > 0.05 for size in control_sizes):
        error("前缘、后缘上和后缘下尺寸都必须处于 0 到 0.05。")
    if not (
        mesh_architect.WAKE_REFINEMENT_MIN
        <= args.wake_refinement
        <= mesh_architect.WAKE_REFINEMENT_MAX
    ):
        error("--wake-refinement 必须处于 1 到 12。")
    if args.mesh_only and args.post_only:
        error("--mesh-only 与 --post-only 不能同时使用。")
    if args.boundary_layer_thickness > 0.5:
        error("--boundary-layer-thickness 必须处于 (0, 0.5]。")


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        validate_args(args)
    except ValueError as exc:
        parser.error(str(exc))
    try:
        report = run_pipeline(args)
    except (FileNotFoundError, ValueError, KeyError, RuntimeError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1
    if report:
        print(f"流程完成，报告已保存: {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

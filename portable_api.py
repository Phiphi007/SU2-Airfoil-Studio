"""Versioned JSON-over-stdio API. Progress goes to stderr; stdout is one JSON object."""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import csv
from datetime import datetime
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import uuid
from zipfile import BadZipFile

from core_modules.runtime_paths import APP_VERSION, application_root, data_root, resource_root
from core_modules.history_monitor import assess_convergence, assess_result_reliability, wall_resolution

API_VERSION = 1
VERSION = APP_VERSION
RESERVED = {"help", "airfoil", "output_dir", "mesh_only", "post_only", "show_gmsh"}


class RequestError(ValueError):
    pass


def parameter_actions() -> dict:
    from main_pipeline import build_parser
    return {a.dest: a for a in build_parser()._actions if a.dest not in RESERVED}


def schema() -> dict:
    return {key: {"default": action.default,
                  "type": ("boolean" if isinstance(action.default, bool) else
                           "integer" if action.type is int else
                           "number" if action.type else "string"),
                  "choices": action.choices, "description": action.help}
            for key, action in parameter_actions().items()}


def parse_request(request: dict):
    from main_pipeline import build_parser, validate_args
    if not isinstance(request, dict):
        raise RequestError("Request must be a JSON object.")
    unknown = set(request) - {"api_version", "mode", "airfoil", "output_dir", "parameters", "external_mesh",
                              "reuse_mesh_from"}
    if unknown:
        raise RequestError(f"Unknown request fields: {sorted(unknown)}")
    version = request.get("api_version", API_VERSION)
    if type(version) is not int or version != API_VERSION:
        raise RequestError("Only api_version=1 is supported.")
    mode = request.get("mode", "mesh")
    if mode not in ("mesh", "solve", "report"):
        raise RequestError("mode must be mesh, solve or report.")
    external = request.get("external_mesh")
    previous = request.get("reuse_mesh_from")
    if previous is not None and (external is not None or mode != "solve"
                                 or not isinstance(previous, str) or not previous.strip()):
        raise RequestError("reuse_mesh_from requires a generated-mesh solve and a case directory.")
    if external is not None:
        if mode not in ("mesh", "solve") or "airfoil" in request:
            raise RequestError("Use external_mesh by itself as the mesh or solve input.")
        if not isinstance(external, dict):
            raise RequestError("external_mesh must be an object.")
        if external.keys() - {"path", "stamp", "wall_marker", "farfield_markers", "wall_type",
                              "wall_temperature"}:
            raise RequestError("Unknown external_mesh fields.")
        for field in ("path", "wall_marker"):
            if not isinstance(external.get(field), str) or not external[field].strip():
                raise RequestError(f"external_mesh.{field} must be a non-empty string.")
        farfield = external.get("farfield_markers", [])
        if not isinstance(farfield, list) or any(not isinstance(tag, str) or not tag for tag in farfield):
            raise RequestError("external_mesh.farfield_markers must be a list of marker names.")
        if external.get("wall_type", "AUTO") not in ("AUTO", "SLIP", "ADIABATIC", "ISOTHERMAL"):
            raise RequestError("Unknown external_mesh.wall_type.")
        temperature = external.get("wall_temperature", 300.0)
        if type(temperature) not in (int, float) or not math.isfinite(temperature) or temperature <= 0:
            raise RequestError("external_mesh.wall_temperature must be a positive number.")
        stamp = external.get("stamp")
        if stamp is not None and (not isinstance(stamp, list) or len(stamp) != 2 or
                                  any(type(part) is not int for part in stamp)):
            raise RequestError("external_mesh.stamp must contain file size and modification time.")
    airfoil = request.get("airfoil", "builtin://naca0012")
    if not isinstance(airfoil, str) or not airfoil.strip():
        raise RequestError("airfoil must be a non-empty file path or builtin://nacaNNNN.")
    if mode != "report" and not airfoil.startswith("builtin://") and not Path(airfoil).is_file():
        raise RequestError(f"Airfoil file not found: {airfoil}")
    output = request.get("output_dir")
    if output is not None and (not isinstance(output, str) or not output.strip()):
        raise RequestError("output_dir must be a non-empty path string.")
    if mode == "report" and output is None:
        raise RequestError("report mode requires an existing output_dir.")
    if output is None:
        name = datetime.now().strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:8]
        output = str(data_root() / "api_cases" / name)
    output_path = Path(output).expanduser().resolve()
    if mode == "report":
        for name in ("history.csv", "surface_flow.csv"):
            if not (output_path / name).is_file():
                raise RequestError(f"report mode requires {output_path / name}")
    elif output_path.exists():
        raise RequestError("output_dir already exists; use a new directory to avoid overwriting results.")
    params = request.get("parameters", {})
    if not isinstance(params, dict):
        raise RequestError("parameters must be a JSON object.")
    actions = parameter_actions()
    unknown = set(params) - actions.keys()
    if unknown:
        raise RequestError(f"Unknown parameters: {sorted(unknown)}")
    args = build_parser().parse_args([])
    for key, value in params.items():
        action = actions[key]
        if isinstance(action.default, bool):
            valid = type(value) is bool
        elif action.type is int:
            valid = type(value) is int
        elif action.type:
            valid = type(value) in (int, float) and math.isfinite(value)
        else:
            valid = isinstance(value, str)
        if not valid:
            raise RequestError(f"Invalid type or non-finite value for parameter {key}.")
        try:
            converted = action.type(str(value)) if action.type else value
        except (ValueError, argparse.ArgumentTypeError) as exc:
            raise RequestError(f"{key}: {exc}") from exc
        if action.choices and converted not in action.choices:
            raise RequestError(f"{key} must be one of {list(action.choices)}.")
        setattr(args, key, converted)
    args.airfoil, args.output_dir = airfoil, str(output_path)
    args.external_mesh = external
    args.reuse_mesh_from = previous
    args.mesh_only, args.post_only = mode == "mesh", mode == "report"
    try:
        validate_args(args)
    except ValueError as exc:
        raise RequestError(str(exc)) from exc
    return args, mode, output_path


def read_last_values(output: Path) -> dict:
    path = output / "history.csv"
    if not path.is_file():
        return {}
    values = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, skipinitialspace=True):
            candidate = {}
            for key, value in row.items():
                if key is None:
                    continue
                try:
                    number = float(value)
                except (ValueError, TypeError):
                    continue
                if math.isfinite(number):
                    candidate[key.strip().strip('"')] = number
            if candidate:
                values = candidate
    return values


def result_files(output: Path) -> dict:
    return {p.relative_to(output).as_posix(): str(p.resolve())
            for p in sorted(output.rglob("*")) if p.is_file() and not p.name.startswith(".")}


def execute(request: dict) -> tuple[dict, int]:
    from time import perf_counter
    started = perf_counter()
    if isinstance(request, dict) and request.get("mode") == "optimize":
        return execute_optimization(request)
    from main_pipeline import run_pipeline
    from core_modules.process_control import ProcessController
    from core_modules.solver_control import SolverControlMonitor
    from core_modules.su2_driver import CalculationCancelled
    args, mode, output = parse_request(request)
    if mode != "report":
        # The exclusive creation also protects simultaneous API calls using the same path.
        try:
            output.mkdir(parents=True, exist_ok=False)
        except FileExistsError as exc:
            raise RequestError("output_dir was created by another request; choose a new directory.") from exc
        # Keep the exact, versioned input next to generated artifacts.  This is
        # required for reproducibility and lets a native GUI reopen the case.
        (output / "case_request.json").write_text(
            json.dumps(request, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    response = {"api_version": API_VERSION, "version": VERSION, "mode": mode,
                "output_dir": str(output), "ok": True, "status": "completed"}
    exit_code = 0
    controller = ProcessController()
    monitor = SolverControlMonitor(output, controller) if mode == "solve" else None
    if monitor:
        monitor.start()
    with (output / "api_run.log").open("a", encoding="utf-8") as log:
        class Progress:
            def write(self, message):
                log.write(message)
                log.flush()
                sys.stderr.write(message)
                sys.stderr.flush()
                return len(message)

            def flush(self):
                log.flush()
                sys.stderr.flush()

        try:
            with redirect_stdout(Progress()):
                report = run_pipeline(args, process_control=controller)
            response["report"] = str(report) if report else None
        except CalculationCancelled:
            response["status"] = (
                "stopped_after_save" if controller.stop_mode == "after_save" else "stopped"
            )
            response["stop_mode"] = controller.stop_mode or "immediate"
        except Exception as exc:
            response.update(ok=False, status="failed", error={"type": type(exc).__name__, "message": str(exc)})
            exit_code = 1
        finally:
            if monitor:
                monitor.close()
    response["mesh"] = getattr(args, "mesh_info", None)
    response["timings"] = {**getattr(args, "timings", {}), "total_s": perf_counter() - started}
    values = read_last_values(output)
    response["last_values"] = values
    if mode == "solve":
        convergence = assess_convergence(output / "history.csv", args.residual_min)
        artifacts = {
            key: (output / name).is_file() and (output / name).stat().st_size > 0
            for key, name in (("history", "history.csv"), ("flow_field", "flow.vtu"),
                              ("surface_data", "surface_flow.csv"), ("restart", "restart_flow.dat"))
        }
        reliability = assess_result_reliability(
            convergence,
            process_ok=bool(response.get("ok")),
            run_status=str(response.get("status", "failed")),
            artifacts=artifacts,
        )
        if (args.subsonic_euler and not args.external_mesh and artifacts["flow_field"]
                and artifacts["surface_data"] and response.get("status") == "completed"):
            try:
                from core_modules.euler_wake import wake_section
                reliability["euler_wake"] = wake_section(output)
            except Exception as exc:
                reliability["warnings"].append(f"Euler wake check unavailable: {exc}")
        if args.solver == "RANS":
            if (not args.external_mesh and response.get("status") == "completed"
                    and artifacts["surface_data"] and {"CL", "CD"} <= values.keys()):
                from core_modules.wall_forces import integrate_wall
                try:
                    split = integrate_wall(output, args.aoa, values)
                except (OSError, ValueError, KeyError, IndexError, EOFError, BadZipFile, TypeError, ArithmeticError) as exc:
                    reliability["warnings"].append(f"Wall force check unavailable: {exc}")
                else:
                    reliability["wall_forces"] = split
                    if not split["within_tolerance"]:
                        reliability["warnings"].append("Wall and history forces differ by over 1e-5.")
            yplus = wall_resolution(output / "surface_flow.csv")
            reliability["wall_y_plus"] = yplus
            if not yplus:
                reliability["warnings"].append("No valid wall Y+ statistics. Check the surface output.")
            elif yplus["maximum"] > 1:
                reliability["warnings"].append(
                    "Some wall samples exceed Y+ = 1. Check wall spacing and drag sensitivity."
                )
        response["convergence"] = convergence
        response["result_quality"] = reliability
        response["residual_target_met"] = convergence["checks"]["residual_target_met"]
        response["convergence_note"] = reliability["scope_note"]
        (output / "convergence.json").write_text(
            json.dumps(
                {"convergence": convergence, "result_quality": reliability},
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            ),
            encoding="utf-8",
        )
    else:
        response["residual_target_met"] = None
        response["convergence_note"] = (
            "No CFD convergence verdict is produced for mesh/report-only tasks."
        )
    response["files"] = result_files(output)
    response["timings"]["total_s"] = perf_counter() - started
    # History and optimization use the original solver verdict. A report-only
    # request (even a failed one) must not replace that case's metadata.
    result_path = output / ("report_result.json" if mode == "report" else "api_result.json")
    response["files"][result_path.name] = str(result_path)
    result_path.write_text(json.dumps(response, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    return response, exit_code


def execute_optimization(request: dict) -> tuple[dict, int]:
    """Run a converged API case through the discrete-adjoint optimizer."""
    from core_modules.su2_driver import _resolve_executable
    from parametric_adjoint.bridge import prepare_case_config
    from parametric_adjoint.config import load_config
    from parametric_adjoint.optimizer import AdjointOptimizer

    allowed = {"api_version", "mode", "case_dir", "output_dir", "method", "steps"}
    unknown = set(request) - allowed
    if unknown:
        raise RequestError(f"Unknown optimization fields: {sorted(unknown)}")
    if request.get("api_version", API_VERSION) != API_VERSION:
        raise RequestError("Only api_version=1 is supported.")

    method = request.get("method", "cst")
    if method not in ("cst", "bce", "hybrid", "relay"):
        raise RequestError("method must be cst, bce, hybrid, or relay.")
    steps = request.get("steps", 3)
    if type(steps) is not int or not 1 <= steps <= 100:
        raise RequestError("steps must be an integer from 1 to 100.")

    case_value = request.get("case_dir")
    output_value = request.get("output_dir")
    if not isinstance(case_value, str) or not case_value.strip():
        raise RequestError("case_dir must be a non-empty path.")
    if not isinstance(output_value, str) or not output_value.strip():
        raise RequestError("output_dir must be a non-empty path.")
    case_dir = Path(case_value).expanduser().resolve()
    output = Path(output_value).expanduser().resolve()
    if output.exists():
        raise RequestError("output_dir already exists; choose a new optimization directory.")

    result_file = case_dir / "api_result.json"
    if not result_file.is_file():
        raise RequestError("Optimization requires a completed API CFD case.")
    baseline = json.loads(result_file.read_text(encoding="utf-8"))
    if baseline.get("mode") != "solve" or baseline.get("ok") is not True:
        raise RequestError("Optimization requires a successful direct CFD case.")
    if (baseline.get("result_quality", {}).get("checks", {}).get("positive_drag") is False
            or float(baseline.get("last_values", {}).get("CD", 1)) <= 0):
        raise RequestError("基准阻力非正，请复核网格和离散格式 / Non-positive baseline CD. Check mesh and numerics.")
    convergence = baseline.get("convergence")
    if isinstance(convergence, dict):
        direct_case_converged = convergence.get("passed") is True
    else:
        # Backward compatibility for cases created before the structured
        # convergence report existed.
        direct_case_converged = baseline.get("residual_target_met") is True
    if not direct_case_converged or baseline.get("result_quality", {}).get("trusted_for_optimization") is False:
        raise RequestError(
            "The direct CFD case has not passed residual and force-stability checks. "
            "Converge it before optimization."
        )

    su2_bin = Path(_resolve_executable("SU2_CFD")).parent
    output.mkdir(parents=True)
    (output / "case_request.json").write_text(
        json.dumps(request, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    response = {
        "api_version": API_VERSION,
        "version": VERSION,
        "mode": "optimize",
        "output_dir": str(output),
        "ok": True,
        "status": "completed",
    }
    try:
        config_file = prepare_case_config(
            case_dir=case_dir,
            su2_bin=su2_bin,
            output_config=output / "optimization_config.json",
            runtime_bin=None,
            mode=method,
            objective_mode="fixed_aoa",
            target_cl=None,
            dcl_dalpha=None,
            dcd_dcl=None,
        )
        config_payload = json.loads(config_file.read_text(encoding="utf-8"))
        config_payload["steps"] = steps
        config_payload["output"] = str(output)
        config_file.write_text(
            json.dumps(config_payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        with (output / "optimization.log").open("w", encoding="utf-8") as log:
            def progress(message: str) -> None:
                line = f"[Progress] {message}\n"
                log.write(line)
                log.flush()
                sys.stderr.write(line)
                sys.stderr.flush()

            response["study"] = AdjointOptimizer(
                load_config(config_file), progress=progress
            ).run()
    except Exception as exc:
        response.update(
            ok=False,
            status="failed",
            error={"type": type(exc).__name__, "message": str(exc)},
        )

    response["files"] = result_files(output)
    result_path = output / "api_result.json"
    response["files"][result_path.name] = str(result_path)
    result_path.write_text(
        json.dumps(response, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8"
    )
    return response, 0 if response["ok"] else 1


def info() -> dict:
    from core_modules.su2_driver import _resolve_executable
    try:
        solver = _resolve_executable("SU2_CFD")
    except FileNotFoundError:
        solver = None
    try:
        from core_modules.mesh_architect import _load_gmsh
        gmsh_version = _load_gmsh().__version__
    except (FileNotFoundError, ImportError, OSError, RuntimeError):
        gmsh_version = None
    adjoint = {}
    if solver:
        solver_dir = Path(solver).parent
        suffix = ".exe" if os.name == "nt" else ""
        adjoint = {
            name: str(solver_dir / f"{name}{suffix}")
            if (solver_dir / f"{name}{suffix}").is_file()
            else None
            for name in ("SU2_CFD_AD", "SU2_DOT_AD", "SU2_DEF")
        }
    return {"api_version": API_VERSION, "version": VERSION, "ok": True,
            "frozen": bool(getattr(sys, "frozen", False)), "platform": sys.platform,
            "application_dir": str(application_root()), "resources_dir": str(resource_root()),
            "default_data_dir": str(data_root()), "su2_executable": solver,
            "gmsh_version": gmsh_version, "adjoint_executables": adjoint,
            "modes": ["mesh", "solve", "report", "optimize"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SU2 AutoFoil JSON API v1; logs on stderr, JSON on stdout.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("info", help="Paths and solver discovery (JSON).")
    sub.add_parser("schema", help="Parameter names, types and defaults (JSON).")
    sub.add_parser("doctor", help="Check the bundled GUI, Gmsh library and SU2 executable (JSON).")
    run = sub.add_parser("run", help="Run a JSON request; --request - reads UTF-8 JSON on stdin.")
    run.add_argument("--request", default="-", help="UTF-8 JSON file or - for stdin.")
    args = parser.parse_args(argv)
    code = 0
    try:
        if args.command == "info":
            result = info()
        elif args.command == "schema":
            result = {"ok": True, "api_version": API_VERSION, "parameters": schema()}
        elif args.command == "doctor":
            result = info()
            with redirect_stdout(sys.stderr):
                import gmsh
                os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
                from PySide6.QtWidgets import QApplication
                from qt_app.main_window import MainWindow
                from qt_app.theme import apply_industrial_theme
                app = QApplication.instance() or QApplication([])
                apply_industrial_theme(app)
                window = MainWindow()
                try:
                    window.show()
                    app.processEvents()
                    if (
                        window.tabs.count() != 5
                        or window.mesh_viewer is window.result_viewer
                        or window.result_display_tabs.indexOf(window.result_viewer) != 0
                        or len(window.solver_monitor.lines) != 3
                    ):
                        raise RuntimeError("Qt workspace initialization failed.")
                finally:
                    window.close()
                    app.processEvents()
            if not result["su2_executable"]:
                raise FileNotFoundError("SU2 executable not found.")
            check = subprocess.run([result["su2_executable"], "--help"], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=20,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if check.returncode:
                raise RuntimeError(f"SU2 dependency check failed: exit {check.returncode}")
            result.update(gui="qt-passed", gmsh=gmsh.__version__, su2=check.stdout.splitlines()[0])
        else:
            payload = sys.stdin.read() if args.request == "-" else Path(args.request).read_text(encoding="utf-8-sig")
            request = json.loads(payload)
            result, code = execute(request)
    except (RequestError, json.JSONDecodeError) as exc:
        result, code = {"ok": False, "api_version": API_VERSION, "error": {"type": "InvalidRequest", "message": str(exc)}}, 2
    except Exception as exc:
        result, code = {"ok": False, "api_version": API_VERSION, "error": {"type": type(exc).__name__, "message": str(exc)}}, 1
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())

"""JSON configuration model with strict, actionable validation."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import math
from pathlib import Path
from typing import Any


def _path(value: str, base: Path) -> Path:
    path = Path(value).expanduser()
    return (base / path).resolve() if not path.is_absolute() else path.resolve()


@dataclass(frozen=True)
class Executables:
    cfd: Path
    cfd_ad: Path
    dot_ad: Path
    deform: Path
    runtime_bin: Path | None = None


@dataclass(frozen=True)
class Case:
    mesh: Path
    restart: Path
    direct_template: Path
    adjoint_template: Path
    marker: str = "airfoil"
    aoa_deg: float = 2.0
    mach: float | None = None
    reynolds: float | None = None
    initial_cl: float | None = None
    initial_cd: float | None = None
    temperature: float | None = None


@dataclass(frozen=True)
class Objective:
    mode: str = "fixed_lift"
    target_cl: float | None = None
    dcl_dalpha: float | None = None
    dcd_dcl: float | None = None


@dataclass(frozen=True)
class Parameterization:
    mode: str = "relay"
    cst_variables: int = 12
    bce_variables: int = 6
    bce_candidates: int = 1200
    bce_min_half_width: float = 0.05
    bce_min_support_points: int = 12
    bce_max_curvature_change: float | None = 0.6
    bce_window: tuple[float, float] | None = None
    endpoint_margin: float = 0.02
    endpoint_taper: bool = True
    shape_mode: str = "camber"
    relay_cst_steps: int = 3
    hybrid_cst_weight: float = 0.65
    hybrid_bce_weight: float = 0.35
    ffd_chordwise_points: int = 8
    ffd_x_margin: float = 0.03
    ffd_y_margin: float = 0.05


@dataclass(frozen=True)
class TrustRegion:
    initial_radius: float = 2.0e-4
    minimum_radius: float = 1.0e-6
    maximum_radius: float = 5.0e-4
    accept_ratio: float = 0.10
    shrink_ratio: float = 0.25
    expand_ratio: float = 0.75
    shrink_factor: float = 0.5
    expand_factor: float = 1.25


@dataclass(frozen=True)
class Constraints:
    max_displacement: float = 0.004
    min_thickness: float = 0.002
    thickness_x_min: float = 0.02
    thickness_x_max: float = 0.98
    aoa_min_deg: float = -10.0
    aoa_max_deg: float = 15.0


@dataclass(frozen=True)
class Solver:
    direct_iterations: int = 6000
    correction_iterations: int = 4000
    adjoint_iterations: int = 800
    adjoint_cfl: float = 50.0
    threads: int = 1
    max_cl_corrections: int = 2
    cl_tolerance: float = 2.0e-5
    direct_residual_target: float = -8.0


@dataclass(frozen=True)
class StudyConfig:
    source: Path
    output: Path
    steps: int
    executables: Executables
    case: Case
    objective: Objective = field(default_factory=Objective)
    parameterization: Parameterization = field(default_factory=Parameterization)
    trust_region: TrustRegion = field(default_factory=TrustRegion)
    constraints: Constraints = field(default_factory=Constraints)
    solver: Solver = field(default_factory=Solver)


def _section(payload: dict[str, Any], name: str) -> dict[str, Any]:
    value = payload.get(name, {})
    if not isinstance(value, dict):
        raise TypeError(f"'{name}' must be a JSON object")
    return value


def load_config(path: str | Path) -> StudyConfig:
    source = Path(path).expanduser().resolve()
    payload = json.loads(source.read_text(encoding="utf-8"))
    base = source.parent
    exe = _section(payload, "executables")
    case = _section(payload, "case")
    required_exe = ("cfd", "cfd_ad", "dot_ad", "deform")
    required_case = ("mesh", "restart", "direct_template", "adjoint_template")
    missing = [f"executables.{key}" for key in required_exe if key not in exe]
    missing += [f"case.{key}" for key in required_case if key not in case]
    if missing:
        raise KeyError("Missing configuration keys: " + ", ".join(missing))

    cfg = StudyConfig(
        source=source,
        output=_path(str(payload.get("output", "runs/default")), base),
        steps=int(payload.get("steps", 5)),
        executables=Executables(
            **{key: _path(str(exe[key]), base) for key in required_exe},
            runtime_bin=_path(str(exe["runtime_bin"]), base) if exe.get("runtime_bin") else None,
        ),
        case=Case(
            mesh=_path(str(case["mesh"]), base),
            restart=_path(str(case["restart"]), base),
            direct_template=_path(str(case["direct_template"]), base),
            adjoint_template=_path(str(case["adjoint_template"]), base),
            marker=str(case.get("marker", "airfoil")),
            aoa_deg=float(case.get("aoa_deg", 2.0)),
            mach=float(case["mach"]) if case.get("mach") is not None else None,
            reynolds=float(case["reynolds"]) if case.get("reynolds") is not None else None,
            initial_cl=float(case["initial_cl"]) if case.get("initial_cl") is not None else None,
            initial_cd=float(case["initial_cd"]) if case.get("initial_cd") is not None else None,
            temperature=float(case["temperature"]) if case.get("temperature") is not None else None,
        ),
        objective=Objective(**_section(payload, "objective")),
        parameterization=Parameterization(**_section(payload, "parameterization")),
        trust_region=TrustRegion(**_section(payload, "trust_region")),
        constraints=Constraints(**_section(payload, "constraints")),
        solver=Solver(**_section(payload, "solver")),
    )
    _validate(cfg)
    return cfg


def _validate(cfg: StudyConfig) -> None:
    if cfg.steps < 1:
        raise ValueError("steps must be >= 1")
    if cfg.parameterization.mode not in {"cst", "bce", "hybrid", "relay", "ffd"}:
        raise ValueError("parameterization.mode must be cst, bce, hybrid, relay, or ffd")
    if cfg.parameterization.shape_mode not in {"camber", "thickness", "both"}:
        raise ValueError("shape_mode must be camber, thickness, or both")
    if not 0.0 < cfg.parameterization.bce_min_half_width < 0.5:
        raise ValueError("bce_min_half_width must lie between 0 and 0.5")
    if cfg.parameterization.bce_min_support_points < 6:
        raise ValueError("bce_min_support_points must be >= 6")
    cap = cfg.parameterization.bce_max_curvature_change
    if cap is not None and (not math.isfinite(cap) or cap <= 0):
        raise ValueError("bce_max_curvature_change must be finite and positive, or null")
    window = cfg.parameterization.bce_window
    if window is not None and (
        cfg.parameterization.mode != "bce" or not isinstance(window, (list, tuple))
        or len(window) != 2 or not 0 <= window[0] < window[1] <= 1
    ):
        raise ValueError("bce_window requires pure D-BCE and two ordered bounds in [0, 1]")
    if not 4 <= cfg.parameterization.ffd_chordwise_points <= 40:
        raise ValueError("ffd_chordwise_points must lie between 4 and 40")
    if not 0.0 <= cfg.parameterization.ffd_x_margin <= 0.5:
        raise ValueError("ffd_x_margin must lie between 0 and 0.5")
    if not 0.005 <= cfg.parameterization.ffd_y_margin <= 0.5:
        raise ValueError("ffd_y_margin must lie between 0.005 and 0.5")
    if cfg.objective.mode not in {"fixed_aoa", "fixed_lift"}:
        raise ValueError("objective.mode must be fixed_aoa or fixed_lift")
    if cfg.objective.mode == "fixed_lift":
        names = ("target_cl", "dcl_dalpha", "dcd_dcl")
        missing = [name for name in names if getattr(cfg.objective, name) is None]
        if missing:
            raise ValueError("fixed_lift requires objective." + ", objective.".join(missing))
        if not math.isfinite(cfg.objective.dcl_dalpha) or cfg.objective.dcl_dalpha == 0:
            raise ValueError("objective.dcl_dalpha must be finite and nonzero")
    if min(cfg.solver.direct_iterations, cfg.solver.correction_iterations,
           cfg.solver.adjoint_iterations, cfg.solver.threads) < 1:
        raise ValueError("Solver iterations and threads must be positive")
    if not math.isfinite(cfg.solver.direct_residual_target) or cfg.solver.direct_residual_target >= 0:
        raise ValueError("solver.direct_residual_target must be finite and negative")
    if not 0 < cfg.trust_region.shrink_factor < 1:
        raise ValueError("trust_region.shrink_factor must lie between 0 and 1")
    if not 0 < cfg.trust_region.minimum_radius <= cfg.trust_region.initial_radius <= cfg.trust_region.maximum_radius:
        raise ValueError("Trust radii must be positive and ordered")
    if cfg.constraints.aoa_min_deg > cfg.constraints.aoa_max_deg:
        raise ValueError("constraints.aoa_min_deg must not exceed aoa_max_deg")
    if not cfg.constraints.aoa_min_deg <= cfg.case.aoa_deg <= cfg.constraints.aoa_max_deg:
        raise ValueError("case.aoa_deg must lie inside the configured AoA bounds")
    for name in ("mach", "reynolds", "temperature"):
        value = getattr(cfg.case, name)
        if value is not None and (not math.isfinite(value) or value <= 0.0):
            raise ValueError(f"case.{name} must be finite and positive")
    for name, file in {
        "case.mesh": cfg.case.mesh,
        "case.restart": cfg.case.restart,
        "case.direct_template": cfg.case.direct_template,
        "case.adjoint_template": cfg.case.adjoint_template,
    }.items():
        if not file.is_file():
            raise FileNotFoundError(f"{name} does not exist: {file}")

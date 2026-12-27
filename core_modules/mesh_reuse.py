"""Reuse only generated geometry. Flow files and boundary definitions are case-specific."""

import hashlib
import json
import shutil
from pathlib import Path

import numpy as np


# Bump when the C-H generator or the interpretation of any input changes.
SCHEMA = "airfoil-ch-1"
FILES = ("mesh.su2", "mesh.msh", "mesh_quality.json", "mesh_preview.npz")
MANIFEST = "mesh_manifest.json"


def fingerprint(x, y, first_height: float, settings: dict) -> str:
    # API inputs such as 100 and 100.0 have the same physical meaning.
    values = {key: float(value) for key, value in settings.items()}
    values.update(schema=SCHEMA, first_height=format(first_height, ".14g"))
    digest = hashlib.sha256(json.dumps(values, sort_keys=True, allow_nan=False).encode())
    digest.update(np.column_stack((x, y)).astype("<f8", copy=False).tobytes())
    return digest.hexdigest()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def record_mesh(output: Path, key: str) -> None:
    hashes = {name: _sha256(output / name) for name in FILES}
    manifest = dict(schema=SCHEMA, inputs=key, sha256=hashes)
    (output / MANIFEST).write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def try_reuse(previous: Path, output: Path, key: str) -> str:
    """Copy independent files into the new case and check the actual bytes copied."""
    try:
        source = previous.resolve(strict=True)
        if source == output or source.parent != output.parent or not source.is_dir():
            return "different_workspace"
        manifest = json.loads((source / MANIFEST).read_text(encoding="utf-8"))
        if (not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA
                or manifest.get("inputs") != key):
            return "inputs_changed"
        hashes = manifest.get("sha256")
        if not isinstance(hashes, dict) or set(hashes) != set(FILES):
            return "invalid_manifest"
        for name in FILES:
            path = source / name
            if not path.is_file() or path.is_symlink() or path.stat().st_size == 0:
                return "missing_file"
        for name in FILES:
            shutil.copyfile(source / name, output / name)
            if _sha256(output / name) != hashes[name]:
                return "hash_mismatch"
        (output / MANIFEST).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    except (OSError, ValueError, RuntimeError):
        return "unavailable"
    return "verified"

"""Manifest and script validation."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema

from backend.config import ShellOpsConfig, load_config
from backend.engine import ManifestValidationError, TmuxEngine, WorkflowManifest, validate_manifest
from backend.layers import load_users

REPO_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = REPO_ROOT / "schemas" / "manifest.v1.json"


def _schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def validate_manifest_file(
    path: Path,
    engine: TmuxEngine,
    *,
    layer_name: str = "",
    layer_root: Path | None = None,
    unix_user: str = "",
    is_core: bool = True,
) -> list[str]:
    errors: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"{path}: invalid JSON: {exc}"]

    try:
        jsonschema.validate(data, _schema())
    except jsonschema.ValidationError as exc:
        errors.append(f"{path}: schema: {exc.message}")

    try:
        loaded = WorkflowManifest.load(
            path,
            layer_name=layer_name,
            layer_root=layer_root or engine.repo_root,
            unix_user=unix_user,
            is_core=is_core,
        )
        validate_manifest(loaded, path)
        script = engine.resolve_script_path(loaded)
    except (ManifestValidationError, ValueError) as exc:
        errors.append(f"{path}: {exc}")
        return errors

    if not script.is_file():
        errors.append(f"{path}: script not found: {script}")
    elif not script.stat().st_mode & 0o111:
        errors.append(f"{path}: script not executable: {script}")

    return errors


def validate_all(
    engine: TmuxEngine,
    *,
    user: str | None = None,
    config: ShellOpsConfig | None = None,
) -> list[str]:
    config = config or load_config(root=REPO_ROOT)
    errors: list[str] = []

    try:
        manifests = engine.list_manifests(refresh=True)
    except ManifestValidationError as exc:
        return [str(exc)]

    if user:
        users = load_users(config.users_dir)
        layer_names = set()
        for entry in users:
            if entry.user == user:
                layer_names.update(layer.name for layer in entry.layers)
        manifests = [m for m in manifests if m.is_core or m.layer_name in layer_names]

    for manifest in manifests:
        if manifest.source_path is None:
            continue
        errors.extend(
            validate_manifest_file(
                manifest.source_path,
                engine,
                layer_name=manifest.layer_name,
                layer_root=manifest.layer_root,
                unix_user=manifest.unix_user,
                is_core=manifest.is_core,
            )
        )

    return errors

"""ShellOps configuration — defaults, env file, and environment overrides."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

DEFAULTS_PATH = Path(__file__).resolve().parents[1] / "config" / "shellops.defaults.yaml"
REPO_ROOT = Path(__file__).resolve().parents[1]


def _parse_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, _, raw = line.partition("=")
        key = key.strip()
        value = raw.strip().strip('"').strip("'")
        values[key] = value
    return values


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _split_origins(value: str | list[str] | None) -> list[str]:
    if value is None:
        return ["*"]
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [part.strip() for part in str(value).split(",") if part.strip()]


@dataclass
class ShellOpsConfig:
    root: Path
    state_dir: Path
    log_dir: Path
    api_host: str
    api_port: int
    users_dir: Path
    cors_origins: list[str] = field(default_factory=lambda: ["*"])
    api_key: str = ""
    manifest_dir: Path | None = None

    @property
    def core_manifest_dir(self) -> Path:
        return self.manifest_dir or (self.root / "backend" / "manifests")

    @property
    def sync_status_path(self) -> Path:
        return self.state_dir / "sync-status.json"


def load_config(
    root: Path | None = None,
    config_path: Path | None = None,
    env_file: Path | None = None,
) -> ShellOpsConfig:
    """Load configuration: defaults YAML → env file → process environment."""
    resolved_root = Path(
        root
        or os.environ.get("SHELLOPS_ROOT")
        or REPO_ROOT
    ).resolve()

    defaults_file = Path(
        config_path
        or os.environ.get("SHELLOPS_CONFIG")
        or (resolved_root / "config" / "shellops.defaults.yaml")
    )
    if not defaults_file.is_file():
        defaults_file = DEFAULTS_PATH

    merged = _load_yaml(defaults_file)

    env_path = Path(
        env_file
        or os.environ.get("SHELLOPS_ENV_FILE")
        or "/etc/shellops/env"
    )
    file_env = _parse_env_file(env_path)
    for key, value in file_env.items():
        os.environ.setdefault(key, value)

    root_value = os.environ.get("SHELLOPS_ROOT", merged.get("root", str(resolved_root)))
    if root_value == ".":
        root_value = str(resolved_root)

    state_dir = Path(
        os.environ.get("SHELLOPS_STATE_DIR", merged.get("state_dir", "/var/lib/shellops"))
    )
    log_dir = Path(os.environ.get("SHELLOPS_LOG_DIR", merged.get("log_dir", "/tmp")))
    users_dir = Path(
        os.environ.get(
            "SHELLOPS_USERS_DIR",
            merged.get("users_dir", "/etc/shellops/users.d"),
        )
    )

    cors_raw = os.environ.get("SHELLOPS_CORS_ORIGINS", merged.get("cors_origins"))
    cors_origins = _split_origins(cors_raw)

    api_key = os.environ.get("SHELLOPS_API_KEY", merged.get("api_key", "") or "")

    return ShellOpsConfig(
        root=Path(root_value).resolve(),
        state_dir=state_dir,
        log_dir=log_dir,
        api_host=os.environ.get("SHELLOPS_API_HOST", merged.get("api_host", "127.0.0.1")),
        api_port=int(os.environ.get("SHELLOPS_API_PORT", merged.get("api_port", 8000))),
        users_dir=users_dir,
        cors_origins=cors_origins,
        api_key=str(api_key).strip(),
    )

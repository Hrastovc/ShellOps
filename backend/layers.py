"""User workflow layer discovery and configuration."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

LAYER_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


class LayerConfigError(ValueError):
    """Raised when user layer configuration is invalid."""


@dataclass(frozen=True)
class LayerDefinition:
    name: str
    repo: str
    ref: str
    path: Path
    local_path: Path | None = None
    user: str = ""
    unix_user: str = ""
    ssh_key_path: Path | None = None
    allowed_repo_hosts: tuple[str, ...] = ()


@dataclass(frozen=True)
class UserDefinition:
    user: str
    unix_user: str
    layers: tuple[LayerDefinition, ...]
    ssh_key_path: Path | None = None
    allowed_repo_hosts: tuple[str, ...] = ()


def _repo_host(repo_url: str) -> str:
    if repo_url.startswith("git@"):
        host_part = repo_url.split(":", 1)[0]
        return host_part.split("@", 1)[-1]
    parsed = urlparse(repo_url)
    return parsed.hostname or ""


def _validate_layer(layer: dict[str, Any], user: UserDefinition, index: int) -> LayerDefinition:
    label = f"layers[{index}]"
    name = str(layer.get("name", "")).strip()
    if not name or not LAYER_NAME_RE.match(name):
        raise LayerConfigError(f"{label}: name must match [a-z0-9][a-z0-9_-]*")

    repo = str(layer.get("repo", "")).strip()
    ref = str(layer.get("ref", "")).strip()
    path_raw = layer.get("path")
    if not path_raw:
        raise LayerConfigError(f"{label}: path is required")
    path = Path(str(path_raw))

    local_path: Path | None = None
    if layer.get("local_path"):
        local_path = Path(str(layer["local_path"]))

    if local_path is None and not repo:
        raise LayerConfigError(f"{label}: repo is required when local_path is not set")
    if local_path is None and not ref:
        raise LayerConfigError(f"{label}: ref is required when local_path is not set")

    allowed = tuple(user.allowed_repo_hosts)
    if repo and allowed:
        host = _repo_host(repo)
        if host not in allowed:
            raise LayerConfigError(
                f"{label}: repo host {host!r} not in allowed_repo_hosts"
            )

    return LayerDefinition(
        name=name,
        repo=repo,
        ref=ref,
        path=path,
        local_path=local_path,
        user=user.user,
        unix_user=user.unix_user,
        ssh_key_path=user.ssh_key_path,
        allowed_repo_hosts=allowed,
    )


def load_user_file(path: Path) -> UserDefinition:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise LayerConfigError(f"{path}: expected YAML mapping")

    user = str(data.get("user", "")).strip()
    unix_user = str(data.get("unix_user", "")).strip()
    if not user:
        raise LayerConfigError(f"{path}: user is required")
    if not unix_user:
        raise LayerConfigError(f"{path}: unix_user is required")

    ssh_key_path = None
    if data.get("ssh_key_path"):
        ssh_key_path = Path(str(data["ssh_key_path"]))

    allowed_hosts = tuple(
        str(item).strip()
        for item in (data.get("allowed_repo_hosts") or [])
        if str(item).strip()
    )

    user_def = UserDefinition(
        user=user,
        unix_user=unix_user,
        layers=(),
        ssh_key_path=ssh_key_path,
        allowed_repo_hosts=allowed_hosts,
    )

    layers_raw = data.get("layers") or []
    if not isinstance(layers_raw, list) or not layers_raw:
        raise LayerConfigError(f"{path}: layers must be a non-empty list")

    layers: list[LayerDefinition] = []
    seen: set[str] = set()
    for index, layer in enumerate(layers_raw):
        if not isinstance(layer, dict):
            raise LayerConfigError(f"{path}: layers[{index}] must be a mapping")
        definition = _validate_layer(layer, user_def, index)
        if definition.name in seen:
            raise LayerConfigError(f"{path}: duplicate layer name {definition.name!r}")
        seen.add(definition.name)
        layers.append(definition)

    return UserDefinition(
        user=user,
        unix_user=unix_user,
        layers=tuple(layers),
        ssh_key_path=ssh_key_path,
        allowed_repo_hosts=allowed_hosts,
    )


def load_users(users_dir: Path) -> list[UserDefinition]:
    if not users_dir.is_dir():
        return []

    users: list[UserDefinition] = []
    for path in sorted(users_dir.glob("*.yaml")):
        users.append(load_user_file(path))
    return users


def resolve_layer_root(layer: LayerDefinition) -> Path:
    if layer.local_path and layer.local_path.is_dir():
        return layer.local_path.resolve()
    return layer.path.resolve()


def list_layer_roots(users_dir: Path) -> list[tuple[LayerDefinition, Path]]:
    roots: list[tuple[LayerDefinition, Path]] = []
    for user in load_users(users_dir):
        for layer in user.layers:
            roots.append((layer, resolve_layer_root(layer)))
    return roots

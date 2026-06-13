"""Git sync for user workflow layers."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any

from backend.config import ShellOpsConfig
from backend.layers import LayerDefinition, UserDefinition, resolve_layer_root

SHA_RE = re.compile(r"^[0-9a-f]{40}$")


def _git_env(layer: LayerDefinition) -> dict[str, str]:
    env = {**os.environ}
    if layer.ssh_key_path and layer.ssh_key_path.is_file():
        env["GIT_SSH_COMMAND"] = (
            f"ssh -i {layer.ssh_key_path} -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"
        )
    return env


def _run_git(args: list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "git failed"
        raise RuntimeError(detail)
    return result.stdout.strip()


def _warn_floating_ref(ref: str) -> None:
    if not SHA_RE.match(ref):
        print(f"warning: ref {ref!r} is not a pinned SHA; prefer full commit SHAs in production")


def sync_layer(layer: LayerDefinition, *, dry_run: bool = False) -> dict[str, Any]:
    effective = resolve_layer_root(layer)
    result: dict[str, Any] = {
        "name": layer.name,
        "path": str(layer.path),
        "effective_root": str(effective),
        "ref": layer.ref,
    }

    if layer.local_path and layer.local_path.is_dir():
        result["local_override"] = True
        result["sha"] = _run_git(["rev-parse", "HEAD"], cwd=effective)
        return result

    if dry_run:
        result["dry_run"] = True
        return result

    _warn_floating_ref(layer.ref)
    env = _git_env(layer)

    if not layer.path.is_dir() or not (layer.path / ".git").is_dir():
        layer.path.parent.mkdir(parents=True, exist_ok=True)
        _run_git(["clone", layer.repo, str(layer.path)], env=env)
    else:
        _run_git(["fetch", "--all", "--prune"], cwd=layer.path, env=env)

    _run_git(["checkout", layer.ref], cwd=layer.path, env=env)
    sha = _run_git(["rev-parse", "HEAD"], cwd=layer.path, env=env)
    result["sha"] = sha
    return result


def sync_user_layers(
    user: UserDefinition,
    *,
    config: ShellOpsConfig,
    dry_run: bool = False,
) -> list[dict[str, Any]]:
    del config  # reserved for future policy hooks
    return [sync_layer(layer, dry_run=dry_run) for layer in user.layers]

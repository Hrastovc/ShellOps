"""ShellOps execution engine — tmux session manager and status log parser."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.config import ShellOpsConfig, load_config
from backend.layers import LayerDefinition, list_layer_roots, load_users

WORKFLOW_ID_RE = re.compile(r"^[a-z0-9_]+$")
NAMESPACE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*/[a-z0-9_]+$")

STAGE_RE = re.compile(r"STAGE:(\d+)/(\d+)")
PROGRESS_RE = re.compile(r"PROGRESS:([\d.]+)")
MESSAGE_RE = re.compile(r"MESSAGE:(.+)")
STARTED_RE = re.compile(r"STARTED:(.+)")
FINISHED_RE = re.compile(r"FINISHED:(SUCCESS|FAILED|CANCELLED)")
ERROR_RE = re.compile(r"ERROR:(.+)")


class ManifestValidationError(ValueError):
    """Raised when a workflow manifest fails schema validation."""


@dataclass
class WorkflowManifest:
    workflow_id: str
    title: str
    category: str
    description: str = ""
    script_path: str = ""
    script_args: list[str] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    log_path: str = ""
    tmux_session: str = ""
    poll_interval_ms: int = 2000
    allow_concurrent: bool = False
    env: dict[str, str] = field(default_factory=dict)
    parameters: list[dict[str, Any]] = field(default_factory=list)
    layer_name: str = ""
    namespace_id: str = ""
    layer_root: Path | None = None
    source_path: Path | None = None
    unix_user: str = ""
    is_core: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WorkflowManifest:
        known = {k for k in cls.__dataclass_fields__}
        payload = {k: data[k] for k in known if k in data}
        return cls(**payload)

    @classmethod
    def load(
        cls,
        path: Path,
        *,
        layer_name: str = "",
        layer_root: Path | None = None,
        unix_user: str = "",
        is_core: bool = True,
    ) -> WorkflowManifest:
        data = json.loads(path.read_text(encoding="utf-8"))
        manifest = cls.from_dict(data)
        manifest.source_path = path
        manifest.layer_name = layer_name
        manifest.layer_root = layer_root if layer_root else None
        manifest.unix_user = unix_user
        manifest.is_core = is_core

        if layer_name:
            manifest.namespace_id = f"{layer_name}/{manifest.workflow_id}"
            safe = manifest.namespace_id.replace("/", "-")
            manifest.tmux_session = f"shellops-{safe}"
            manifest.log_path = f"/tmp/shellops-{safe}.log"
        else:
            manifest.namespace_id = manifest.workflow_id

        validate_manifest(manifest, path)
        return manifest


@dataclass
class JobStatus:
    workflow_id: str
    namespace_id: str
    running: bool
    finished: bool
    success: bool | None
    stage_current: int
    stage_total: int
    stage_name: str
    progress: float
    message: str
    started_at: str | None
    log_tail: list[str] = field(default_factory=list)


def namespace_to_safe_name(namespace_id: str) -> str:
    return namespace_id.replace("/", "-")


def validate_manifest(manifest: WorkflowManifest, source: Path | None = None) -> None:
    """Validate manifest fields against the ShellOps v1 schema."""
    label = str(source or manifest.namespace_id or manifest.workflow_id)

    if not manifest.workflow_id or not WORKFLOW_ID_RE.match(manifest.workflow_id):
        raise ManifestValidationError(f"{label}: workflow_id must match [a-z0-9_]+")

    if manifest.namespace_id and "/" in manifest.namespace_id:
        if not NAMESPACE_ID_RE.match(manifest.namespace_id):
            raise ManifestValidationError(
                f"{label}: namespace_id must match layer/workflow pattern"
            )

    if not manifest.title.strip():
        raise ManifestValidationError(f"{label}: title is required")

    if not manifest.category.strip():
        raise ManifestValidationError(f"{label}: category is required")

    if not manifest.script_path.strip():
        raise ManifestValidationError(f"{label}: script_path is required")

    if ".." in Path(manifest.script_path).parts:
        raise ManifestValidationError(f"{label}: script_path must not contain '..'")

    if not manifest.steps:
        raise ManifestValidationError(f"{label}: steps must contain at least one entry")

    if not manifest.log_path.startswith("/tmp/"):
        raise ManifestValidationError(f"{label}: log_path must be under /tmp/")

    if not manifest.tmux_session.strip():
        raise ManifestValidationError(f"{label}: tmux_session is required")

    if manifest.poll_interval_ms < 100:
        raise ManifestValidationError(f"{label}: poll_interval_ms must be >= 100")


def _path_within_root(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


class TmuxEngine:
    """Manages detached tmux sessions and parses worker status log files."""

    def __init__(
        self,
        config: ShellOpsConfig | None = None,
        repo_root: Path | None = None,
    ):
        self.config = config or load_config(root=repo_root)
        if repo_root:
            self.config.root = Path(repo_root).resolve()
        self.repo_root = self.config.root
        self._manifest_cache: list[WorkflowManifest] | None = None

    def invalidate_cache(self) -> None:
        self._manifest_cache = None

    def _load_core_manifests(self) -> list[WorkflowManifest]:
        manifests: list[WorkflowManifest] = []
        manifest_dir = self.config.core_manifest_dir
        if not manifest_dir.is_dir():
            return manifests
        for path in sorted(manifest_dir.glob("*.json")):
            manifests.append(
                WorkflowManifest.load(
                    path,
                    layer_root=self.repo_root,
                    is_core=True,
                )
            )
        return manifests

    def _load_layer_manifests(self) -> list[WorkflowManifest]:
        manifests: list[WorkflowManifest] = []
        for layer, layer_root in list_layer_roots(self.config.users_dir):
            manifest_dir = layer_root / "manifests"
            if not manifest_dir.is_dir():
                continue
            for path in sorted(manifest_dir.glob("*.json")):
                manifests.append(
                    WorkflowManifest.load(
                        path,
                        layer_name=layer.name,
                        layer_root=layer_root,
                        unix_user=layer.unix_user,
                        is_core=False,
                    )
                )
        return manifests

    def list_manifests(self, *, refresh: bool = False) -> list[WorkflowManifest]:
        if self._manifest_cache is not None and not refresh:
            return list(self._manifest_cache)

        manifests = self._load_core_manifests() + self._load_layer_manifests()
        seen_namespace: dict[str, Path | None] = {}
        seen_layer_bare: dict[tuple[str, str], Path | None] = {}

        for manifest in manifests:
            if manifest.namespace_id in seen_namespace:
                other = seen_namespace[manifest.namespace_id]
                raise ManifestValidationError(
                    f"Duplicate namespace_id {manifest.namespace_id!r}: "
                    f"{manifest.source_path} and {other}"
                )
            seen_namespace[manifest.namespace_id] = manifest.source_path

            if manifest.layer_name:
                key = (manifest.layer_name, manifest.workflow_id)
                if key in seen_layer_bare:
                    other = seen_layer_bare[key]
                    raise ManifestValidationError(
                        f"Duplicate workflow_id {manifest.workflow_id!r} in layer "
                        f"{manifest.layer_name!r}: {manifest.source_path} and {other}"
                    )
                seen_layer_bare[key] = manifest.source_path

        self._manifest_cache = manifests
        return list(manifests)

    def get_manifest(self, workflow_id: str) -> WorkflowManifest | None:
        query = workflow_id.strip()
        manifests = self.list_manifests()

        exact = [m for m in manifests if m.namespace_id == query]
        if len(exact) == 1:
            return exact[0]
        if len(exact) > 1:
            raise ManifestValidationError(f"Ambiguous workflow_id: {query}")

        bare_matches = [m for m in manifests if m.workflow_id == query]
        if len(bare_matches) == 1:
            return bare_matches[0]
        if len(bare_matches) > 1:
            raise ManifestValidationError(
                f"Ambiguous bare workflow_id {query!r}; use namespaced form "
                f"({', '.join(m.namespace_id for m in bare_matches)})"
            )
        return None

    def resolve_script_path(self, manifest: WorkflowManifest) -> Path:
        script = Path(manifest.script_path)
        root = manifest.layer_root or self.repo_root
        resolved = script if script.is_absolute() else (root / script)

        if ".." in script.parts:
            raise ManifestValidationError(
                f"{manifest.namespace_id}: script_path must not contain '..'"
            )

        if manifest.layer_root and not _path_within_root(resolved, manifest.layer_root):
            raise ManifestValidationError(
                f"{manifest.namespace_id}: script_path escapes layer root"
            )

        if manifest.is_core and script.is_absolute() and not _path_within_root(resolved, self.repo_root):
            raise ManifestValidationError(
                f"{manifest.namespace_id}: absolute script_path must stay under repo root"
            )

        return resolved.resolve()

    def is_session_active(self, session_name: str) -> bool:
        result = subprocess.run(
            ["tmux", "has-session", "-t", session_name],
            capture_output=True,
            check=False,
        )
        return result.returncode == 0

    def running_manifests_for_user(self, user: str) -> list[WorkflowManifest]:
        running: list[WorkflowManifest] = []
        user_defs = {u.user: u for u in load_users(self.config.users_dir)}
        user_def = user_defs.get(user)
        if not user_def:
            return running

        layer_names = {layer.name for layer in user_def.layers}
        for manifest in self.list_manifests():
            if manifest.layer_name in layer_names and self.is_session_active(manifest.tmux_session):
                status = self.get_status(manifest)
                if status.running:
                    running.append(manifest)
        return running

    def _build_tmux_command(
        self,
        manifest: WorkflowManifest,
        extra_args: list[str] | None = None,
    ) -> str:
        script_path = self.resolve_script_path(manifest)
        args = list(manifest.script_args)
        if extra_args:
            args.extend(extra_args)

        env_pairs = {**manifest.env}
        env_prefix = " ".join(
            f"{key}={shlex.quote(value)}" for key, value in env_pairs.items()
        )
        if env_prefix:
            env_prefix = f"{env_prefix} "

        script_invocation = " ".join(
            [shlex.quote(str(script_path)), *[shlex.quote(a) for a in args]]
        )
        workdir = manifest.layer_root or self.repo_root

        inner = (
            f"cd {shlex.quote(str(workdir))} && "
            f"{env_prefix}bash {script_invocation}"
        )

        if manifest.unix_user and manifest.unix_user != os.environ.get("USER", ""):
            inner = f"runuser -u {shlex.quote(manifest.unix_user)} -- bash -lc {shlex.quote(inner)}"

        return inner

    def start_workflow(
        self,
        manifest: WorkflowManifest,
        extra_args: list[str] | None = None,
    ) -> None:
        script_path = self.resolve_script_path(manifest)
        if not script_path.is_file():
            raise FileNotFoundError(f"Script not found: {script_path}")
        if not os.access(script_path, os.X_OK):
            raise PermissionError(f"Script is not executable: {script_path}")

        if self.is_session_active(manifest.tmux_session):
            if not manifest.allow_concurrent:
                raise RuntimeError(
                    f"Tmux session already active: {manifest.tmux_session}"
                )
            self.stop_workflow(manifest)

        log_path = Path(manifest.log_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text("", encoding="utf-8")

        command = self._build_tmux_command(manifest, extra_args)
        result = subprocess.run(
            [
                "tmux",
                "new-session",
                "-d",
                "-s",
                manifest.tmux_session,
                command,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip() or "unknown error"
            raise RuntimeError(f"Failed to start tmux session: {detail}")

    def stop_workflow(self, manifest: WorkflowManifest) -> None:
        if self.is_session_active(manifest.tmux_session):
            subprocess.run(
                ["tmux", "kill-session", "-t", manifest.tmux_session],
                capture_output=True,
                check=False,
            )

        log_path = Path(manifest.log_path)
        if log_path.is_file():
            with log_path.open("a", encoding="utf-8") as handle:
                handle.write(
                    f"FINISHED:CANCELLED\n"
                    f"MESSAGE:Stopped by operator at "
                    f"{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n"
                )

    def read_log_lines(self, log_path: Path, tail: int = 20) -> list[str]:
        if not log_path.is_file():
            return []
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        return lines[-tail:]

    def parse_log(self, log_path: Path) -> dict[str, Any]:
        """Scan the log file and return the latest value for each token type."""
        parsed: dict[str, Any] = {
            "stage_current": 0,
            "stage_total": 0,
            "progress": 0.0,
            "message": "",
            "started_at": None,
            "finished": None,
            "error": None,
        }

        if not log_path.is_file():
            return parsed

        for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            if match := STAGE_RE.search(line):
                parsed["stage_current"] = int(match.group(1))
                parsed["stage_total"] = int(match.group(2))
                continue

            if match := PROGRESS_RE.search(line):
                parsed["progress"] = float(match.group(1))
                continue

            if match := MESSAGE_RE.search(line):
                parsed["message"] = match.group(1).strip()
                continue

            if match := STARTED_RE.search(line):
                parsed["started_at"] = match.group(1).strip()
                continue

            if match := FINISHED_RE.search(line):
                parsed["finished"] = match.group(1)
                continue

            if match := ERROR_RE.search(line):
                parsed["error"] = match.group(1).strip()

        return parsed

    def _stage_name(self, manifest: WorkflowManifest, stage_current: int) -> str:
        if stage_current <= 0:
            return ""
        index = stage_current - 1
        if 0 <= index < len(manifest.steps):
            return manifest.steps[index]
        return f"Step {stage_current}"

    def get_status(self, manifest: WorkflowManifest) -> JobStatus:
        log_path = Path(manifest.log_path)
        parsed = self.parse_log(log_path)
        session_alive = self.is_session_active(manifest.tmux_session)

        finished_token = parsed.get("finished")
        finished = finished_token is not None
        running = session_alive and not finished

        success: bool | None = None
        if finished_token == "SUCCESS":
            success = True
        elif finished_token in {"FAILED", "CANCELLED"}:
            success = False

        stage_current = parsed["stage_current"] or 0
        stage_total = parsed["stage_total"] or len(manifest.steps)

        return JobStatus(
            workflow_id=manifest.workflow_id,
            namespace_id=manifest.namespace_id,
            running=running,
            finished=finished,
            success=success,
            stage_current=stage_current,
            stage_total=stage_total,
            stage_name=self._stage_name(manifest, stage_current),
            progress=float(parsed["progress"]),
            message=str(parsed["message"]),
            started_at=parsed["started_at"],
            log_tail=self.read_log_lines(log_path),
        )

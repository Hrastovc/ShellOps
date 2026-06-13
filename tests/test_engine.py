"""Engine unit tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.config import ShellOpsConfig
from backend.engine import TmuxEngine, WorkflowManifest, namespace_to_safe_name

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def engine(tmp_path):
    config = ShellOpsConfig(
        root=ROOT,
        state_dir=tmp_path / "state",
        log_dir=tmp_path,
        api_host="127.0.0.1",
        api_port=8000,
        users_dir=tmp_path / "users.d",
    )
    return TmuxEngine(config=config)


def test_parse_log_reads_latest_tokens(tmp_path, engine):
    log = tmp_path / "job.log"
    log.write_text(
        "STARTED:2026-01-01T00:00:00Z\n"
        "STAGE:1/2\n"
        "PROGRESS:10\n"
        "STAGE:2/2\n"
        "PROGRESS:100\n"
        "MESSAGE:Done\n"
        "FINISHED:SUCCESS\n",
        encoding="utf-8",
    )
    parsed = engine.parse_log(log)
    assert parsed["stage_current"] == 2
    assert parsed["stage_total"] == 2
    assert parsed["progress"] == 100.0
    assert parsed["finished"] == "SUCCESS"


def test_namespace_session_name():
    assert namespace_to_safe_name("alice/my_workflow") == "alice-my_workflow"


def test_core_manifests_exclude_video_upscale(engine):
    ids = {m.namespace_id for m in engine.list_manifests(refresh=True)}
    assert "hello_world" in ids
    assert "video_upscale" not in ids


def test_layer_manifest_namespaces(tmp_path):
    layer_root = tmp_path / "layer"
    (layer_root / "manifests").mkdir(parents=True)
    (layer_root / "scripts").mkdir()
    script = layer_root / "scripts" / "sample.sh"
    script.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
    script.chmod(0o755)

    manifest_path = layer_root / "manifests" / "sample.json"
    manifest_path.write_text(
        """
{
  "workflow_id": "sample",
  "title": "Sample",
  "category": "demo",
  "script_path": "scripts/sample.sh",
  "steps": ["One"],
  "log_path": "/tmp/shellops-sample.log",
  "tmux_session": "shellops-sample",
  "poll_interval_ms": 1000
}
""",
        encoding="utf-8",
    )

    loaded = WorkflowManifest.load(
        manifest_path,
        layer_name="dev",
        layer_root=layer_root,
        unix_user="tester",
        is_core=False,
    )
    assert loaded.namespace_id == "dev/sample"
    assert loaded.tmux_session == "shellops-dev-sample"
    assert loaded.log_path == "/tmp/shellops-dev-sample.log"

"""ShellOps FastAPI application — HTTP layer over TmuxEngine."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.config import load_config
from backend.engine import ManifestValidationError, TmuxEngine

config = load_config()
engine = TmuxEngine(config=config)

app = FastAPI(
    title="ShellOps",
    description="Minimal self-hosted task orchestrator and durable workflow runner",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


def require_api_key(request: Request) -> None:
    if not config.api_key:
        return
    provided = request.headers.get("X-ShellOps-Key") or request.headers.get(
        "Authorization", ""
    ).removeprefix("Bearer ").strip()
    if provided != config.api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


class StartRequest(BaseModel):
    workflow_id: str = Field(..., min_length=1)
    args: list[str] = Field(default_factory=list)


def _manifest_to_api(manifest) -> dict[str, object]:
    page = f"/workflows/run.html?id={manifest.namespace_id}"
    payload: dict[str, object] = {
        "workflow_id": manifest.workflow_id,
        "namespace_id": manifest.namespace_id,
        "title": manifest.title,
        "category": manifest.category,
        "description": manifest.description,
        "steps": manifest.steps,
        "poll_interval_ms": manifest.poll_interval_ms,
        "parameters": manifest.parameters,
        "layer_name": manifest.layer_name or None,
        "is_core": manifest.is_core,
        "page": page,
    }
    return payload


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/workflows", dependencies=[Depends(require_api_key)])
async def list_workflows() -> dict[str, list[dict[str, object]]]:
    try:
        workflows = [_manifest_to_api(m) for m in engine.list_manifests()]
    except ManifestValidationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {"workflows": workflows}


@app.post("/api/start", status_code=202, dependencies=[Depends(require_api_key)])
async def start_workflow(body: StartRequest) -> dict[str, object]:
    try:
        manifest = engine.get_manifest(body.workflow_id)
    except ManifestValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if manifest is None:
        raise HTTPException(status_code=404, detail=f"Unknown workflow: {body.workflow_id}")

    if engine.is_session_active(manifest.tmux_session) and not manifest.allow_concurrent:
        status = engine.get_status(manifest)
        if status.running:
            raise HTTPException(status_code=409, detail="Workflow already running")

    try:
        engine.start_workflow(manifest, body.args or None)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except ManifestValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        message = str(exc)
        if "already active" in message:
            raise HTTPException(status_code=409, detail=message) from exc
        raise HTTPException(status_code=500, detail=message) from exc

    return {
        "workflow_id": manifest.workflow_id,
        "namespace_id": manifest.namespace_id,
        "running": True,
        "tmux_session": manifest.tmux_session,
        "log_path": manifest.log_path,
        "started_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


@app.get("/api/status", dependencies=[Depends(require_api_key)])
async def get_status(
    workflow_id: str = Query(..., min_length=1),
) -> dict[str, object]:
    try:
        manifest = engine.get_manifest(workflow_id)
    except ManifestValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if manifest is None:
        raise HTTPException(status_code=404, detail=f"Unknown workflow: {workflow_id}")

    status = engine.get_status(manifest)
    payload = asdict(status)
    payload["elapsed_seconds"] = None
    return payload


@app.post("/api/stop", dependencies=[Depends(require_api_key)])
async def stop_workflow(
    workflow_id: str = Query(..., min_length=1),
) -> dict[str, object]:
    try:
        manifest = engine.get_manifest(workflow_id)
    except ManifestValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if manifest is None:
        raise HTTPException(status_code=404, detail=f"Unknown workflow: {workflow_id}")

    engine.stop_workflow(manifest)
    return {
        "workflow_id": manifest.workflow_id,
        "namespace_id": manifest.namespace_id,
        "stopped": True,
    }


@app.get("/api/sync/status", dependencies=[Depends(require_api_key)])
async def sync_status(
    user: str | None = Query(default=None),
) -> dict[str, object]:
    path = config.sync_status_path
    if not path.is_file():
        return {"users": {}}

    data = json.loads(path.read_text(encoding="utf-8"))
    if user:
        users = data.get("users", {})
        if user not in users:
            return {"users": {}}
        return {"users": {user: users[user]}}
    return data

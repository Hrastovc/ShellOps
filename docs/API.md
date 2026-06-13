# API Reference

Base URL when served through a reverse proxy: `/api`  
Direct backend (development): `http://127.0.0.1:8000/api`

All responses are JSON unless noted. When `SHELLOPS_API_KEY` is set, send `X-ShellOps-Key` on all routes except health.

## Authentication

| Header | Value |
|--------|-------|
| `X-ShellOps-Key` | API key from `/etc/shellops/env` |
| `Authorization` | `Bearer <api-key>` (alternative) |

---

## `GET /api/health`

Liveness check (no auth required).

**Response 200**

```json
{ "status": "ok" }
```

---

## `GET /api/workflows`

List registered workflow manifests from core and all discovered layers.

**Response 200**

```json
{
  "workflows": [
    {
      "workflow_id": "hello_world",
      "namespace_id": "hello_world",
      "title": "Hello World",
      "category": "demo",
      "description": "…",
      "steps": ["Say hello"],
      "poll_interval_ms": 1000,
      "parameters": [],
      "layer_name": null,
      "is_core": true,
      "page": "/workflows/run.html?id=hello_world"
    },
    {
      "workflow_id": "video_upscale",
      "namespace_id": "you/video_upscale",
      "layer_name": "you",
      "is_core": false,
      "page": "/workflows/run.html?id=you/video_upscale"
    }
  ]
}
```

---

## `POST /api/start`

Start a workflow in a detached tmux session.

**Request body**

```json
{
  "workflow_id": "hello_world",
  "args": ["--dry-run"]
}
```

| Field | Type | Description |
|-------|------|-------------|
| `workflow_id` | string | Namespaced (`you/job`) or bare ID when unique |
| `args` | string[] | Extra CLI args appended after manifest `script_args` |

**Response 202**

```json
{
  "workflow_id": "hello_world",
  "namespace_id": "hello_world",
  "running": true,
  "tmux_session": "shellops-hello_world",
  "log_path": "/tmp/shellops-hello_world.log",
  "started_at": "2026-06-05T18:30:00Z"
}
```

**Errors**

| Code | Condition |
|------|-----------|
| 400 | Ambiguous bare workflow_id |
| 401 | Missing/invalid API key |
| 404 | Unknown workflow |
| 409 | Session already running |
| 500 | Script missing or tmux failure |

---

## `GET /api/status`

Poll workflow progress parsed from the status log.

**Query:** `workflow_id` (namespaced or bare)

**Response 200**

```json
{
  "workflow_id": "hello_world",
  "namespace_id": "hello_world",
  "running": true,
  "finished": false,
  "success": null,
  "stage_current": 1,
  "stage_total": 1,
  "stage_name": "Say hello",
  "progress": 50.0,
  "message": "Hello from ShellOps",
  "started_at": "2026-06-05T18:30:00Z",
  "log_tail": ["STAGE:1/1", "PROGRESS:50.0"],
  "elapsed_seconds": null
}
```

---

## `POST /api/stop`

Kill the tmux session and append `FINISHED:CANCELLED` to the log.

**Query:** `workflow_id`

**Response 200**

```json
{
  "workflow_id": "hello_world",
  "namespace_id": "hello_world",
  "stopped": true
}
```

---

## `GET /api/sync/status`

Return recorded layer sync SHAs from `{SHELLOPS_STATE_DIR}/sync-status.json`.

**Query:** optional `user`

**Response 200**

```json
{
  "users": {
    "alice": {
      "updated_at": "2026-06-05T19:00:00Z",
      "layers": [
        {
          "name": "alice",
          "ref": "main",
          "sha": "abc123…",
          "effective_root": "/var/lib/shellops/users/alice/layers/alice"
        }
      ]
    }
  }
}
```

---

## CORS

Controlled by `SHELLOPS_CORS_ORIGINS`. Preflight `OPTIONS` requests are handled by FastAPI CORSMiddleware.

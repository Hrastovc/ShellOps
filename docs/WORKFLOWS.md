# Workflows Guide

ShellOps workflows combine:

1. **Manifest** — `manifests/{workflow_id}.json` (core or layer repo)
2. **Worker script** — bash worker referenced by `script_path`
3. **UI** — generic [frontend/workflows/run.html](../frontend/workflows/run.html) driven by manifest `parameters[]`

Layer workflows live in **`meta-<user>-shellops`** repos — see [RFC 001](rfc/001-user-workflow-layers.md).

## Manifest schema

Full JSON Schema: [schemas/manifest.v1.json](../schemas/manifest.v1.json)

```json
{
  "$schema": "shellops/manifest/v1",
  "workflow_id": "my_workflow",
  "title": "Human-readable title",
  "category": "demo",
  "description": "Dashboard summary",
  "script_path": "scripts/my_workflow.sh",
  "script_args": [],
  "steps": ["Step one", "Step two"],
  "log_path": "/tmp/shellops-my_workflow.log",
  "tmux_session": "shellops-my_workflow",
  "poll_interval_ms": 2000,
  "allow_concurrent": false,
  "env": {},
  "parameters": [
    {
      "name": "dry_run",
      "type": "boolean",
      "label": "Dry run",
      "default": false
    }
  ]
}
```

### Layer manifests

- `script_path` is relative to the **layer root**
- API exposes `namespace_id` as `{layer_name}/{workflow_id}`
- Tmux/log paths are auto-namespaced when using default naming patterns

### Validation rules

| Field | Required | Constraints |
|-------|----------|-------------|
| `workflow_id` | yes | `[a-z0-9_]+` |
| `title`, `category` | yes | Non-empty |
| `script_path` | yes | No `..`; must resolve inside layer/core root |
| `steps` | yes | At least one entry |
| `log_path` | yes | Must start with `/tmp/` |
| `tmux_session` | yes | Unique per host |
| `parameters[]` | no | Drives generic UI form |

Run `shellops validate` after editing manifests.

## Status log protocol

Workers write append-only lines to the manifest's `log_path`. Source [scripts/lib/log_tokens.sh](../scripts/lib/log_tokens.sh):

```bash
LOG="/tmp/shellops-my_workflow.log"
source scripts/lib/log_tokens.sh
init_log
stage 1 2
progress 50
message "Working…"
finish_ok
```

The engine runs scripts **without tee** — scripts must write tokens themselves (prevents duplicate lines).

### Tokens

| Token | Example | Meaning |
|-------|---------|---------|
| `STARTED` | `STARTED:2026-06-05T18:30:00Z` | ISO 8601 start |
| `STAGE` | `STAGE:2/4` | Current step index |
| `PROGRESS` | `PROGRESS:42.5` | Global 0–100 |
| `MESSAGE` | `MESSAGE:…` | Human status |
| `ERROR` | `ERROR:…` | Failure detail |
| `FINISHED` | `FINISHED:SUCCESS` | Terminal state |

## Authoring checklist

1. Add manifest JSON under `manifests/`
2. Add executable bash worker under `scripts/`
3. `shellops validate`
4. For layer repos: `shellops sync --user YOU`
5. Test via `/workflows/run.html?id=NAMESPACE/workflow_id`

## Core examples

| Workflow | Script |
|----------|--------|
| `hello_world` | [scripts/examples/hello_world.sh](../scripts/examples/hello_world.sh) |
| `disk_report` | [scripts/examples/disk_report.sh](../scripts/examples/disk_report.sh) |
| `folder_hash` | [scripts/examples/folder_hash.sh](../scripts/examples/folder_hash.sh) |

Advanced GPU/media pipelines belong in personal meta repos — see [examples/README.md](../examples/README.md).

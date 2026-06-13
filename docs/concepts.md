# Concepts

## Manifests

Each workflow is a JSON file describing:

- Worker script path (relative to core repo or layer root)
- Human-readable steps (mapped to `STAGE:n/total` tokens)
- Tmux session name and `/tmp/` log path
- Optional `parameters[]` for the generic UI

Schema: [schemas/manifest.v1.json](../schemas/manifest.v1.json)

## Status log protocol

Workers append lines to the manifest log file:

| Token | Example |
|-------|---------|
| `STARTED` | `STARTED:2026-06-05T18:30:00Z` |
| `STAGE` | `STAGE:2/4` |
| `PROGRESS` | `PROGRESS:42.5` |
| `MESSAGE` | `MESSAGE:Processing…` |
| `ERROR` | `ERROR:details` |
| `FINISHED` | `FINISHED:SUCCESS` |

Use [scripts/lib/log_tokens.sh](../scripts/lib/log_tokens.sh) in workers. The engine does **not** tee script output into the log (avoids duplicate lines).

## Layers and namespacing

| Core | User layer |
|------|------------|
| `backend/manifests/*.json` | `{layer}/manifests/*.json` |
| ID: `hello_world` | ID: `you/my_workflow` |
| Scripts under `SHELLOPS_ROOT` | Scripts under layer root |

Host registry: `/etc/shellops/users.d/*.yaml` — see [RFC 001](rfc/001-user-workflow-layers.md).

## Sync vs local override

- **Production:** `shellops sync` clones/updates pinned refs into `path`
- **Development:** set `local_path` in user yaml → discovery uses dev clone, sync skips git

## Execution model

1. API validates manifest and script path (no traversal outside layer root)
2. Engine clears log file and starts detached tmux session
3. UI polls `/api/status` which parses the log file tail
4. Operator can `shellops attach` or `shellops logs`

Jobs run as `unix_user` from the user yaml when different from the API service account (requires `runuser`).

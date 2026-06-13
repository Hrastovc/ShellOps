# ShellOps

ShellOps is a minimal, self-hosted **shell script orchestrator** for bare-metal Linux. Declarative JSON manifests define pipelines; a FastAPI backend spawns durable tmux workers; a static web UI polls structured log files for progress.

**Development roadmap:** [PLAN.md](PLAN.md)

## What it is

- Code-first workflow definitions (JSON manifests + bash workers)
- Detached tmux execution — jobs survive UI and API restarts
- Layer model inspired by KAS/Yocto — personal workflows live in separate `meta-*` git repos

## What it is not

- Multi-node clustering, Kubernetes, or containers
- A replacement for GitHub Actions or Jenkins
- Windows/macOS support

## Quick start (5 minutes)

```bash
git clone https://github.com/Hrastovc/ShellOps.git
cd ShellOps
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export SHELLOPS_ROOT="$PWD"
uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```bash
curl -s http://127.0.0.1:8000/api/health
curl -s -X POST http://127.0.0.1:8000/api/start \
  -H 'Content-Type: application/json' \
  -d '{"workflow_id":"hello_world","args":["--dry-run"]}'
curl -s 'http://127.0.0.1:8000/api/status?workflow_id=hello_world'
```

Open the dashboard by serving `frontend/` (any static file server) or follow [docs/deployment.md](docs/deployment.md).

## Architecture

```
Browser → static frontend → /api/* → FastAPI → TmuxEngine → tmux + /tmp/shellops-*.log
                                              ↘ user layer manifests (optional)
```

| Component | Role |
|-----------|------|
| **Core repo** | Engine, API, UI, built-in demo workflows |
| **User layers** | `meta-<user>-shellops` repos synced to `/var/lib/shellops/...` |
| **Host config** | `/etc/shellops/users.d/*.yaml` (not in git) |

## User workflow layers

Register a personal repo:

```yaml
# /etc/shellops/users.d/you.yaml
user: you
unix_user: you
layers:
  - name: you
    repo: git@github.com:you/meta-you-shellops.git
    ref: main
    path: /var/lib/shellops/users/you/layers/you
```

```bash
shellops sync --user you
shellops workflows list
```

Copy [templates/meta-shellops-starter/](templates/meta-shellops-starter/) to bootstrap your layer repo.

## Repository layout

```
ShellOps/
├── backend/           # FastAPI + TmuxEngine + config
├── frontend/          # Static dashboard + run.html
├── scripts/examples/  # Built-in demo workers
├── shellops/          # Operator CLI (python -m shellops)
├── config/            # Default YAML settings
├── deploy/templates/  # systemd, Apache, env templates
├── schemas/           # manifest.v1.json
├── templates/         # meta-shellops-starter layer template
└── docs/              # Guides and RFCs
```

## Operator CLI

```bash
./tools/shellops sync --user you
./tools/shellops validate
./tools/shellops attach hello_world
./tools/shellops logs hello_world -f
```

## Production install

1. Copy [deploy/templates/env.example](deploy/templates/env.example) → `/etc/shellops/env`
2. Render [deploy/templates/shellops-api.service.in](deploy/templates/shellops-api.service.in) with your paths
3. Render [deploy/templates/apache/shellops.conf.in](deploy/templates/apache/shellops.conf.in) or use Caddy/nginx — see [docs/deployment.md](docs/deployment.md)

## Documentation

- [Getting started](docs/getting-started.md)
- [Concepts](docs/concepts.md)
- [API reference](docs/API.md)
- [Workflow author guide](docs/WORKFLOWS.md)
- [Layer sync](docs/sync.md)
- [Security](docs/security.md)
- [RFC 001: User workflow layers](docs/rfc/001-user-workflow-layers.md)

## Examples

Core ships portable demos (`hello_world`, `disk_report`, `folder_hash`). GPU or media pipelines belong in personal layer repos — see [examples/README.md](examples/README.md).

## License

MIT — see [LICENSE](LICENSE).

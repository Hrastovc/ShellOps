# Getting started

## Prerequisites

- Linux host with bash and tmux
- Python 3.12+
- Optional: Apache, nginx, or Caddy for production UI + reverse proxy

## Local development

```bash
git clone https://github.com/Hrastovc/ShellOps.git
cd ShellOps
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # optional
export SHELLOPS_ROOT="$PWD"
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Serve the frontend (simple Python server):

```bash
cd frontend && python3 -m http.server 8080
```

Open `http://127.0.0.1:8080/` — configure your static server to proxy `/api` to port 8000, or use [deploy/compose/docker-compose.yml](../deploy/compose/docker-compose.yml).

## First workflow

```bash
curl -X POST http://127.0.0.1:8000/api/start \
  -H 'Content-Type: application/json' \
  -d '{"workflow_id":"hello_world","args":["--dry-run"]}'
```

Or use the UI: `/workflows/run.html?id=hello_world`.

## Add a personal layer

1. Copy `templates/meta-shellops-starter/` to a new git repo
2. Install `deploy/templates/users.d/example.yaml` as `/etc/shellops/users.d/you.yaml` (edit paths)
3. `shellops sync --user you`
4. Workflows appear as `you/<workflow_id>` in the API

## Next steps

- [Concepts](concepts.md) — layers, namespacing, log protocol
- [Deployment](deployment.md) — systemd + Apache/nginx/Caddy
- [Sync guide](sync.md) — deploy keys and dev overrides

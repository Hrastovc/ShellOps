# Contributing to ShellOps

Thanks for your interest in ShellOps!

## Development setup

```bash
git clone https://github.com/Hrastovc/ShellOps.git
cd ShellOps
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export SHELLOPS_ROOT="$PWD"
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Run tests:

```bash
pytest
shellops validate
bash -n scripts/examples/*.sh
```

## Pull requests

1. Keep changes focused — one concern per PR when possible
2. Update docs when behavior or APIs change
3. Ensure CI passes (`pytest`, manifest validation, `bash -n`)
4. Follow existing code style (minimal comments, no drive-by refactors)

## Workflow content

Personal or team workflows belong in **`meta-<user>-shellops`** layer repos, not in the core tree. See [docs/rfc/001-user-workflow-layers.md](docs/rfc/001-user-workflow-layers.md).

## Roadmap

See [PLAN.md](PLAN.md) for phased implementation history.

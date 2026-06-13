# Changelog

## v1.0.0 — 2026-06-13

### Added

- Portable configuration via `backend/config.py`, `config/shellops.defaults.yaml`, and `/etc/shellops/env`
- Multi-user workflow layers with namespaced IDs (`layer/workflow`)
- `shellops` CLI: `sync`, `layers list`, `workflows list`, `validate`, `attach`, `logs`
- Core demo workflows: `hello_world`, `disk_report`, `folder_hash`, `sync_workflows`
- Manifest-driven generic UI at `frontend/workflows/run.html` with `parameters[]`
- JSON Schema for manifests (`schemas/manifest.v1.json`)
- Optional API key auth and configurable CORS
- `templates/meta-shellops-starter/` layer template
- pytest suite and GitHub Actions CI

### Changed

- Workers log directly to status files (engine no longer tees output — fixes duplicate tokens)
- `video_upscale` removed from core; lives in personal meta layer repos only

### Documentation

- RFC 001 user workflow layers, sync guide, security guide, getting started, deployment

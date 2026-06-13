# ShellOps Development Plan

Master implementation tracker for evolving ShellOps from a single-host prototype into a portable, GitHub-ready platform with KAS-inspired per-user workflow layers.

See [docs/rfc/001-user-workflow-layers.md](docs/rfc/001-user-workflow-layers.md) for the normative layer spec.

## Philosophy

**Purpose:** ShellOps brings a code-first CI/CD mindset to native bash on a single Linux host.

**Design principles:** core vs content separation, KAS-style sync (not submodules), fail closed on security, convention over configuration.

## Dependency graph

```
Phase 0 → Phase 1 → Phase 2 → Phase 3
Phase 2 → Phase 4; Phase 3 → Phase 4
Phase 4 → Phase 5
Phase 1 → Phase 6 → Phase 7 → Phase 8 → Phase 9
Phase 5 → Phase 9
```

---

## Phase 0 — Author PLAN.md (bootstrap)

**Goal:** Canonical tracker for all subsequent work.

**Deliverables:**
- [x] Create PLAN.md at repo root
- [x] Add link from README.md to PLAN.md
- [x] Add docs/rfc/001-user-workflow-layers.md

**Acceptance:** PLAN.md exists; every phase has Goals, Deliverables, Acceptance tests, Files touched.

---

## Phase 1 — Portable platform core

**Goal:** Remove machine-specific assumptions; centralize configuration.

**Deliverables:**
- [x] Add config/shellops.defaults.yaml
- [x] Add .env.example
- [x] Add backend/config.py
- [x] Refactor backend/engine.py to use config
- [x] Parameterize deploy templates (systemd, Apache, env)
- [x] Update README install section
- [x] Update .gitignore

**Acceptance tests:**
- [x] Fresh clone + env → uvicorn starts; /api/health returns 200
- [x] No absolute home paths in core manifests or deploy docs

**Files touched:** backend/config.py, backend/engine.py, deploy/templates/*, README.md, .env.example, .gitignore

---

## Phase 2 — Multi-user workflow layers

**Goal:** Load manifests from user layers; namespace workflow IDs.

**Deliverables:**
- [x] Update RFC with layer config schema
- [x] Add deploy/templates/users.d/example.yaml
- [x] Add backend/layers.py
- [x] Extend WorkflowManifest with layer fields
- [x] Refactor manifest discovery and script resolution
- [x] Namespace workflow IDs in API
- [x] Update tmux session + log path convention
- [x] Add schemas/manifest.v1.json
- [x] Remove video_upscale from core
- [x] Add sync_workflows stub manifest

**Acceptance tests:**
- [x] Core repo alone lists only built-in workflows
- [x] Layer manifests use namespaced IDs
- [x] Duplicate bare workflow_id across layers → validation error

**Files touched:** backend/layers.py, backend/engine.py, backend/main.py, schemas/, deploy/templates/users.d/

---

## Phase 3 — shellops sync CLI

**Goal:** Clone/update user layer repos; pinned refs and dev local_path.

**Deliverables:**
- [x] shellops CLI entry point
- [x] Commands: sync, layers list, workflows list, validate
- [x] sync behavior with sync-status.json
- [x] Refuse sync if workflows running
- [x] Optional ssh_key_path via GIT_SSH_COMMAND
- [x] Implement sync_workflows built-in workflow
- [x] Add docs/sync.md

**Acceptance tests:**
- [x] shellops sync --user works
- [x] local_path override skips git pull
- [x] sync_workflows dry-run via API

**Files touched:** shellops/, backend/manifests/sync_workflows.json, scripts/sync_workflows.sh, docs/sync.md

---

## Phase 4 — Generic example workflows

**Goal:** Portable core demos; fix log duplication.

**Deliverables:**
- [x] hello_world, disk_report, folder_hash examples
- [x] scripts/lib/log_tokens.sh
- [x] Fix log duplication in engine (no tee; scripts log directly)
- [x] Update docs/WORKFLOWS.md

**Acceptance tests:**
- [x] hello_world --dry-run E2E via API
- [x] shellops validate passes for core manifests
- [x] No duplicate STAGE/PROGRESS lines

**Files touched:** backend/manifests/*.json, scripts/examples/*, scripts/lib/log_tokens.sh, backend/engine.py

---

## Phase 5 — Generic workflow UI

**Goal:** Manifest-driven forms; no per-workflow HTML required.

**Deliverables:**
- [x] parameters[] in manifest schema
- [x] frontend/workflows/run.html
- [x] Dynamic parameter form in app.js
- [x] API includes parameters, namespace_id, page URL
- [x] Dashboard shows namespace / layer badge

**Acceptance tests:**
- [x] Run hello_world and disk_report from generic page
- [x] Layer workflow with parameters starts with user args

**Files touched:** schemas/manifest.v1.json, backend/main.py, frontend/, frontend/assets/app.js

---

## Phase 6 — Engine quality and CLI polish

**Goal:** Production-grade validation and operator tooling.

**Deliverables:**
- [x] pytest + tests/test_engine.py, tests/test_layers.py
- [x] shellops validate (schema, executable, path traversal)
- [x] shellops attach, shellops logs
- [x] Path guards in engine
- [x] GET /api/sync/status

**Acceptance tests:**
- [x] pytest passes
- [x] Invalid manifest fails validate with clear message

**Files touched:** tests/, requirements.txt, shellops/, backend/engine.py, backend/main.py

---

## Phase 7 — Security hardening

**Goal:** Safe defaults before WAN exposure.

**Deliverables:**
- [x] Optional SHELLOPS_API_KEY
- [x] Configurable CORS origins
- [x] docs/security.md
- [x] allowed_repo_hosts in user yaml
- [x] Floating branch warning in sync
- [x] Document unix_user job execution

**Acceptance tests:**
- [x] API key enabled → 401 without key
- [x] CORS blocks unknown Origin

**Files touched:** backend/main.py, backend/config.py, docs/security.md

---

## Phase 8 — GitHub public release preparation

**Goal:** Shareable core repo; legal/CI hygiene.

**Deliverables:**
- [x] LICENSE (MIT)
- [x] CONTRIBUTING.md, SECURITY.md, CHANGELOG.md
- [x] .github/workflows/ci.yml
- [x] README rewrite for strangers
- [x] templates/meta-shellops-starter/
- [x] Scrub internal hosts/paths
- [x] examples/README.md
- [x] docs/migration/video-upscale-to-layer.md

**Acceptance tests:**
- [x] CI green on clean clone
- [x] README + starter template enable hello_world run

**Files touched:** root docs, .github/, templates/, README

---

## Phase 9 — Documentation consolidation and v1.0.0

**Goal:** Stable docs and tagged release.

**Deliverables:**
- [x] docs/getting-started.md, deployment.md, concepts.md
- [x] Update docs/API.md
- [x] deploy/compose/ optional profile
- [x] Tag v1.0.0 with CHANGELOG entry
- [x] Mark all PLAN.md phase checkboxes complete

**Acceptance tests:**
- [x] Full walkthrough documented
- [x] video_upscale runs from meta repo only (documented)

**Files touched:** docs/, deploy/compose/, CHANGELOG.md

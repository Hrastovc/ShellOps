# RFC 001: User Workflow Layers

Status: **Accepted**

## Summary

ShellOps separates the **platform core** from **user workflow content** using KAS/Yocto-inspired layers. Each operator maintains one or more git repositories (`meta-<user>-shellops`) that ShellOps discovers via host configuration under `/etc/shellops/users.d/`.

## Motivation

- Avoid forking the core repo for personal workflows
- Pin workflow content to git refs for reproducible deployments
- Support multiple users on one host with namespaced workflow IDs
- Enable local development via `local_path` override without changing production paths

## Layer repository layout

```
meta-<user>-shellops/
├── shellops.layer.yaml      # optional metadata
├── manifests/
│   └── my_workflow.json
├── scripts/
│   └── my_workflow.sh
├── frontend/workflows/      # optional custom UI (legacy)
└── README.md
```

## Host configuration schema

File: `/etc/shellops/users.d/<name>.yaml`

```yaml
user: alice                    # logical ShellOps user id
unix_user: alice               # POSIX user jobs run as (see Security)
ssh_key_path: /etc/shellops/keys/alice_deploy  # optional, for git sync
allowed_repo_hosts:            # optional allowlist for sync safety
  - github.com
  - git.example.com
layers:
  - name: alice                # layer name → workflow namespace prefix
    repo: git@github.com:alice/meta-alice-shellops.git
    ref: main                  # branch, tag, or full SHA (SHA recommended in prod)
    path: /var/lib/shellops/users/alice/layers/alice
    local_path: /home/dev/meta-alice-shellops  # optional dev override
```

### Field reference

| Field | Required | Description |
|-------|----------|-------------|
| `user` | yes | Identifier used by `shellops sync --user` |
| `unix_user` | yes | POSIX account for job execution |
| `ssh_key_path` | no | Deploy key for unattended `git fetch` |
| `allowed_repo_hosts` | no | Hostnames permitted in layer `repo` URLs |
| `layers[].name` | yes | Namespace prefix; must be unique per user file |
| `layers[].repo` | yes* | Git remote URL (*not required when only `local_path` is used) |
| `layers[].ref` | yes* | Branch, tag, or SHA to checkout after fetch |
| `layers[].path` | yes | Clone destination on disk |
| `layers[].local_path` | no | When set and exists, wins over `path` for discovery and sync skips git |

## Namespacing

- Core built-in manifests keep bare IDs: `hello_world`
- Layer manifests are exposed as `{layer_name}/{workflow_id}`: `alice/my_workflow`
- API accepts either form when unambiguous; prefer namespaced IDs when multiple layers exist
- Tmux session: `shellops-{layer}-{workflow}` (slashes in namespace become hyphens)
- Log path: `/tmp/shellops-{layer}-{workflow}.log` unless manifest overrides (must stay under `/tmp/`)

## Discovery order

1. `backend/manifests/*.json` (core built-ins)
2. For each registered layer (sorted by user file, then layer order): `{layer_root}/manifests/*.json`

At startup, duplicate bare `workflow_id` values across layers for the same effective namespace scope are rejected. Duplicate `namespace_id` values are always rejected.

## Script resolution

- `script_path` in a layer manifest is relative to **layer root**, not the ShellOps core repo
- Absolute paths are allowed but must not escape layer root (no `..` segments)
- Core manifests resolve scripts relative to `SHELLOPS_ROOT`

## Sync semantics (`shellops sync`)

1. Load user config from `users.d/<user>.yaml`
2. For each layer:
   - If `local_path` is set and exists → record override, skip git operations
   - Else if clone missing → `git clone`
   - Else → `git fetch`, checkout `ref`, record resolved SHA in `{state_dir}/sync-status.json`
3. Refuse sync if any workflow for that user is currently running (active tmux session)
4. Optional `GIT_SSH_COMMAND` when `ssh_key_path` is configured

## Security notes

- Pin `ref` to full SHAs in production
- Use `allowed_repo_hosts` to block arbitrary remotes
- Jobs should run as `unix_user`; the API service account must be permitted to drop privileges (see [docs/security.md](../security.md))

## Related documents

- [docs/sync.md](../sync.md) — operator guide
- [PLAN.md](../../PLAN.md) — implementation phases

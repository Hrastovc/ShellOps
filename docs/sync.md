# Layer sync

ShellOps discovers workflows from git-backed **layer repositories**, similar to KAS checking out Yocto layers.

## Configure a user

```yaml
# /etc/shellops/users.d/alice.yaml
user: alice
unix_user: alice
ssh_key_path: /etc/shellops/keys/alice_deploy
allowed_repo_hosts:
  - github.com
layers:
  - name: alice
    repo: git@github.com:alice/meta-alice-shellops.git
    ref: deadbeefdeadbeefdeadbeefdeadbeefdeadbeef
    path: /var/lib/shellops/users/alice/layers/alice
```

## Sync commands

```bash
shellops sync --user alice          # fetch + checkout ref for all alice layers
shellops sync --user alice --dry-run
shellops layers list
shellops workflows list
```

Sync records resolved SHAs in `{SHELLOPS_STATE_DIR}/sync-status.json`. Query via `GET /api/sync/status?user=alice`.

## Safety

- Sync is **refused** while any workflow for that user is running (use `--force` to override)
- Floating branch names log a warning — pin SHAs in production
- `allowed_repo_hosts` blocks unexpected git remotes

## Deploy keys

1. Generate an ed25519 key on the host: `ssh-keygen -t ed25519 -f /etc/shellops/keys/alice_deploy`
2. Add the public key as a **read-only** deploy key on the layer repo
3. Set `ssh_key_path` in the user yaml

ShellOps sets `GIT_SSH_COMMAND='ssh -i … -o IdentitiesOnly=yes'` during sync.

## Development override

```yaml
layers:
  - name: alice
    repo: git@github.com:alice/meta-alice-shellops.git
    ref: main
    path: /var/lib/shellops/users/alice/layers/alice
    local_path: /home/alice/dev/meta-alice-shellops
```

When `local_path` exists:

- Manifest discovery reads from the dev clone
- `shellops sync` prints `using local override` and does not run git

## Built-in sync workflow

The core manifest `sync_workflows` runs `shellops sync` inside tmux — useful for operators who prefer the web UI.

## Bootstrap a layer repo

Copy [templates/meta-shellops-starter/](../templates/meta-shellops-starter/) and push to your git host.

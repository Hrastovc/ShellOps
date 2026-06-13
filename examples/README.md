# Examples

## Core built-in workflows

These ship with the ShellOps repository and require no extra layers:

| ID | Purpose |
|----|---------|
| `hello_world` | Verify install; supports `--dry-run` |
| `disk_report` | Write `df` output to `/tmp` |
| `folder_hash` | Hash files with staged progress |
| `sync_workflows` | Run `shellops sync` from the UI |

Run via API or the generic UI at `/workflows/run.html?id=hello_world`.

## Advanced workflows (user layers)

GPU, media, or site-specific pipelines should live in a **`meta-<user>-shellops`** repository, not in core.

Start from [templates/meta-shellops-starter/](../templates/meta-shellops-starter/) which includes a `video_upscale` example manifest and script template.

See [docs/migration/video-upscale-to-layer.md](../docs/migration/video-upscale-to-layer.md) for migrating workflows out of an older monolithic ShellOps tree.

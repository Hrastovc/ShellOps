# meta-example-shellops

Personal ShellOps workflow layer. Copy this template, push to your git host, and register it in `/etc/shellops/users.d/`.

## Layout

```
manifests/   # workflow JSON blueprints
scripts/     # bash workers
```

## Included example

- `video_upscale` — advanced GPU pipeline (requires ffmpeg, Real-ESRGAN, Vulkan). Customize `env` in the manifest for your host.

## Register on a ShellOps host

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

Then:

```bash
shellops sync --user you
curl http://127.0.0.1:8000/api/workflows
```

See the ShellOps core repo [docs/sync.md](https://github.com/Hrastovc/ShellOps/blob/master/docs/sync.md) for deploy keys and dev `local_path` overrides.

# Migrating video_upscale to a user layer

`video_upscale` was removed from the ShellOps **core** repository in v1.0.0. It now belongs in a personal `meta-<user>-shellops` layer repo.

## Why

- Core ships portable demos only (`hello_world`, `disk_report`, …)
- GPU/FFmpeg/Real-ESRGAN paths are host-specific
- Layer model keeps the platform repo shareable on GitHub

## Steps

### 1. Create a layer repo

```bash
cp -a templates/meta-shellops-starter/ ~/dev/meta-you-shellops
cd ~/dev/meta-you-shellops
git init && git add . && git commit -m "Initial layer"
git remote add origin git@github.com:you/meta-you-shellops.git
git push -u origin main
```

The starter template already includes `manifests/video_upscale.json` and `scripts/video_upscale.sh` (from the legacy core worker).

### 2. Customize manifest env

Edit `manifests/video_upscale.json`:

```json
"env": {
  "VULKAN_ICD_FILENAMES": "/usr/share/vulkan/icd.d/nvidia_icd.json",
  "SHELLOPS_ESRGAN_BIN": "/usr/local/bin/realesrgan-ncnn-vulkan",
  "SHELLOPS_ESRGAN_MODELS": "/opt/realesrgan/models"
}
```

Adjust for your GPU stack and binary locations.

### 3. Register on the host

```yaml
# /etc/shellops/users.d/you.yaml
user: you
unix_user: you
layers:
  - name: you
    repo: git@github.com:you/meta-you-shellops.git
    ref: main
    path: /var/lib/shellops/users/you/layers/you
    # local_path: /home/you/dev/meta-you-shellops
```

### 4. Sync and run

```bash
shellops sync --user you
curl -s http://127.0.0.1:8000/api/workflows | jq '.workflows[] | select(.namespace_id|test("video_upscale"))'
```

Start via API:

```bash
curl -X POST http://127.0.0.1:8000/api/start \
  -H 'Content-Type: application/json' \
  -d '{"workflow_id":"you/video_upscale","args":["/path/in.mp4","/path/out.mp4","0"]}'
```

Or open `/workflows/run.html?id=you/video_upscale`.

## Recovering from an old monolithic tree

If you still have the pre-v1.0 ShellOps checkout:

```bash
git show OLD_COMMIT:scripts/video_upscale.sh > meta-you-shellops/scripts/video_upscale.sh
git show OLD_COMMIT:backend/manifests/video_upscale.json > meta-you-shellops/manifests/video_upscale.json
# Remove hardcoded /home/... paths from env block
chmod +x meta-you-shellops/scripts/video_upscale.sh
```

Remove the Real-ESRGAN symlink from core (`bin/realesrgan-ncnn-vulkan`) and reference your system binary via `SHELLOPS_ESRGAN_BIN` instead.

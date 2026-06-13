#!/usr/bin/env bash
# ShellOps video_upscale worker — multi-step FFmpeg / ImageMagick / Real-ESRGAN pipeline.
set -euo pipefail

WORKFLOW_ID="video_upscale"
LOG="/tmp/shellops-${WORKFLOW_ID}.log"
WORK="/tmp/shellops-${WORKFLOW_ID}-work"
TOTAL_STEPS=4
DRY_RUN=0

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ESRGAN_BIN="${SHELLOPS_ESRGAN_BIN:-${REPO_ROOT}/bin/realesrgan-ncnn-vulkan}"
ESRGAN_MODELS="${SHELLOPS_ESRGAN_MODELS:-${REPO_ROOT}/../Real-ESRGAN-ncnn-vulkan/models}"

POSITIONAL=()
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    *) POSITIONAL+=("$arg") ;;
  esac
done

INPUT="${POSITIONAL[0]:-}"
OUTPUT="${POSITIONAL[1]:-}"
DOWNSCALE="${POSITIONAL[2]:-0}"

log() { echo "$1" >> "$LOG"; echo "$1"; }
stage()    { log "STAGE:$1/${TOTAL_STEPS}"; }
progress() { log "PROGRESS:$1"; }
message()  { log "MESSAGE:$1"; }
fail() {
  message "$1"
  log "ERROR:$1"
  log "FINISHED:FAILED"
  exit 1
}

calc_progress() {
  local base="$1"
  local span="$2"
  local current="$3"
  local total="$4"
  if [[ "$total" -le 0 ]]; then
    echo "$base"
    return
  fi
  echo "scale=1; ${base} + (${current} / ${total}) * ${span}" | bc -l
}

require_cmd() {
  command -v "$1" >/dev/null 2>&1 || fail "Required command not found: $1"
}

resolve_fps() {
  local rate
  rate="$(ffprobe -v error -select_streams v:0 \
    -show_entries stream=avg_frame_rate \
    -of csv=p=0 "$INPUT" 2>/dev/null || true)"
  if [[ -z "$rate" || "$rate" == "0/0" ]]; then
    rate="$(ffprobe -v error -select_streams v:0 \
      -show_entries stream=r_frame_rate \
      -of csv=p=0 "$INPUT")"
  fi
  if [[ "$rate" == */* ]]; then
    local num="${rate%/*}"
    local den="${rate#*/}"
    if [[ "$den" -eq 0 ]]; then
      echo "24000/1001"
      return
    fi
    echo "scale=6; ${num} / ${den}" | bc -l
  else
    echo "$rate"
  fi
}

watch_frame_progress() {
  local output_dir="$1"
  local total="$2"
  local base="$3"
  local span="$4"
  local pid="$5"

  while kill -0 "$pid" 2>/dev/null; do
    local done
    done="$(find "$output_dir" -maxdepth 1 -type f \( -name '*.png' -o -name '*.jpg' -o -name '*.webp' \) 2>/dev/null | wc -l)"
    local pct
    pct="$(calc_progress "$base" "$span" "$done" "$total")"
    progress "$pct"
    message "Real-ESRGAN frame ${done}/${total}"
    sleep 2
  done
}

: > "$LOG"
log "STARTED:$(date -u +%Y-%m-%dT%H:%M:%SZ)"

if [[ "$DRY_RUN" -eq 1 ]]; then
  stage 1; progress 0
  message "Dry-run: simulating frame extraction…"
  sleep 1
  progress 10

  stage 2
  message "Dry-run: simulating optional downscale…"
  sleep 1
  progress 25

  stage 3
  message "Dry-run: simulating dual-GPU upscale…"
  for pct in 30 45 60 75 90; do
    sleep 1
    progress "$pct"
    message "Dry-run: upscaling frame batch (${pct}%)"
  done

  stage 4
  message "Dry-run: simulating video remux…"
  sleep 1
  progress 100
  message "Dry-run complete"
  log "FINISHED:SUCCESS"
  exit 0
fi

[[ -n "$INPUT" ]] || fail "Usage: $0 [--dry-run] <input.mp4> [output.mp4] [downscale_pct]"
[[ -f "$INPUT" ]] || fail "Input file not found: $INPUT"

if [[ -z "$OUTPUT" ]]; then
  OUTPUT="${INPUT%.*}_upscaled.mp4"
fi

if ! [[ "$DOWNSCALE" =~ ^[0-9]+$ ]] || [[ "$DOWNSCALE" -lt 0 || "$DOWNSCALE" -gt 100 ]]; then
  fail "Downscale percent must be an integer between 0 and 100"
fi

require_cmd ffmpeg
require_cmd ffprobe
require_cmd bc

if [[ "$DOWNSCALE" -gt 0 ]]; then
  require_cmd convert
fi

[[ -x "$ESRGAN_BIN" ]] || fail "Real-ESRGAN binary not executable: $ESRGAN_BIN"
[[ -d "$ESRGAN_MODELS" ]] || fail "Real-ESRGAN models directory not found: $ESRGAN_MODELS"

mkdir -p "$WORK/frames" "$WORK/frames_ds" "$WORK/frames_up"
rm -rf "${WORK:?}/frames/"* "${WORK}/frames_ds/"* "${WORK}/frames_up/"* 2>/dev/null || true

FPS="$(resolve_fps)"
FRAME_PATTERN="${WORK}/frames/frame_%06d.png"

trap 'fail "Pipeline failed at line ${LINENO}"' ERR

# ═══════════════════════════════════════════════════════════════════
# STEP 1/4 — Frame extraction (FFmpeg)
# ═══════════════════════════════════════════════════════════════════
stage 1
progress 0
message "Extracting frames with FFmpeg…"

ffmpeg -hide_banner -loglevel error -y -i "$INPUT" -qscale:v 2 "$FRAME_PATTERN"
shopt -s nullglob
FRAMES=( "${WORK}/frames"/frame_*.png )
shopt -u nullglob

FRAME_COUNT="${#FRAMES[@]}"
[[ "$FRAME_COUNT" -gt 0 ]] || fail "Frame extraction produced no images"
message "Extracted ${FRAME_COUNT} frames"
progress 10

# ═══════════════════════════════════════════════════════════════════
# STEP 2/4 — Optional downscale (ImageMagick)
# ═══════════════════════════════════════════════════════════════════
stage 2
UPSCALE_SRC="${WORK}/frames"

if [[ "$DOWNSCALE" -gt 0 ]]; then
  message "Downscaling frames to ${DOWNSCALE}% with ImageMagick…"
  mkdir -p "${WORK}/frames_ds"
  UPSCALE_SRC="${WORK}/frames_ds"

  idx=0
  for frame in "${FRAMES[@]}"; do
    idx=$((idx + 1))
    convert "$frame" -resize "${DOWNSCALE}%" "${UPSCALE_SRC}/$(basename "$frame")"
    pct="$(calc_progress 10 15 "$idx" "$FRAME_COUNT")"
    progress "$pct"
    message "Downscaled frame ${idx}/${FRAME_COUNT}"
  done
else
  message "Skipping downscale step (downscale_pct=0)"
  progress 25
fi

# ═══════════════════════════════════════════════════════════════════
# STEP 3/4 — Dual-GPU Real-ESRGAN upscale (Vulkan)
# ═══════════════════════════════════════════════════════════════════
stage 3
progress 25
message "Starting dual-GPU Real-ESRGAN (T600 @ GPU0, Mali @ GPU1)…"

UPSCALE_OUT="${WORK}/frames_up"
mkdir -p "$UPSCALE_OUT"

export VK_ICD_FILENAMES="${VULKAN_ICD_FILENAMES:-/usr/share/vulkan/icd.d/nvidia_icd.json}"

"$ESRGAN_BIN" \
  -m "$ESRGAN_MODELS" \
  -g 0,1 \
  -j 1:4,2:2 \
  -t 400 \
  -n realesrgan-x4plus-anime \
  -i "${UPSCALE_SRC}/" \
  -o "${UPSCALE_OUT}/" \
  -f png \
  -v > >(while IFS= read -r line; do
    echo "$line"
    if [[ "$line" =~ ([0-9]+)/([0-9]+) ]]; then
      cur="${BASH_REMATCH[1]}"
      tot="${BASH_REMATCH[2]}"
      if [[ "$tot" -gt 0 ]]; then
        pct="$(calc_progress 25 65 "$cur" "$tot")"
        progress "$pct"
        message "Real-ESRGAN frame ${cur}/${tot}"
      fi
    fi
  done) \
  2>&1 &
ESRGAN_PID=$!

watch_frame_progress "$UPSCALE_OUT" "$FRAME_COUNT" 25 65 "$ESRGAN_PID" &
WATCH_PID=$!

wait "$ESRGAN_PID"
kill "$WATCH_PID" 2>/dev/null || true
wait "$WATCH_PID" 2>/dev/null || true

UPSCALED_COUNT="$(find "$UPSCALE_OUT" -maxdepth 1 -type f -name '*.png' 2>/dev/null | wc -l)"
[[ "$UPSCALED_COUNT" -gt 0 ]] || fail "Real-ESRGAN produced no upscaled frames"
message "Upscaled ${UPSCALED_COUNT}/${FRAME_COUNT} frames"
progress 90

# ═══════════════════════════════════════════════════════════════════
# STEP 4/4 — Remux to video (FFmpeg)
# ═══════════════════════════════════════════════════════════════════
stage 4
message "Remuxing upscaled frames to ${OUTPUT}…"
progress 92

OUTPUT_DIR="$(dirname "$OUTPUT")"
[[ -d "$OUTPUT_DIR" ]] || mkdir -p "$OUTPUT_DIR"

ffmpeg -hide_banner -loglevel error -y \
  -framerate "$FPS" \
  -i "${UPSCALE_OUT}/frame_%06d.png" \
  -i "$INPUT" \
  -map 0:v:0 -map 1:a? \
  -c:v libx264 -crf 18 -pix_fmt yuv420p \
  -c:a copy -shortest \
  "$OUTPUT"

progress 100
message "Complete: ${OUTPUT}"
log "FINISHED:SUCCESS"

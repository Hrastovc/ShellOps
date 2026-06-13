#!/usr/bin/env bash
set -euo pipefail

WORKFLOW_ID="sync_workflows"
LOG="/tmp/shellops-${WORKFLOW_ID}.log"
# shellcheck source=../lib/log_tokens.sh
source "$(dirname "$0")/../lib/log_tokens.sh"

USER="${SHELLOPS_SYNC_USER:-${1:-}}"
DRY_RUN=0
if [[ "${1:-}" == "--dry-run" ]] || [[ "${2:-}" == "--dry-run" ]]; then
  DRY_RUN=1
fi

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
CLI=(python3 -m shellops sync)
if [[ -n "$USER" && "$USER" != "--dry-run" ]]; then
  CLI+=(--user "$USER")
fi

init_log
stage 1 2
message "Syncing workflow layers"
progress 10

if [[ "$DRY_RUN" == 1 ]]; then
  message "Dry run — would run: ${CLI[*]}"
  progress 100
  finish_ok
  exit 0
fi

if ! (cd "$ROOT" && "${CLI[@]}"); then
  fail "shellops sync failed"
fi

stage 2 2
message "Layer sync complete"
progress 100
finish_ok

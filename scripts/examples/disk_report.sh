#!/usr/bin/env bash
set -euo pipefail

WORKFLOW_ID="disk_report"
LOG="/tmp/shellops-${WORKFLOW_ID}.log"
# shellcheck source=../lib/log_tokens.sh
source "$(dirname "$0")/../lib/log_tokens.sh"

OUTPUT="${1:-/tmp/shellops-disk-report.txt}"

init_log
stage 1 2
message "Collecting disk usage"
progress 10

{
  echo "ShellOps disk report — $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo
  df -h
} > "$OUTPUT"

progress 50
stage 2 2
message "Report written to ${OUTPUT}"
progress 100
finish_ok

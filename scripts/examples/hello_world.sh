#!/usr/bin/env bash
set -euo pipefail

WORKFLOW_ID="hello_world"
LOG="/tmp/shellops-${WORKFLOW_ID}.log"
# shellcheck source=../lib/log_tokens.sh
source "$(dirname "$0")/../lib/log_tokens.sh"

DRY_RUN=0
if [[ "${1:-}" == "--dry-run" ]]; then
  DRY_RUN=1
fi

init_log
stage 1 1
message "Hello from ShellOps"
progress 50
sleep 1
progress 100
message "Done"
finish_ok

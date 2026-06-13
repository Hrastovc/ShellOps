#!/usr/bin/env bash
set -euo pipefail

WORKFLOW_ID="folder_hash"
LOG="/tmp/shellops-${WORKFLOW_ID}.log"
# shellcheck source=../lib/log_tokens.sh
source "$(dirname "$0")/../lib/log_tokens.sh"

TARGET="${1:-.}"
TOTAL_STEPS=3

init_log
stage 1 "$TOTAL_STEPS"
message "Scanning ${TARGET}"
progress 5

count=0
while IFS= read -r _; do
  count=$((count + 1))
done < <(find "$TARGET" -type f 2>/dev/null | head -n 100)

stage 2 "$TOTAL_STEPS"
message "Hashing up to ${count} files"
progress 40

hashed=0
while IFS= read -r file; do
  sha256sum "$file" >/dev/null
  hashed=$((hashed + 1))
  pct=$((40 + hashed * 50 / (count + 1)))
  progress "$pct"
done < <(find "$TARGET" -type f 2>/dev/null | head -n 100)

stage 3 "$TOTAL_STEPS"
message "Hashed ${hashed} files under ${TARGET}"
progress 100
finish_ok

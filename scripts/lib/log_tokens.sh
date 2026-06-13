#!/usr/bin/env bash
# Shared ShellOps log token helpers — source from worker scripts.
# Workers write directly to LOG (no tee in engine) to avoid duplicate lines.

: "${LOG:?LOG must be set before sourcing log_tokens.sh}"

log()      { echo "$1" >> "$LOG"; echo "$1"; }
stage()    { log "STAGE:$1/$2"; }
progress() { log "PROGRESS:$1"; }
message()  { log "MESSAGE:$1"; }
fail()     { message "$1"; log "ERROR:$1"; log "FINISHED:FAILED"; exit 1; }
finish_ok(){ progress 100; log "FINISHED:SUCCESS"; }

init_log() {
  : > "$LOG"
  log "STARTED:$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}

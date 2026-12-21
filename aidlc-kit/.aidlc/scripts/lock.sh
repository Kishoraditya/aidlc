#!/usr/bin/env bash
# lock.sh: single-agent repo lock (see process/11-multi-agent-coordination.md).
# Usage: lock.sh acquire <agent> <TASK-####> | lock.sh release | lock.sh status
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
LOCK="$ROOT/.aidlc/state/LOCK"
case "${1:-status}" in
  acquire)
    if [[ -f "$LOCK" ]]; then echo "❌ Locked:"; cat "$LOCK"; exit 1; fi
    printf "agent: %s\ntask: %s\nsince: %s\n" "${2:?agent}" "${3:?task}" "$(date -u +%FT%TZ)" > "$LOCK"
    echo "🔒 acquired"; cat "$LOCK" ;;
  release) rm -f "$LOCK"; echo "🔓 released" ;;
  status)  if [[ -f "$LOCK" ]]; then cat "$LOCK"; else echo "unlocked"; fi ;;
  *) echo "usage: lock.sh acquire <agent> <task> | release | status"; exit 2 ;;
esac

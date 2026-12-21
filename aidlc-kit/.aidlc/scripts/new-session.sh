#!/usr/bin/env bash
# new-session.sh: open a session log for an agent.
# Usage: .aidlc/scripts/new-session.sh claude-code
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
LOGS="$ROOT/.aidlc/state/logs"
AGENT="${1:-agent}"
TODAY=$(date +%Y-%m-%d)
mkdir -p "$LOGS"
N=$(find "$LOGS" -maxdepth 1 -name "$TODAY-$AGENT-*" 2>/dev/null | wc -l | tr -d ' ')
FILE="$LOGS/$TODAY-$AGENT-$((N + 1)).md"
sed -e "s/YYYY-MM-DD/$TODAY/" -e "s/<agent>/$AGENT/" -e "s/#<n>/#$((N + 1))/" \
    -e "s/\*\*Started:\*\* HH:MM/**Started:** $(date +%H:%M)/" \
    "$ROOT/.aidlc/templates/session-log.md" > "$FILE"
echo "$FILE"

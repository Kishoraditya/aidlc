#!/usr/bin/env bash
# new-task.sh: scaffold a Task folder from templates (wrapper around new_task.py; no sed, any title is safe).
# Usage: .aidlc/scripts/new-task.sh "Short imperative title" [type] [size] [risk]
# Example: .aidlc/scripts/new-task.sh "Add PDF loader" feat 2 S
set -euo pipefail
exec python3 "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/new_task.py" "$@"

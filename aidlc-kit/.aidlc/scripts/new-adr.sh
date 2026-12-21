#!/usr/bin/env bash
# new-adr.sh: create the next ADR from the template (wrapper around `aidlc adr new`; any title is safe).
# Usage: .aidlc/scripts/new-adr.sh "Use Qdrant as vector store"
set -euo pipefail
exec python3 "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/cli/aidlc.py" adr new "$@"

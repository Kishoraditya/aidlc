#!/usr/bin/env bash
# loop.sh: L4 autonomous loop (Ralph-style): fresh agent run per iteration, deterministic gates decide "done".
#
# Usage:
#   .aidlc/scripts/loop.sh --agent "claude -p" [--max-iterations 10] [--max-tasks 5] [--gate "make test"] [--i-am-sandboxed]
#
# The agent command gets the prompt on stdin. Examples (check your tool's headless flags):
#   --agent "claude -p"        --agent "codex exec"        --agent "gemini -p"
#
# Safety (process/17, process/18):
#   * refuses to run on a protected branch, or without --i-am-sandboxed (container / VM / sandbox mode)
#   * stops on .aidlc/state/STOP, on budget limits, or after 3 consecutive failed iterations on one task
#   * a task is complete only when the gate passes AND every acceptance.json criterion passes
#   * never merges: it leaves branches/PRs for human review (Gate 2)
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"; cd "$ROOT"
AGENT=""; MAX_IT=10; MAX_TASKS=5; GATE="make test"; SANDBOXED=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --agent) AGENT="$2"; shift 2 ;;
    --max-iterations) MAX_IT="$2"; shift 2 ;;
    --max-tasks) MAX_TASKS="$2"; shift 2 ;;
    --gate) GATE="$2"; shift 2 ;;
    --i-am-sandboxed) SANDBOXED=1; shift ;;
    *) echo "unknown arg $1"; exit 2 ;;
  esac
done
[[ -n "$AGENT" ]] || { echo "❌ --agent required"; exit 2; }
[[ "$SANDBOXED" == 1 ]] || { echo "❌ L4 loops must run in a sandbox/container. Re-run with --i-am-sandboxed once that's true."; exit 2; }
BRANCH="$(git rev-parse --abbrev-ref HEAD)"
[[ "$BRANCH" =~ ^(main|master)$ ]] && { echo "❌ refusing to loop on $BRANCH"; exit 2; }

S=.aidlc/scripts
for ((t = 1; t <= MAX_TASKS; t++)); do
  [[ -f .aidlc/state/STOP ]] && { echo "⛔ STOP file: exiting"; exit 0; }
  TASK="$(python3 "$S/ready.py" --json | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d[0]["id"] if d else "")')"
  [[ -n "$TASK" ]] || { echo "✅ no ready work left"; exit 0; }
  python3 "$S/ready.py" --claim "$TASK" --agent loop >/dev/null
  echo "▶ $TASK"
  fails=0
  for ((i = 1; i <= MAX_IT; i++)); do
    [[ -f .aidlc/state/STOP ]] && { echo "⛔ STOP file: exiting"; exit 0; }
    PROMPT="You are an AI-DLC builder agent in an autonomous loop (iteration $i/$MAX_IT).
Follow AGENTS.md. Use the aidlc-build-task procedure for $TASK only.
Read .aidlc/state/tasks/$TASK/{contract.md,context-pack.md,acceptance.json,log.md} and handoff.json if present.
Make ONE meaningful increment toward a failing acceptance criterion, run tests, commit with trailers, append to log.md.
Never edit acceptance criteria text, never delete tests, never push to main, never merge.
If blocked, write questions.md + handoff.json and stop."
    AIDLC_TASK="$TASK" AIDLC_ROLE=builder AIDLC_AGENT=loop bash -c "$AGENT" <<<"$PROMPT" || true
    if bash -c "$GATE" && python3 "$S/ready.py" --verify "$TASK"; then
      python3 "$S/log-event.py" --event gate --name loop-complete --status ok --task "$TASK" --agent loop >/dev/null
      echo "✅ $TASK passes gates + acceptance after $i iteration(s). Open/update its PR for human review."
      break
    fi
    fails=$((fails + 1))
    python3 "$S/log-event.py" --event gate --name "loop-iter-$i" --status fail --task "$TASK" --agent loop >/dev/null
    if (( fails >= 3 )); then
      echo "⚠️ $TASK: 3 consecutive failures, so marking blocked and moving on"
      python3 - "$TASK" <<'PY'
import sys; sys.path.insert(0, ".aidlc/scripts")
from aidlc_lib import TASKS, set_frontmatter
set_frontmatter(TASKS / sys.argv[1] / "contract.md", status="blocked")
PY
      break
    fi
  done
done
echo "Budget reached (max tasks $MAX_TASKS)."

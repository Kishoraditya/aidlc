---
name: aidlc-build-task
description: Execute the next AI-DLC task end to end with one command ("build and test next"): claim, minimal context package, isolate, implement test-first, verify, request approval, save evidence and a portable handoff. Use when the user says "build and test next", "do TASK-####", or asks to implement planned work.
---

# Build and test next

1. Make sure telemetry identity is set: `export AIDLC_AGENT=<your-agent-id> AIDLC_MODEL=<model>`.
2. Run **`./aidlc build-and-test next`** (or `--task TASK-####`). It runs steps 1–8 (state, readiness, policies, task selection,
   dependencies, context package, agent selection, isolated branch) and stops at step 9 with "your turn".
   - If it halts (✋), read the reason: blocked dependency, budget, CONFLICT in context, lock, or kill switch. Fix it or report it to the human.
3. Read **only** `.aidlc/state/tasks/<TASK>/context-package.md`. Load "on demand" files only if needed, and log each expansion in `log.md`.
   Resolve any ⚠️ warnings first (stale or conflicting context).
4. For each acceptance criterion: write the failing test (RED), implement (GREEN), refactor. Stay within `touches`.
   Discovered work becomes `./aidlc task new --title "…" --discovered-from <TASK>`, never a silent edit.
5. Log decisions as `DECISION: …` and assumptions as `ASSUMPTION: …` in `log.md`. Use versioned docs (`analysis/docs-index.md`).
   Blocked by an error? Run `./aidlc blocker <TASK> --log <file>` and follow the checklist.
6. Commit with Conventional Commits + trailers (`Task:`, `Agent:`, `Model:`, `Role:`).
7. Run **`./aidlc build-and-test next`** again. It verifies (gates by change type + acceptance), requests Gate 2 approval, checks integration,
   commits evidence and writes `handoff.yaml`. If verification fails, read `test-report.md`, fix, commit and run it again.
8. Push the task branch and open a PR from the template. Report to the human: steps covered (titles + files), summary of all files changed, test results.

Never: approve, merge, unpause, override gates, edit acceptance criteria text, delete tests, push to the base branch.
Stop rules: 3 failed attempts on the same error, estimate > 3 mandates, or a 🔴 question → `./aidlc task block <TASK> --reason "…"` + `./aidlc handoff <TASK>`.

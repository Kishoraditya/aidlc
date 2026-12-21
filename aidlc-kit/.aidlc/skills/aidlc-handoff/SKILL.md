---
name: aidlc-handoff
description: Transfer an in-progress AI-DLC task to another session, agent, or LLM without losing context, or accept one with a read-back. Use when ending a session mid-task, when context is ~70% full, when switching models, or when starting a task that has handoff.json.
---

# Handoff / take over a task

## Sending
1. Commit WIP to the task branch. Know whether the tests pass or fail, and why.
2. `python3 .aidlc/scripts/handoff.py write TASK-#### --from <agent> [--to <agent>]`, which pre-fills sha, branch and AC status.
3. Edit `handoff.json`: `state_summary`, `next_steps` (exact commands), `decisions`, `assumptions`, `gotchas`, `context_delta`.
   Write model-neutral prose, as if briefing a new senior engineer. No tool-specific tricks.
4. Release the lock. Optionally `msg.py send --type handoff --to <agent>`.

## Receiving
1. Read `handoff.json` before anything else, then the context pack plus the `context_delta` files.
2. `python3 .aidlc/scripts/handoff.py accept TASK-#### --by <agent> --summary "<goal; state; next step; risks>"`.
   This records the read-back and checks the git SHA. On a mismatch, stop and ask.
3. Acquire the lock and continue with `aidlc-build-task` from step 4.

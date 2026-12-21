---
name: aidlc-fast
description: Build several small AI-DLC tasks together as one batch (one branch, one verification run, one PR, one human approval) with ./aidlc fast, and see what can run in parallel with ./aidlc waves. Use when the user wants to go faster, says the process is slow, asks to do the next few tasks, or when several ready XS/S tasks touch different files.
---

# Fast lane: a wave of small tasks as one batch

Process: `.aidlc/process/41-fast-lane-autonomy-and-windows.md`.

1. `./aidlc waves` shows the plan in waves. `./aidlc fast --dry-run` shows which ready tasks would join the next batch.
2. `./aidlc fast` claims them on one branch and prints the brief (`.aidlc/state/batches/BATCH-….md`).
3. For each task in the brief: read ONLY its context package, write failing tests first, implement, stay inside its
   `touches`, commit with trailers (Task/Agent/Model/Role). The tasks touch different files: if your harness has
   sub-agents or worktrees, do them in parallel.
4. Run `./aidlc fast` again. It verifies every task (repository gates once, acceptance per task). If one fails,
   fix it and run again, or `./aidlc fast drop TASK-…` to send it back to the queue.
5. When it says verified: push, `./aidlc pr open BATCH-…`, and tell the human to review the one PR and run
   `./aidlc approve BATCH-… --by human:<name>`.

Never edit acceptance criteria, never delete tests, never approve, never push to main. L/M/R tasks are not in the
fast lane: use `./aidlc build-and-test next` for them. `./aidlc autonomy explain TASK-…` says why a task is or isn't.

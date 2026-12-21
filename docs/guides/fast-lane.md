# Fast lane and batches

**Bottom line:** small, independent tasks are built together on one branch, verified with the repository gates run
once, evaluated one by one, and reviewed by a human once for the whole wave. Nothing is skipped per task: Gate 1,
criteria, evidence, the evaluator and the ledger still apply to each. When a shared gate fails, `fast bisect` finds
the task that broke it.

## When to use it

| Use the fast lane | Keep the full pipeline |
|---|---|
| a backlog of XS to M tasks with clear criteria | anything R; L unless you chose the fast preset |
| tasks that do not touch the same files | tasks that depend on each other inside the wave |
| strong tests, so a batch failure is visible | weak or slow test suites |

## Turn it on

```bash
./aidlc fast on --by human:you          # the fast preset + fast plan profile, one human step (in the ledger)
./aidlc autonomy                        # see what changed per risk class
```

Without `fast on`, the default *balanced* preset already batches XS to M with a review budget of 10.

| Preset | Batches up to | Review budget per batch | Auto-approved |
|---|---|---|---|
| careful | XS (fast lane off) | — | nothing |
| balanced (default) | M | 10 | nothing |
| fast | L, each L as its own flagged commit | 16 | XS after a passing evaluation (still merged by PR) |

R never batches, in any preset.

## Plan, build, review

```bash
./aidlc fast plan "Add CSV and PDF export to reports, with tests"   # planner model writes the epic; lint feedback ≤2 rounds
./aidlc fast plan --from plan.json                                   # or bring a plan (generic plan JSON)
./aidlc waves                                                        # which tasks can run side by side
./aidlc fast go                                                      # wave after wave
```

Or step by step:

```bash
./aidlc fast                     # claim the next wave as one batch (BATCH-…), build context packages
# … builders implement each task, each commit with its own "Task: TASK-####" trailer …
./aidlc fast                     # again: gates once, criteria per task, evaluator per task, one state commit
./aidlc pr body BATCH-…          # the PR description
./aidlc approve BATCH-… --by human:you
```

Headless, in parallel worktrees: `./aidlc fast --run --parallel 3`.

## When the batch fails

A task's own criteria failing names that task. A **shared** gate failing (the whole unit suite, lint) makes every
task look guilty. Bisect it:

```bash
./aidlc fast bisect                 # default gate: unit
./aidlc fast bisect --gate lint
./aidlc fast bisect --drop          # also revert the culprit's commits and return it to the queue
```

```text
bisecting 3 task(s) on gate 'unit' (python3 -m pytest -q) from 4f2c9e1a77
  ❌ TASK-0012 fails 'unit' on its own
  5 gate run(s)
```

How it works: for a subset of tasks, a throwaway worktree is made at the batch's merge base and only those tasks'
commits (found by the `Task:` trailer) are cherry-picked onto it, then the gate runs. The set is halved until each
culprit is a single task. If both halves pass but the whole fails, the pair is reported as an **interaction**: review
those tasks together. If the gate fails on the base itself, no task is blamed.

`--drop` makes one revert commit per culprit on the batch branch (no history rewrite), returns the task to the
queue, and tells you to run `./aidlc fast` again. It never approves, merges or pushes.

For scripts and other branches:

```bash
./aidlc fast bisect --base main --head my-branch --task TASK-1 --task TASK-2 --gate-cmd "npm test" --json
```

## Other batch commands

| Command | What it does |
|---|---|
| `./aidlc fast status` | the open batch and its tasks |
| `./aidlc fast drop TASK` | take one task out (back to the queue; its code stays on the branch) |
| `./aidlc fast abort` | return every task to the queue |
| `./aidlc fast off --by human:you` | back to balanced |

## Good practice

- Size batches to your review capacity, not to the agent's speed (`fast.max_mandates`).
- Commit each task separately with its trailer: bisection and `drop` depend on it.
- Read the L commits line by line; the PR flags them.
- Watch `./aidlc outcomes`: review wait and fix rounds should fall; scope vetoes should stay near zero.

Reference: process documents [41](../../aidlc-kit/.aidlc/process/41-fast-lane-autonomy-and-windows.md),
[42 §1, §3](../../aidlc-kit/.aidlc/process/42-harness-v4.md), [43](../../aidlc-kit/.aidlc/process/43-first-users.md).

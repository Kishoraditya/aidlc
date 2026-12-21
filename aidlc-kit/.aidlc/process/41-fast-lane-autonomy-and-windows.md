# 41. Going faster: waves, the fast lane, autonomy you can manage (v3.5)

The pilot that used this kit to build a product found that the controls were right, but the plumbing around them
made a small task slower than writing it: a 15-step pipeline, ~6 state commits, one PR and one review per task.
v3.5 keeps every control and removes the repetition.

## 1. See what can run at the same time: `./aidlc waves`

The plan is split into **waves**. A wave holds tasks that do not depend on each other and do not touch the same
files, so they can be built side by side. Tasks with `parallel_safe: false` (migrations, lockfiles) stand alone.

```
Wave 1 · 3 task(s) side by side · longest 2 mandate(s)
   TASK-0004  Add the settings screen     ready   risk S  size 2  ⚡ fast lane
   ...
One at a time: 23 mandate(s). Wave by wave: 9 mandate(s) (≈2.6× faster with enough agents)
```

## 2. Build a wave as one batch: `./aidlc fast`

```
./aidlc fast                 # claims the next ready ⚡ tasks as ONE batch on ONE branch, builds their context packages
  … implement them (in any order, or in parallel with sub-agents / worktrees), commit …
./aidlc fast                 # verifies the batch, requests ONE approval, commits state ONCE
./aidlc pr open BATCH-…      # one PR (or ./aidlc pr body BATCH-… for the text)
./aidlc approve BATCH-… --by human:<you>      # one review, one approval: every task is approved and bound
```

Headless: `./aidlc fast --run --parallel 3` builds each task with the configured agent in its own git worktree,
three at a time, merges each into the batch branch (a task whose changes conflict goes back to the queue), then
verifies. Stuck on one task: `./aidlc fast drop TASK-…`. Give up: `./aidlc fast abort`.

| Shared per batch | Still per task |
|---|---|
| branch, repository gates (lint, types, tests, secrets, architecture: run **once**), state commit, PR, review | Gate 1, dependencies, budgets, capabilities, blast-radius cap, autonomy and sandbox, context package, acceptance criteria, evidence, ledger entry, approval binding |

Who gets in: risk ≤ `fast.max_risk` (default S), not an independent-review class, not L0/L1. Everything else uses
`./aidlc build-and-test next`, which also got lighter: state is committed **once per task** (`state.commit: "gate"`;
`"step"` restores the old behaviour), and a run whose task is already finished is never resumed.

## 3. Autonomy you can see and change: `./aidlc autonomy`

```
./aidlc autonomy                                  # policy per risk class: level, fast lane, auto-approval, review
./aidlc autonomy explain TASK-0007                # why this task gets its level (contract → risk → blast radius → cap)
./aidlc autonomy preset careful|balanced|fast --by human:<you>
./aidlc autonomy set --risk M --level L3 --fast-max-risk M --auto-approve XS --by human:<you>
./aidlc autonomy task TASK-0007 --level L1 --by human:<you>
```

| Preset | Cap | XS | S | M | L | R | Fast lane | Auto-approve |
|---|---|---|---|---|---|---|---|---|
| careful | L2 | L2 | L2 | L1 | L1 | L0 | off | none |
| **balanced** (default) | L3 | L2 | L2 | L2 | L1 | L0 | XS, S | none |
| fast | L4 | L4 | L3 | L3 | L2 | L1 | up to M | XS |

A task's level is the **lowest** of: its contract's `autonomy:` (empty = from its risk class), its risk class, its
blast-radius cap and the repository cap. L and R work is never auto-approved and R never runs above L2. Changes
are human-only, recorded in the ledger, and change the policy hash (approvals bound to the old policy must be given
again). L3/L4 run unattended in sandbox S3/S4, which need a filtering egress proxy (`sandbox.egress_proxy`).

## 4. One page for people: `./aidlc report`

`STATUS.md` (commit it) and `.aidlc.local/visuals/status.html`: MVP scope from the PRD with progress per feature,
every epic and task with status, owner and PR, blockers and 🔴 questions, approvals waiting, open batches, the next
waves, health and the autonomy policy. `.aidlc/state/backlog.md` is generated from the same data. `./aidlc sync`
refreshes both.

## 5. Merges, approvals and the ledger

* **Approvals survive merging main.** If the task's own changes are identical after main is merged in, the approval
  still holds. A change to the task's files, its acceptance, its evidence or the policy still voids it.
* **The ledger never forks.** `aidlc init` registers a git merge driver: main's entries stay as they are, the
  branch's are re-chained after them. A ledger that was already forked: `./aidlc ledger rebase`.
* **Approvals are not stranded.** `./aidlc approve … --commit` commits the record (on a new branch when you are on
  main). PRs that only change plans or state need no TASK id; CI checks the graph and the criteria instead.
* **Stale local main.** Diffs and bindings use `origin/<base>` unless your local base has unpushed commits.

## 6. Windows and mixed teams

Supported human shell on Windows: **Git Bash** (from Git for Windows). The kit finds Git Bash itself (never the WSL
stub in System32; override with `AIDLC_BASH`), runs every verify and gate command through bash (never cmd.exe),
re-runs itself in Python's UTF-8 mode, writes LF everywhere, and hashes paths and content the same way on every
OS, so approvals given on Windows are valid on Linux. `.gitattributes` (installed) sets `* text=auto eol=lf`;
`aidlc git-setup` records executable bits in git so a Windows commit cannot drop them, and installs a pre-push
guard so an agent session can never push to main even where the host has no branch protection.

## 7. When you change the kit itself

`./aidlc kit patch add "why"` records the files you changed and the diff (`.aidlc.local/kit-patches/`);
`./aidlc kit patch export` writes one file to send to the kit's maintainers. Then a human runs `./aidlc lock`.

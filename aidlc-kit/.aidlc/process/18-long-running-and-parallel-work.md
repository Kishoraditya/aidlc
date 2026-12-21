# 18 — Large Volumes of Unblocked Work: task graph, parallel agents, long-running loops

## 1. The task graph (what makes work "unblocked")

Every task contract's front-matter is a node in a dependency graph:

```yaml
blocked_by: [TASK-0003]       # hard dependency (affects readiness)
related: [TASK-0009]          # soft link
discovered_from: TASK-0002    # found while doing another task
touches: ["src/ingest/**", "tests/ingest/**"]   # files it may modify
parallel_safe: true           # no shared global state (migrations, lockfiles, config) → can run concurrently
```

`python3 .aidlc/scripts/ready.py` computes **ready work**: status `ready`, every `blocked_by` is `done`, nothing else
`in-progress` overlaps on `touches:`, and the kill switch is off. It also detects cycles and prints the critical path.
`ready.py --json` gives the orchestrator a machine-readable list. `ready.py --lanes N` groups ready tasks into N non-overlapping lanes for N parallel agents.

> Want a stronger task store? [Beads](https://github.com/steveyegge/beads) (`bd`) is a git-backed graph issue tracker built for agents, with
> the same ideas (blocks / related / parent-child / discovered-from, `bd ready`). Record the switch in an ADR and point `AGENTS.md` to it. The process stays the same.

## 2. Decomposing for parallelism

When the planner decomposes (see `02`), it also:
1. Builds a **walking skeleton** first: the thinnest end-to-end slice, which unblocks everything else.
2. Puts **contracts before implementations**: interface/schema tasks (OpenAPI, Pydantic models, DB schema) come first, so dependents can build against stubs in parallel.
3. Minimises `touches:` overlap. Shared files (routers, registries, lockfiles, migrations) get **one owner task** per group.
4. Marks `parallel_safe: false` for migrations, dependency bumps and global config.
5. Gives each lane its own fixtures and test data. No shared mutable test databases.

## 3. Running agents in parallel (when enabled by ADR; the default is one agent at a time)

- **Isolation:** one git **worktree** + branch per agent per task (`git worktree add ../wt-TASK-0004 -b feat/TASK-0004-x`).
- **Claiming:** `ready.py --claim TASK-0004 --agent codex` sets `owner` and `in-progress` (commit that to `main` or a coordination branch; first wins).
- **Integration:** a merge queue (or rebase-then-merge), one PR per task. Re-run gates after rebase.
- **Conflict:** an overlapping change detected after the fact goes to the *later* PR to resolve. Semantic conflicts go to the conflict ladder (`13`).
- **Cost:** multi-agent runs use many times more tokens than single-agent chats. Parallelise only truly independent work, and track `cost_usd` per task.

## 4. Long-running and autonomous work (L4)

Patterns adopted from Anthropic's long-running harness research and the "Ralph" loop technique:

| Practice | How it shows up in this kit |
|---|---|
| An **initializer** turns a spec into a complete, testable feature list before any coding | The planner writes `acceptance.json` per task, with every criterion `"passes": false` |
| Agents may **only flip `passes`**. They never delete or reword criteria | `check-aidlc.py` fails if criteria shrink. Changing a criterion needs a human |
| **One feature per iteration**, commit, and update a progress file | One task per loop iteration. `log.md` + `handoff.json` are the progress file |
| Each iteration starts **fresh** and orients from disk (git log, progress, tests) | Boot sequence in `AGENTS.md` + read-back |
| **Completion is decided by deterministic gates**, not by the model | `loop.sh` stops a task only when `make test` etc. pass and `acceptance.json` is all `true` |
| A **learnings** section carries institutional memory across iterations | `state/learning-log.md` is read at boot |

`./.aidlc/scripts/loop.sh --agent "<headless agent command>" --max-iterations 10 --max-tasks 5` runs the loop.
It requires a sandbox/container, refuses to run on `main`, and stops on the `STOP` file, a budget limit or 3 consecutive failures.

**Use loops for mechanical, well-specified work** (migrations, test backfill, lint/type fixes, codemods). Don't use them for design or UX decisions.

## 5. Working unattended without blocking

When an agent hits a question at L3/L4:
1. Write it to `questions.md` with a recommended default and mark it 🔴 or non-blocking.
2. If it's **non-blocking and two-way**, proceed with the recommended default, tag it `ASSUMPTION`, and move on.
3. If it's **blocking or one-way**, mark the task `blocked`, `msg.py send --type block`, and pick the next ready task (never idle-wait).

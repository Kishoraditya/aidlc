---
name: aidlc-decompose
description: Turn a human query or feature request into AI-DLC epics, stories and ≤3-mandate Task Contracts with context packs, acceptance.json and a dependency graph. Use when the user asks to build, plan or break down any non-trivial request.
---

# Decompose a query (AI-DLC Inception)

1. Read `AGENTS.md`, `.aidlc/state/project-context.md`, the latest 20 lines of `.aidlc/state/learning-log.md`.
2. **Classify** the request XS/S/M/L/R (`.aidlc/process/01-lifecycle.md`). Round up if unsure.
3. **Restate** the goal in one sentence plus the success metric. List every `ASSUMPTION:`.
4. **Five Whys** to the root need. Write `.aidlc/state/tasks/EPIC-###/intent.md` (skip for XS/S).
5. **Questions**: write `questions.md` (multiple choice + your recommendation). Stop if any 🔴 blocking question is unanswered.
6. **Search first**: existing modules, OSS packages, MCP servers (`.aidlc/process/09-open-source-policy.md`).
7. **Slice** with the toolkit in `.aidlc/process/02-task-decomposition.md`: walking skeleton first, contract-first, SPIDR, INVEST, EARS acceptance criteria.
8. For each task run `.aidlc/scripts/new-task.sh "<title>" <type> <size> <risk>` and fill in:
   - `contract.md` (incl. `blocked_by`, `touches`, `parallel_safe`, `role`, `autonomy`)
   - `context-pack.md` (minimum files to load)
   - `acceptance.json` (one EARS entry per AC, all `passes: false`, each with a `verify` command)
9. Run `python3 .aidlc/scripts/ready.py --check` (no cycles, no unknown deps), then `ready.py --lanes 2` to see parallelism.
10. Update `.aidlc/state/backlog.md` in groups (bolts), log `plan` events, and request **Gate 1** from the human.

Never write product code in this skill.

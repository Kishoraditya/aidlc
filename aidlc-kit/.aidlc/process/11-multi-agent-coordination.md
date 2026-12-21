# 11 — Multi-Agent Coordination

## Default mode: one agent at a time

Until the team scales up, **exactly one agent works on the codebase at a time**, enforced by `.aidlc/state/LOCK`.

```bash
.aidlc/scripts/lock.sh acquire claude-code TASK-0042   # writes agent, task, timestamp
.aidlc/scripts/lock.sh release
.aidlc/scripts/lock.sh status
```

- A stale lock (> 24h with no commits) may be broken **by a human only**.
- The LOCK file is committed on the working branch, so it's visible in PRs.

## Scaling up to parallel agents (when enabled by ADR)

| Concern | Rule |
|---|---|
| Isolation | One git **worktree** + one branch per agent per task |
| Claiming | A task is claimed by setting `owner:` in `contract.md` + `backlog.md` in a tiny PR / commit to `main` (first wins) |
| Conflicts | Tasks touching the same files are never in progress concurrently (the contract lists `touches:` paths) |
| Specialisation | Optional roles: **planner** (Inception), **builder** (Construction), **reviewer** (an AI pre-review before the human), **tester**, **doc-keeper** |
| Cross-review | A different agent/model pre-reviews a PR before the human reviews it (reduces self-grading bias) |
| Communication | Only via repo files (`questions.md`, `handoff.md`, PR comments). No hidden channels. |

## Handoffs (between sessions, agents or humans)

Write `TASK-####/handoff.md` (template provided): state, what's done, what's next, open questions, gotchas, and exact commands to resume.
The next agent reads `handoff.md` **first**.

## Tool-agnostic

Claude Code, Codex, Gemini CLI, Kiro, Cursor and Copilot all read `AGENTS.md` (directly or via the pointer files).
Model-specific tricks don't belong in process docs.

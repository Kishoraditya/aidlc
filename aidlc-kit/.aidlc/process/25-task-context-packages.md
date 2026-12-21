# 25 — Task Context Packages (precise context per task)

> Don't give every agent the entire project. Give each task a **context package**: the minimum sufficient, provenance-tagged context.
> **Context isolation ≠ knowledge isolation.** Shared contracts, accepted decisions, dependency outcomes and reusable facts relevant to the task are always included as summaries.

Built by `aidlc context TASK` (and automatically by step 6 of `build-and-test next`) into `context-package.md` (what the agent reads) + `context-package.json` (metadata).

| Section | Contents | Source |
|---|---|---|
| Objective | What must be accomplished | contract → Goal |
| Scope | What can and cannot change (`touches`, non-goals) | contract |
| Dependencies | Outcomes of required previous tasks (status, verification, handoff summary), not their history | dependency task folders |
| Architecture | Only the sections/ADRs relevant to the touched paths and task keywords | architecture.md, decisions/ |
| Files | Pack files + touched files (inline when high relevance and within budget) + importers (on demand) | context-pack.md, git, module graph |
| Standards | Enterprise and project rules **for these file types** (`applies_to`) | enterprise/*.md, project-context Conventions |
| Contracts | APIs, schemas, migrations, protos touching this task | `contracts_globs` |
| Tests | Acceptance criteria (EARS + verify command) and existing related tests | acceptance.json, tests/ |
| Risks | Risk class, autonomy, blocking questions, blockers, flaky tests nearby | questions.md, blocker-*.md, flaky.json |
| Evidence | Previous verification, handoff, DECISION/ASSUMPTION lines | verification.json, handoff.json, log.md |
| Knowledge | Reusable facts matching the task (with source/confidence/expiry) | knowledge/facts.jsonl |
| Completion | Exact Definition of Done incl. required gates for these changes | DoD + gate selection |

## Mechanics
- **Budgets:** `budgets.context_tokens` (default 24k) for the package and `budgets.task_tokens` / `task_cost_usd` for the whole task. The pipeline halts if a task exceeds its budget, and only a human raises it.
- **Relevance scoring:** deterministic scores (pack 1.0 · acceptance 1.0 · touched 0.95 · contract 0.85 · dependency 0.8 · ADR 0.75 · standard 0.7 · test 0.7 · architecture 0.65 + keyword/path boosts · fact 0.6 · importer 0.5). Content is inlined highest-score-first until the budget is used. Everything else is listed **on demand**.
- **Provenance:** each item records source path, tier (human > adr > process > contract > enterprise > project > code > inference), git sha and last-modified date.
- **Conflict / outdated detection:** referenced ADRs that are not accepted, missing dependencies or files, expired facts, enterprise docs past `review_by`, and docs much older than the code they describe are listed at the top of the package. A `CONFLICT` halts the pipeline until resolved (`aidlc-resolve-conflict`).
- **Automatic compaction:** `aidlc compact TASK` keeps the last N log entries plus every DECISION/ASSUMPTION/BLOCKER line, and archives the full log to Layer 2. Agents also compact at ~70% context and continue in a fresh session via handoff.
- **Task-specific memory:** the task folder (log, questions, decisions, verification, handoff). **Reusable project knowledge:** `knowledge/facts.jsonl`.
- **Explicit handoff packages:** `handoff.yaml/json` (process/15, `aidlc handoff`).
- **Expansion rule:** reading anything not in the package is allowed, but must be logged in `log.md` with a reason. Many expansions mean the package or contract was poor, and that is tracked in metrics.

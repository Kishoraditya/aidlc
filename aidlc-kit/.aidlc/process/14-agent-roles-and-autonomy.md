# 14 — Agent Roles, Responsibilities and Autonomy Levels

Roles are **hats, not products**. Any agent (Claude, Codex, Gemini, Kiro, Copilot, a local model) can wear any hat
if it's registered in `.aidlc/agents/registry.yaml` with that role. One session wears **one hat at a time**.

## Role catalogue

| Role | Owns | Reads | Writes | Must not | Log/trace type |
|---|---|---|---|---|---|
| **orchestrator** | Picks ready work, dispatches, merges results, keeps the backlog true | backlog, ready graph, mailbox | backlog, mailbox, LOCK | Write product code | `orchestrate` events, dispatch spans |
| **planner** | Inception: intent, questions, PRD, decomposition, context packs | everything needed for scoping | `EPIC-*`, `TASK-*/contract.md`, `context-pack.md`, `acceptance.json` | Implement | `plan` events + decision lines |
| **architect** | Design, ADRs, `architecture.md`, threat model (M/L/R) | architecture, ADRs, code structure | ADRs (proposed), tech-design, threat-model | Accept its own ADR | `decision` events |
| **builder** | Implements one task, test-first | its context pack | code, tests, task log | Edit outside `touches:`, change acceptance criteria | `build` events, tool spans |
| **tester** | Writes and extends tests, adversarial cases, fills the test report | contract, code under test | tests, `test-report.md`, `acceptance.json` passes (via gate) | Weaken or delete tests | `test` events with counts |
| **reviewer** | Pre-reviews a PR before the human: correctness, scope, DoD | the diff, contract, test report | PR review comments, `review.md` | Approve or merge, review its own work | `review` events with a verdict |
| **security** | SAST triage, threat model check, secrets, deps, agent-permission review | diff, policy, deps | security notes, findings | Silence findings without an ADR | `security` events |
| **doc-keeper** | Keeps CHANGELOG, architecture, README and the learning log in sync | merged PRs | docs (A/C changes only) | Make X/R doc changes without an ADR | `docs` events |
| **release** | Prepares the release, notes, version, rollback plan | CHANGELOG, tags | release PR | Deploy to production without Gate 3 | `release` events |

Small teams collapse roles: **planner + architect**, **builder + tester**, **reviewer + security**. Never collapse **builder** with **reviewer** for the same task.

## Autonomy levels (per risk class: `./aidlc autonomy`; a task may override in `contract.md` → `autonomy:`)

Since v3.5 the level comes from the task's risk class (preset *balanced* by default; humans change it with
`./aidlc autonomy preset|set`), capped by the blast radius and the repository cap; the lowest wins. See process/41.

| Level | Name | Agent may | Human does | Use for |
|---|---|---|---|---|
| **L0** | Suggest | Propose only (plan, diff in a comment) | Makes every change | R-class, unfamiliar domains |
| **L1** | Supervised | Edit and run locally. Each risky command is approved | Watches live | First tasks in a new repo |
| **L2** | Gated (**default**) | Do a whole task on a branch and open a PR | Reviews the PR (Gate 2) | Most S/M tasks |
| **L3** | Batch | Run a task group unattended in a sandbox, opening one PR per task | Reviews PRs in batch | Well-specified groups with strong tests |
| **L4** | Autonomous loop | Loop over ready tasks until gates pass or the budget ends (`18-long-running-and-parallel-work.md`) | Sets the budget and reviews the output | Mechanical work: migrations, test backfill, lint fixes |

**Least agency** (from the OWASP Agentic Top 10): give the lowest level that gets the job done. Raise levels per task, never globally.
L3/L4 require: sandbox or container, scoped token, no production credentials, all gates in CI, and an iteration and cost budget.

## Capability ≠ authority

`registry.yaml` lists what each agent **can** do (model, tools, context size, strengths).
`policy/permissions.yaml` lists what each **role** is **allowed** to do. Authority always comes from the role, never from the model's capability.

## Picking the agent/model for a role

| Need | Prefer |
|---|---|
| Long-horizon planning, large-context reading | The model with the largest reliable context and the best reasoning |
| Fast mechanical edits | A cheaper, faster model |
| Review / judge | A **different model family** from the builder (reduces self-preference bias) |
| Security review | The strongest model + deterministic scanners (never the model alone) |

Record the choice in the session log (`model:`) so metrics can compare models per role.

# 01 — Lifecycle: Inception → Construction → Operations

AI-DLC replaces sprints with **bolts**: short cycles measured in hours or days, not weeks.
The workflow is **adaptive**. Stages are selected and their depth is set by the request's size and risk.

## Step 1: Classify the request (always first)

| Class | Examples | Stages run | Gate 1 needed? |
|---|---|---|---|
| **XS: trivial** | typo, copy change, config value | Construction only (1 task, abbreviated contract) | No (PR review suffices) |
| **S: small** | bug fix, small feature in one module | Light Inception (contract + questions) → Construction | Yes, lightweight |
| **M: medium** | feature across modules, new endpoint + UI | Full Inception (PRD-lite, decomposition, design note) → Construction | Yes |
| **L: large** | new service, new integration, data model change | Full Inception + PRD + Tech Design + ADRs → Construction (task groups) → Operations | Yes, plus architecture review |
| **R: risky** | auth, payments, PII, migrations, infra, deletes | Same as L plus a threat model + rollback plan | Yes, plus a named expert |

Write the classification and the reason at the top of the first task log. If unsure, round **up**.

## Phase 1: Inception (WHAT and WHY)

| Stage | Output (file) | Skip when |
|---|---|---|
| 1.1 Intent capture | `tasks/EPIC-###/intent.md`: problem, user, success metric | XS |
| 1.2 Clarifying questions | `questions.md`: multiple-choice where possible, answered **in the file** by a human | XS |
| 1.3 Workspace scan | Update `state/project-context.md` if it's stale (brownfield) | Context is fresh |
| 1.4 Requirements | `templates/prd.md` (M: PRD-lite, L/R: full) | XS, S |
| 1.5 User stories | `templates/user-story.md` with acceptance criteria (Given/When/Then) | XS |
| 1.6 Design | `templates/tech-design.md` + ADRs (L/R) or a design note in the contract (M) | XS, S |
| 1.7 Decomposition | Task Contracts + ordering in `backlog.md` (see `02-task-decomposition.md`) | Never |
| ◆ **Gate 1** | Human approves the plan in `questions.md` / PR comment / chat, recorded in the epic log | XS |

## Phase 2: Construction (HOW), a loop per task

```
claim(lock) → load context pack → write/extend tests (RED) → implement (GREEN)
→ refactor → verify gates → update docs/ADR/architecture → task log + test report
→ open PR → ◆ Gate 2 human review → address comments → merge → release lock
```

Verify gates (all must pass locally **and** in CI): lint · typecheck · unit · integration · security scan · coverage ≥ threshold.

## Phase 3: Operations (RUN and LEARN)

| Stage | Output |
|---|---|
| 3.1 Release | `CHANGELOG.md` entry (SemVer), tag, release notes |
| ◆ **Gate 3** | Human approves the production deploy (always for R-class) |
| 3.2 Observe | Logs/metrics/traces checked against the success metric in `intent.md` |
| 3.3 Learn | `templates/postmortem.md` for incidents. One line per insight in `state/learning-log.md` |

## Cadence

- **Bolt** = one task group (≈1–3 tasks, ≤ 1 day). Humans review at the end of each bolt.
- **Mob elaboration** (humans + AI, 30–60 min) for L/R Inception: AI proposes, humans challenge.
- **Weekly**: backlog grooming, learning-log review, process retro (Start / Stop / Continue).

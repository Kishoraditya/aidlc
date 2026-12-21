---
id: TASK-0000
title: <imperative, specific title>
type: feat | fix | refactor | docs | test | chore | security | perf
epic: EPIC-000          # or none
story: <story id/title> # or none
status: draft           # draft | ready | in-progress | in-review | done | blocked | dropped
size_mandates: 1        # 1 (≤4h) | 2 (6–10h) | 3 (~2d). Never > 3
risk_class: S           # XS | S | M | L | R
owner: unassigned       # agent or human name
blocked_by: []          # [TASK-0001]  hard deps (affect readiness)
related: []             # soft links
discovered_from:        # TASK-#### if found while doing another task
touches: []             # paths/globs this task will modify (conflict detection)
parallel_safe: true     # false for migrations, lockfiles, global config
role: builder           # primary role (see process/14)
autonomy:               # empty = from the risk class (./aidlc autonomy); or L0 suggest | L1 supervised | L2 gated | L3 batch | L4 loop
reuses: []              # open-source components this builds on: [name@version (Licence)], checked at plan --validate
budget: {max_iterations: 10, max_cost_usd: 5}
created: YYYY-MM-DD
---

# TASK-0000: <title>

## Goal (one sentence)
<What outcome, for whom, and why now.>

## Scope
- In: …
- **Non-goals:** …

## Acceptance criteria (testable)
- **AC-1** Given … When … Then …
- **AC-2** Given … When … Then …
- **AC-3 (failure path)** Given … When … Then … (error handled, logged)

## Approach (design note)
<3–8 bullets. Link tech-design / ADR for M+.>
- Reuse / OSS considered: <package or module> because …

## Test plan
| AC | Test level | Test name / file |
|----|-----------|------------------|
| AC-1 | unit | tests/… |

## Steps (2–15 minutes each, written for a builder with no other context; required for M and above)
1. …

## Dependencies (why each blocked_by; what this task needs from it)
- …

## Risks and rollback
- Risk: … → Mitigation: …
- Rollback: revert PR / feature flag `…`

## Non-functional requirements
- Performance: … · Security: … · Observability: logs/metrics added …

## Definition of Done
See `.aidlc/process/12-definition-of-done.md`.

# Concepts

**Bottom line:** a request becomes **task contracts**; a human approves the plans at **Gate 1**; an agent builds each
task inside its **boundary**; aidlc **verifies** every criterion and **evaluates** the change; a human approves at
**Gate 2**; every decision goes into a **hash-chained ledger**. How much ceremony a task gets depends on its **risk
class**, and how much an agent may do alone depends on the **autonomy** level for that class.

## The lifecycle

```mermaid
flowchart LR
  R[Request] --> P[plan: task contracts]
  P --> L{plan lint}
  L -- template or thin --> P
  L -- passes --> G1[Gate 1: human approves plan]
  G1 --> B[build inside the task boundary]
  B --> V[verify: gates once, each criterion fresh]
  V -- fails --> B
  V --> E[evaluate: rules, hold-out tests, reviewer model]
  E -- blocker --> B
  E -- pass --> G2[Gate 2: human approves the change]
  G2 --> M[merge, sync, outcomes]
```

Every arrow above is code, not advice. The two diamonds that loop back are where most review load disappears.

## Task contract

One folder per task: `.aidlc/state/tasks/TASK-####/`.

| File | Holds |
|---|---|
| `contract.md` | front matter (status, risk, touches, dependencies, owner) and the plan: goal, scope, non-goals, approach, steps, test plan, risks with rollback |
| `acceptance.json` | the criteria: EARS text, kind (happy, failure, edge), a targeted verify command, whether it passes |
| `context-package.md` | what the builder reads first, built for this task |
| `boundary.json` | the write and read sets ([context layer](context-layer.md)) |
| `verification.json`, `test-report.md` | the last verification, bound to a tree hash |
| `evaluation.json`, `review.md` | the evaluator's findings |
| `approval-binding.json` | what a human approval was bound to |
| `log.md`, `questions.md`, `events.jsonl`, `state.jsonl` | progress, open questions, events and every state transition |

## EARS criteria

Criteria use the EARS patterns so a test can check them:

- WHEN *trigger* THE *system* SHALL *response* (happy path)
- IF *bad condition* THEN THE *system* SHALL *response* (failure path; every task needs one)
- WHILE *state* THE *system* SHALL … · WHERE *feature* THE *system* SHALL …

Each criterion has its own verify command (one test, not the whole suite; from risk M a whole-suite command is an error).

## Risk classes

| Class | Meaning | Plan depth at Gate 1 | Batched? (balanced preset) |
|---|---|---|---|
| XS | trivial, reversible | goal, scope, ≥2 criteria with a failure path | yes |
| S | small, local | + non-goals, test plan | yes |
| M | several files or a behaviour change | + approach (≥2 points), risks with rollback, steps | yes |
| L | cross-cutting or user-visible risk | + approach ≥3 points | fast preset only, as its own flagged commit |
| R | regulated, security-critical or irreversible | + a linked ADR or design | never; always a human at every gate |

`risk_rules` in the config raise a class automatically for risky paths (auth, payments, migrations, …); they never
lower it.

## Gates

| Gate | When | Who | What it checks |
|---|---|---|---|
| Gate 1 | before any build | a human (`approve plan`) | the plan passes lint: no templates, depth by risk, criteria, touches, dependencies |
| Verification | after the build | code | required repository gates (tests, lint, secrets, dependencies, architecture…) once, then each criterion's own command, at the committed tree |
| Evaluation | before the human sees it | code (+ optional reviewer model) | scope veto, criteria fresh and passing, hold-out tests, weakened tests, size budget, plan still complete |
| Gate 2 | after evaluation passes | a human (`approve TASK`) | you review the diff; the approval is bound to it |
| Gate 3 | deploy (optional) | a human | release and rollout checks (`./aidlc deploy`) |

## Autonomy

Each risk class maps to a level, and the lowest of (contract, risk class, blast radius, repository cap) wins:

| Level | Agent may | Human |
|---|---|---|
| L0 Suggest | propose only | makes every change |
| L1 Supervised | edit and run locally; risky commands approved | watches |
| L2 Gated (default) | do a whole task on a branch and open a PR | reviews at Gate 2 |
| L3 Batch | run a group unattended in a sandbox | reviews in batches |
| L4 Loop | loop over ready tasks until gates pass or the budget ends | sets the budget, reviews output |

Presets (`./aidlc autonomy preset careful|balanced|fast --by human:you`): **careful** (no batches beyond XS),
**balanced** (default: batches up to M, review budget 10), **fast** (batches up to L, XS auto-approved after a passing
evaluation, review budget 16). `./aidlc fast on` switches to the fast preset in one human step. R never batches.

## Approvals and the ledger

- Only humans approve: approve commands refuse agent sessions, the MCP server has no approve tool, and the guard
  blocks agents from editing approval records.
- An approval is bound to the diff hash, the criteria, the verification record and the policy hash. Any change makes
  it stale.
- Every approval, override, autonomy change and ADR decision is appended to `.aidlc/state/ledger.jsonl`, each entry
  hashing the previous one. `./aidlc audit` and `./aidlc ledger verify` detect edits; a merge driver re-chains the
  ledger across branches.

## Evidence

"Tested" means a command ran and passed, recorded with the tree it ran on. `verify` re-runs criteria whose files
changed. Evidence files go to `.aidlc/state/tasks/TASK/` (summaries, in git) and the artifact store (full logs,
outside git). `./aidlc evidence bundle TASK` packages it for an auditor.

## Where state lives

| Layer | Where | Holds |
|---|---|---|
| shared | git: `.aidlc/state/` | contracts, criteria, status history, approvals, ledger, ADRs, summaries |
| external | artifact store (`~/.aidlc-artifacts/<repo>/` by default) | full logs, transcripts, screenshots, large reports |
| local | `.aidlc.local/` (gitignored) | model config and keys, run journals, guard denials, hold-out output, caches |

Details: process document [26](../aidlc-kit/.aidlc/process/26-storage-and-portability.md).

## Words used in these docs

| Word | Meaning |
|---|---|
| builder | the agent (or person) implementing a task |
| touches | the files a task may change; its write boundary |
| context package | the brief built for one task; the task card is its one-page version |
| batch | a wave of independent small tasks built, verified and reviewed together (`fast`) |
| drift | a builder leaving the plan: scope vetoes, reads outside the boundary, weakened tests, … |
| hold-out | an acceptance test only the evaluator runs |

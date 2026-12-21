# 02 — Task Decomposition: from a query to Task Contracts

## The hierarchy

```
Query (human, free text)
 └─ EPIC-###   one outcome / user value          (folder: state/tasks/EPIC-###/)
     └─ STORY  one user-visible behaviour, has acceptance criteria
         └─ TASK-####  one PR-sized unit of work, ≤ 3 mandates   (folder: state/tasks/TASK-####/)
```

XS requests skip EPIC/STORY and go straight to one TASK.

## Sizing in mandates (story points)

| Mandates | Effort | Rule |
|---|---|---|
| **1** | ≤ 3–4 hours | Ideal task size |
| **2** | ~6–10 hours | OK |
| **3** | ~2 days | Maximum. Consider splitting |
| **> 3** | — | **Not allowed. Split it.** |

Apply a +50% planning-fallacy buffer when converting mandates to calendar time.

## Decomposition algorithm (agents follow this exactly)

1. **Restate** the query in one sentence plus the success metric. List `ASSUMPTION:`s.
2. **Five Whys** on the problem until you hit the root need. Record it in `intent.md`.
3. **Ask** clarifying questions in `questions.md` (multiple choice + "other"). Don't guess. Stop until answered (unless the request is XS).
4. **Search first**: is there an existing module or OSS tool that solves this? (`09-open-source-policy.md`)
5. **Slice vertically** (tracer bullets): each story delivers a thin end-to-end path (API → logic → storage → test). Don't slice by layer ("all DB first").
6. **MECE check**: the tasks together cover the stories completely, with no overlap between tasks.
7. **Order by dependency** and risk, riskiest-unknown first. Mark `blocked_by`.
8. **Group** into bolts (task groups) so the human can say "build and test next".
9. **Write a Task Contract per task** (`templates/task-contract.md`) **and a Context Pack** (`templates/context-pack.md`).
10. **Update `state/backlog.md`** and request **Gate 1**.

## Task Contract essentials (the "unified task contract")

Every task folder contains:

```
state/tasks/TASK-0042/
├── contract.md        # WHAT: goal, scope, non-goals, acceptance criteria, size, risk class, deps
├── context-pack.md    # WHICH context to load (files, ADRs, docs, token budget)
├── questions.md       # open questions + human answers
├── log.md             # append-only work log (what, why, assumptions, commands run)
├── test-report.md     # filled before PR
└── handoff.md         # only if work stops mid-way
```

## Status lifecycle

`draft → ready (Gate 1 passed) → in-progress (LOCK held) → in-review (PR open) → done (merged + DoD met)`
Side states: `blocked` (with reason + question link) and `dropped` (with reason).

## Decomposition toolkit (pick what fits the request)

| Technique | Use it to | Rule of thumb |
|---|---|---|
| **Story mapping** (Patton) | Lay out the user journey (backbone) and slice releases horizontally across it | Release 1 = walking skeleton across the whole journey |
| **Walking skeleton** | First task = thinnest end-to-end path deployable to staging | Unblocks parallel work (see `18`) |
| **SPIDR** splitting (Spikes, Paths, Interfaces, Data, Rules) | Split a story that's too big | Split by path (happy/alt/error) or data subset before splitting by layer |
| **INVEST** check | Validate each story: Independent, Negotiable, Valuable, Estimable, Small, Testable | Fails "Independent" → fix `blocked_by` or merge stories |
| **EARS** requirement syntax | Write unambiguous acceptance criteria | `WHEN <trigger> THE <system> SHALL <response>` · `IF <unwanted> THEN THE <system> SHALL …` · `WHILE <state> …` |
| **Contract-first** | Interfaces/schemas as their own early tasks | Dependents build against stubs in parallel |
| **Spike** | Unknowns in a Complex domain (Cynefin) | Time-boxed ≤ 1 mandate. Output is a finding + updated contracts |
| **Prioritise**: MoSCoW for scope, **RICE** or **WSJF** for order | Order the backlog | Risk-first within equal value |
| **Critical path** | Find the chain that sets total duration | `ready.py` prints it. Shorten it by splitting or adding stubs |

**Machine-checkable acceptance:** each task also gets `acceptance.json` (template in `templates/`), one entry per AC with
`"passes": false`. Agents may only flip `passes` through a passing gate. Rewording or deleting criteria needs a human (`18` §4).

**Discovered work:** if you find a bug or improvement outside the contract, **don't fix it silently**. Run
`new-task.sh "…"`, set `discovered_from: TASK-####`, and continue your own task. This prevents scope creep and keeps the work from being lost.

**Re-plan triggers:** an estimate grows past 3 mandates, a spike invalidates an assumption, 3 failed attempts on the same error, or a human changes scope. In each case, stop, update the contracts, and re-request Gate 1 if the scope changed.

## Anti-patterns

- ❌ "Implement the feature" as a single task
- ❌ Tasks without acceptance criteria
- ❌ Horizontal slicing ("backend task", "frontend task") with nothing testable end-to-end
- ❌ Starting code while `questions.md` has unanswered blocking questions

# Tutorial: your first governed change

**Bottom line:** in about 20 minutes you take one small change through the whole lifecycle in your own repository:
write a task contract, watch Gate 1 refuse it until it is real, approve it, let an agent build it inside its
boundary, see the evaluator block an out-of-scope edit, and approve the verified result. Every command here was run on
19 Dec 2026; the outputs are trimmed copies of what it printed.

The example adds `divide(a, b)` to a small Python calculator (the same sample `./aidlc try` uses). Replace paths and
commands with your own; the steps do not change.

## Before you start

- aidlc is installed and `./aidlc init` has run ([getting started](../getting-started.md), steps 3 and 4).
- `git status` is clean and you are on your base branch (usually `main`).
- Optional: an agent CLI or MCP client. Without one, you play the builder yourself.

## Step 1. Create the task

```bash
./aidlc task new --title "Add divide to the calculator" --touches "src/calc/ops.py,tests/test_ops.py" --risk S
```

`touches` is the write boundary: the only files this task may change. `--risk` is one of XS, S, M, L, R; it decides
how much plan Gate 1 demands and whether the task may be batched ([concepts](../concepts.md#risk-classes)).

The task lives in `.aidlc/state/tasks/TASK-0001/`: `contract.md` (the plan) and `acceptance.json` (the criteria).

## Step 2. Gate 1 refuses the template

```bash
./aidlc plan lint
```

```text
❌ TASK-0001  risk S  plan depth 62%  (standard profile)
     ❌ Goal is empty or still the template
     ❌ Scope 'In:' is empty or still the template (`- In: …`)
     ❌ Non-goals is empty or still the template (required for risk S)
     ❌ Test plan is empty or still the template (required for risk S)
     ❌ acceptance criteria still hold template text
```

This is the first control: a plan an agent would have to invent at build time cannot be approved.

## Step 3. Write the plan

In `contract.md`, replace the template lines:

```markdown
<What outcome, for whom, and why now.>   →   Users of the calculator can divide two numbers and get a clear error for zero.

## Scope
- In: a `divide(a, b)` function in src/calc/ops.py with unit tests
- **Non-goals:** changes to util.py or other operations

## Approach (design note)
- Add divide next to add in ops.py and round through util.rnd
- Raise ZeroDivisionError with a readable message when b is 0
- Reuse / OSS considered: stdlib only, because the change is one function
```

Fill the test plan table with the verify command of each criterion. Then write `acceptance.json`, with at least two
criteria, one of them a failure path, each with a **targeted** verify command (the test for that criterion, not the
whole suite):

```json
{"task": "TASK-0001", "criteria": [
  {"id": "AC-1", "ears": "WHEN divide(6, 3) is called THE calculator SHALL return 2", "kind": "happy",
   "verify": "python3 -m unittest tests.test_ops.TestDivide.test_divide", "passes": false},
  {"id": "AC-2", "ears": "IF b is 0 THEN THE calculator SHALL raise ZeroDivisionError", "kind": "failure",
   "verify": "python3 -m unittest tests.test_ops.TestDivide.test_divide_by_zero", "passes": false}]}
```

Criteria are written in EARS form (WHEN … THE … SHALL …, IF … THEN …). Run `./aidlc plan lint` until it passes.

## Step 4. Approve the plan (Gate 1)

```bash
git add -A && git commit -m "plan: add divide"
./aidlc approve plan all --by human:you
git add -A && git commit -m "gate 1: plan approved"
```

Run the same approve command inside an agent session (`AIDLC_AGENT` set) and it is refused: plans are approved by
humans only. The approval is written to the hash-chained ledger in `.aidlc/state/ledger.jsonl`.

## Step 5. Build

```bash
./aidlc build-and-test next
```

```text
  [ 9/15] execute       ⏸  your turn
▶ Implement TASK-0001 now using ONLY .aidlc/state/tasks/TASK-0001/context-package.md
```

Give your agent the task card (`./aidlc card TASK-0001`, one page) or the context package. With MCP, the agent calls
`aidlc_next` and `aidlc_task_card` itself. The card lists what it may write (`src/calc/ops.py`, `tests/test_ops.py`)
and what it may read without asking.

The agent writes the tests first, implements `divide`, and commits with a trailer:

```bash
git commit -m "feat: divide [TASK-0001]

Task: TASK-0001
Agent: claude"
```

## Step 6. See the evaluator block scope creep

Suppose the agent also "tidied" `src/calc/util.py`. Run the pipeline again:

```bash
./aidlc build-and-test next
```

```text
  [10/15] verify        ✓ VERIFIED ✅
  [11/15] approval      ✋ evaluation blocked the task (see evaluation.json / review.md):
                          scope: changed outside touches: src/calc/util.py. Change the plan (human) or move the edit to its own task
```

The task goes back to `executing`; no human was asked to review anything. The drift report counts it
(`./aidlc outcomes` → `scope veto (changed outside touches) 1`).

Fix it by removing the edit from the task's commits (amend, or revert and squash), then run the pipeline again:

```text
  [10/15] verify        ✓ VERIFIED ✅
  [11/15] approval      ✓ approval requested (A-…). Human: `aidlc approve TASK-0001 --by human:<you>` after PR review
```

## Step 7. Approve the change (Gate 2)

Review the diff, then:

```bash
./aidlc approve TASK-0001 --by human:you --reason "reviewed the divide diff"
```

The approval is bound to the diff hash, the criteria, the fresh verification and the policy hash. Change one byte of
the code afterwards and the approval is refused as "not fresh" until you verify again.

## Step 8. Merge and measure

Push the branch, open the PR (`./aidlc pr body TASK-0001` writes the description), merge it, then:

```bash
./aidlc sync          # integrated + approved → done
./aidlc outcomes      # lead time, review wait, fix rounds, cost, drift
./aidlc audit         # ledger, approvals and evidence integrity
```

## What you just used

| Control | Where it acted |
|---|---|
| Plan gate | step 2: a template plan could not be approved |
| Human-only approvals | steps 4 and 7 |
| Write boundary and evaluator scope veto | step 6 |
| Fresh verification of each criterion | steps 6 and 7 |
| Ledger and audit | steps 4, 7 and 8 |

## Next

- Add a hold-out test the builder cannot see: [evaluation and hold-out tests](../guides/evaluation-and-holdout.md).
- Run many small tasks with one review: [fast lane](../guides/fast-lane.md).
- Let your agent drive it all over MCP: [agents, MCP and providers](../guides/agents-mcp-providers.md).

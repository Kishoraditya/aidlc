# Best practices

**Bottom line:** start small, spend your effort at Gate 1, size risk honestly, give each criterion its own test,
keep `touches` narrow, let the evaluator speak before you read the diff, and look at `./aidlc outcomes` every week.
The kit pays back when plans are real; it costs you when they are not.

## The first two weeks

| When | Do | Why |
|---|---|---|
| Day 1 | `./aidlc try`, install, `./aidlc init`, fix the gates `init` guessed | gates you do not trust make every result noise |
| Day 1 | learn five commands (`./aidlc commands`); ignore the rest | 130 commands are for audits and the harness, not for you |
| Week 1 | balanced preset, interactive or MCP builds, 5 to 10 tasks | you learn what a good contract looks like on your code |
| Week 1 | add `risk_rules` for your sensitive paths | so R work is never batched by accident |
| Week 2 | `fast on` for small work if week 1 went well | fewer reviews once plans are reliable |
| Week 2 | first `./aidlc outcomes` and `./aidlc feedback` | numbers to decide what to keep |

## Planning

- **Write the goal for the user, not the code.** "Users can export reports as CSV" beats "add export function".
- **One task, one reviewable change.** If the approach needs more than about eight points, split it.
- **Size risk honestly.** Under-sizing buys a batch slot and costs you a bad merge. `risk_rules` raise a class;
  nothing lowers one.
- **Narrow `touches`.** Every path you add is a path the agent may change without asking. Add test files through
  the test plan, not through `touches`.
- **Name the failure path.** One `IF … THEN … SHALL` criterion per task, minimum. Plan lint insists.
- **Targeted verify commands.** `pytest tests/test_export.py::test_quotes_commas`, not `pytest`. Whole-suite
  commands prove the suite, not the criterion.

## Building

- **Fresh session per task.** Start the agent from the task card, not from yesterday's conversation.
- **Commit per task with the trailer** (`Task: TASK-0007`). Batches, bisection and outcomes rely on it.
- **Let the evaluator run first.** If it blocks, do not read the diff; send it back.
- **Two fix rounds at most.** A third rarely helps; rewrite the plan instead.
- **A reviewer from another model family.** Same-family reviewers share blind spots; the evaluator warns you.

## Reviewing

- **Review the plan harder than the code.** Gate 1 is cheap to fix; Gate 2 is not.
- **Write your own summary for L and R** (`approve --explain "…"`). It goes in the ledger and makes you read.
- **Batches sized to your capacity.** `fast.max_mandates` is about you, not the agent.
- **Read L commits line by line**; they are flagged in batch PRs.
- **Use hold-out tests where it matters** — money, auth, data loss — not everywhere.

## Security and setup

- **One bot identity and token per agent**; branch protection on main (PR, the `aidlc` check, CODEOWNERS).
- **Keys only in environment variables or `.aidlc.local/`.** Never in `.aidlc/config.json`.
- **A sandbox for anything unattended.** L3/L4 need a sandbox profile, a scoped token and a budget.
- **Keep the kit unmodified**, or record changes with `./aidlc kit patch add` so they can go upstream.

## Measuring

Watch these in `./aidlc outcomes`, weekly:

| Signal | Healthy | If not |
|---|---|---|
| human review wait | falling | batches too big, or plans too thin |
| fix rounds per task | about 0 to 1 | criteria vague, or verify commands too broad |
| scope vetoes | rare | `touches` too narrow, or the agent is wandering: check the card |
| context expansions | a few per task | many: the context package misses something; few with weak reasons: tighten |
| state-commit share | under 25% | set `state.commit: gate` |

Share it with us: `./aidlc feedback` writes an anonymous summary you can paste into a discussion.

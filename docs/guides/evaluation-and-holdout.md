# Evaluation and hold-out tests

**Bottom line:** before a human reads a change, the evaluator runs rule checks (scope, criteria, freshness, hold-out
tests, weakened tests, size, plan) and, if you configure one, a reviewer model. Any blocker sends the task back to
the builder, with the findings, up to two fix rounds. Hold-out tests are acceptance tests a human writes and the
builder can never read, so passing them means meeting the need, not gaming visible tests.

## What the evaluator checks

```bash
./aidlc evaluate TASK-0004            # or BATCH-…; --no-model for rules only; --json
```

| Rule | Severity | What triggers it |
|---|---|---|
| scope | blocker | a changed file outside `touches` (and the test files the plan names) |
| criteria | blocker | a criterion not passing, or verification not fresh (files changed since) |
| holdout | blocker | a hold-out criterion failing (reported by id and EARS only) |
| tests | blocker / major | assertions removed while code changed, new skip/only markers, tautologies, tests without assertions, deleted tests |
| boundary | major | context expansions without a real reason |
| size | major | more changed lines than the review budget for the risk class |
| plan | major | the contract no longer passes plan lint |
| model panel | per finding | the reviewer model's findings above `min_confidence`, one lens per call (correctness, security, scope) |

It runs automatically in the approval step of every task and batch. `review.evaluate` in `.aidlc/config.json` sets
`block` (default), `warn` or `off`. Results: `evaluation.json` and `review.md` in the task folder.

## The fix loop

`./aidlc harness run --task TASK` feeds blocking findings back to the builder and runs again, at most twice (a third
round rarely helps). After that, the task waits for a human.

## Hold-out tests

```bash
# a human writes the criterion and, if needed, a test file under .aidlc/holdout/
mkdir -p .aidlc/holdout
cat > .aidlc/holdout/test_export_holdout.py <<'PY'
import unittest
from src.reports.export import to_csv

class HoldOut(unittest.TestCase):
    def test_commas_are_quoted(self):
        self.assertEqual(to_csv([["a,b", 1]]), '"a,b",1\r\n')
PY
./aidlc holdout add TASK-0004 \
  --ears 'WHEN a cell contains a comma THE export SHALL quote it' \
  --verify 'python3 -m unittest discover -s .aidlc/holdout -p "test_export_holdout.py" -t .' \
  --kind edge

./aidlc holdout list TASK-0004     # humans see the criteria; agents see only the count
./aidlc holdout run TASK-0004      # what the evaluator runs
```

| Protection | How |
|---|---|
| builders cannot write criteria | `holdout add` refuses agent sessions |
| builders cannot read them | task boundary, guard (Read, Grep, Glob and shell reads), MCP `aidlc_read`, retrieval index, card and context package all exclude `.aidlc/holdout/` and `holdout.paths` |
| builders cannot learn them from failures | the evaluator reports only the id and EARS text; command output stays in `.aidlc.local/holdout/` |
| reads are counted | `guard:holdout-read` events, shown in `./aidlc outcomes` |

To keep hold-out tests somewhere else, list the globs in `.aidlc/config.json`:

```json
{"holdout": {"paths": ["tests/holdout/**"]}}
```

**Limit:** a builder that runs arbitrary code (for example a Python one-liner that opens the file) is not stopped by
the guard. For untrusted unattended runs, use a sandbox profile that hides the hold-out folder
([process 17](../../aidlc-kit/.aidlc/process/17-agent-security-and-guardrails.md)).

## Writing good hold-out tests

- Test the need from the user's side (edge cases, failure paths), not the implementation.
- Keep them few: two or three per task that matters. They cost evaluation time on every run.
- Do not copy a visible criterion: a hold-out test should catch what the visible ones miss.

Reference: process documents [36](../../aidlc-kit/.aidlc/process/36-test-quality-and-enforcement.md),
[42 §4](../../aidlc-kit/.aidlc/process/42-harness-v4.md), [43](../../aidlc-kit/.aidlc/process/43-first-users.md).

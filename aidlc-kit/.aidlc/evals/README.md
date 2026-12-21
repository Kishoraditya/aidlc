# Evals: golden set for process, agent and model changes

Put 5–20 representative, already-merged tasks here so changes to `AGENTS.md`, skills, role cards, policies or models
can be replayed and compared before adoption (see `process/19-metrics-and-evals.md`).

```
evals/
  golden/
    G-001-<slug>/
      task/            # copy of the original TASK folder (contract, context-pack, acceptance.json)
      base_sha.txt     # commit to replay from
      expected.md      # what a good outcome looks like (merged diff summary, review notes)
  results/
    YYYY-MM-DD-<change>.md   # pass rate, review findings, cost, judge model + rubric
```

Judge with a **different model family** than the one under test, using a fixed rubric, randomised option order and capped lengths.

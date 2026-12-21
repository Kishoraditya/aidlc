# 12 — Definition of Ready and Definition of Done

## Definition of Ready (a task may enter `in-progress`)

- [ ] Contract has goal, scope, non-goals and testable acceptance criteria
- [ ] Size ≤ 3 mandates, risk class set
- [ ] Context pack written
- [ ] No unanswered **blocking** questions
- [ ] Dependencies (`blocked_by`) done
- [ ] Gate 1 passed (S and above)

## Definition of Done (a task may be marked `done`)

**Code**
- [ ] All acceptance criteria met and demonstrated
- [ ] Lint, typecheck, unit, integration and security all green in CI
- [ ] Coverage on changed lines ≥ 80%
- [ ] Error handling + structured logging on new paths
- [ ] Docstrings on every new public function/class/module

**Evidence**
- [ ] `acceptance.json`: every criterion `passes: true`, set by `ready.py --verify` (not by hand)
- [ ] `test-report.md` filled in (scenarios, correctness, security, sanity, coverage, gaps)
- [ ] Commits carry `Task:` / `Agent:` / `Model:` / `Role:` trailers. Events logged (`events.jsonl`)
- [ ] `log.md` complete, assumptions resolved or flagged
- [ ] PR lists steps covered + a summary of all files changed

**Knowledge**
- [ ] `architecture.md` updated if boundaries/data/deps changed
- [ ] ADR written if a decision was made
- [ ] `CHANGELOG.md` "Unreleased" entry added
- [ ] README/docs updated for any user-facing change
- [ ] Learning-log line if something surprised you

**Process**
- [ ] Human approved the PR (Gate 2); squash-merged
- [ ] LOCK released, `backlog.md` status = done

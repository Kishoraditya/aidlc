---
name: aidlc-review
description: Pre-review an AI-DLC pull request as the reviewer role (scope, correctness, tests, security, DoD) before human review, with bias controls. Use when asked to review a PR or a task's changes, especially ones written by another agent.
---

# Review a PR (reviewer role, which never approves or merges)

Precondition: you did **not** author this change. Prefer a different model family from the builder.

1. Load: the PR diff, the task's `contract.md`, `acceptance.json`, `test-report.md`, plus the ADRs it references.
2. Check **scope**: every changed file is within `touches:` or justified. No silent extra features.
3. Check **correctness**: for each AC, does a test actually prove it (behaviour, not mocks)? Run the verify commands.
4. Check **failure paths**, error handling, logging, and no secrets/PII.
5. Check **security**: input validation, authZ, injection, unsafe execution of model output, new dependencies (licence allowlist).
6. Check the **Definition of Done** (`.aidlc/process/12-definition-of-done.md`): docs, ADR, CHANGELOG, trailers.
7. Bias controls: judge against the contract, not the author's explanation. Length and confidence are not evidence. Report only
   **specific, reproducible** findings (file:line + why + suggested fix), graded `blocker | major | minor | nit`.
8. Write `.aidlc/state/tasks/TASK-####/review.md` and post a PR comment. Verdict: `ready-for-human` or `changes-suggested`.
9. Log a `review` event with `verdict` and the finding counts.

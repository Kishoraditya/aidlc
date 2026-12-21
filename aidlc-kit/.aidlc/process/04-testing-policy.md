# 04 — Testing Policy: always test, and prove it

## Principles

- **Test-first (TDD) by default.** Write a failing test (RED), make it pass (GREEN), then refactor.
- **Bugs start with a reproducing test.** No fix is merged without a test that failed before the fix.
- **Tests are part of the task**, not a follow-up task.
- **Testing is a merge gate.** Every PR carries a test report (`templates/test-report.md`).

## Test pyramid and minimums

| Level | What | Required for | Target |
|---|---|---|---|
| Unit | Pure logic, edge cases, error paths | Every task | Coverage ≥ 80% on changed lines |
| Integration | Module boundaries, DB, queues, APIs (use containers or fakes) | S and above touching I/O | Every new boundary |
| Contract | API schemas (OpenAPI / JSON Schema / Pydantic) | Any API change | Every endpoint |
| E2E / smoke | Critical user journeys | M and above, before release | Happy path + 1 failure path |
| Security | SAST, secret scan, dependency audit, authz tests | Every PR (CI) and R-class (manual review) | Zero high/critical |
| Performance | Benchmarks on hot paths | When the contract lists an NFR | Within the NFR budget |
| AI/LLM evals | Golden sets, regression evals for prompts/agents | Any prompt/model change | No regression vs baseline |

## What every test report must state

1. **Scenarios** covered (happy, edge, failure, abuse), mapped to acceptance criteria
2. **Correctness**: commands run plus pass/fail counts
3. **Security**: scan results
4. **Sanity**: a manual or smoke check of the actual behaviour (screenshot/curl output)
5. **Coverage** delta
6. **Not tested**, and why (honest gaps)

## Forbidden

- ❌ Deleting, skipping or weakening tests to make CI green (needs human approval + ADR)
- ❌ Asserting on mocks only, with no behaviour checked
- ❌ Snapshot tests as the only check of logic
- ❌ Real external services or real credentials in tests

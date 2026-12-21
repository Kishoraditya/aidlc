# 23 — Testing Matrix: what runs, when, and how it's proven

Gates live in `.aidlc/config.json → gates[]`. `aidlc init` auto-detects unit/lint/typecheck and adds the rest as **optional templates**.
A gate is selected for a task by **changed-file type** (`when` globs) and **risk class** (`risk`). Make a template `"required": true` once its tool is set up.
An optional gate whose tool is missing shows as `not_configured` in the test report, so the gap stays visible.

| Test type | Default gate | Triggered by changes to | Required for | Suggested tools |
|---|---|---|---|---|
| Unit | `unit` | code | all | pytest, vitest/jest, go test |
| Integration | (in unit suite or `integration`) | I/O boundaries | S+ with I/O | testcontainers, docker compose |
| Contract | `contract` | OpenAPI/schemas/api | any API change | Schemathesis, Pact, Spectral |
| End-to-end | `e2e` | UI/routes | M+ | Playwright |
| Regression | whole suite on every verify | — | all | (the suite) |
| Visual regression | `visual-regression` | UI/CSS | UI changes | Playwright snapshots, Chromatic, Percy |
| Accessibility | `accessibility` | UI | UI changes | axe-core with Playwright, Pa11y |
| Cross-browser/device | `cross-browser` | UI | L/R UI | Playwright projects (chromium/firefox/webkit), BrowserStack |
| Performance/load | `performance` | API/hot paths | L/R or NFR | k6, Locust |
| Security: SAST | `sast` | code | all (CI) | Semgrep, CodeQL |
| Security: secrets | `secrets` (required) | all | all | `aidlc scan secrets`, gitleaks |
| Security: dependencies | `dependency-audit` | manifests | all | pip-audit, npm audit, osv-scanner |
| Security: DAST | `dast` | API | R | OWASP ZAP baseline against staging |
| Container scanning | `container-scan` | Dockerfile/compose | container changes | Trivy, Grype |
| Infrastructure validation | `iac-scan` | *.tf, k8s, helm | infra changes | `tofu validate/plan`, Trivy config, Checkov |
| Database migrations | `migration` | migrations/*.sql | M+ | apply → rollback → re-apply on a disposable DB, plus data checks |
| Smoke | release step | — | releases | curl/Playwright smoke against the deployed env |
| Failure/recovery | `chaos` (custom) | infra/resilience | R | Toxiproxy, fault injection, restore drills |
| Architecture | `architecture` (required) | code | all | `aidlc arch check`, import-linter, dependency-cruiser, ArchUnit |
| AI/LLM evals | `evals` (custom) | prompts/agents | prompt/model changes | golden sets in `.aidlc/evals/` |

## Rules that make results trustworthy

- **Independent verification:** `aidlc verify T --worktree` runs the gates in a fresh checkout of the committed HEAD, so uncommitted or ignored local state can't make a test pass. CI is the final independent verifier.
- **Deterministic execution:** pin dependencies (lockfiles), fixed seeds, frozen time, no network in unit tests, hermetic fixtures, synthetic data only.
- **Flaky-test detection:** failing gates are re-run (`retries.flaky_reruns`). Pass-after-fail is recorded in `.aidlc/state/flaky.json` and shown on the dashboard. Quarantine needs a task + owner.
- **Coverage and quality thresholds:** enforce in the gate command (e.g. `pytest --cov --cov-fail-under=80`, mutation testing for critical modules).
- **Test-to-requirement traceability:** every acceptance criterion has a `verify` command. The test report and dashboard map AC → command → result → changed files.
- **Reproducible failure reports:** gate output is stored in Layer 2 (content-addressed) and the report keeps a redacted tail, failure class and environment fingerprint. `aidlc blocker` turns it into an investigation.
- **Evidence retention:** summaries in git (forever). Full logs, screenshots and reports in Layer 2 per the storage policy retention.
- **Mandatory retesting:** verification is bound to the content hash of changed files. Any later change makes it stale, approval is refused and the task drops back to `implemented`.

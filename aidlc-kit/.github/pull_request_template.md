<!-- Title: type(scope): summary [TASK-####]   (Conventional Commits) -->

## BLUF
<!-- One or two sentences: what changed and why. -->

## Steps / tasks covered
| Task / step | Title | Files |
|---|---|---|
| TASK-#### | … | `src/…`, `tests/…` |

## Files changed
<!-- Every file, one line each: A = added, M = modified, D = deleted -->
- `A path/to/file.py`: …
- `M path/to/other.py`: …

## Test report
<!-- Paste the summary or link .aidlc/state/tasks/TASK-####/test-report.md -->
- Scenarios → AC: …
- Correctness: `make test` → N passed
- Security: gitleaks / SAST / audit → 0 high/critical
- Sanity: …
- Coverage (changed lines): __%
- Not tested: …

## Risk and rollback
- Risk class: XS | S | M | L | R
- Rollback: revert / flag `…`

## Knowledge updated
- [ ] `architecture.md` · [ ] ADR-#### · [ ] CHANGELOG · [ ] docs/README
- doc-change: <!-- A | C | X | R (required if .aidlc/process/ changed) -->

## Context the agent used
- Context pack: `.aidlc/state/tasks/TASK-####/context-pack.md`
- Session log: `.aidlc/state/logs/…`
- Assumptions: …

## Checklist (Definition of Done)
- [ ] All acceptance criteria met
- [ ] Lint, types, tests and security green
- [ ] No secrets / PII added
- [ ] New dependencies are licence-allowlisted (`09-open-source-policy.md`)
- [ ] Docstrings on new public code

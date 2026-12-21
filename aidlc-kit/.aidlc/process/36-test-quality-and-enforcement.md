# 36. Test quality, reward-hacking defence and cheap enforcement (v3.3)

An agent optimising for "gates pass" will, sooner or later, make the gates easier instead of the code better.
The defences are deterministic and run before any reviewer looks.

| Gate | Catches | Command |
|---|---|---|
| `test-integrity` (required) | removed assertions while code changed, new skip/xfail/only, `assert True`-style tautologies, tests that assert nothing, deleted tests, expected values rewritten alongside the code (warn) | `aidlc quality tests` |
| `mutation` (optional; require it per risk) | tests that still pass when the changed lines are mutated (stdlib AST, runs in a copy) | `aidlc mutate [--min-score 0.6]` |
| `dependencies` (required on manifest changes) | packages that don't exist (hallucinated), are days old, have one release, or sit one edit from a popular name | `aidlc deps check --changed` |
| `conventions` (required) | layering violations, banned patterns, missing headers, oversized files, naming | `aidlc lint` + `policy/conventions.json` |
| policy tests (CI) | guard rules that let an attack through, allow rules that swallow a deny, decisions that changed | `aidlc policy test` |

Start a repo with `aidlc enforce bootstrap`: pre-commit with gitleaks, formatters/linters per ecosystem and the fast AI-DLC
gates; it never overwrites your files. Overrides follow principle 12: a human, a reason, bound to the exact content.

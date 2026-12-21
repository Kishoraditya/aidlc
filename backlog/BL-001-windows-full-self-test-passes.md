---
id: BL-001
title: Windows: full self-test passes
type: test
size: M
risk: S
status: done
labels: [test-report, help wanted]
needs: Windows 10/11, Git for Windows, Python 3.9 and 3.13
---

# BL-001: Windows: full self-test passes

## Why
Windows is the platform most likely to break first-time users. `aidlc try` passes there, but the full self-test has not completed.

## Scope
- **In:** Run `./aidlc self-test` on Windows from Git Bash and PowerShell; fix failures with portable code.
- **Out:** Dropping a test to make it pass; Windows-only code paths that bypass `aidlc_lib.sh()`.

## Likely files
`aidlc-kit/.aidlc/tests/`, `aidlc-kit/.aidlc/cli/core.py`, `docs/troubleshooting.md`

## Acceptance criteria
- When `./aidlc self-test` runs on Windows with Python 3.9 and 3.13, it shall report zero failures.
- When a test is Windows-specific, it shall say why in its docstring.

## How to show it's done
Attach the self-test output to a Test report issue; maintainers rerun the `ci` workflow with `os=["windows-latest"]`.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-001: Windows: full self-test passes`, so nobody duplicates the work.

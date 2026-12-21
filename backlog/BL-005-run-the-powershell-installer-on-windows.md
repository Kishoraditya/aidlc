---
id: BL-005
title: Run the PowerShell installer on Windows
type: test
size: S
risk: S
status: open
labels: [test-report, good first issue]
needs: Windows with PowerShell and Git for Windows
---

# BL-005: Run the PowerShell installer on Windows

## Why
`get.ps1` is written but has never been run.

## Scope
- **In:** Install into a scratch repository with `get.ps1`, with and without `-Ref` and `-Dir`; fix what fails.
- **Out:** Changing what the installer installs.

## Likely files
`get.ps1`, `docs/getting-started.md`

## Acceptance criteria
- When `get.ps1` runs in a scratch repository, it shall install the kit, verify it against `KIT_MANIFEST.json` and leave existing files untouched.

## How to show it's done
Test report with the PowerShell version and the installer output.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-005: Run the PowerShell installer on Windows`, so nobody duplicates the work.

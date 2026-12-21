---
id: BL-018
title: Turn automatic CI back on
type: chore
size: S
risk: S
status: open
labels: [maintainers]
needs: maintainer access
---

# BL-018: Turn automatic CI back on

## Why
CI runs only by hand for now. It should guard every pull request again.

## Scope
- **In:** Restore the commented triggers in the three workflows, then make `ci` a required check.
- **Out:** Changing what the workflows run.

## Likely files
`.github/workflows/`, `docs/maintainers/ci.md`

## Acceptance criteria
- When a pull request opens, `ci` shall run on Linux.
- When `main` changes, the full matrix shall run.

## How to show it's done
Maintainer task: done when the first automatic run is green.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-018: Turn automatic CI back on`, so nobody duplicates the work.

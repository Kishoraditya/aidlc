---
id: BL-013
title: Keep task state outside product commits
type: feature
size: L
risk: M
status: open
labels: [enhancement]
needs: none
---

# BL-013: Keep task state outside product commits

## Why
In the first pilot most commits were kit state, not product changes.

## Scope
- **In:** An option to keep task state in git notes or a dedicated state branch.
- **Out:** Changing the default before it has been tested on a real backlog.

## Likely files
`aidlc-kit/.aidlc/cli/pipeline.py`, `aidlc-kit/.aidlc/cli/statelock.py`, `aidlc-kit/.aidlc/process/26-storage-and-portability.md`

## Acceptance criteria
- When the option is on, a task's product branch shall contain no state commits.
- Audit and approval checks shall give the same results in both modes.

## How to show it's done
Self-tests that run one task in each mode and compare audit output.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-013: Keep task state outside product commits`, so nobody duplicates the work.

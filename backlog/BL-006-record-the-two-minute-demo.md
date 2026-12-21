---
id: BL-006
title: Record the two-minute demo
type: docs
size: S
risk: XS
status: open
labels: [docs, good first issue]
needs: a terminal recorder (asciinema or similar)
---

# BL-006: Record the two-minute demo

## Why
The README's first screen should show the loop working, not describe it.

## Scope
- **In:** Record `./aidlc try --pause`; add the recording or a GIF to the README.
- **Out:** Edited or staged output: the recording must be a real run.

## Likely files
`README.md`, `docs/assets/` (new)

## Acceptance criteria
- The README shall show a recording of a real `aidlc try` run under two minutes long.

## How to show it's done
Open a docs pull request with the recording.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-006: Record the two-minute demo`, so nobody duplicates the work.

---
id: BL-008
title: Evidence from the running app attached to acceptance criteria
type: feature
size: L
risk: M
status: open
labels: [enhancement]
needs: a web app to test against
---

# BL-008: Evidence from the running app attached to acceptance criteria

## Why
Some criteria can only be shown in a running app: a screenshot, a recording or a browser check.

## Scope
- **In:** Let a criterion name an evidence command whose output file is hashed into verification and shown at review.
- **Out:** A bundled browser (stdlib only: call the team's own Playwright or similar if present).

## Likely files
`aidlc-kit/.aidlc/cli/verify.py`, `aidlc-kit/.aidlc/schemas/`, `aidlc-kit/.aidlc/process/04-testing-policy.md`

## Acceptance criteria
- When a criterion has an evidence command, verification shall store its output hash and the review shall link the file.
- When the evidence file changes after verification, approval shall be refused as stale.

## How to show it's done
Self-tests in a throwaway repository; feature row in `aidlc-kit/FEATURES.md`.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-008: Evidence from the running app attached to acceptance criteria`, so nobody duplicates the work.

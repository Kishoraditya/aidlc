---
id: BL-010
title: Capture decisions from pull request reviews as ADRs
type: feature
size: M
risk: S
status: open
labels: [enhancement]
needs: GitHub CLI for live tests (optional)
---

# BL-010: Capture decisions from pull request reviews as ADRs

## Why
Decisions made in review comments get lost, which is the spec-drift gap.

## Scope
- **In:** A command that drafts ADRs from review threads a human marks as decisions; a human accepts each one.
- **Out:** Accepting ADRs automatically.

## Likely files
`aidlc-kit/.aidlc/cli/adr.py`, `aidlc-kit/.aidlc/cli/collab.py`

## Acceptance criteria
- When a review thread is marked as a decision, the command shall draft an ADR that cites the thread.
- Drafted ADRs shall stay proposed until a human accepts them.

## How to show it's done
Self-tests with recorded review fixtures.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-010: Capture decisions from pull request reviews as ADRs`, so nobody duplicates the work.

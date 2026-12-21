---
id: BL-014
title: Best-of-N attempts merged by the evaluator
type: feature
size: L
risk: M
status: open
labels: [enhancement]
needs: an agent CLI and a budget for N runs
---

# BL-014: Best-of-N attempts merged by the evaluator

## Why
For hard tasks, several attempts and a judged pick beat one attempt.

## Scope
- **In:** Run N builds in separate worktrees; the evaluator ranks them; a human approves one.
- **Out:** The evaluator approving a winner.

## Likely files
`aidlc-kit/.aidlc/cli/harness.py`, `aidlc-kit/.aidlc/cli/evaluator.py`

## Acceptance criteria
- When best-of-N runs, each attempt shall be verified and evaluated on its own.
- Only the attempt a human approves shall merge.

## How to show it's done
Self-tests with the built-in `micro` builder and a mock provider.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-014: Best-of-N attempts merged by the evaluator`, so nobody duplicates the work.

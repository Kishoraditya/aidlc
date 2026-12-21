---
id: BL-004
title: Check adapter flags for Aider, Goose, Cursor agent and OpenHands
type: test
size: S
risk: XS
status: open
labels: [adapter, good first issue]
needs: one of those CLIs installed
---

# BL-004: Check adapter flags for Aider, Goose, Cursor agent and OpenHands

## Why
Four adapters are written but their flags have not been checked against the installed CLI.

## Scope
- **In:** Run `./aidlc harness flags` with the CLI installed; update the adapter command if a flag changed.
- **Out:** Live builds (BL-003).

## Likely files
`aidlc-kit/.aidlc/cli/harness.py` (`ADAPTERS`)

## Acceptance criteria
- When `harness flags` runs with the CLI installed, every flag aidlc uses shall appear in its `--help`.

## How to show it's done
Paste the `harness flags` output into a Test report issue.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-004: Check adapter flags for Aider, Goose, Cursor agent and OpenHands`, so nobody duplicates the work.

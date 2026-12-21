---
id: BL-009
title: Write task status back to imported specs
type: feature
size: L
risk: M
status: open
labels: [enhancement]
needs: a Spec Kit, Kiro, OpenSpec or Taskmaster project
---

# BL-009: Write task status back to imported specs

## Why
aidlc imports specs from other tools, but after merge the original spec still shows the task as open.

## Scope
- **In:** After Gate 2, update the source spec's task status in its own format, one importer at a time.
- **Out:** Two-way live sync; editing spec content other than status.

## Likely files
`aidlc-kit/.aidlc/cli/specimport.py`, `aidlc-kit/.aidlc/cli/specformats.py`

## Acceptance criteria
- When an imported task is approved, its status in the source spec shall be marked done in that tool's format.
- When the source spec changed since import, aidlc shall report a conflict and not overwrite it.

## How to show it's done
Self-tests with fixture specs for each format.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-009: Write task status back to imported specs`, so nobody duplicates the work.

---
id: BL-011
title: Lite install profile
type: feature
size: M
risk: S
status: open
labels: [enhancement]
needs: none
---

# BL-011: Lite install profile

## Why
A full install adds many files. Most teams start with five commands.

## Scope
- **In:** `install.sh --profile lite` copies only what the core commands need and fetches the rest on demand.
- **Out:** Removing files from the full profile.

## Likely files
`aidlc-kit/install.sh`, `aidlc-kit/.aidlc/cli/core.py`, `aidlc-kit/KIT_MANIFEST.json`

## Acceptance criteria
- When installed with the lite profile, `aidlc try` shall still pass.
- When a command needs a missing file, it shall say which profile adds it.

## How to show it's done
Self-test that installs the lite profile into a throwaway repository and runs `try`.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-011: Lite install profile`, so nobody duplicates the work.

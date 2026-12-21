---
id: BL-012
title: Signed releases and an SBOM
type: chore
size: M
risk: M
status: open
labels: [enhancement]
needs: a signing key held by a maintainer (never in the repository)
---

# BL-012: Signed releases and an SBOM

## Why
Users install by piping a script; a signed manifest and an SBOM let them check what they get.

## Scope
- **In:** Sign `KIT_MANIFEST.json` in the release workflow; publish an SBOM; document verification.
- **Out:** Storing keys in the repository or in workflow files.

## Likely files
`.github/workflows/release.yml`, `aidlc-kit/.aidlc/cli/integrity.py`, `docs/maintainers/releasing.md`

## Acceptance criteria
- When a release is built, its manifest shall be signed and an SBOM attached.
- When `get.sh` verifies a signed release, a tampered file shall be refused.

## How to show it's done
Self-test for signature checking with a test key; a dry-run release by a maintainer.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-012: Signed releases and an SBOM`, so nobody duplicates the work.

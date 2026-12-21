---
id: BL-003
title: End-to-end builds through four agent adapters
type: test
size: M
risk: M
status: open
labels: [test-report, adapter]
needs: Claude Code, Codex CLI, Gemini CLI or mini-SWE-agent, with your own account
---

# BL-003: End-to-end builds through four agent adapters

## Why
Adapter flags are checked against `--help`, but no live build has run through them.

## Scope
- **In:** `./aidlc harness run --task TASK` with each adapter on the bundled sample repository; report the outcome and fix adapter bugs.
- **Out:** New adapters (see BL-004); changing the approval flow.

## Likely files
`aidlc-kit/.aidlc/cli/harness.py`, `docs/guides/agents-mcp-providers.md`

## Acceptance criteria
- When `harness run` drives an adapter, the task shall reach awaiting approval or fail with a named reason.
- The adapter table in the guide shall record the CLI version that was run.

## How to show it's done
Test report (scenario S4) with the adapter, CLI version and the run journal summary.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-003: End-to-end builds through four agent adapters`, so nobody duplicates the work.

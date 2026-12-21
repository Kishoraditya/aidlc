---
id: BL-007
title: Claude Code plugin and MCP registry listings
type: feature
size: M
risk: S
status: open
labels: [enhancement]
needs: a Claude Code install; an account on the registry you list in
---

# BL-007: Claude Code plugin and MCP registry listings

## Why
People find tools inside their agent. A plugin and a registry entry make aidlc installable from there.

## Scope
- **In:** A Claude Code plugin manifest that starts `aidlc mcp serve`; listing text for MCP registries; install docs.
- **Out:** An approve tool or any path that lets an agent approve.

## Likely files
`aidlc-kit/.aidlc/plugins/`, `aidlc-kit/.aidlc/cli/mcp_server.py`, `docs/guides/agents-mcp-providers.md`

## Acceptance criteria
- When the plugin is installed, `aidlc_status` shall be callable from Claude Code.
- The MCP tool list shall still contain no approve tool.

## How to show it's done
Self-test for the plugin manifest; a test report from a real install.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-007: Claude Code plugin and MCP registry listings`, so nobody duplicates the work.

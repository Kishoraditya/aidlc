# 17 — Agent Security Layer: from advisory rules to enforced guardrails

> **Prompt rules are policy. Hooks, sandboxes, tokens and branch protection are enforcement.**
> `AGENTS.md` asks agents to behave. This doc is how the repo makes sure they do.

## Defence in depth (all layers are shipped or configured by this kit)

| Layer | What | Where | Enforced? |
|---|---|---|---|
| 1 Instructions | `AGENTS.md`, role cards | repo | Advisory |
| 2 Agent permissions | Deny/allow rules (e.g. Claude Code `permissions.deny`) | `.claude/settings.json` | Yes, by that harness |
| 3 Pre-tool hooks | `policy/guard.py` blocks destructive commands, secret reads, pushes to `main`, non-allowlisted network | `.claude/settings.json` hooks → `guard.py` | Yes (Claude Code). Other harnesses: run `guard.py` via their hook system or a wrapper |
| 4 Sandbox | OS/container isolation for L3/L4 (Claude Code `/sandbox`, devcontainer, Docker, microVM) | `.devcontainer/` (yours) | Yes |
| 5 Git hooks | pre-commit: secrets, no commit to `main`, Conventional Commits | `.pre-commit-config.yaml` | Yes, locally |
| 6 CI gates | Traceability, gitleaks, SAST, deps/licences, tests | `.github/workflows/aidlc.yml` | Yes |
| 7 Platform | Branch protection, CODEOWNERS, required reviews, scoped bot tokens | GitHub settings | Yes, **you must turn it on** |

For Claude Code specifically: a `PreToolUse` hook must **exit 2** (or return `permissionDecision: deny`) to block. Exit 1 is only a warning.
Hooks can tighten permissions but never loosen deny rules. Check your harness's docs, because headless or "bare" modes may skip hooks. That's why layers 4–7 exist.

## Rule of Two (per session) and the lethal trifecta

A session should not combine all three of: **[A] process untrusted input** (issues, web, dependency code, PR comments from outsiders),
**[B] access sensitive data or secrets**, and **[C] change state or communicate externally** (push, deploy, call APIs, send messages).
This is Meta's "Agents Rule of Two", built on Simon Willison's "lethal trifecta" (private data + untrusted content + exfiltration channel).

| Role | A untrusted | B sensitive | C external/state | Profile |
|---|---|---|---|---|
| planner reading public issues | ✅ | ❌ | ❌ (writes only to its branch) | A |
| builder | ⚠️ (deps, docs) | ❌ (no secrets) | ✅ (pushes branch) | A+C, with no secrets → OK |
| release | ❌ | ✅ (release token) | ✅ | B+C, with no untrusted input → OK |
| **forbidden** | ✅ | ✅ | ✅ | needs a human in the loop for every C action |

## OWASP Top 10 for Agentic Applications (2026): kit coverage

OWASP's Agentic Top 10 introduces "**least agency**": agents get only the autonomy a bounded task needs.

| Risk theme | Kit control |
|---|---|
| Goal hijack / prompt injection (direct and indirect) | Instruction-source boundary (`13` §3), Rule of Two, guard hooks, untrusted-content tagging |
| Tool misuse / excessive agency | Role permissions (`policy/permissions.yaml`), autonomy levels (`14`), deny rules |
| Identity and privilege abuse | One identity + scoped token **per agent**. No shared PATs. No production creds for L0–L2 |
| Supply chain (models, MCP servers, packages, skills) | MCP allowlist with pinned versions, licence and dependency review, skills reviewed like code |
| Unexpected code execution | Sandbox for L3/L4, `guard.py` blocks `curl \| sh`, `eval` patterns flagged by SAST |
| Memory/context poisoning | State files are reviewed in PRs. `learning-log` and `AGENTS.md` changes need CODEOWNERS |
| Insecure inter-agent communication | File mailbox with schema, no instruction escalation via messages (`15`), A2A signed agent cards for remote agents |
| Cascading failures | Per-task budgets, 3-strike stop rule, small PRs, feature flags |
| Human-agent trust exploitation | Mandatory risk section, random deep reviews, "agent wrote this" disclosure in the PR |
| Rogue / untraceable agents | Agent registry, commit trailers (`Agent:`, `Model:`, `Task:`), events log, kill switch (`.aidlc/state/STOP`) |

## MCP server hygiene

- Only servers listed in `policy/mcp-allowlist.yaml`, **pinned to a version**, with an owner and a review date.
- Tool descriptions are untrusted text. "Tool poisoning" and "rug pulls" (definitions changing after approval) are documented attacks, so re-review when the version changes.
- Local MCP servers run with the least filesystem/network access. Remote servers use OAuth/scoped tokens, never shared static keys.
- An LLM-supplied URL is never fetched without allowlist validation.

## Agent identity and provenance

Each agent commit carries trailers (the commit-msg template and `check-aidlc.py` verify them on PR commits when `AIDLC_REQUIRE_TRAILERS=1`):

```
Task: TASK-0004
Agent: codex-cli
Model: gpt-x.y
Role: builder
Co-Authored-By: <agent> <email>
```

Use a separate bot account or GitHub App per agent where possible, so audit logs show *which* agent did *what*. Sign commits (Sigstore/gitsign or SSH signing) for R-class repos.

## Kill switch

Creating `.aidlc/state/STOP` (any content) makes `guard.py` deny every mutating tool call and `loop.sh` exit. Delete it to resume.

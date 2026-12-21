# 21 — Interoperability: standards and frameworks this kit maps to

The kit is **tool-agnostic**. If your team already uses one of these, map it instead of duplicating.

## Open standards used

| Standard | Purpose | Where in kit |
|---|---|---|
| **AGENTS.md** (Agentic AI Foundation / Linux Foundation) | Agent instructions read by ~20+ tools | `AGENTS.md` + pointer files |
| **Agent Skills** (`SKILL.md`, agentskills.io; donated to AAIF) | Portable, on-demand procedures for agents | `.aidlc/skills/*/SKILL.md` |
| **MCP** (Model Context Protocol) | Agent ↔ tools/data | `policy/mcp-allowlist.yaml` |
| **A2A** (Agent2Agent, Linux Foundation; A2A v1.0) | Agent ↔ agent across services, via agent cards | `agents/registry.yaml` fields are A2A-card compatible (name, description, skills, url) |
| **OpenTelemetry GenAI semconv** | Traces for agents/models/tools | `16-observability-and-traces.md` |
| Conventional Commits, SemVer, Keep a Changelog | History and releases | `05` |
| C4 model, ADRs (Nygard), Mermaid | Architecture | `07` |
| EARS (Easy Approach to Requirements Syntax) | Unambiguous acceptance criteria | `02`, `templates/acceptance.json` |
| OWASP Agentic Top 10, OWASP MCP cheat sheet | Agent security | `17` |

## Spec-driven development frameworks: file mapping

| This kit | GitHub Spec Kit | Kiro | BMAD-METHOD | OpenSpec |
|---|---|---|---|---|
| `project-context.md` + `AGENTS.md` | `constitution.md` | steering files | project brief / core config | `project.md` |
| `templates/prd.md` | `spec.md` | `requirements.md` (EARS) | PRD | change `proposal.md` |
| `templates/tech-design.md` + ADRs | `plan.md` | `design.md` | architecture doc | `design.md` |
| `TASK-*/contract.md` | `tasks.md` items | `tasks.md` items | story files | `tasks.md` |
| Roles (`14`) | — | agent hooks | 12+ persona agents (PM, architect, dev, QA…) | — |
| Risk classes XS → R | bug extension (assess → fix → test) | Bugfix Specs | Quick Flow | per-change |

Rule: **one source of truth per artifact**. If Spec Kit writes `spec.md`, link it from the task contract rather than copying it.

## Agent harness patterns referenced

- Anthropic: *Effective context engineering for AI agents* (compaction, structured note-taking, sub-agents), *Effective harnesses for long-running agents* (initializer + coding agent, feature list, progress file), and the planner / generator / evaluator harness for long-running app development.
- Ralph loop (Geoffrey Huntley et al.): fresh-context iterations against deterministic checks.
- Beads (`bd`): git-backed dependency graph for agent work.
- Git worktrees for parallel isolation (supported by most major coding agents).

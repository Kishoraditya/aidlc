# 00 — Start Here: the AI-DLC Operating Manual (kit v4)

> **Audience:** every AI agent (Claude, Codex, Gemini, Kiro, Cursor, Copilot, local models) and every human on this repo.
> **Read time:** 2 minutes. Everything else is linked from here.
> **Building one task?** You need only its card: `./aidlc card TASK` (or the MCP tool `aidlc_task_card`). v4 harness: [process/42](process/42-harness-v4.md).

## What this is

An **AI-Driven Development Lifecycle**: AI proposes, plans, decomposes, implements and tests. Humans own **intent,
approval and irreversible decisions**. Depth adapts to the request (a typo skips stages, a new service gets all of them).
Methodology adapted from AWS Labs' AI-DLC (MIT-0), plus spec-driven development, Anthropic's context and harness research, OWASP agentic security, and OpenTelemetry GenAI conventions.

## The one-picture view

```
 QUERY ─► INCEPTION ───────────────► CONSTRUCTION (per task, parallel lanes) ─► OPERATIONS
          planner/architect           ready.py → claim → context pack            release, observe,
          intent · questions          test-first → implement → gates              metrics, post-mortem,
          PRD · design · ADR          ready.py --verify flips acceptance          learning log
          tasks + acceptance.json     reviewer (other model) pre-review
          dependency graph            ◆ G2 human PR review                       ◆ G3 release
          ◆ G1 human approves plan
 ───────────────────────────── cross-cutting ─────────────────────────────────
 roles+autonomy (14) · decisions/conflicts/biases (13) · mailbox+handoff (15) · events/traces (16)
 guardrails: hooks, sandbox, Rule of Two, MCP allowlist, kill switch (17) · metrics & evals (19)
```

## Folder map

| Path | What | Who writes |
|---|---|---|
| `AGENTS.md` | Boot sequence, non-negotiables, commands | Humans (CODEOWNERS) |
| `.aidlc/CONSTITUTION.md` | The 14 principles (highest authority after recorded human decisions) | Humans (ADR) |
| `./aidlc` → `.aidlc/cli/` | The CLI: `build-and-test next`, verify, approve, audit, visualize… (stdlib Python) | Framework |
| `.aidlc/config.json` · `.aidlc.local/config.json` | Team config (gates, budgets, risk rules, fitness) · developer overrides (agents, models) | Team · developer |
| `.aidlc/enterprise/` | Organisational intelligence: 17-area questionnaire (or `--link` to a shared repo) | Owners per area |
| `.aidlc/registry/tools.json` | Approved tools/versions/models | Platform team |
| `.aidlc/plugins/` | Extensions without modifying core | Humans |
| `.aidlc/tests/` | Framework self-tests (`./aidlc self-test`, CI) | Framework |
| `.aidlc/process/01–21` | The rules (see the index below) | Humans, via ADR |
| `.aidlc/skills/*/SKILL.md` | Portable procedures (Agent Skills standard): decompose, build, handoff, review, conflict, security | Humans |
| `.aidlc/templates/` | Task contract, context pack, acceptance.json, questions, test report, ADR, PRD, tech design, story, threat model, conflict record, handoff (md + json), session log, post-mortem | Humans |
| `.aidlc/schemas/` | JSON Schemas: message, event, handoff | Humans |
| `.aidlc/agents/registry.yaml` | Which agents/models may work here (capabilities, A2A-card fields) | Humans |
| `.aidlc/policy/` | Role permissions, guard rules + `guard.py` (enforced), MCP allowlist | Humans (CODEOWNERS) |
| `.aidlc/state/` | Living memory: project-context, architecture, backlog, learning-log, decisions/, tasks/, logs/ (sessions + `events.jsonl`), mailbox/, LOCK, STOP | Agents + humans |
| `.aidlc/scripts/` | ready (graph), new-task, new-adr, new-session, lock, handoff, msg, log-event, metrics, loop, check-aidlc (CI) | — |
| `.claude/settings.json` | Claude Code deny rules + PreToolUse hook → `guard.py` | Humans |

## Process index

| # | Topic | # | Topic |
|---|---|---|---|
| 01 | Lifecycle and risk classes | 12 | Definition of Ready / Done |
| 02 | Task decomposition (+ toolkit: story map, SPIDR, INVEST, EARS) | 13 | Decisions, conflicts, biases |
| 03 | Context engineering | 14 | Agent roles and autonomy levels L0–L4 |
| 04 | Testing policy | 15 | Agent communication and handoff / LLM switching |
| 05 | Git, commits, PRs | 16 | Observability: events + OTel GenAI traces |
| 06 | Logging and traceability | 17 | Agent security: enforced guardrails, OWASP Agentic |
| 07 | Architecture and doc-change classes | 18 | Unblocked work: task graph, parallel lanes, long-running loops |
| 08 | Security and data protection | 19 | Metrics and evals |
| 09 | Open source first | 20 | Compliance crosswalk (EU AI Act, ISO 42001, NIST) |
| 10 | Human-in-the-loop gates | 21 | Interop: standards + Spec Kit / Kiro / BMAD / OpenSpec mapping |
| 11 | Multi-agent coordination | 22 | Research & discovery (source hierarchy, blockers, versioned docs) |
| 23 | Testing matrix (all test types, flaky, retest, traceability) | 24 | Architecture: diagrams, fitness functions, drift, impact |
| 25 | Task context packages (budgets, relevance, provenance) | 26 | Storage layers & portability (what goes where) |
| 27 | Enterprise context & onboarding | 28 | Workflow state machine & CLI reference |
| 29 | Enterprise capabilities matrix | 30 | Research synthesis: sources → adopted features |
| 31 | Execution infrastructure: env, sandbox, capabilities, budgets, contracts, recovery | 32 | Repository intelligence, impact, contracts, instructions, drift |
| 33 | Delivery & operations: CI, trackers, test data, deploy readiness, production feedback | 34 | Harness bench, metrics, calibration, AI-readiness |
| 40 | Inception (idea → approved plan, clickdummy feedback) · Kanban board · project health | 41 | Fast lane & waves · autonomy policy · STATUS report · Windows |

## Golden rules

0. **One command:** `./aidlc build-and-test next`. It enforces everything below.
1. **Contract before code.** No `TASK-####` + `acceptance.json`, no commit.
2. **Minimum sufficient context.** Pack first, and log any expansion.
3. **The harness decides done.** Gates and `ready.py --verify`, never the model's opinion.
4. **Small PRs, one task each.** Max 3 mandates.
5. **Write it down.** The next agent, or the next model, starts with zero memory.
6. **Enforce, don't hope.** Rules that matter live in hooks, CI and branch protection.
7. **Stop at gates.** Asking is cheap and a wrong irreversible action is expensive.
8. **Autonomy ≠ boundary.** What you may decide (L0–L4) and what you can technically do (sandbox S0–S4, capabilities, budgets) are separate, and both apply.

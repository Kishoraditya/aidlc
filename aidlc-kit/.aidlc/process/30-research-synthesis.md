# 30 — Research Synthesis: what the field does, and what this kit adopted

The kit is a **composition of proven practices used as peripherals around one flow** (`./aidlc build-and-test next`).
Every row names the source idea and where it lives here, so you can trace (and challenge) each design decision.

| Source | Idea | Adopted as |
|---|---|---|
| **Andrej Karpathy**, Software 3.0 talk (YC AI Startup School, 2025) | Partial autonomy + **autonomy slider**. Make **verification fast and easy**. Keep AI on a **tight leash** | Autonomy levels L0–L4 per task (`process/14`), small ≤3-mandate tasks, fast deterministic gates, `implemented ≠ verified` |
| Karpathy, "agentic engineering" (Feb 2026) | You orchestrate agents and act as oversight, without compromising quality | The whole human-gated pipeline. Human-only approvals. Quality gates are non-bypassable |
| **Garry Tan's gstack** (open-source Claude Code skills) | A process of role skills run in sprint order (think → plan → build → review → test → ship → retro) with product challenge up front, plus safety skills | Role catalogue + skills: `aidlc-product-review` (forcing questions, scope modes), `aidlc-investigate`, `aidlc-retro`, guard/kill switch |
| **OpenAI**, "Harness engineering" (Feb 2026) | Repo knowledge as **system of record**, a short AGENTS.md as a **map**, mechanical enforcement (structural tests, linters with remediation), **doc-gardening / garbage-collection** agents, quality scores, versioned execution plans | AGENTS.md ≈75 lines as a map, `.aidlc/` system of record, fitness violations carry `fix` hints, `aidlc garden`, `aidlc readiness`, task logs + plans in repo |
| **Stripe Minions** | Unattended one-shot agents producing human-reviewed PRs, **Blueprints** mixing deterministic nodes with agent loops, one isolated **devbox** per task | The 15-step pipeline *is* a blueprint (deterministic steps 1–8, 10–15 around agent step 9). Worktree/devcontainer per task. Human review at Gate 2 |
| **Factory Agent Readiness** (8 pillars, 5 levels, CI gating) | Score whether the *repo* is ready for autonomy, then block merges that lower it | `aidlc readiness` (9 pillars, levels 1–5, remediation tasks, `--ratchet` in CI), fully deterministic so the gate is stable |
| **Google DORA 2025** (AI Capabilities Model) | AI amplifies existing strengths/dysfunctions. 7 capabilities incl. clear AI policy, healthy data ecosystem, user-centric focus | AI governance (enterprise/16), enterprise context + knowledge, version control discipline, small batches, product strategy (enterprise/17), platform (CLI) |
| **AWS AI-DLC** | Inception → Construction → Operations, adaptive depth, human approval | `process/01` lifecycle, risk classes XS → R |
| **Anthropic** context engineering + long-running harnesses | Finite attention budget, compaction, structured notes, sub-agents. Initializer + feature list + progress file | Context packages with budgets, `aidlc compact`, handoffs, acceptance.json pass-flags, run journals |
| **ACE: Agentic Context Engineering** (ICLR 2026) | Contexts as **evolving playbooks** with generation → reflection → curation, and incremental deltas to avoid brevity bias/context collapse | `aidlc learn` playbook (dedupe → reinforce, helpful/harmful counters, never rewrite), top entries injected into context packages |
| **Chroma "Context Rot"** (2025) + lost-in-the-middle | Performance degrades as input grows, even on simple tasks | Small default budgets, relevance-first inlining, load-on-demand, **recap at the end** of every package |
| **SWE-agent ACI** (NeurIPS 2024) | Interface design matters as much as the model: concise feedback, guardrails like lint-on-edit | Gate output tails (redacted, 15 lines), guard hooks, failure classes, remediation hints |
| **METR** time horizons + developer RCT | Task length agents can do keeps doubling, but felt productivity ≠ measured productivity | Autonomy raised by *measured* readiness/metrics, not belief. `metrics.py`, `aidlc retro`, evals |
| **AI code review market** (CodeRabbit, Greptile, Bugbot, Qodo, Graphite) | Codebase-aware review. Same-family reviewers limit independent verification | Deterministic review package + **cross-family reviewer** warning + independent review for L/R |
| **Frugality research** (prompt caching, cache-aware routing) | Switching models mid-session wipes prompt-cache savings. Route at **session/task** level. Stable prefixes | `model_routing` (tier chosen once per task and pinned), stable sections first in packages, budgets halt runaway spend |
| **Spec-driven development** (Spec Kit, Kiro, BMAD, OpenSpec; Fowler/Thoughtworks) | Spec as the artifact, EARS requirements, persona agents | Contracts + EARS acceptance, interop mapping (`process/21`) |
| **Security**: OWASP Agentic Top 10, Rule of Two, lethal trifecta, OWASP MCP | Least agency, break the trifecta, tool poisoning | `process/17`, guard, permissions, MCP allowlist |
| **Standards**: AGENTS.md, Agent Skills, MCP, A2A, OTel GenAI | Interoperability | Pointer files, `.aidlc/skills`, allowlist, registry fields, event schema |

## Design principles distilled
1. **Harness > model.** Invest in environment, interfaces and feedback loops. The model is swappable.
2. **Deterministic shell, agentic core.** Everything that can be deterministic is (selection, context, gates, approvals, evidence). Only implementation is agentic.
3. **Verification is the product.** Fast, independent, content-bound verification decides "done".
4. **Repo is the memory.** Durable, reviewable files. Chat history is never required.
5. **Continuous entropy control.** Garden, playbook and readiness run continuously in small increments.
6. **Measure, then grant autonomy.** Readiness and metrics, not vibes, move the autonomy slider.
7. **Frugal by construction.** Small packages, session-pinned routing, cache-friendly ordering, budgets.

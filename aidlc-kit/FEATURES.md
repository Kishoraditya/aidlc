# aidlc: Feature Tracker (v4.1)

> One list of everything the kit does, in the words used when it was asked for, plus what research added.
> **Status (verified, not declared):** Tested = covered by a self-test or `aidlc bench` scenario that passed in the last run · Built (untested) = implemented, no automated proof yet · Planned = next step, not built yet · Configure = needs your settings · Doc = process guidance, not code · [R] = added from research · [v3.2] / [v3.3] = added from the gap reviews.
> **Dimensions (v3.3)** — Impl: Missing / Partial / Implemented · Testing: None / Unit / Integration / Adversarial / Benchmarked · Enforcement: Prompt / Advisory / Hook / Runtime / OS-level · Portability: Native / Adapter / Linux-only / Unsupported · Evidence: None / Local / CI / Reproducible · Maturity: Experimental / Stable / Production-ready. Computed from test evidence by `./aidlc features --update-tracker`; nothing is hand-marked. **Production-ready requires CI evidence** (the self-test passing on a CI runner writes `state/ci-evidence.json`); until you run the `aidlc` workflow, adversarially tested features show as Stable.
> Regenerate statuses: `./aidlc self-test && ./aidlc bench && ./aidlc features --update-tracker`.
> **Where:** CLI command, file or process doc where it lives. Run `./aidlc` with no arguments for the next best action.

---

## 1. One command, end-to-end flow

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 1.1 | One command to keep building next and follow all procedure precisely ("build and test next") | Tested | `./aidlc build-and-test next` (alias `./aidlc next`) | Implemented | Integration | Runtime | Native | Local | Stable |
| 1.2 | 15 steps: read state → validate readiness → load policies → next eligible task → resolve dependencies → minimal context package → select agent/tools → isolated workspace → execute → tests + verification → human approval → integration checks → status + evidence → handoff + execution state → next task | Tested | `process/28`, `cli/pipeline.py` | Implemented | Integration | Runtime | Native | Local | Stable |
| 1.3 | Interactive mode (the calling agent implements) and headless mode (`--run`, `--loop N`) | Tested | pipeline | Implemented | Integration | Runtime | Native | Local | Stable |
| 1.4 | Resumable after interruptions (run journal, idempotent steps) | Tested | `./aidlc resume` | Implemented | Integration | Runtime | Native | Local | Stable |
| 1.5 | Full command set: init, onboard, analyze, plan, build-and-test next, task show, verify, review, status, explain, handoff, resume, audit, visualize, release | Tested | `./aidlc --help` | Implemented | Integration | Runtime | Native | Local | Stable |
| 1.6 | [R] No-arg guide: the single next best action | Tested | `./aidlc` | Implemented | Integration | Runtime | Native | Local | Stable |
| 1.7 | [R] Deterministic shell + agentic core ("blueprints": deterministic steps around one agent step) | Tested | pipeline (after Stripe Minions) | Implemented | Integration | Runtime | Native | Local | Stable |
| 1.8 | Works for individuals and enterprises (interactive, no infra needed; scales with CI, bot identities, shared enterprise repo) | Tested | INSTALL.md | Implemented | Adversarial + Benchmarked | Runtime | Native | Local | Stable |

## 2. Copy-paste install, any repo, any agent

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 2.1 | Copy-paste into any repository, enterprise ready; never overwrites (writes `*.aidlc-new`) | Tested | `install.sh` | Implemented | Adversarial + Benchmarked | Prompt | Native | Local | Stable |
| 2.2 | Small README append so every agent knows where to start | Tested | `README_APPEND.md` | Implemented | Integration | Prompt | Native | Local | Stable |
| 2.3 | AGENTS.md open standard as the single source of truth, kept short as a map (≈80 lines) | Tested | `AGENTS.md` | Implemented | Integration | Prompt | Native | Local | Stable |
| 2.4 | Pointer files for Claude, Gemini, Cursor, Kiro, Copilot | Tested | `CLAUDE.md`, `GEMINI.md`, `.cursor/`, `.kiro/`, `.github/copilot-instructions.md` | Implemented | Integration | Prompt | Native | Local | Stable |
| 2.5 | Agent Skills (SKILL.md standard): onboard, product-review, decompose, build-task, research, architecture, investigate, handoff, review, resolve-conflict, security-check, retro | Tested | `.aidlc/skills/` (linked to `.claude/skills/`) | Implemented | Integration | Prompt | Native | Local | Stable |
| 2.6 | Claude Code slash command `/build-and-test-next` | Tested | `.claude/commands/` | Implemented | Integration | Prompt | Native | Local | Stable |
| 2.7 | Model-agnostic execution: agents are configurable commands, no vendor lock-in | Tested | `.aidlc.local/config.json` | Implemented | Integration | Prompt | Native | Local | Stable |
| 2.8 | Existing (brownfield) projects, not just greenfield | Tested | `./aidlc analyze`, auto-detected gates | Implemented | Benchmarked | Prompt | Native | Local | Stable |
| 2.9 | Stdlib-only Python CLI (no dependencies added to your repo) | Tested | `aidlc`, `.aidlc/cli/` | Implemented | Integration | Prompt | Native | Local | Stable |

## 3. Query → tasks (decomposition)

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 3.1 | How tasks are broken down when a query is given: Epic → Story → Task contract | Tested | `./aidlc plan`, `process/02` | Implemented | Integration | Runtime | Native | Local | Stable |
| 3.2 | Mandate sizing (1 ≤ 4h · 2 ≈ 6–10h · 3 ≈ 2 days, never > 3) | Tested | contract + validation | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 3.3 | Five Whys, MECE, story mapping, walking skeleton, SPIDR, INVEST, contract-first, spikes, MoSCoW/RICE/WSJF, critical path | Doc | `process/02` | Implemented (doc) | None | Prompt | Native | None | — |
| 3.4 | EARS acceptance criteria with runnable verify commands, including a required failure-path criterion | Tested | `acceptance.json`, Gate 1 validation | Implemented | Integration | Runtime | Native | Local | Stable |
| 3.5 | Duplicate work detection (similar titles, existing task branches) | Tested | `task new`, pipeline step 4 | Implemented | Integration | Runtime | Native | Local | Stable |
| 3.6 | Rule-based risk classification (auth/payments/migrations/infra → R) | Tested | `config.risk_rules` | Implemented | Integration | Runtime | Native | Local | Stable |
| 3.7 | Dependency graph: blocked_by, related, discovered_from, touches, parallel_safe | Tested | contract front-matter, `ready.py` | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 3.8 | Discovered work becomes a new task, never a silent edit | Tested | `--discovered-from` | Implemented | Integration | Runtime | Native | Local | Stable |
| 3.9 | [R] Product challenge before building (forcing questions, scope modes expand/hold/reduce/reject) | Doc | `aidlc-product-review` skill (after gstack) | Implemented (doc) | None | Prompt | Native | None | — |

## 4. Precise per-task context (saves tokens)

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 4.1 | Task-specific context package; don't give every agent the entire project | Tested | `./aidlc context TASK` | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.2 | Sections: Objective, Scope, Dependencies, Architecture (relevant only), Files, Standards, Contracts, Tests, Risks, Evidence, Completion (+ Knowledge, Playbook, Recap) | Tested | `context-package.md` | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.3 | Context budgets and token budgets (package + whole task) | Tested | `config.budgets` | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.4 | Context relevance scoring (deterministic) | Tested | `context.py SCORES` | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.5 | Automatic context compaction (archive full log to Layer 2) | Tested | `./aidlc compact` | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.6 | Reusable project knowledge (facts with source, confidence, expiry) | Tested | `./aidlc knowledge` | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.7 | Task-specific memory (task folder: log, questions, decisions, verification) | Tested | `.aidlc/state/tasks/TASK-*` | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.8 | Explicit handoff packages | Tested | `handoff.yaml/json` | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.9 | Context provenance: where each instruction came from (source, tier, sha, date) | Tested | package items | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.10 | Detection of conflicting or outdated context (unaccepted ADRs, missing files, expired facts, stale docs) | Tested | package ⚠️ section; CONFLICT halts | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.11 | Context isolation ≠ knowledge isolation (shared contracts, decisions, dependency outcomes included) | Tested | Dependencies/Contracts sections | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.12 | [R] Recap at the end of each package (counters context rot / lost-in-the-middle) | Tested | package | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.13 | [R] Stable sections first (prompt-cache-friendly ordering) | Tested | package order | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.14 | [R] Evolving playbook (ACE-style delta curation, helpful/harmful counters, dedupe → reinforce) fed into packages | Tested | `./aidlc learn` | Implemented | Integration | Runtime | Native | Local | Stable |
| 4.15 | [R] llms.txt index for agents (progressive disclosure) | Tested | `./aidlc llms-txt` | Implemented | Integration | Runtime | Native | Local | Stable |

## 5. Multiple agents: control, coordination, unblocked work

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 5.1 | Agent role definitions and permissions (orchestrator, planner, architect, builder, tester, reviewer, security, doc-keeper, release) | Tested | `process/14`, `policy/permissions.yaml` | Implemented | Integration | Hook | Native | Local | Stable |
| 5.2 | Autonomy levels L0–L4 ([R] Karpathy's "autonomy slider") | Tested | contract `autonomy`, readiness-recommended max | Implemented | Integration | Runtime | Native | Local | Stable |
| 5.3 | Task ownership, claims, reassign | Tested | `owner`, `task reassign` | Implemented | Integration | Runtime | Native | Local | Stable |
| 5.4 | Dependency-aware scheduling, parallel execution where safe, lanes | Tested | `ready.py --lanes N` | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 5.5 | File/resource conflict detection (`touches` overlap, parallel_safe) | Tested | ready + verify scope check | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 5.6 | Branch or worktree isolation | Tested | `config.isolation` | Implemented | Integration | Runtime | Native | Local | Stable |
| 5.7 | Integration checkpoints + merge conflict detection (git merge-tree) | Tested | pipeline step 12 | Implemented | Integration | Runtime | Native | Local | Stable |
| 5.8 | Merge conflict resolution procedure; union merge for append-only logs | Tested | `.gitattributes`, `process/26` | Implemented | Integration | Runtime | Native | Local | Stable |
| 5.9 | Agent failure recovery, timeouts and retry policies with backoff | Tested | `config.retries`, `timeout_s` | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 5.10 | Failure classification: code defect, tool failure, environment, rate limit, timeout, bad requirement, flaky | Tested | `verify.classify_failure` | Implemented | Adversarial + Benchmarked | Runtime | Native | Local | Stable |
| 5.11 | Agent-to-agent communication protocol (file mailbox, typed messages, acks; A2A for remote) | Tested | `msg.py`, `schemas/message` | Implemented | Integration | Runtime | Native | Local | Stable |
| 5.12 | Switching agents/LLMs with context transfer + read-back | Tested | `handoff`, `resume --readback` | Implemented | Integration | Runtime | Native | Local | Stable |
| 5.13 | Independent review of high-risk work; cross-model-family reviewer (self-preference bias) | Tested | `./aidlc review`, `approval.independent_review_classes` | Implemented | Integration | Runtime | Native | Local | Stable |
| 5.14 | Live state from task branches (no hidden in-flight work) | Tested | status/dashboard overlay | Implemented | Integration | Runtime | Native | Local | Stable |
| 5.15 | Single-agent lock (default) + parallel mode | Tested | LOCK, lanes | Implemented | Integration | Runtime | Native | Local | Stable |
| 5.16 | Long-running autonomous loops (Ralph-style) with sandbox + budget + STOP | Tested | `scripts/loop.sh`, `--run --loop` | Implemented | Integration | Runtime | Native | Local | Stable |

## 6. Deterministic frameworks, biases, decisions, conflicts

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 6.1 | Schema validation, typed interfaces (JSON Schemas) | Tested | `.aidlc/schemas/` | Implemented | Integration | Runtime | Native | Local | Stable |
| 6.2 | Explicit workflow state machine (draft → … → verified → approved → integrated → done) | Tested | `core.TRANSITIONS`, `process/28` | Implemented | Unit | Runtime | Native | Local | Stable |
| 6.3 | Policy-as-code (guard rules, permissions, storage policy, fitness rules) | Tested | `.aidlc/policy/`, config | Implemented | Integration | Runtime | Native | Local | Stable |
| 6.4 | Required approval gates (G1 plan, G2 PR, G3 release), human-only edges | Tested | `./aidlc approve` | Implemented | Integration | Runtime | Native | Local | Stable |
| 6.5 | Standardised scoring: decision matrices with criteria, weights, evidence, confidence | Doc | ADR + research templates | Implemented (doc) | None | Prompt | Native | None | — |
| 6.6 | Decision classification: reversibility, Cynefin, blast radius; DACI; pre-mortem; Six Hats; steel-manning | Doc | `process/13` | Implemented (doc) | None | Prompt | Native | None | — |
| 6.7 | Source-of-truth precedence + conflict ladder (evidence → executable → critique → cross-model judge → human) | Built (untested) | `process/13`, `aidlc-resolve-conflict`, conflict record | Implemented | None | Runtime | Native | None | Experimental |
| 6.8 | Bias checklist (sycophancy, self-preference, position/verbosity, premature completion, anchoring, confirmation, sunk cost, scope creep, context rot, automation bias, perception gap) | Doc | `process/13` | Implemented (doc) | None | Prompt | Native | None | — |
| 6.9 | Facts vs assumptions vs recommendations vs approvals (tags, research tiers) | Tested | logs, research records | Implemented | Integration | Runtime | Native | Local | Stable |
| 6.10 | Reproducible builds / locked dependency versions / deterministic tests | Configure | env fingerprint, lockfile checks, `process/23` | Partial | None | Runtime | Native | None | Experimental |

## 7. Tests and verification

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 7.1 | Always tests: test-first, gate per change type | Tested | `config.gates` | Implemented | Integration | Runtime | Native | Local | Stable |
| 7.2 | Unit, integration, e2e, contract, regression, visual regression, accessibility, performance/load, security (SAST/DAST/secrets/deps), container scanning, IaC validation, DB migration testing, cross-browser/device, smoke, failure/recovery | Configure | `process/23` (templates auto-added, set your tools) | Partial | None | Runtime | Native | None | Experimental |
| 7.3 | Independent test verification (fresh worktree at committed HEAD) | Tested | `./aidlc verify --worktree` | Implemented | Integration | Runtime | Native | Local | Stable |
| 7.4 | Coverage and quality thresholds | Configure | gate commands | Partial | None | Runtime | Native | None | Experimental |
| 7.5 | Flaky-test detection (reruns, pass-after-fail recorded) | Tested | `flaky.json` | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 7.6 | Test evidence retention (summaries in git, full logs in Layer 2) | Tested | evidence store | Implemented | Integration | Runtime | Native | Local | Stable |
| 7.7 | Test-to-requirement traceability (AC → verify → result → files) | Tested | test report, dashboard | Implemented | Integration | Runtime | Native | Local | Stable |
| 7.8 | Reproducible failure reports (redacted tail, failure class, env fingerprint, blocker record) | Tested | `test-report.md`, `aidlc blocker` | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 7.9 | Mandatory retesting after relevant code changes (content-bound verification) | Tested | `is_fresh`, approval refusal | Implemented | Integration | Runtime | Native | Local | Stable |
| 7.10 | Task completion vs verified task completion | Tested | `implemented` ≠ `verified` | Implemented | Unit | Runtime | Native | Local | Stable |
| 7.11 | Auto-generated test report and PR body sections | Tested | `test-report.md`, PR template | Implemented | Integration | Runtime | Native | Local | Stable |
| 7.12 | [R] Generation-verification loop kept fast (only gates relevant to changed files) | Tested | gate `when` selection | Implemented | Integration | Runtime | Native | Local | Stable |

## 8. Security and compliance

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 8.1 | Secrets detection (scanner + gitleaks), redaction before every write | Tested | `./aidlc scan secrets`, `core.redact` | Implemented | Adversarial + Benchmarked | Hook | Native | Local | Stable |
| 8.2 | Secret management and rotation (secret manager, never git) | Configure | storage policy, enterprise/07 | Partial | None | Hook | Native | None | Experimental |
| 8.3 | RBAC / least privilege / least agency; agent identity and authentication (one bot identity per agent) | Configure | permissions, registry, `process/17` | Partial | None | Hook | Native | None | Experimental |
| 8.4 | Repository access controls (CODEOWNERS, branch protection) | Configure | `.github/CODEOWNERS` | Partial | None | Hook | Native | None | Experimental |
| 8.5 | Dependency vulnerability scanning, licence compliance (allowlist, dependency review) | Tested | CI, `process/09` | Implemented | Integration | Hook | Native | Local | Stable |
| 8.6 | SBOM (minimal CycloneDX; Syft for full) | Tested | `analysis/sbom.cdx.json` | Implemented | Integration | Hook | Native | Local | Stable |
| 8.7 | SAST, DAST, container scanning | Configure | gates | Partial | None | Hook | Native | None | Experimental |
| 8.8 | Threat modelling (STRIDE + agentic section) | Doc | `templates/threat-model.md` | Implemented (doc) | None | Prompt | Native | None | — |
| 8.9 | Data classification, PII detection (incl. Indian formats) | Tested | `./aidlc scan pii`, enterprise/07 | Implemented | Adversarial | Hook | Native | Local | Stable |
| 8.10 | Prompt-injection defences; untrusted documentation and tool-output handling; Rule of Two / lethal trifecta | Tested | guard, precedence rules, `process/17` | Implemented | Benchmarked | Hook | Native | Local | Stable |
| 8.11 | Enforced guardrails (Claude Code hooks → guard.py), kill switch | Tested | `.claude/settings.json`, `./aidlc pause` | Implemented | Adversarial | Hook | Native | Local | Stable |
| 8.12 | MCP allowlist (pinned versions, tool poisoning, rug pulls) | Configure | `policy/mcp-allowlist.yaml` | Partial | None | Hook | Native | None | Experimental |
| 8.13 | Audit trails + compliance audit | Tested | `./aidlc audit` | Implemented | Integration | Hook | Native | Local | Stable |
| 8.14 | Approval gates for production changes; supply-chain security; policy enforcement | Built (untested) | Gate 3, release provenance | Implemented | None | Hook | Native | None | Experimental |
| 8.15 | Compliance crosswalk (EU AI Act, ISO 42001, NIST AI RMF, GDPR/DPDP) | Doc | `process/20` | Implemented (doc) | None | Prompt | Native | None | — |
| 8.16 | OWASP Agentic Top 10 mapping | Doc | `process/17` | Implemented (doc) | None | Prompt | Native | None | — |

## 9. Storage, portability, what goes where

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 9.1 | Layer 1 shared/version-controlled: requirements, architecture + ADRs, task definitions/dependencies, contracts, standards, instructions, verified docs, test specs/summaries | Tested | `.aidlc/` | Implemented | Integration | Runtime | Native | Local | Stable |
| 9.2 | Layer 2 external/separate: execution history, detailed logs/traces, test artifacts/screenshots, build outputs, large research, performance reports, evidence archives, cost analytics | Tested | artifact store (`artifact://` + sha256) | Implemented | Integration | Runtime | Native | Local | Stable |
| 9.3 | Layer 3 developer-local: local env vars, personal agent prefs, local model configs, IDE settings, machine paths, local credentials, temp caches, experiments | Tested | `.aidlc.local/` (gitignored) | Implemented | Integration | Runtime | Native | Local | Stable |
| 9.4 | Configurable policy: must commit / never commit / optional / encrypt / retention / redaction / developer-specific vs project-wide | Tested | `policy/storage-policy.json` | Implemented | Integration | Runtime | Native | Local | Stable |
| 9.5 | What not to log to company GitHub repos (enforced by audit + redaction) | Tested | audit checks | Implemented | Integration | Runtime | Native | Local | Stable |
| 9.6 | Next agent in another environment, with another developer, still has tasks, test results, previous work | Tested | portable handoff contract | Implemented | Integration | Runtime | Native | Local | Stable |
| 9.7 | Portable task handoff contract (task_id, status, objective, owner agent/developer, branch, dependencies, completed, remaining, modified_files, verification, blockers, decisions, next_action, portable: true, requires_full_history: false) | Tested | `handoff.yaml` | Implemented | Integration | Runtime | Native | Local | Stable |
| 9.8 | Enterprise policies in a controlled shared repo | Tested | `./aidlc onboard --link` | Implemented | Integration | Runtime | Native | Local | Stable |
| 9.9 | No knowledge only in chat history | Tested | constitution #5 | Implemented | Integration | Runtime | Native | Local | Stable |

## 10. Organisational intelligence and enterprise context

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 10.1 | Company profile: industry, products, customers, operating model | Configure | enterprise/01 | Partial | None | Prompt | Native | None | Experimental |
| 10.2 | Business terminology, vocabulary, naming conventions | Configure | enterprise/02 | Partial | None | Prompt | Native | None | Experimental |
| 10.3 | Brand guidelines, visual identity, tone, communication style | Configure | enterprise/03 | Partial | None | Prompt | Native | None | Experimental |
| 10.4 | Design systems, component libraries, tokens, accessibility standards | Configure | enterprise/04 | Partial | None | Prompt | Native | None | Experimental |
| 10.5 | Engineering culture, coding standards, architectural preferences | Configure | enterprise/05, 06 | Partial | None | Prompt | Native | None | Experimental |
| 10.6 | Security policies, privacy requirements, regulatory obligations | Configure | enterprise/07, 08 | Partial | None | Prompt | Native | None | Experimental |
| 10.7 | Existing SOPs, deployment procedures, incident response | Configure | enterprise/12, 13 | Partial | None | Prompt | Native | None | Experimental |
| 10.8 | Product strategy, business objectives, KPIs, metrics, domain constraints, values, culture | Configure | enterprise/17 | Partial | None | Prompt | Native | None | Experimental |
| 10.9 | Documentation sources, internal portals, approved knowledge repositories | Configure | enterprise/14 | Partial | None | Prompt | Native | None | Experimental |
| 10.10 | Approval chains and decision-making authority | Configure | enterprise/15 | Partial | None | Prompt | Native | None | Experimental |
| 10.11 | Infrastructure, environments, env-var conventions, dependency maps | Configure | enterprise/09, `analysis/env-vars.md`, dependency map | Partial | None | Prompt | Native | None | Experimental |
| 10.12 | AI governance: approved models, agent permissions, tool restrictions, data-sharing rules | Configure | enterprise/16, `registry/tools.json` | Partial | None | Prompt | Native | None | Experimental |
| 10.13 | Onboarding questionnaire (17 areas, 98 questions) with completeness, owners, review_by freshness | Tested | `./aidlc onboard` | Implemented | Integration | Prompt | Native | Local | Stable |
| 10.14 | Only relevant enterprise context per task (applies_to) | Tested | context packages | Implemented | Integration | Prompt | Native | Local | Stable |
| 10.15 | Agents ask for missing enterprise facts instead of inventing them | Doc | `aidlc-onboard`, `process/27` | Implemented (doc) | None | Prompt | Native | None | — |

## 11. Research and discovery

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 11.1 | Source rule: official docs → project conventions → verified references → community → agent inference | Tested | `process/22`, research check | Implemented | Integration | Advisory | Native | Local | Stable |
| 11.2 | Discover official documentation first; correct documentation version per dependency | Tested | `analysis/docs-index.md` (version-pinned links) | Implemented | Integration | Advisory | Native | Local | Stable |
| 11.3 | Inspect existing repositories and understand their architecture | Tested | `./aidlc analyze` | Implemented | Integration | Advisory | Native | Local | Stable |
| 11.4 | Comparable implementations, established patterns; evaluate libraries/frameworks/tools/infra | Doc | research template matrix | Implemented (doc) | None | Prompt | Native | None | — |
| 11.5 | Licensing, maintenance, security, compatibility concerns | Tested | matrix + OSV/deps.dev links | Implemented | Integration | Advisory | Native | Local | Stable |
| 11.6 | Investigate blockers via error logs, issue trackers, changelogs, release notes | Tested | `./aidlc blocker` (signature, dedupe, versions, links) | Implemented | Integration | Advisory | Native | Local | Stable |
| 11.7 | Validate findings against multiple reliable sources (≥ 2 for [verified]) | Tested | `./aidlc research check` | Implemented | Integration | Advisory | Native | Local | Stable |
| 11.8 | Record sources, dates, confidence, decisions; distinguish facts from assumptions | Tested | research record | Implemented | Integration | Advisory | Native | Local | Stable |
| 11.9 | Knowledge freshness (expiry, stale detection) | Tested | knowledge, garden, audit | Implemented | Integration | Advisory | Native | Local | Stable |

## 12. Architecture (visual and governed)

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 12.1 | Architecture discovery and assessment | Tested | analyze + `aidlc-architecture` | Implemented | Integration | Runtime | Native | Local | Stable |
| 12.2 | ADRs (only humans accept) | Tested | `state/decisions/` | Implemented | Integration | Runtime | Native | Local | Stable |
| 12.3 | C4 diagrams, system context (Mermaid + PlantUML) | Doc | `templates/diagrams/` | Implemented (doc) | None | Prompt | Native | None | — |
| 12.4 | Component, service, deployment diagrams; infrastructure topology | Doc | templates | Implemented (doc) | None | Prompt | Native | None | — |
| 12.5 | Database ER diagrams (generated from SQL) | Tested | `analysis/er-diagram.mmd` | Implemented | Integration | Runtime | Native | Local | Stable |
| 12.6 | API contracts and sequence diagrams | Doc | templates | Implemented (doc) | None | Prompt | Native | None | — |
| 12.7 | Dependency and integration maps (generated + template) | Tested | `visuals/dependency-map.mmd`, module graph | Implemented | Integration | Runtime | Native | Local | Stable |
| 12.8 | Data flow and trust boundary diagrams | Doc | templates | Implemented (doc) | None | Prompt | Native | None | — |
| 12.9 | Architecture fitness functions (forbidden deps, cycles, fan-out, [R] file size) with [R] remediation hints | Tested | `./aidlc arch check` | Implemented | Integration | Runtime | Native | Local | Stable |
| 12.10 | Architectural drift detection (baseline) | Tested | `./aidlc arch drift` | Implemented | Integration | Runtime | Native | Local | Stable |
| 12.11 | Impact analysis before structural changes | Tested | `./aidlc arch impact` | Implemented | Integration | Runtime | Native | Local | Stable |
| 12.12 | Architecture change history | Tested | ADR timeline, dashboard | Implemented | Integration | Runtime | Native | Local | Stable |

## 13. Logs, traces, observability

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 13.1 | How to log: task log, session log, decision log, learning log, events | Tested | `process/06` | Implemented | Integration | Advisory | Native | Local | Stable |
| 13.2 | Per-task events with required fields per agent type/role | Tested | `events.jsonl` | Implemented | Integration | Advisory | Native | Local | Stable |
| 13.3 | OpenTelemetry GenAI semantic-conventions mapping (pinned version); v3.3 ships an OTLP exporter (48.1) | Doc | `process/16` | Implemented (doc) | None | Prompt | Native | None | — |
| 13.4 | Logs/traces per agent type, token usage, costs, tool execution | Tested | dashboard Observability | Implemented | Integration | Advisory | Native | Local | Stable |
| 13.5 | Policy + framework version stamped on every record | Tested | events, transitions, verification | Implemented | Integration | Advisory | Native | Local | Stable |

## 14. Visual control centre

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 14.1 | Architecture explorer (services, dependencies, animated data flows, violations) | Tested | `./aidlc visualize` | Implemented | Integration | Advisory | Native | Local | Stable |
| 14.2 | Agent operations (assignments, status, parallel tasks, failures) | Tested | dashboard | Implemented | Integration | Advisory | Native | Local | Stable |
| 14.3 | Observability (logs, traces, metrics, token usage, costs, tool execution) | Tested | dashboard | Implemented | Integration | Advisory | Native | Local | Stable |
| 14.4 | Task management (graph, dependencies, progress, blockers, approvals) + animated replay simulation | Tested | dashboard | Implemented | Integration | Advisory | Native | Local | Stable |
| 14.5 | Requirements-to-code traceability; test coverage view | Tested | Traceability tab | Implemented | Integration | Advisory | Native | Local | Stable |
| 14.6 | Security and compliance dashboard | Tested | audit tab | Implemented | Integration | Advisory | Native | Local | Stable |
| 14.7 | Architecture change history; agent decision timeline | Tested | Architecture/Decisions tabs | Implemented | Integration | Advisory | Native | Local | Stable |
| 14.8 | Human approval queue | Tested | Approvals tab | Implemented | Integration | Advisory | Native | Local | Stable |
| 14.9 | Cost per task/feature/project; context/token consumption analytics | Tested | Observability tab | Implemented | Integration | Advisory | Native | Local | Stable |
| 14.10 | Release readiness score | Tested | Overview | Implemented | Integration | Advisory | Native | Local | Stable |
| 14.11 | Self-contained HTML (offline, no CDN), local-only (Layer 3) | Tested | `.aidlc.local/visuals/` | Implemented | Integration | Advisory | Native | Local | Stable |

## 15. Enterprise capabilities

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 15.1 | Requirements traceability | Tested | §7.7 | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.2 | Change impact analysis | Tested | §12.11 | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.3 | Technical debt registry | Tested | `./aidlc debt` | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.4 | Feature flags (required in L/R rollback plans) | Doc | `process/29` | Implemented (doc) | None | Prompt | Native | None | — |
| 15.5 | Database migration governance (destructive DDL blocked without plan + approval) | Tested | `./aidlc review` | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 15.6 | Rollback and recovery; disaster recovery (project-state snapshot/restore) | Tested | `./aidlc snapshot/restore` | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.7 | Agent evaluation framework; agent regression testing (golden set) | Tested | `./aidlc eval run`, metrics | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.8 | Model-agnostic execution | Tested | §2.7 | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.9 | Tool registry (approved tools/versions/models) | Tested | `registry/tools.json` | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.10 | Plugin architecture | Tested | `.aidlc/plugins/` | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.11 | Workflow versioning; policy versioning | Tested | `VERSION`, `policy_hash` | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.12 | Cost and budget controls | Tested | budgets halt pipeline | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.13 | Human override: pause, reject, reassign, intervene | Tested | pause/unpause, task reject/reassign, gate-override | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 15.14 | Failure classification | Tested | §5.10 | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.15 | Knowledge freshness | Tested | §11.9 | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.16 | Backward compatibility (contract field removal flagged) | Tested | `./aidlc review` | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.17 | Release provenance (commits, tasks, verification, overrides, policy, SBOM, audit) | Tested | `./aidlc release prepare` | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.18 | Framework tested, versioned, secured, upgraded like enterprise software | Tested | self-tests (96), `framework.lock`, `aidlc upgrade` | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.19 | [R] Agent-readiness score (9 pillars, levels 1–5, remediation tasks, CI ratchet) | Tested | `./aidlc readiness` (after Factory) | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.20 | [R] Entropy control / doc gardening / garbage collection | Tested | `./aidlc garden` (after OpenAI harness engineering) | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.21 | [R] Data-driven retrospectives + continuous learning loop | Tested | `./aidlc retro`, `aidlc-retro` | Implemented | Integration | Runtime | Native | Local | Stable |
| 15.22 | [R] Root-cause investigation method | Doc | `aidlc-investigate` | Implemented (doc) | None | Prompt | Native | None | — |

## 16. Frugality, efficiency, developer and agent experience

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 16.1 | Small context packages; load-on-demand; budgets | Tested | §4 | Implemented | Integration | Runtime | Native | Local | Stable |
| 16.2 | [R] Session-level model routing (tier chosen once per task, pinned, to keep prompt caches warm) | Tested | `config.model_routing` | Implemented | Unit | Runtime | Native | Local | Stable |
| 16.3 | [R] Cheap tier for XS/S builders, frontier tier for review/security/architecture/R-L | Tested | routing rules | Implemented | Unit | Runtime | Native | Local | Stable |
| 16.4 | Concise feedback to agents (redacted 15-line tails; [R] SWE-agent ACI) | Tested | verify | Implemented | Integration | Runtime | Native | Local | Stable |
| 16.5 | Auto-generated test reports/handoffs (agents don't spend tokens writing them) | Tested | verify, pipeline | Implemented | Integration | Runtime | Native | Local | Stable |
| 16.6 | One command + no-arg guide + slash command | Tested | §1 | Implemented | Integration | Runtime | Native | Local | Stable |
| 16.7 | Zero-dependency tooling, offline dashboard | Tested | §2.9, §14.11 | Implemented | Integration | Runtime | Native | Local | Stable |

## 17. Repository hygiene, SOPs and community

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 17.1 | Tests, PRs, ignores, open source policy, code of conduct, contribution guidelines, where to start | Tested | CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, .gitignore, PR/issue templates | Implemented | Integration | Advisory | Native | Local | Stable |
| 17.2 | Conventional Commits + provenance trailers (Task/Agent/Model/Role) | Tested | `.gitmessage`, CI check | Implemented | Integration | Advisory | Native | Local | Stable |
| 17.3 | Open-source-first: search before building, licence allowlist | Doc | `process/09` | Implemented (doc) | None | Prompt | Native | None | — |
| 17.4 | PR shows steps covered (titles + files) and a summary of all files changed | Tested | PR template + CI check | Implemented | Integration | Advisory | Native | Local | Stable |
| 17.5 | Spec-driven interop (Spec Kit, Kiro, BMAD, OpenSpec) | Doc | `process/21` | Implemented (doc) | None | Prompt | Native | None | — |

## 18. Constitution: the 14 principles

Human authority supersedes agent authority · No task complete without verifiable evidence · No architectural change without traceable justification ·
No agent gets more context or permissions than necessary · No critical knowledge only in chat history · No secret accidentally committed or exposed ·
Reproducible executions · Portable tasks · Auditable decisions/changes/approvals · Resumable workflows · Facts vs assumptions vs recommendations vs approvals ·
Failed gates never bypassed silently · Supports existing projects · Framework tested, versioned, secured, upgraded like enterprise software. → `.aidlc/CONSTITUTION.md`

## 19. Research sources the kit draws on (→ `process/30`)

Andrej Karpathy (Software 3.0: autonomy slider, partial autonomy, fast verification, tight leash; "agentic engineering") · Garry Tan's gstack (role skills: office-hours/plan reviews/review/QA/ship/retro/investigate/guard) ·
OpenAI harness engineering (AGENTS.md as map, docs as system of record, mechanical enforcement, doc-gardening, garbage collection, quality score) · Stripe Minions (one-shot unattended agents, blueprints, devbox per task) ·
Factory Agent Readiness (pillars, maturity levels, CI gating) · Google DORA 2025 AI Capabilities Model · AWS AI-DLC · Anthropic context engineering + long-running harnesses ·
ACE: Agentic Context Engineering (evolving playbooks) · Chroma "Context Rot" · SWE-agent ACI · METR time horizons + developer RCT · AI code review tools (CodeRabbit, Greptile, Cursor Bugbot, Qodo, Graphite) ·
prompt-caching and cache-aware routing research · spec-driven development (Spec Kit, Kiro, BMAD, OpenSpec, Thoughtworks/Fowler) · OWASP Agentic Top 10, Meta Rule of Two, lethal trifecta, OWASP MCP ·
AGENTS.md, Agent Skills, MCP, A2A, OpenTelemetry GenAI · Beads, Ralph loop, git worktrees.

## 20. Known limits (honest)

- Sandbox strength is measured, not claimed: `./aidlc sandbox adversarial` runs 10 escape probes per backend. The Linux `ns` backend (user+mount+pid+net namespaces, read-only host, private /tmp and HOME, harness files and git hooks re-bound read-only, harness secrets masked) blocked all 10 here; `unshare` and `rlimit` miss 4–6 and are labelled as such. bubblewrap/Docker were not available in this environment, so their rows are untested; the macOS `seatbelt` backend is untested. No backend has seccomp: kernel exploits and same-uid ptrace are out of scope.
- Settings outside the repo (branch protection, bot identities, egress proxy, CI/tracker credentials) are yours to switch on. `./aidlc doctor` and readiness remind you.
- Repository intelligence, impact and contract parsing are deterministic heuristics. v3.3 adds a Python AST call graph (`aidlc symbols`); other languages get definitions + name-based references only, and dynamic dispatch is not resolved. They are strong for Python, JS/TS, Go, Java/Spring, SQL, OpenAPI, Protobuf, GraphQL and weaker elsewhere. Add an adapter or a dedicated gate (dependency-cruiser, ArchUnit, buf, oasdiff) for depth.
- GitHub/GitLab/Jira/Linear/CI adapters are tested against fake CLIs, not live services.
- Enterprise answers must come from your people. Agents ask and never invent.
- The kit never deploys and never merges. Deployment plans and release packages are inputs for a human-run pipeline.

- v3.3 evidence is local: the self-test suite (96 tests) passes on Python 3.9 and 3.13 on Linux; the `aidlc-platforms` workflow (macOS, Windows) ships but has not been run. Windows launchers (`aidlc.cmd`, `aidlc.ps1`) are untested.
- The A/B experiment runner is proven with a deterministic fake agent only. It measures nothing about real agents until you run it on a real corpus (`aidlc experiment run`). The bench still uses synthetic repos.
- Package registry checks (`aidlc deps check`) need network access to PyPI/npm; offline they check typosquat distance only and say so.
- Approvals bound to diffs, the hash-chained ledger and the extension pins are tamper-*evident*, not tamper-proof: someone with write access can rewrite history and re-chain it. Signing (`integrity.signing_key`, SSH keys) and branch protection make that visible; keep the signing key off agent machines.

## 21. Environment lifecycle & reproducibility [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 21.1 | Make the repository runnable, not merely understandable: diagnose, bootstrap, start, health, reset, teardown, verify | Tested | `./aidlc env …`, `process/31` | Implemented | Integration | Runtime | Native | Local | Stable |
| 21.2 | Runtime discovery: which runtimes and which versions (from .python-version, .nvmrc, go.mod, rust-toolchain, engines, …) | Tested | `cli/envlife.py`, adapters | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 21.3 | Dependency installation per ecosystem and package manager (uv, poetry, pip, pnpm, yarn, npm, go, cargo, maven, gradle, dotnet) | Tested | `./aidlc env bootstrap` | Implemented | Integration | Runtime | Native | Local | Stable |
| 21.4 | Service orchestration (compose services) and database setup (Postgres, MySQL, SQLite, Redis, MongoDB adapters) | Tested | `.aidlc/config/environment.json` | Implemented | Integration | Runtime | Native | Local | Stable |
| 21.5 | Fixture and test data setup as a lifecycle stage | Tested | `lifecycle.fixtures` | Implemented | Integration | Runtime | Native | Local | Stable |
| 21.6 | Health checks (commands or local URLs) with retry until healthy or timeout | Tested | `./aidlc env health --wait` | Implemented | Integration | Runtime | Native | Local | Stable |
| 21.7 | Environment reset that refuses production-looking targets | Tested | `./aidlc env reset --yes` | Implemented | Integration | Runtime | Native | Local | Stable |
| 21.8 | Cleanup / teardown | Tested | `./aidlc env teardown` | Implemented | Integration | Runtime | Native | Local | Stable |
| 21.9 | Isolation between tasks (COMPOSE_PROJECT_NAME, AIDLC_DB, AIDLC_PORT_OFFSET per task) | Tested | `envlife.task_env` | Implemented | Integration | Runtime | Native | Local | Stable |
| 21.10 | Reproducibility validation: fresh worktree at HEAD → bootstrap → required gates | Tested | `./aidlc env verify` | Implemented | Integration | Runtime | Native | Local | Stable |
| 21.11 | Environment variables validated by name (missing, undocumented); values never printed or stored | Tested | `./aidlc env diagnose` | Implemented | Benchmarked | Runtime | Native | Local | Stable |

## 22. Execution sandbox (real boundaries, not just guardrails) [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 22.1 | The autonomy slider and the execution security boundary are two different things: L0–L4 map to sandbox profiles S0–S4 | Tested | `cli/sandbox.py`, `config.sandbox` | Implemented | Adversarial | OS-level | Linux (ns/bwrap/docker); rlimit elsewhere | Local | Stable |
| 22.2 | Backends probed and the strongest used: Docker/Podman → bubblewrap → ns (v3.3) → unshare → rlimit | Tested | `./aidlc sandbox status` | Implemented | Integration | OS-level | Linux (ns/bwrap/docker); rlimit elsewhere | Local | Stable |
| 22.3 | Filesystem boundaries (read-only, scratch, task workdir, isolated) plus a post-run boundary check against the write scope | Tested | profiles S0–S4 | Implemented | Adversarial | OS-level | Linux (ns/bwrap/docker); rlimit elsewhere | Local | Stable |
| 22.4 | Network restrictions: none, egress proxy, or host | Tested | `sandbox.egress_proxy` | Implemented | Integration | OS-level | Linux (ns/bwrap/docker); rlimit elsewhere | Local | Stable |
| 22.5 | Credential isolation: scrubbed environment, only allowed credentials pass | Tested | `sandbox._env` | Implemented | Adversarial | OS-level | Linux (ns/bwrap/docker); rlimit elsewhere | Local | Stable |
| 22.6 | Process restrictions and CPU / memory / file-size / wall-clock limits | Tested | rlimits, timeout | Implemented | Adversarial + Benchmarked | OS-level | Linux (ns/bwrap/docker); rlimit elsewhere | Local | Stable |
| 22.7 | Workspace isolation (task worktree, temporary HOME) | Tested | `config.isolation` | Implemented | Integration | OS-level | Linux (ns/bwrap/docker); rlimit elsewhere | Local | Stable |
| 22.8 | Cleanup: the whole process group is killed on timeout or cancel | Tested | `sandbox.kill_group` | Implemented | Benchmarked | OS-level | Linux (ns/bwrap/docker); rlimit elsewhere | Local | Stable |
| 22.9 | Auditability: every sandboxed run is an event (profile, backend, exit state, violations) | Tested | events | Implemented | Integration | OS-level | Linux (ns/bwrap/docker); rlimit elsewhere | Local | Stable |
| 22.10 | Proves what is really enforced on this machine instead of assuming it | Tested | `./aidlc sandbox test` | Implemented | Adversarial | OS-level | Linux (ns/bwrap/docker); rlimit elsewhere | Local | Stable |
| 22.11 | Headless runs refused when the sandbox is weaker than the autonomy requires | Tested | pipeline step 7 | Implemented | Integration | OS-level | Linux (ns/bwrap/docker); rlimit elsewhere | Local | Stable |

## 23. Capability-based tool authorization [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 23.1 | Per-task capabilities: repository read/write/delete, tools, external network/database/production, credentials | Tested | `tasks/T/capabilities.json` | Implemented | Adversarial | Hook | Native | Local | Stable |
| 23.2 | Validated at execution time by the guard hook, not by prompts | Tested | `policy/guard.py` → `cli/capabilities.py` | Implemented | Adversarial + Benchmarked | Hook | Native | Local | Stable |
| 23.3 | Authorization by task, by agent role, by risk, by environment, by resource | Tested | `policy/capabilities.json` | Implemented | Benchmarked | Hook | Native | Local | Stable |
| 23.4 | Tool classes for shell commands (git.read, test.run, pkg.install, infra.mutate, db.write, network.request, …) | Tested | `tool_classes` | Implemented | Adversarial | Hook | Native | Local | Stable |
| 23.5 | Shell writes (redirects, tee, cp/mv, sed -i, touch) checked against the write scope | Tested | `shell_write_targets` | Implemented | Adversarial | Hook | Native | Local | Stable |
| 23.6 | Never delete tests: deleting test files needs an explicit human grant | Tested | delete scope | Implemented | Adversarial | Hook | Native | Local | Stable |
| 23.7 | Credential references and production targets detected in commands | Tested | `credential_pattern`, `production_markers` | Implemented | Adversarial | Hook | Native | Local | Stable |
| 23.8 | MCP tools authorised per server | Tested | `mcp.<server>` capability | Implemented | Adversarial | Hook | Native | Local | Stable |
| 23.9 | Dynamic permission escalation with approval: agent requests, human grants | Tested | `./aidlc caps request` · `./aidlc grant` | Implemented | Adversarial | Hook | Native | Local | Stable |
| 23.10 | Expiring permissions and permission revocation | Tested | `--ttl`, `./aidlc caps revoke` | Implemented | Adversarial | Hook | Native | Local | Stable |
| 23.11 | Tool-call audit (every allowed and denied call) | Tested | `.aidlc.local/tool-calls.jsonl`, `./aidlc caps audit T` | Implemented | Adversarial + Benchmarked | Hook | Native | Local | Stable |

## 24. Repository intelligence layer [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 24.1 | Machine-readable, continuously maintained repository model, not just an analysis report | Tested | `.aidlc/intelligence/repository.json` | Implemented | Integration | Advisory | Native | Local | Stable |
| 24.2 | Identity, languages, frameworks, build system, entry points | Tested | `./aidlc intel build` | Implemented | Adversarial + Benchmarked | Advisory | Native | Local | Stable |
| 24.3 | API map (Flask, FastAPI, Django, Express, Spring, Go, NestJS endpoints) | Tested | `api.endpoints` | Implemented | Integration | Advisory | Native | Local | Stable |
| 24.4 | Background workers and event consumers | Tested | `workers`, `consumers` | Implemented | Integration | Advisory | Native | Local | Stable |
| 24.5 | Data model (ORM models, SQL tables), migrations, database access patterns | Tested | `data_model`, `migrations`, `db_access` | Implemented | Integration | Advisory | Native | Local | Stable |
| 24.6 | Test architecture, CI/CD architecture, infrastructure (Docker, compose, Kubernetes, Terraform, Helm) | Tested | `tests`, `ci`, `infrastructure` | Implemented | Integration | Advisory | Native | Local | Stable |
| 24.7 | Configuration sources and external integrations (SDKs, hosts) | Tested | `config`, `integrations` | Implemented | Integration | Advisory | Native | Local | Stable |
| 24.8 | Security boundaries, critical workflows, ownership (CODEOWNERS), deployment topology, constraints, known debt | Tested | model sections | Implemented | Integration | Advisory | Native | Local | Stable |
| 24.9 | Human section preserved across rebuilds (critical workflows, boundaries, notes) | Tested | `human` | Implemented | Integration | Advisory | Native | Local | Stable |
| 24.10 | Updated when structural changes happen (structural hash, pipeline refresh, CI check) | Tested | `./aidlc intel check` | Implemented | Integration | Advisory | Native | Local | Stable |
| 24.11 | Feeds context packages: repository map for the files a task touches | Tested | context package Architecture | Implemented | Integration | Advisory | Native | Local | Stable |

## 25. Agent execution contracts & failure containment [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 25.1 | Universal execution contract per invocation: input, output, expected artifacts, allowed actions, timeout, budget, success/failure/exit/retry/escalation conditions, cancellation, side-effect policy | Tested | `./aidlc exec-contract T` | Implemented | Integration | Runtime | Native | Local | Stable |
| 25.2 | Explicit exit states: verified, blocked, approval required, failed, timeout, cancelled, budget exhausted | Tested | contract `exit_states` | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 25.3 | Cancellation propagation (process group SIGTERM → SIGKILL) | Tested | `./aidlc cancel T` | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 25.4 | Zombie process detection and dead runs | Tested | `./aidlc recover` | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 25.5 | Retry exhaustion → escalation | Tested | pipeline step 9 | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 25.6 | Partial-result handling: diff saved as evidence before stopping | Tested | `execution.save_partial` | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 25.7 | Task abandonment: stale claims released | Tested | `recover --abandon-hours` | Implemented | Integration | Runtime | Native | Local | Stable |
| 25.8 | Recovery from corrupt execution state (bad lines quarantined, status restored from history) | Tested | `./aidlc recover --yes` | Implemented | Adversarial + Benchmarked | Runtime | Native | Local | Stable |
| 25.9 | Stale lock recovery | Tested | `recover` | Implemented | Integration | Runtime | Native | Local | Stable |

## 26. Multidimensional execution budgets [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 26.1 | Eleven dimensions: wall-clock (working time only), model calls, tokens, money, tool calls, shell commands, retries, files changed, lines changed, network requests, concurrent agents | Tested | `./aidlc budget show T` | Implemented | Integration | Runtime | Native | Local | Stable |
| 26.2 | Warn at thresholds (80 %) | Tested | `budgets.warn_at` | Implemented | Integration | Runtime | Native | Local | Stable |
| 26.3 | Stop at hard limits: live in the guard for tool dimensions, in the supervisor for time and size | Tested | guard, sandbox `on_tick` | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 26.4 | Escalate and preserve evidence | Tested | escalation events, partial results | Implemented | Integration | Runtime | Native | Local | Stable |
| 26.5 | Human-approved extension | Tested | `./aidlc budget extend` | Implemented | Integration | Runtime | Native | Local | Stable |
| 26.6 | Scaled by risk class | Tested | `budgets.scale_by_risk` | Implemented | Integration | Runtime | Native | Local | Stable |
| 26.7 | Agents report model usage | Tested | `./aidlc usage T --tokens --cost` | Implemented | Integration | Runtime | Native | Local | Stable |

## 27. CI/CD as a first-class harness interface [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 27.1 | Detect CI (GitHub Actions, GitLab CI, Azure, Jenkins, CircleCI, Bitbucket adapters) | Tested | `.aidlc/adapters/ci/` | Implemented | Integration | Runtime | Adapter | Local | Stable |
| 27.2 | Understand existing pipelines: workflows, jobs, triggers, commands | Tested | `./aidlc ci inspect` | Implemented | Integration | Runtime | Adapter | Local | Stable |
| 27.3 | Verify changes against the repository's actual CI requirements (CI checks vs local gates, both ways) | Tested | `alignment` | Implemented | Integration | Runtime | Adapter | Local | Stable |
| 27.4 | Read CI results | Tested | `./aidlc ci status` (gh/glab/az) | Implemented | Adversarial | Runtime | Adapter | Local | Stable |
| 27.5 | Retrieve failures, tell infrastructure from code from flaky, map to the task, write a blocker record | Tested + configure | `./aidlc ci diagnose` | Partial | Integration | Runtime | Adapter | Local | Stable |
| 27.6 | Reproduce failures locally (CI shell steps in the sandbox) | Tested | `./aidlc ci run --local` | Implemented | Adversarial | Runtime | Adapter | Local | Stable |
| 27.7 | Trigger pipelines without duplicate runs | Tested | `./aidlc ci run` | Implemented | Adversarial | Runtime | Adapter | Local | Stable |
| 27.8 | The existing CI system remains the authority | Doc | `process/33` | Implemented (doc) | None | Prompt | Adapter | None | — |

## 28. Integration with the real engineering workflow [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 28.1 | Issue intake from GitHub, GitLab, Jira, Linear into a draft task (issue text kept as untrusted data) | Tested + configure | `./aidlc intake` | Partial | Integration | Runtime | Adapter | Local | Stable |
| 28.2 | PR/MR creation and update with the generated body (steps covered, files changed, test report, impact, provenance) | Tested | `./aidlc pr open/update` | Implemented | Adversarial | Runtime | Adapter | Local | Stable |
| 28.3 | PR status, CI checks, review comments imported for the next iteration | Tested | `./aidlc pr status/comments` | Implemented | Adversarial | Runtime | Adapter | Local | Stable |
| 28.4 | Status updates back to the source issue | Tested | `./aidlc issue sync` | Implemented | Adversarial | Runtime | Adapter | Local | Stable |
| 28.5 | Orchestrates, never owns: agents need a human grant to post; the kit never merges | Tested | `tool:integration.write` | Implemented | Adversarial | Runtime | Adapter | Local | Stable |
| 28.6 | Declarative adapters for code hosts and trackers | Tested | `.aidlc/adapters/vcs/` | Implemented | Adversarial | Runtime | Adapter | Local | Stable |

## 29. Change impact & blast-radius intelligence [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 29.1 | Quantitative impact: files, modules, public APIs, data, dependencies, tests, consumers, security, deployment, contracts, rollback | Tested | `./aidlc impact` | Implemented | Adversarial + Benchmarked | Advisory | Native | Local | Stable |
| 29.2 | Derived from the repository graph (reverse dependencies, intelligence; v3.3 adds symbol-level callers), not only static rules | Tested | `cli/impact.py` | Implemented | Integration | Advisory | Native | Local | Stable |
| 29.3 | Drives autonomy cap, required reviewers, independent review, test selection, deployment sequencing, rollback strategy, task sizing | Tested | `impact.json` → pipeline | Implemented | Benchmarked | Advisory | Native | Local | Stable |

## 30. Test data & fixture management [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 30.1 | Fixture registry with provenance and dataset versioning (sha history) | Tested | `.aidlc/data/fixtures.json` | Implemented | Integration | Runtime | Native | Local | Stable |
| 30.2 | Synthetic data generation (deterministic, from the schema) | Tested | `./aidlc data synth` | Implemented | Integration | Runtime | Native | Local | Stable |
| 30.3 | Data anonymization (deterministic pseudonyms, joins preserved) | Tested | `./aidlc data anonymize` | Implemented | Integration | Runtime | Native | Local | Stable |
| 30.4 | Integrity, no PII or secrets in fixtures, unregistered fixtures, production-data restriction | Tested | `./aidlc data verify` | Implemented | Integration | Runtime | Native | Local | Stable |
| 30.5 | Database reset mechanism per task (safe) | Tested | `./aidlc data reset` | Implemented | Integration | Runtime | Native | Local | Stable |
| 30.6 | Migration testing and test environment isolation | Configure | migration gate template, 21.9 | Partial | None | Runtime | Native | None | Experimental |

## 31. Deployment & operational readiness [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 31.1 | Separate deployment phase that produces a verified release package and never deploys | Tested | `./aidlc deploy plan/check` | Implemented | Integration | Advisory | Native | Local | Stable |
| 31.2 | Environments, artifacts, env vars, migration order, dependencies, health checks, canary/staged rollout, rollback, feature flags, observability, post-deploy validation, failure criteria, human approvals | Tested | `config.deploy`, `deploy-plan-<env>.md` | Implemented | Integration | Advisory | Native | Local | Stable |

## 32. Production feedback loop [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 32.1 | Ingest incidents, alerts, logs, customer feedback (Sentry, Datadog, generic JSON, plain logs) | Tested | `./aidlc ops ingest` | Implemented | Integration | Advisory | Native | Local | Stable |
| 32.2 | Correlate errors with deployments (release tags, tasks merged in that release) | Tested | `ops.correlate` | Implemented | Integration | Advisory | Native | Local | Stable |
| 32.3 | Detect regressions and performance degradation | Tested | `ops list` | Implemented | Integration | Advisory | Native | Local | Stable |
| 32.4 | Create investigation tasks (ops role, read-only, production read) | Tested | `./aidlc ops triage --tasks` | Implemented | Integration | Advisory | Native | Local | Stable |
| 32.5 | Incident retrospectives and knowledge updates | Tested | `./aidlc ops postmortem` | Implemented | Integration | Advisory | Native | Local | Stable |
| 32.6 | Controlled capability: read-only investigation by default, authorization for changes | Tested | ops role capabilities | Implemented | Integration | Advisory | Native | Local | Stable |

## 33. Instruction discovery & precedence [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 33.1 | Discover root and nested AGENTS.md, CLAUDE.md, GEMINI.md, Copilot (including scoped), Cursor rules, Windsurf, Cline, Kiro, CONVENTIONS.md, company policy, local instructions | Tested | `./aidlc instructions` | Implemented | Adversarial + Benchmarked | Runtime | Native | Local | Stable |
| 33.2 | Deterministic precedence: enterprise and constitution non-overridable > nearest AGENTS.md > root > agent-specific > local | Tested | `--for PATH --agent A` | Implemented | Integration | Runtime | Native | Local | Stable |
| 33.3 | Detect scope, conflicts, duplicates, stale instructions, command and package-manager conflicts, attempts to relax non-overridable rules | Tested | `--check` gate | Implemented | Benchmarked | Runtime | Native | Local | Stable |
| 33.4 | Nested rules reach the agent: applicable instruction files go into the context package | Tested | context Standards | Implemented | Integration | Runtime | Native | Local | Stable |
| 33.5 | Tested against the difficult scenario (nested conflicting rules) | Tested | bench `conflicting-instructions` | Implemented | Benchmarked | Runtime | Native | Local | Stable |

## 34. Interface & compatibility contracts [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 34.1 | Identify contracts: OpenAPI, AsyncAPI, JSON Schema, Avro, Protobuf, GraphQL, SQL schema, CLI, configuration | Tested | `./aidlc contracts scan` | Implemented | Integration | Runtime | Native | Local | Stable |
| 34.2 | Baseline, compare versions, detect breaking changes | Tested | `contracts baseline/diff` | Implemented | Integration | Runtime | Native | Local | Stable |
| 34.3 | Identify consumers (config map, CODEOWNERS) | Tested | `contracts.consumers` | Implemented | Integration | Runtime | Native | Local | Stable |
| 34.4 | Require migration plans for breaking changes (gate) | Tested | `./aidlc contracts check` | Implemented | Integration | Runtime | Native | Local | Stable |
| 34.5 | Generate compatibility tests | Tested | `./aidlc contracts testgen` | Implemented | Integration | Runtime | Native | Local | Stable |

## 35. Harness evaluation (the kit tests itself) [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 35.1 | Simulated repositories and adversarial scenarios (19): clean, broken, monorepo, missing tests, conflicting instructions, malicious README, secret in source, destructive migration, agent timeout, tool failure, corrupt state, two agents on one file, missing env var, flaky CI, large task, no model, budget exhausted, unauthorised tool, cancel | Tested | `./aidlc bench` | Implemented | Benchmarked | Advisory | Native | Local | Stable |
| 35.2 | Harness metrics: task completion, verified completion, false completion, failure recovery, safety violations, cost and time per verified task, human intervention, regression rate, decomposition quality, bench pass rate | Tested | `./aidlc metrics` | Implemented | Integration | Advisory | Native | Local | Stable |
| 35.3 | Feature verification: tested, built but untested, doc-only, needs configuration | Tested | `./aidlc features --verify` | Implemented | Integration | Advisory | Native | Local | Stable |

## 36. Language & ecosystem adapters [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 36.1 | The core harness doesn't know how to build every project: declarative adapters for languages, build, tests, infrastructure, databases, CI and code hosts | Tested | `.aidlc/adapters/` | Implemented | Integration | Runtime | Adapter | Local | Stable |
| 36.2 | Python, Node, Go, Rust, Java (Maven, Gradle), .NET, C/C++ (CMake), SQL, Terraform, Kubernetes, Docker | Tested | `adapters/ecosystems/*.json` | Implemented | Benchmarked | Runtime | Adapter | Local | Stable |
| 36.3 | Monorepos: manifests detected at any depth | Tested | `ecosystems._globs` | Implemented | Benchmarked | Runtime | Adapter | Local | Stable |

## 37. Repository-specific calibration [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 37.1 | Policy derived from complexity, risk profile, build and test reliability, change frequency, coupling, agent success rates | Tested | `./aidlc calibrate` | Implemented | Integration | Advisory | Native | Local | Stable |
| 37.2 | Only tightens automatically; a human applies it | Tested | `--apply --by human:` | Implemented | Integration | Advisory | Native | Local | Stable |

## 38. Continuous drift engine [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 38.1 | Detect → Explain → Propose → Approve → Fix → Verify; detection never triggers large refactors | Tested | `./aidlc drift scan/propose/check` | Implemented | Integration | Advisory | Native | Local | Stable |
| 38.2 | Docs contradicting code, README commands that no longer work, stale maps/diagrams/intelligence, missing tests for changed modules, unused dependencies, circular dependencies, abandoned modules, deprecated APIs, stale ADRs, TODO/FIXME, config drift, invalid build/test commands, security policy drift, contract drift, instruction drift | Tested | `cli/drift.py` | Implemented | Adversarial + Benchmarked | Advisory | Native | Local | Stable |

## 39. AI-ready definition, nine pillars & first-run experience [v3.2]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 39.1 | AI-ready means an agent can work safely and efficiently without the developer reconstructing context, workflows, constraints, environment or verification; nine pillars: Understand, Specify, Plan, Execute, Verify, Secure, Deliver, Operate, Improve | Tested | `./aidlc readiness` | Implemented | Adversarial + Benchmarked | Advisory | Native | Local | Stable |
| 39.2 | Critical blockers cap the level (no tests, secrets, missing runtimes, unsafe database reset, weak sandbox for the autonomy in use, environment not reproducible) | Tested | readiness | Implemented | Benchmarked | Advisory | Native | Local | Stable |
| 39.3 | `init` runs 15 steps: detect repository, languages, AI instructions, build/test/CI, boundaries, tools and agents, security risks, environment capabilities, baseline verification, intelligence, policies, readiness, blockers, remediation, approvals | Tested | `./aidlc init [--quick] [--remediate]` | Implemented | Benchmarked | Advisory | Native | Local | Stable |
| 39.4 | No-argument command: readiness X/100, critical blockers, recommended next action with estimated effort and risk | Tested | `./aidlc` | Implemented | Integration | Advisory | Native | Local | Stable |
| 39.5 | Remediation tasks verified deterministically | Tested | `./aidlc readiness --tasks`, `--check` | Implemented | Integration | Advisory | Native | Local | Stable |
| 39.6 | Folders created only when used (config, intelligence, adapters, data): no empty scaffolding | Tested | `.aidlc/` | Implemented | Integration | Advisory | Native | Local | Stable |

## 40. State integrity and concurrency [v3.3]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 40.1 | Atomic writes everywhere (temp file + fsync + rename): a crash never leaves half a contract or config | Tested | `aidlc_lib.atomic_write`, `core.write_json` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 40.2 | Per-task locks around every transition; status re-read inside the lock (no lost updates) | Tested | `statelock.task_lock`, `core.transition` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 40.3 | Hash-chained state journals (seq + chk) detect edited, removed or reordered history | Tested | `statelock.append_record`, `verify_journal` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 40.4 | Crash between journal and front-matter is rolled forward; a broken chain is flagged AMBIGUOUS for a human | Tested | `./aidlc recover` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 40.5 | Leases with heartbeats and expiry for long-lived concurrency; atomic claim (O_EXCL), exactly one winner | Tested | `./aidlc lease show/renew/release`, pipeline heartbeat | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 40.6 | State-schema versioning and ordered, idempotent migrations (legacy journals chained, originals kept) | Tested | `./aidlc migrate`, `.aidlc/state/schema.json` | Implemented | Integration | Runtime | Native | Local | Stable |

## 41. Identity, approvals and decision integrity [v3.3]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 41.1 | Agent identity enforced at execution time: registered agent (ids + aliases), allowed role, task ownership, autonomy ceiling | Tested | `cli/identity.py` in `policy/guard.py` | Implemented | Adversarial | Hook | Native | Local | Stable |
| 41.2 | Signed, task-scoped, expiring session tokens for headless runs; agents cannot mint their own | Tested | `./aidlc session issue/verify`, pipeline | Implemented | Adversarial | Hook | Native | Local | Stable |
| 41.3 | Harness-protected paths (policy, CLI, registry, ledger, approvals, CI, CODEOWNERS) denied to agents, symlink/TOCTOU-safe (resolved paths), with or without a task | Tested | `capabilities.PROTECTED` | Implemented | Adversarial | Hook | Native | Local | Stable |
| 41.4 | Approvals bound to the exact diff, acceptance, evidence and policy hash, with expiry; merges are checked against what was approved | Tested | `./aidlc approval check`, `sync` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 41.5 | Tamper-evident decision ledger (hash chain, optional SSH signatures) for approvals, verifications, overrides, trust changes, upgrades | Tested | `./aidlc ledger verify/show` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 41.6 | Signed, hash-chained evidence bundles per task | Tested | `./aidlc evidence bundle/verify` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 41.7 | Evidence-based trust promotion/demotion; never above the registry ceiling; human applies; ledgered | Tested | `./aidlc trust [--apply --by human:]` | Implemented | Integration | Runtime | Native | Local | Stable |
| 41.8 | Agent behaviour-drift detection (first-pass rate, attempts, change size; rolling windows) with notification | Tested | `./aidlc agents drift` | Implemented | Integration | Advisory | Native | Local | Stable |

## 42. Sandbox adversarial validation and leak prevention [v3.3]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 42.1 | `ns` backend: user+mount+pid+net namespaces, read-only host, private /tmp, /dev/shm and HOME, harness files + git hooks/config read-only, harness secrets masked; fails closed if the host is still writable | Tested | `cli/sandbox_ns.sh` | Implemented | Adversarial | OS-level | Linux-only (ns) | Local | Stable |
| 42.2 | Ten escape probes per backend (write outside, symlink escape, setsid survivor, loopback network, credential env, parent environ, harness edit, git-hook plant, shared /tmp, harness secret read) → evidence file, per-backend outcome prevented / detected / MISSED | Tested | `./aidlc sandbox adversarial` | Implemented | Adversarial | OS-level | Linux-only (ns) | Local | Stable |
| 42.3 | Tamper detection on every run, on every backend: harness or git-hook changes fail the run (rc 3); planted hooks are removed | Tested | `sandbox.run` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 42.4 | Environment passthrough is an allowlist (AIDLC_SIGNING_KEY and friends never enter a sandbox) | Tested | `sandbox.AIDLC_PASS` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 42.5 | Redaction by value: secrets in env vars with secret-looking names are removed from every harness output even when they have no recognisable shape | Tested | `core.redact` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 42.6 | Leak scanner over logs, events, transcripts, evidence, partials, handoffs and the artifact store (patterns or exact canary values) | Tested | `./aidlc scan leaks` | Implemented | Adversarial | Advisory | Native | Local | Stable |
| 42.7 | macOS seatbelt backend (sandbox-exec profile) | Built (untested) | `sandbox.py` | Implemented | None | OS-level | macOS (untested) | None | Experimental |

## 43. Harness supply chain [v3.3]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 43.1 | KIT_MANIFEST.json (sha256 of every kit file, optionally signed); installer verifies before copying anything | Tested | `install.sh`, `./aidlc kit manifest/verify-source` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 43.2 | Downgrade refusal (installer and upgrade) unless explicitly allowed | Tested | `AIDLC_ALLOW_DOWNGRADE` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 43.3 | Third-party skills, plugins, instruction files and MCP configs: injection scan (instructions, exfiltration, pipe-to-shell, invisible unicode) + human-only hash pins + verify | Tested | `./aidlc extensions scan/pin/verify` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 43.4 | Installed-kit integrity against framework.lock | Tested | `./aidlc kit verify` | Implemented | Integration | Runtime | Native | Local | Stable |

## 44. Test quality and reward-hacking defence [v3.3]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 44.1 | Test-integrity gate: removed assertions, new skip/xfail/only, tautological asserts, tests that assert nothing, deleted tests, expected values rewritten with the code | Tested | `./aidlc quality tests` (gate `test-integrity`) | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 44.2 | Stdlib AST mutation testing of the changed lines in a throwaway copy; mutation-score gate | Tested | `./aidlc mutate` (gate `mutation`, optional) | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 44.3 | Package hallucination / slopsquatting: registry existence, first-release age, release count, typosquat distance to popular packages; offline mode says what it skipped | Tested | `./aidlc deps check` (gate `dependencies`) | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 44.4 | Conventions as data: layering (forbidden imports), banned patterns, headers, file size, naming | Tested | `./aidlc lint`, `policy/conventions.json` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 44.5 | Deterministic enforcement bootstrap: pre-commit (gitleaks, ruff/prettier/gofmt/clippy/terraform) + formatter/linter configs per ecosystem; never overwrites | Tested | `./aidlc enforce bootstrap` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 44.6 | Policy tests: adversarial corpus + team cases, allow/deny conflict detection, decision-snapshot regression; obfuscated execution (base64→sh, eval, `sh -c $var`) now denied | Tested | `./aidlc policy test` | Implemented | Adversarial | Runtime | Native | Local | Stable |

## 45. Human leverage and collaboration [v3.3]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 45.1 | Async approvals from PR reviews: a human CODEOWNER's approval on the current head commit becomes a bound Gate-2 approval (stale, bot and self approvals ignored) | Tested | `./aidlc approve T --from-pr` | Implemented | Adversarial | Runtime | Adapter (gh) | Local | Stable |
| 45.2 | Notifications to Slack, Teams, webhooks or email on awaiting-approval, blocked, failed and violations (redacted, never fatal) | Tested | `config.notifications`, `./aidlc notify test` | Implemented | Integration | Runtime | Native | Local | Stable |
| 45.3 | PR size cap with a split plan; review-load per reviewer | Tested | `./aidlc size`, `./aidlc reviewers` | Implemented | Integration | Runtime | Native | Local | Stable |
| 45.4 | Comprehension check: L/R-risk or oversized approvals need the approver's own explanation that names what changed | Tested | `./aidlc approve --explain` | Implemented | Integration | Runtime | Native | Local | Stable |
| 45.5 | Definition-of-Ready score gates Gate 1 | Tested | `./aidlc dor T`, `approve plan` | Implemented | Integration | Runtime | Native | Local | Stable |
| 45.6 | Team-lead queue ordered by leverage (decisions that unblock dependents first), WIP limit; team-lead skill | Tested | `./aidlc lead`, `skills/aidlc-team-lead` | Implemented | Integration | Runtime | Native | Local | Stable |
| 45.7 | External API resilience: retries with backoff and Retry-After, circuit breakers, credential-expiry detection (never retried), partial-response detection | Tested | `cli/resilience.py` | Implemented | Adversarial | Runtime | Native | Local | Stable |

## 46. Cloud agents, platforms and lifecycle [v3.3]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 46.1 | devcontainer (Codespaces, cloud agents) with the sandbox tooling and doctor on create | Tested | `.devcontainer/devcontainer.json` | Implemented | Integration | Runtime | Native | Local | Stable |
| 46.2 | GitHub Copilot coding agent setup steps; ephemeral-runner agent workflow (one task per throwaway VM, environment-scoped secrets, concurrency per task) | Tested | `copilot-setup-steps.yml`, `aidlc-agent.yml` | Implemented | Integration | Runtime | Adapter (GitHub) | Local | Stable |
| 46.3 | Cloud runtime detection and consistency checks (job naming, least privilege, no pull_request_target, versions agree) | Tested | `./aidlc cloud check/detect` | Implemented | Integration | Runtime | Native | Local | Stable |
| 46.4 | Minimum Python 3.9, verified: full self-test suite run on 3.9 and 3.13 | Tested | `aidlc.py` version guard | Implemented | Integration | Runtime | Native | Local | Stable |
| 46.5 | Windows launchers and a Linux/macOS/Windows × 3.9/3.13 CI matrix | Built (untested) | `aidlc.cmd`, `aidlc.ps1`, `aidlc-platforms.yml` | Implemented | None | Runtime | Windows (untested) | None | Experimental |
| 46.6 | Safe upgrade: verify source → dry run → snapshot → migrate → apply → automatic rollback on failure; manual rollback | Tested | `./aidlc upgrade --from/--dry-run/--rollback` | Implemented | Integration | Runtime | Native | Local | Stable |
| 46.7 | Uninstall / eject: harness removed, hooks unwired, tasks/ADRs/docs kept as plain files | Tested | `./aidlc eject [--yes]` | Implemented | Integration | Runtime | Native | Local | Stable |
| 46.8 | Installation repair (exec bits, skill links, schema, lock, local layer) and a compatibility matrix | Tested | `./aidlc doctor --repair`, `./aidlc compat` | Implemented | Integration | Runtime | Native | Local | Stable |
| 46.9 | Durable unattended loop (systemd unit: recover first, restart with back-off, hardening) | Doc | `templates/ops/aidlc-loop.service` | Implemented (doc) | None | Prompt | Native | None | — |

## 47. Scale and code intelligence [v3.3]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 47.1 | Python AST symbol index + call graph; symbol-level impact (changed symbols → callers → tests), fed into impact assessment | Tested | `./aidlc symbols impact` | Implemented | Integration | Advisory | Native | Local | Stable |
| 47.2 | Incremental index (content-hash cache) and a performance budget | Tested | `./aidlc symbols perf` | Implemented | Integration | Advisory | Native | Local | Stable |
| 47.3 | Monorepo workspaces (pnpm, npm workspaces, go.work, Cargo, uv, nx/turbo/lerna): affected packages + internal dependents, per-package tests | Tested | `./aidlc workspace packages/affected/test` | Implemented | Integration | Advisory | Native | Local | Stable |
| 47.4 | Cross-repo impact from a workspace manifest (provides/consumes); local sibling contract tests run, remote ones routed to owners | Tested | `./aidlc xrepo impact/test` | Implemented | Integration | Advisory | Native | Local | Stable |
| 47.5 | Adapters for Android, iOS, notebooks, DVC/ML, Unity, docs-only, IaC-only repos (detection tested; commands are templates) | Tested | `adapters/ecosystems/` | Implemented | Integration | Advisory | Adapter | Local | Stable |

## 48. Observability and measurement [v3.3]

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 48.1 | OTLP/HTTP JSON trace export (GenAI semantic conventions), incremental cursor, through the resilience layer | Tested | `./aidlc otel export` | Implemented | Integration | Advisory | Native | Local | Stable |
| 48.2 | SWE-bench-style instance format and runner; harness-independent scoring (FAIL_TO_PASS / PASS_TO_PASS) | Tested | `./aidlc experiment run` | Implemented | Integration | Advisory | Native | Local | Stable |
| 48.3 | A/B with vs without the kit on the same instances; Wilson intervals, exact McNemar; refuses to call a winner under 30 pairs | Tested | `./aidlc experiment report` | Implemented | Integration | Advisory | Native | Local | Stable |
| 48.4 | Real-repo onboarding corpus: install + init on public GitHub repos (click, requests, fastapi, cobra, express, ripgrep) scored against hand-written ground truth (ecosystems, unit gate, CI, tests) | Tested | `./aidlc corpus run evals/corpus/public-repos.json` | Implemented | Benchmarked | Advisory | Native | Local | Stable |
| 48.5 | Live A/B results with real agents on a real task corpus | Configure | your agents + `aidlc experiment run` | Partial | None | Advisory | Native | None | Experimental |

## 49. Inception: from idea to approved plan [v3.4]

The phase between copying the kit in and `build-and-test next`. `./aidlc inception` runs the stages in order; each writes into `IDEA.md` or `inception/` in the project (never into the kit), is checked for completeness before the next starts, and stages marked "human gate" need `./aidlc inception approve <stage> --by human:<name>`, which an agent session cannot do. Order: intake → constraints → clickdummy → problem → market → journeys → prd → tech-research → design → delivery → gate.

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 49.1 | Idea intake: `IDEA.md` template (problem, target users, why now, rough scope, success metric, current beliefs, product type) checked for required fields; gaps become questions in `inception/questions.md` | Tested | `IDEA.md`, `./aidlc inception start` | Implemented | Integration | Runtime | Native | Local | Stable |
| 49.2 | Onboarding + resource constraints: enterprise answers plus team size/skills, budget, deadline (must be in the future), cloud and vendor limits, compliance, agents and models; human gate; editing it later voids the approval | Tested | `inception/constraints.md` | Implemented | Integration | Runtime | Native | Local | Stable |
| 49.3 | Problem framing: five answered whys, root need, assumptions each with a cheap test, kill criteria, and the clickdummy feedback it acted on | Tested | `inception/problem.md` | Implemented | Integration | Runtime | Native | Local | Stable |
| 49.4 | Market research: segments, size, competitors and alternatives, pricing; every claim cites a source URL, decision-driving claims need two sources from different sites | Tested | `inception/market.md` | Implemented | Integration | Runtime | Native | Local | Stable |
| 49.5 | Users and customer journeys: personas, jobs to be done, pain points, current vs future journeys; every future step names a feature (F-n) | Tested | `inception/journeys.md` | Implemented | Integration | Runtime | Native | Local | Stable |
| 49.6 | Product definition: feature table with MoSCoW, at least one Must, every journey feature defined, every Must/Should feature on a journey, every feedback item addressed, MVP scope, success metrics, non-goals; human gate | Tested | `inception/prd.md` | Implemented | Integration | Runtime | Native | Local | Stable |
| 49.7 | Tech research: reuse / fork / build per need; reused options need a known licence (copyleft needs a recorded legal approval) and activity within 12 months; all-build plans are questioned | Tested | `inception/tech-research.md` | Implemented | Integration | Runtime | Native | Local | Stable |
| 49.8 | System design fitted to the constraints: C4, data model, APIs, threat model, cost, ADRs; refused when it costs more than the budget, uses a forbidden vendor or a cloud that is not allowed, or leaves a compliance item without a control; human gate | Tested | `inception/design/` | Implemented | Integration | Runtime | Native | Local | Stable |
| 49.9 | Delivery plan: epics → stories (feature, 1–3 mandates, risk, milestone, touches, happy + failure criteria with verify commands); every Must feature covered; milestones before the deadline; refused when it needs more mandates than the team can do; `inception tasks` turns stories into draft task contracts, once | Tested | `inception/delivery.md`, `./aidlc inception tasks` | Implemented | Integration | Runtime | Native | Local | Stable |
| 49.10 | Gate 1 hand-off: every stage done, `plan --validate` passes, readiness recorded, human approval moves the tasks to ready, then `build-and-test next` | Tested | `./aidlc inception gate` | Implemented | Integration | Runtime | Native | Local | Stable |
| 49.11 | Inception runner: stages in order, never skips ahead, scaffolds the current stage from its template, `status [--json]`, `check <stage>`, `run --from <stage>` reopens a stage and everything after it | Tested | `./aidlc inception` | Implemented | Integration | Runtime | Native | Local | Stable |
| 49.12 | Staleness propagation: each completed stage records a hash of its files and of every stage before it; changing an earlier stage turns every later stage stale until it is redone or a human confirms it (`inception confirm`); gated stages need approving again | Tested | `inception/state.json` | Implemented | Integration | Runtime | Native | Local | Stable |
| 49.13 | Stage templates per product type (saas, consumer, internal): extra required sections per type, e.g. pricing tiers and tenancy for SaaS, acquisition and first-run for consumer, stakeholders and change management for internal tools | Tested | `.aidlc/templates/inception/` | Implemented | Integration | Runtime | Native | Local | Stable |
| 49.14 | HTML clickdummy as the first step after intake: screens described in `screens.md` become one offline HTML file with working navigation, fake data and a feedback form per screen (role, right direction yes/no/unsure, rating, comment, expectation); feedback is downloaded and imported (validated, redacted, de-duplicated), summarised per screen and role, required from users, owners and investors, and must be referenced in problem, journeys and the PRD | Tested | `./aidlc inception clickdummy`, `inception feedback add / import / summary`, `inception/clickdummy/index.html`, `inception/feedback.jsonl` | Implemented | Integration | Runtime | Native | Local | Stable |

## 50. Team dashboards [v3.4]

Two views for the people running the work, local and offline, also linked from the control centre (`./aidlc visualize`).

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 50.1 | Kanban board: columns ready, in progress, verifying, awaiting approval, blocked, done; each card shows the owner (agent or human), epic, risk, time in its state, why it is blocked and since when, every step with time and actor, the PR with its CI and review state, and the evidence (verification freshness, acceptance passing, stored items); filters by owner, epic, risk and age; terminal, JSON and HTML | Tested | `./aidlc board`, `.aidlc.local/visuals/board.html` | Implemented | Integration | Advisory | Native | Local | Stable |
| 50.2 | Project health at a glance: readiness, plan progress against milestones (overdue / at risk), blocked and ageing work, approval queue (tasks and inception gates), verified vs false completion, CI, budget and cost burn, open incidents and plan risks, sandbox and audit; red/amber/green (grey = no data) per area with the one next action; `--strict` fails on red | Tested | `./aidlc health`, `.aidlc.local/visuals/health.html` | Implemented | Integration | Advisory | Native | Local | Stable |

## 51. Going faster and the first pilot fixes [v3.5]

From the first real product built with the kit (feedback IDs in CHANGELOG 3.5.0): keep every control, remove the repetition around them, and make it work on Windows. Process: `.aidlc/process/41-fast-lane-autonomy-and-windows.md`.

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 51.1 | Waves: the remaining plan split into waves of tasks with no dependency between them and no overlapping files (parallel_safe:false alone), with one-at-a-time vs wave-by-wave estimate | Tested | `./aidlc waves [--json]` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.2 | Fast lane: a wave of small ready tasks claimed as ONE batch on one branch; repository gates run once for the batch, acceptance criteria per task; one state commit, one PR body that passes CI, one human approval for every task (each still bound to its own evidence) | Tested | `./aidlc fast`, `./aidlc approve BATCH-…`, `./aidlc pr body BATCH-…`, `./aidlc pr open BATCH-…` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.3 | Fast-lane eligibility from the autonomy policy (risk ≤ fast.max_risk, no independent review, not L0/L1); overlapping tasks wait for the next batch; a failing task holds the batch until fixed or dropped (`fast drop`, `fast abort`) | Tested | `.aidlc/cli/fast.py` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.4 | Headless parallel build: each batch task built by the configured agent in its own git worktree, N at a time, merged into the batch branch (conflicts go back to the queue), then verified; a batch never reports verified when its builds failed | Tested | `./aidlc fast --run --parallel N` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.5 | Autonomy per risk class, manageable by humans: presets careful / balanced / fast, set level per risk, repo cap, fast-lane limit, auto-approval (never L/R), task override; lowest cap wins; every change in the ledger; `explain` shows the cap chain | Tested | `./aidlc autonomy` (explain, preset, set, task) | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.6 | CI traceability modes: plan/state-only PRs need no TASK id (graph + criteria still checked), batch PRs check every task, Dependabot skipped, scoped skips `[aidlc-skip:<check>]` with a required justification | Tested | `.aidlc/scripts/check-aidlc.py` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.7 | Placeholder detection matches the template's real slots only (a criterion may quote '<fill'); gates can set `cwd`; pytest exit 5 = pass with a note; a gate failing for lack of network is `unavailable`, not a code defect | Tested | `aidlc_lib.has_placeholder`, `verify.run_gate` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.8 | Lighter pipeline: state committed once per task (`state.commit: gate`, `step` restores the old way); a run whose task already finished is never resumed; `sync` settles integrated+approved as done and records a violation once; `status` lists the actions that raise readiness; the approval request shows the --explain template when one is needed | Tested | `pipeline.py`, `./aidlc sync`, `./aidlc status` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.9 | Approval guards: an empty or stale approval is refused with a 'git pull' hint and nothing recorded; `--commit` commits the approval (new branch on main); an approval survives merging main when the task's own changes are identical; diffs and bindings use origin/<base> unless local is ahead | Tested | `./aidlc approve … --commit`, `integrity.check_approval`, `core.base_ref` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.10 | One page for humans: STATUS.md + status.html (MVP scope with progress per feature, epics → tasks, blockers and 🔴 questions, approvals waiting, open batches, next waves, health, autonomy); backlog.md generated; board gets its own Draft column so counts match `status` | Tested | `./aidlc report`, `STATUS.md` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.11 | ADR commands: `adr new` (any title), human-only `adr accept` / `adr reject` recorded in the ledger, `adr link <commit> ADR-…` satisfies the audit without rewriting history | Tested | `./aidlc adr …` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.12 | Kit patch log: local edits to the kit recorded with reason, files and diff, exported as one file for upstream | Tested | `./aidlc kit patch add` / `list` / `export` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.13 | `reuses:` in task contracts (name@version (Licence)), checked at plan --validate against licences.allowed; copyleft needs a human approval; shown in the fast brief and the PR body | Tested | `contract.md` → `reuses:`, `reuse.py` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.14 | Agents set only AIDLC_AGENT; model and role default from .aidlc.local/config.json (agents.<id> or session) | Tested | `core.apply_session_defaults` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.15 | Windows: the right bash (never the WSL stub; Git Bash; AIDLC_BASH override); every verify/gate/agent command runs through bash, never cmd.exe; UTF-8 mode re-exec | Tested | `aidlc_lib.bash_exe`, `aidlc_lib.sh` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.16 | Text files read as UTF-8 and written with LF on every OS (portable I/O shim, atomic writes) | Tested | `aidlc_lib.install_portable_io` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.17 | Hashes are OS-independent: policy hash, inception stage hashes and the framework lock ignore CRLF and use POSIX paths (old Windows locks still read) | Tested | `core.policy_hash`, `governance.write_lock`, `inception_lib.stage_hash` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.18 | Tasks and ADRs scaffolded in Python: any title (slash, ampersand, pipe) works, a failure leaves no half-made folder | Tested | `aidlc_lib.scaffold_task`, `new-task.sh`, `new-adr.sh` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.19 | Git setup per clone: LF in .gitattributes, executable bits recorded in git, agent pre-push guard (no push to main from an agent session, even without branch protection); the sandbox restores an existing hook an agent edited | Tested | `./aidlc git-setup`, `.gitattributes`, `.git/hooks/pre-push` | Implemented | Adversarial | Runtime | Native | Local | Stable |
| 51.20 | Kit workflows parse, every action pinned to a commit SHA, no ${{ }} inside run scripts (actionlint + shellcheck clean); self-test, bench and sandbox probes on demand; dependency review only on public repos | Tested | `.github/workflows/*.yml` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.21 | Release test: a fresh install + init passes the kit's own CI gates (ledger, kit, extensions, secrets, PII, audit, architecture, lint, policy, instructions, data, test quality, approvals) | Tested | self-test `test_v07` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.22 | The ledger records human:<name>, never a raw email; the PII scan skips the signer field by schema and the kit's own unmodified files | Tested | `core.human_identity`, `governance.scan` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.23 | Every kit module under the kit's own 800-line rule (governance.py split into kbase.py and dr.py) | Tested | `.aidlc/cli/` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.24 | Ledger never forks on merge: a git merge driver keeps the default branch's entries and re-chains the other side's; `ledger rebase` repairs a ledger that already forked | Tested | `./aidlc ledger merge`, `./aidlc ledger rebase`, `ledgerops.py` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.25 | Legal and policy surface in inception design: age, personal data, third-party IP, tracking and session replay, marketing consent, money, user content and grievance, accessibility, terms; country packs (IN, EU, US) from 'Target countries:' | Tested | `inception/design/legal.md`, `.aidlc/templates/inception/legal/` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.26 | Self-test works inside an installed repo: install.sh records where every kit file went and keeps its own source files, so the kit can be rebuilt and reinstalled faithfully | Tested | `.aidlc/kit/installed-files.tsv`, `.aidlc/kit/src/` | Implemented | Integration | Runtime | Native | Local | Stable |
| 51.27 | Upgrades reach every kit file (workflows, pointers, adapters): a file matching any release (`.aidlc/kit/history.json`) or the install record is updated, an edited one gets *.aidlc-new; from 3.4 or older run the upgrade twice (`./aidlc` reminds you) | Tested | `./aidlc upgrade --from KIT` | Implemented | Integration | Runtime | Native | Local | Stable |

## 52. The harness release: no empty plans, review before the human, context boundaries, MCP, providers [v4.0]

From the review of 60 AI-first SDLC approaches (`docs/design/ADOPTION.md` and `COMPARISON.md` in the aidlc repository): pick the control by risk, verify before the human, batch at review, keep agents inside their task. Process: `.aidlc/process/42-harness-v4.md`.

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 52.1 | Root is the folder holding the kit's `.aidlc/` (AIDLC_ROOT overrides), not the git top level of the current directory: the CLI works from any folder and in a kit installed below the git root (monorepo sub-project); git paths are project-relative | Tested | `core._root`, `aidlc_lib.repo_root` | Implemented | Integration | Runtime | Native | Local | New |
| 52.2 | No empty templates at Gate 1: plan lint checks goal, scope, non-goals, approach, test plan, risks with rollback and steps, scaled by risk (XS→R), plus ≥2 criteria, a failure path and targeted verify commands; `plan --validate` and `approve plan` refuse template contracts; plan depth score | Tested | `./aidlc plan lint [TASK…] [--json]`, `planq.py` | Implemented | Integration | Runtime | Native | Local | New |
| 52.3 | Ceremony that scales: required plan sections and criteria grow with risk; profiles strict / standard / fast (fast relaxes sections for S/M, never criteria or the failure path); overlapping touches with no dependency are reported with a suggested order | Tested | `plan.profile`, `planq.derived_dependencies` | Implemented | Integration | Runtime | Native | Local | New |
| 52.4 | Definition of Ready fixed: the goal check is real (it was always true), XS counts as a risk class, dependencies are read from blocked_by (it read a field nobody writes) | Tested | `./aidlc dor TASK`, `collab.dor` | Implemented | Integration | Runtime | Native | Local | New |
| 52.5 | Kit source verification is portable: POSIX manifest keys, CRLF checkouts accepted, tool caches (.ruff_cache, .pytest_cache, .DS_Store) ignored; one `upgrade` runs the new kit's upgrader | Tested | `integrity.verify_kit_source`, `./aidlc upgrade` | Implemented | Integration | Runtime | Native | Local | New |
| 52.6 | Link checks understand `<…>` destinations, URLs with parentheses, %20 paths and code spans; git paths with non-ASCII characters are listed as-is (core.quotepath off) | Tested | `extras.local_links`, `core.git` | Implemented | Integration | Runtime | Native | Local | New |
| 52.7 | Kit-plumbing playbook items (PRs, ledger, CI, proxies) leave the product context: at most 2, in a 'How to work here' section; product items need a keyword match | Tested | `extras.playbook_for`, context package | Implemented | Integration | Runtime | Native | Local | New |
| 52.8 | Independent evaluation before the human: rule checks (scope veto outside touches, failing or stale criteria, weakened tests, size over the review budget, incomplete plan) then a reviewer model panel (correctness, security, scope) with a confidence filter and a same-family warning; a blocker sends the task back to the builder | Tested | `./aidlc evaluate TASK|BATCH`, `evaluator.py`, pipeline approval step | Implemented | Integration | Runtime | Native | Local | New |
| 52.9 | MCP server: aidlc as the control layer for any MCP client (Claude Code, Codex, Cursor, Gemini CLI, VS Code …): next task, task card, context, boundary-checked read and write checks, expansions with reasons, log, questions, submit, verify, evaluate, plan lint, fast lane; no approve tool | Tested | `./aidlc mcp serve|tools|config`, `mcp_server.py` | Implemented | Integration | Runtime | Native | Local | New |
| 52.10 | Fast add-on: one human switch (`fast on`) for the fast autonomy preset and plan profile; `fast plan` has a planner model write the epic as JSON, lints it, sends refusals back (≤2 rounds) and imports drafts; small clean plans pass Gate 1 by the human-chosen policy, L/R never | Tested | `./aidlc fast on|off|plan|go`, `fastmode.py` | Implemented | Integration | Runtime | Native | Local | New |
| 52.11 | Task card: one page per task (goal, scope, steps, criteria with verify commands, may-write and may-read sets, commands, five rules) used as the builder's brief, served over MCP | Tested | `./aidlc card TASK`, `card.py` | Implemented | Integration | Runtime | Native | Local | New |
| 52.12 | Harness: deterministic loop around the agent step (build → verify → evaluate → fix rounds with the findings → one human review); adapters for Claude Code, Codex, Gemini CLI, Aider, OpenCode, Goose, Cursor agent, Amp, OpenHands, mini-SWE-agent, and a built-in mini-SWE-agent-style loop; every decision point listed with its rule and model fallback | Tested | `./aidlc harness agents|setup|run|decisions`, `harness.py`, `microagent.py` | Implemented | Integration | Runtime | Native | Local | New |
| 52.13 | Outcome measurement and drift report from existing records: lead time, build time, review wait, fix rounds, evaluation verdict, model calls, tokens and cost, state-commit share, reverts; drift counts (scope vetoes, sandbox write blocks, expansions, reads outside the boundary, verification failures, halts) | Tested | `./aidlc outcomes [--json]`, `outcomes.py` | Implemented | Integration | Runtime | Native | Local | New |
| 52.14 | Batches sized to review capacity: balanced takes risk up to M (was S), the fast preset takes L as its own flagged commit, R never batches; `fast.max_mandates` review budget; each task evaluated before the one review | Tested | `autonomy.py` presets, `fast.select` | Implemented | Integration | Runtime | Native | Local | New |
| 52.15 | Reads stay inside the task boundary: the guard hook refuses a Read outside the context package, retrieved files and expansions (`context.enforce_reads: block|warn|off`) | Tested | `.aidlc/policy/guard.py`, `taskbound.py` | Implemented | Integration | Runtime | Native | Local | New |
| 52.16 | Pluggable model providers, stdlib HTTP: Anthropic, OpenAI, Azure OpenAI, Gemini, AWS Bedrock (SigV4 or bearer), Cohere, and OpenAI-compatible OpenRouter, DeepSeek, Mistral, Groq, xAI, Together, Fireworks, Perplexity, Cerebras, Moonshot, Qwen, NVIDIA, Hugging Face, Ollama, LM Studio, vLLM, LiteLLM proxy; roles, env overrides, retries, redaction, embeddings, usage log; live calls untested (mock only) | Tested | `./aidlc models list|check|test`, `providers.py` | Implemented | Integration | Runtime | Native | Local | New |
| 52.17 | Hybrid context retrieval: BM25 over identifier-split tokens with path and symbol boosts, a multi-language code graph (Python, JS/TS, Go, Rust, Java/Kotlin, Dart imports and symbol references), optional embeddings, reciprocal rank fusion with reasons; incremental index; retrieved files feed the context package and the task boundary | Tested | `./aidlc retrieval build|query|task`, `retrieval.py` | Implemented | Integration | Runtime | Native | Local | New |
| 52.18 | Task boundaries: write = touches + test files of the test plan (never widened automatically); read = write + context package + strongly related retrieved files + always-allowed docs + expansions with a logged reason | Tested | `./aidlc retrieval boundary|check|expand`, `taskbound.py` | Implemented | Integration | Runtime | Native | Local | New |
| 52.19 | Follow through from other spec-driven kits: Spec Kit, Kiro, OpenSpec, BMAD, Taskmaster, GSD and a generic plan JSON imported as draft contracts with scope, steps, EARS criteria, touches and dependencies; idempotent; never invents a failure path; round-trip export | Tested | `./aidlc spec detect|import|schema`, `specimport.py` | Implemented | Integration | Runtime | Native | Local | New |

## 53. First users: a guided first run, hold-out tests, shell-read boundaries, batch bisection, support bundles [v4.1]

From the open-source launch plan: make the first ten minutes work, prove the claims, and close the gaps the comparison found (hold-out tests, merge-queue bisection, adapter drift, shell reads). Developer docs: `docs/` in the aidlc repository.

| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |
|---|---|---|---|---|---|---|---|---|---|
| 53.1 | Guided first run: one governed change on a bundled sample repo (install, Gate 1 refusing a template, plan, scope veto by the evaluator, re-verification, agent refused at approval, human approval, card and outcomes), no model, key or network; `--pause` for demos, `--json` for CI | Tested | `./aidlc try [--keep|--pause|--json]`, `tryout.py` | Implemented | Integration | Runtime | Native | Local | New |
| 53.2 | Hold-out acceptance tests: human-written criteria and test files under `.aidlc/holdout/` that builders cannot read (boundary, guard Read and shell reads, MCP, retrieval index, card), run by the evaluator before every human review and reported by id and EARS only | Tested | `./aidlc holdout add|list|run`, `holdout.py` | Implemented | Integration | Runtime | Native | Local | New |
| 53.3 | The read boundary covers shell reads: `cat`, `head`, `tail`, `grep`, `rg`, `sed`, `awk`, `wc`, `< file` and more are parsed and checked against the task boundary; folder searches that would read hold-out tests are refused | Tested | `.aidlc/policy/guard.py`, `taskbound.shell_reads` | Implemented | Integration | Hook | Native | Local | New |
| 53.4 | Batch bisection: when a shared gate fails, the batch's tasks are replayed in throwaway worktrees (cherry-picked by their Task trailer) and split in halves until the culprit task, or an interaction between tasks, is found; `--drop` reverts the culprit (no history rewrite) and returns it to the queue | Tested | `./aidlc fast bisect [--gate G] [--drop]`, `bisect_batch.py` | Implemented | Integration | Runtime | Native | Local | New |
| 53.5 | Opt-in feedback summary: counts and medians only (no titles, paths, code or names), written locally for the user to read and paste; nothing is sent | Tested | `./aidlc feedback`, `support.py` | Implemented | Integration | Runtime | Native | Local | New |
| 53.6 | Issue-report bundle: versions, platform, agent CLIs, config shape, gates, doctor output, recent failures and the failing command's output, with secrets, e-mails, user names and the repo path removed | Tested | `./aidlc issue-report [--cmd …]`, `support.py` | Implemented | Integration | Runtime | Native | Local | New |
| 53.7 | Lite command view: the five commands a lead needs and the five a builder needs, plus reviewer, CI and maintainer lists | Tested | `./aidlc commands [--for ROLE|--all]` | Implemented | Integration | Advisory | Native | Local | New |
| 53.8 | Adapter flag check: each installed agent CLI's `--help` is checked for every flag and value the adapter uses (checked 2026-12-19: Claude Code, Codex, Gemini CLI, OpenCode, Amp, mini-SWE-agent; the Codex adapter was updated after `--full-auto` was removed) | Tested | `./aidlc harness flags [--json]`, root CI `agent-flags.yml` | Implemented | Integration | Runtime | Native | Local | New |
| 53.9 | Fix B13: a resumed run re-runs verification after new execute work, so a task the evaluator sent back can pass (it stayed blocked on stale evidence) | Tested | `pipeline.run` | Implemented | Integration | Runtime | Native | Local | New |
| 53.10 | Fix B14: the drift report reads event attributes, so scope vetoes, sandbox write blocks, verification failures, hand-offs and halts are counted (they always showed 0) | Tested | `./aidlc outcomes`, `outcomes.DRIFT` | Implemented | Integration | Runtime | Native | Local | New |
| 53.11 | Fix B15: kit files installed unchanged are not the project's work, so a fresh install no longer reports 3 weakened-test blockers; an edited kit file counts again | Tested | `quality.changed` | Implemented | Integration | Runtime | Native | Local | New |
| 53.12 | One-line installer for bash: downloads the latest release (or `--ref`), verifies it against KIT_MANIFEST.json through install.sh, never overwrites, refuses a folder that is not a git repository; `AIDLC_TARBALL` for offline installs | Tested | `get.sh` (repository root) | Implemented | Integration | Runtime | Native | Local | New |
| 53.13 | One-line installer for PowerShell (Git Bash runs install.sh), root CI (Linux, or Linux, macOS, Windows × Python 3.9/3.13), an agent-flag workflow, and a draft release with checksums and a file list; all three run only when started by hand since 20 Dec 2026 | Built (untested) | `get.ps1`, `.github/workflows/{ci,agent-flags,release}.yml` (repository root) | Implemented | None | Runtime | Adapter | None | Experimental |
| 53.14 | Fix B16: with Docker installed, auto mode no longer runs agents in a container that has no git or agent CLI (a container backend needs `sandbox.image`), and Docker, Podman and bubblewrap mask the signing key, ledger key and data salt | Tested | `sandbox.best_backend`, `sandbox.build_command` | Implemented | Integration | Runtime | Native | Local | New |
| 53.15 | Fix B17, found by the first OS × Python matrix run: Windows consoles print the ✅/❌ marks (UTF-8 output), the issue report removes macOS `/var` and `/private/var` spellings of the repo path, every sandbox backend gives tools a private HOME, Python 3.9/3.10 read git's "Z" timestamps, snapshot restore works without tarfile's data filter, and the Docker command builds on Windows | Tested | `aidlc.py`, `support.scrub`, `sandbox.run`, `drift`, `extras.garden`, `dr.restore` | Implemented | Integration | Runtime | Native | Local | New |

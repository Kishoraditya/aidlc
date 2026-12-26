# aidlc features

**Bottom line:** 439 features in 53 areas. 391 tested, 22 configure, 21 doc, 5 built (untested). *Tested* means a self-test or bench scenario covering it passed in the last tracker run; nothing is hand-marked. The source of truth, with six evidence dimensions per feature, is [`aidlc-kit/FEATURES.md`](aidlc-kit/FEATURES.md) (installed into projects as `.aidlc/kit/FEATURES.md`). How it compares with other tools: [`COMPARISON.md`](COMPARISON.md).

## What makes aidlc different

| # | Feature | Command | Why it matters |
|---|---|---|---|
| 1 | Plans cannot pass Gate 1 as templates; depth scales with risk | `./aidlc plan lint` | empty plans are the main reason agents drift |
| 2 | An evaluator runs before any human reads the change | `./aidlc evaluate TASK` | scope creep, stale evidence and weakened tests never reach your review |
| 3 | Hold-out acceptance tests the builder cannot read | `./aidlc holdout add` | stops "pass the tests" without "meet the need" |
| 4 | Per-task read and write boundaries, enforced on tool and shell reads | `./aidlc retrieval boundary TASK` | agents stay inside the task |
| 5 | Human-only approvals bound to the diff, criteria, fresh verification and policy | `./aidlc approve TASK --by human:you` | refused in agent sessions (AIDLC_AGENT or the harness's own marker), GitHub-review-only with `approval.source: pr`, and an approval goes stale when the code changes |
| 6 | Hash-chained ledger of every decision | `./aidlc audit` | tamper-evident record for reviews and audits |
| 7 | Risk-scaled batching: one review per wave of small tasks | `./aidlc fast on`, `fast go` | fewer reviews without dropping a control |
| 8 | Bisect a failing batch to the task that broke it | `./aidlc fast bisect` | drop one task instead of the batch |
| 9 | One policy across 10 agent CLIs and any MCP client | `./aidlc harness setup`, `./aidlc mcp serve` | the same rules whatever tool your team uses |
| 10 | Pluggable model providers, no model id built in | `./aidlc models list` | Claude, OpenAI, Gemini, Bedrock, OpenRouter, Ollama and more |
| 11 | Measured outcomes and a drift report | `./aidlc outcomes` | know whether it made you faster |
| 12 | A one-minute guided first run, offline | `./aidlc try` | see the whole loop before adopting it |

## Areas

| # | Area | Features | Tested |
|---|---|---|---|
| 1 | [One command, end-to-end flow](#1-one-command-end-to-end-flow) | 8 | 8 |
| 2 | [Copy-paste install, any repo, any agent](#2-copy-paste-install-any-repo-any-agent) | 9 | 9 |
| 3 | [Query → tasks (decomposition)](#3-query--tasks-decomposition) | 9 | 7 |
| 4 | [Precise per-task context (saves tokens)](#4-precise-per-task-context-saves-tokens) | 15 | 15 |
| 5 | [Multiple agents: control, coordination, unblocked work](#5-multiple-agents-control-coordination-unblocked-work) | 16 | 16 |
| 6 | [Deterministic frameworks, biases, decisions, conflicts](#6-deterministic-frameworks-biases-decisions-conflicts) | 10 | 5 |
| 7 | [Tests and verification](#7-tests-and-verification) | 12 | 10 |
| 8 | [Security and compliance](#8-security-and-compliance) | 16 | 7 |
| 9 | [Storage, portability, what goes where](#9-storage-portability-what-goes-where) | 9 | 9 |
| 10 | [Organisational intelligence and enterprise context](#10-organisational-intelligence-and-enterprise-context) | 15 | 2 |
| 11 | [Research and discovery](#11-research-and-discovery) | 9 | 8 |
| 12 | [Architecture (visual and governed)](#12-architecture-visual-and-governed) | 12 | 8 |
| 13 | [Logs, traces, observability](#13-logs-traces-observability) | 5 | 4 |
| 14 | [Visual control centre](#14-visual-control-centre) | 11 | 11 |
| 15 | [Enterprise capabilities](#15-enterprise-capabilities) | 22 | 20 |
| 16 | [Frugality, efficiency, developer and agent experience](#16-frugality-efficiency-developer-and-agent-experience) | 7 | 7 |
| 17 | [Repository hygiene, SOPs and community](#17-repository-hygiene-sops-and-community) | 5 | 3 |
| 21 | [Environment lifecycle & reproducibility [v3.2]](#21-environment-lifecycle--reproducibility-v32) | 11 | 11 |
| 22 | [Execution sandbox (real boundaries, not just guardrails) [v3.2]](#22-execution-sandbox-real-boundaries-not-just-guardrails-v32) | 11 | 11 |
| 23 | [Capability-based tool authorization [v3.2]](#23-capability-based-tool-authorization-v32) | 11 | 11 |
| 24 | [Repository intelligence layer [v3.2]](#24-repository-intelligence-layer-v32) | 11 | 11 |
| 25 | [Agent execution contracts & failure containment [v3.2]](#25-agent-execution-contracts--failure-containment-v32) | 9 | 9 |
| 26 | [Multidimensional execution budgets [v3.2]](#26-multidimensional-execution-budgets-v32) | 7 | 7 |
| 27 | [CI/CD as a first-class harness interface [v3.2]](#27-cicd-as-a-first-class-harness-interface-v32) | 7 | 6 |
| 28 | [Integration with the real engineering workflow [v3.2]](#28-integration-with-the-real-engineering-workflow-v32) | 5 | 5 |
| 29 | [Change impact & blast-radius intelligence [v3.2]](#29-change-impact--blast-radius-intelligence-v32) | 3 | 3 |
| 30 | [Test data & fixture management [v3.2]](#30-test-data--fixture-management-v32) | 6 | 5 |
| 31 | [Deployment & operational readiness [v3.2]](#31-deployment--operational-readiness-v32) | 2 | 2 |
| 32 | [Production feedback loop [v3.2]](#32-production-feedback-loop-v32) | 6 | 6 |
| 33 | [Instruction discovery & precedence [v3.2]](#33-instruction-discovery--precedence-v32) | 5 | 5 |
| 34 | [Interface & compatibility contracts [v3.2]](#34-interface--compatibility-contracts-v32) | 5 | 5 |
| 35 | [Harness evaluation (the kit tests itself) [v3.2]](#35-harness-evaluation-the-kit-tests-itself-v32) | 3 | 3 |
| 36 | [Language & ecosystem adapters [v3.2]](#36-language--ecosystem-adapters-v32) | 3 | 3 |
| 37 | [Repository-specific calibration [v3.2]](#37-repository-specific-calibration-v32) | 2 | 2 |
| 38 | [Continuous drift engine [v3.2]](#38-continuous-drift-engine-v32) | 2 | 2 |
| 39 | [AI-ready definition, nine pillars & first-run experience [v3.2]](#39-ai-ready-definition-nine-pillars--first-run-experience-v32) | 6 | 6 |
| 40 | [State integrity and concurrency [v3.3]](#40-state-integrity-and-concurrency-v33) | 6 | 6 |
| 41 | [Identity, approvals and decision integrity [v3.3]](#41-identity-approvals-and-decision-integrity-v33) | 8 | 8 |
| 42 | [Sandbox adversarial validation and leak prevention [v3.3]](#42-sandbox-adversarial-validation-and-leak-prevention-v33) | 7 | 6 |
| 43 | [Harness supply chain [v3.3]](#43-harness-supply-chain-v33) | 4 | 4 |
| 44 | [Test quality and reward-hacking defence [v3.3]](#44-test-quality-and-reward-hacking-defence-v33) | 6 | 6 |
| 45 | [Human leverage and collaboration [v3.3]](#45-human-leverage-and-collaboration-v33) | 7 | 7 |
| 46 | [Cloud agents, platforms and lifecycle [v3.3]](#46-cloud-agents-platforms-and-lifecycle-v33) | 9 | 7 |
| 47 | [Scale and code intelligence [v3.3]](#47-scale-and-code-intelligence-v33) | 5 | 5 |
| 48 | [Observability and measurement [v3.3]](#48-observability-and-measurement-v33) | 5 | 4 |
| 49 | [Inception: from idea to approved plan [v3.4]](#49-inception-from-idea-to-approved-plan-v34) | 14 | 14 |
| 50 | [Team dashboards [v3.4]](#50-team-dashboards-v34) | 2 | 2 |
| 51 | [Going faster and the first pilot fixes [v3.5]](#51-going-faster-and-the-first-pilot-fixes-v35) | 27 | 27 |
| 52 | [The harness release: no empty plans, review before the human, context boundaries, MCP, providers [v4.0]](#52-the-harness-release-no-empty-plans-review-before-the-human-context-boundaries-mcp-providers-v40) | 19 | 19 |
| 53 | [First users: a guided first run, hold-out tests, shell-read boundaries, batch bisection, support bundles [v4.1]](#53-first-users-a-guided-first-run-hold-out-tests-shell-read-boundaries-batch-bisection-support-bundles-v41) | 15 | 14 |

## 1. One command, end-to-end flow

| # | Feature | Status | Where |
|---|---|---|---|
| 1.1 | One command to keep building next and follow all procedure precisely ("build and test next") | Tested | `./aidlc build-and-test next` (alias `./aidlc next`) |
| 1.2 | 15 steps: read state → validate readiness → load policies → next eligible task → resolve dependencies → minimal context package → select agent/tools → isolated … | Tested | `process/28`, `cli/pipeline.py` |
| 1.3 | Interactive mode (the calling agent implements) and headless mode (`--run`, `--loop N`) | Tested | pipeline |
| 1.4 | Resumable after interruptions (run journal, idempotent steps) | Tested | `./aidlc resume` |
| 1.5 | Full command set: init, onboard, analyze, plan, build-and-test next, task show, verify, review, status, explain, handoff, resume, audit, visualize, release | Tested | `./aidlc --help` |
| 1.6 | [R] No-arg guide: the single next best action | Tested | `./aidlc` |
| 1.7 | [R] Deterministic shell + agentic core ("blueprints": deterministic steps around one agent step) | Tested | pipeline (after Stripe Minions) |
| 1.8 | Works for individuals and enterprises (interactive, no infra needed; scales with CI, bot identities, shared enterprise repo) | Tested | INSTALL.md |

## 2. Copy-paste install, any repo, any agent

| # | Feature | Status | Where |
|---|---|---|---|
| 2.1 | Copy-paste into any repository, enterprise ready; never overwrites (writes `*.aidlc-new`) | Tested | `install.sh` |
| 2.2 | Small README append so every agent knows where to start | Tested | `README_APPEND.md` |
| 2.3 | AGENTS.md open standard as the single source of truth, kept short as a map (≈80 lines) | Tested | `AGENTS.md` |
| 2.4 | Pointer files for Claude, Gemini, Cursor, Kiro, Copilot | Tested | `CLAUDE.md`, `GEMINI.md`, `.cursor/`, `.kiro/`, `.github/copilot-instructions.md` |
| 2.5 | Agent Skills (SKILL.md standard): onboard, product-review, decompose, build-task, research, architecture, investigate, handoff, review, resolve-conflict, … | Tested | `.aidlc/skills/` (linked to `.claude/skills/`) |
| 2.6 | Claude Code slash command `/build-and-test-next` | Tested | `.claude/commands/` |
| 2.7 | Model-agnostic execution: agents are configurable commands, no vendor lock-in | Tested | `.aidlc.local/config.json` |
| 2.8 | Existing (brownfield) projects, not just greenfield | Tested | `./aidlc analyze`, auto-detected gates |
| 2.9 | Stdlib-only Python CLI (no dependencies added to your repo) | Tested | `aidlc`, `.aidlc/cli/` |

## 3. Query → tasks (decomposition)

| # | Feature | Status | Where |
|---|---|---|---|
| 3.1 | How tasks are broken down when a query is given: Epic → Story → Task contract | Tested | `./aidlc plan`, `process/02` |
| 3.2 | Mandate sizing (1 ≤ 4h · 2 ≈ 6–10h · 3 ≈ 2 days, never > 3) | Tested | contract + validation |
| 3.3 | Five Whys, MECE, story mapping, walking skeleton, SPIDR, INVEST, contract-first, spikes, MoSCoW/RICE/WSJF, critical path | Doc | `process/02` |
| 3.4 | EARS acceptance criteria with runnable verify commands, including a required failure-path criterion | Tested | `acceptance.json`, Gate 1 validation |
| 3.5 | Duplicate work detection (similar titles, existing task branches) | Tested | `task new`, pipeline step 4 |
| 3.6 | Rule-based risk classification (auth/payments/migrations/infra → R) | Tested | `config.risk_rules` |
| 3.7 | Dependency graph: blocked_by, related, discovered_from, touches, parallel_safe | Tested | contract front-matter, `ready.py` |
| 3.8 | Discovered work becomes a new task, never a silent edit | Tested | `--discovered-from` |
| 3.9 | [R] Product challenge before building (forcing questions, scope modes expand/hold/reduce/reject) | Doc | `aidlc-product-review` skill (after gstack) |

## 4. Precise per-task context (saves tokens)

| # | Feature | Status | Where |
|---|---|---|---|
| 4.1 | Task-specific context package; don't give every agent the entire project | Tested | `./aidlc context TASK` |
| 4.2 | Sections: Objective, Scope, Dependencies, Architecture (relevant only), Files, Standards, Contracts, Tests, Risks, Evidence, Completion (+ Knowledge, Playbook, Recap) | Tested | `context-package.md` |
| 4.3 | Context budgets and token budgets (package + whole task) | Tested | `config.budgets` |
| 4.4 | Context relevance scoring (deterministic) | Tested | `context.py SCORES` |
| 4.5 | Automatic context compaction (archive full log to Layer 2) | Tested | `./aidlc compact` |
| 4.6 | Reusable project knowledge (facts with source, confidence, expiry) | Tested | `./aidlc knowledge` |
| 4.7 | Task-specific memory (task folder: log, questions, decisions, verification) | Tested | `.aidlc/state/tasks/TASK-*` |
| 4.8 | Explicit handoff packages | Tested | `handoff.yaml/json` |
| 4.9 | Context provenance: where each instruction came from (source, tier, sha, date) | Tested | package items |
| 4.10 | Detection of conflicting or outdated context (unaccepted ADRs, missing files, expired facts, stale docs) | Tested | package ⚠️ section; CONFLICT halts |
| 4.11 | Context isolation ≠ knowledge isolation (shared contracts, decisions, dependency outcomes included) | Tested | Dependencies/Contracts sections |
| 4.12 | [R] Recap at the end of each package (counters context rot / lost-in-the-middle) | Tested | package |
| 4.13 | [R] Stable sections first (prompt-cache-friendly ordering) | Tested | package order |
| 4.14 | [R] Evolving playbook (ACE-style delta curation, helpful/harmful counters, dedupe → reinforce) fed into packages | Tested | `./aidlc learn` |
| 4.15 | [R] llms.txt index for agents (progressive disclosure) | Tested | `./aidlc llms-txt` |

## 5. Multiple agents: control, coordination, unblocked work

| # | Feature | Status | Where |
|---|---|---|---|
| 5.1 | Agent role definitions and permissions (orchestrator, planner, architect, builder, tester, reviewer, security, doc-keeper, release) | Tested | `process/14`, `policy/permissions.yaml` |
| 5.2 | Autonomy levels L0–L4 ([R] Karpathy's "autonomy slider") | Tested | contract `autonomy`, readiness-recommended max |
| 5.3 | Task ownership, claims, reassign | Tested | `owner`, `task reassign` |
| 5.4 | Dependency-aware scheduling, parallel execution where safe, lanes | Tested | `ready.py --lanes N` |
| 5.5 | File/resource conflict detection (`touches` overlap, parallel_safe) | Tested | ready + verify scope check |
| 5.6 | Branch or worktree isolation | Tested | `config.isolation` |
| 5.7 | Integration checkpoints + merge conflict detection (git merge-tree) | Tested | pipeline step 12 |
| 5.8 | Merge conflict resolution procedure; union merge for append-only logs | Tested | `.gitattributes`, `process/26` |
| 5.9 | Agent failure recovery, timeouts and retry policies with backoff | Tested | `config.retries`, `timeout_s` |
| 5.10 | Failure classification: code defect, tool failure, environment, rate limit, timeout, bad requirement, flaky | Tested | `verify.classify_failure` |
| 5.11 | Agent-to-agent communication protocol (file mailbox, typed messages, acks; A2A for remote) | Tested | `msg.py`, `schemas/message` |
| 5.12 | Switching agents/LLMs with context transfer + read-back | Tested | `handoff`, `resume --readback` |
| 5.13 | Independent review of high-risk work; cross-model-family reviewer (self-preference bias) | Tested | `./aidlc review`, `approval.independent_review_classes` |
| 5.14 | Live state from task branches (no hidden in-flight work) | Tested | status/dashboard overlay |
| 5.15 | Single-agent lock (default) + parallel mode | Tested | LOCK, lanes |
| 5.16 | Long-running autonomous loops (Ralph-style) with sandbox + budget + STOP | Tested | `scripts/loop.sh`, `--run --loop` |

## 6. Deterministic frameworks, biases, decisions, conflicts

| # | Feature | Status | Where |
|---|---|---|---|
| 6.1 | Schema validation, typed interfaces (JSON Schemas) | Tested | `.aidlc/schemas/` |
| 6.2 | Explicit workflow state machine (draft → … → verified → approved → integrated → done) | Tested | `core.TRANSITIONS`, `process/28` |
| 6.3 | Policy-as-code (guard rules, permissions, storage policy, fitness rules) | Tested | `.aidlc/policy/`, config |
| 6.4 | Required approval gates (G1 plan, G2 PR, G3 release), human-only edges | Tested | `./aidlc approve` |
| 6.5 | Standardised scoring: decision matrices with criteria, weights, evidence, confidence | Doc | ADR + research templates |
| 6.6 | Decision classification: reversibility, Cynefin, blast radius; DACI; pre-mortem; Six Hats; steel-manning | Doc | `process/13` |
| 6.7 | Source-of-truth precedence + conflict ladder (evidence → executable → critique → cross-model judge → human) | Built (untested) | `process/13`, `aidlc-resolve-conflict`, conflict record |
| 6.8 | Bias checklist (sycophancy, self-preference, position/verbosity, premature completion, anchoring, confirmation, sunk cost, scope creep, context rot, automation bias, … | Doc | `process/13` |
| 6.9 | Facts vs assumptions vs recommendations vs approvals (tags, research tiers) | Tested | logs, research records |
| 6.10 | Reproducible builds / locked dependency versions / deterministic tests | Configure | env fingerprint, lockfile checks, `process/23` |

## 7. Tests and verification

| # | Feature | Status | Where |
|---|---|---|---|
| 7.1 | Always tests: test-first, gate per change type | Tested | `config.gates` |
| 7.2 | Unit, integration, e2e, contract, regression, visual regression, accessibility, performance/load, security (SAST/DAST/secrets/deps), container scanning, IaC validation, … | Configure | `process/23` (templates auto-added, set your tools) |
| 7.3 | Independent test verification (fresh worktree at committed HEAD) | Tested | `./aidlc verify --worktree` |
| 7.4 | Coverage and quality thresholds | Configure | gate commands |
| 7.5 | Flaky-test detection (reruns, pass-after-fail recorded) | Tested | `flaky.json` |
| 7.6 | Test evidence retention (summaries in git, full logs in Layer 2) | Tested | evidence store |
| 7.7 | Test-to-requirement traceability (AC → verify → result → files) | Tested | test report, dashboard |
| 7.8 | Reproducible failure reports (redacted tail, failure class, env fingerprint, blocker record) | Tested | `test-report.md`, `aidlc blocker` |
| 7.9 | Mandatory retesting after relevant code changes (content-bound verification) | Tested | `is_fresh`, approval refusal |
| 7.10 | Task completion vs verified task completion | Tested | `implemented` ≠ `verified` |
| 7.11 | Auto-generated test report and PR body sections | Tested | `test-report.md`, PR template |
| 7.12 | [R] Generation-verification loop kept fast (only gates relevant to changed files) | Tested | gate `when` selection |

## 8. Security and compliance

| # | Feature | Status | Where |
|---|---|---|---|
| 8.1 | Secrets detection (scanner + gitleaks), redaction before every write | Tested | `./aidlc scan secrets`, `core.redact` |
| 8.2 | Secret management and rotation (secret manager, never git) | Configure | storage policy, enterprise/07 |
| 8.3 | RBAC / least privilege / least agency; agent identity and authentication (one bot identity per agent) | Configure | permissions, registry, `process/17` |
| 8.4 | Repository access controls (CODEOWNERS, branch protection) | Configure | `.github/CODEOWNERS` |
| 8.5 | Dependency vulnerability scanning, licence compliance (allowlist, dependency review) | Tested | CI, `process/09` |
| 8.6 | SBOM (minimal CycloneDX; Syft for full) | Tested | `analysis/sbom.cdx.json` |
| 8.7 | SAST, DAST, container scanning | Configure | gates |
| 8.8 | Threat modelling (STRIDE + agentic section) | Doc | `templates/threat-model.md` |
| 8.9 | Data classification, PII detection (incl. Indian formats) | Tested | `./aidlc scan pii`, enterprise/07 |
| 8.10 | Prompt-injection defences; untrusted documentation and tool-output handling; Rule of Two / lethal trifecta | Tested | guard, precedence rules, `process/17` |
| 8.11 | Enforced guardrails (Claude Code hooks → guard.py), kill switch | Tested | `.claude/settings.json`, `./aidlc pause` |
| 8.12 | MCP allowlist (pinned versions, tool poisoning, rug pulls) | Configure | `policy/mcp-allowlist.yaml` |
| 8.13 | Audit trails + compliance audit | Tested | `./aidlc audit` |
| 8.14 | Approval gates for production changes; supply-chain security; policy enforcement | Built (untested) | Gate 3, release provenance |
| 8.15 | Compliance crosswalk (EU AI Act, ISO 42001, NIST AI RMF, GDPR/DPDP) | Doc | `process/20` |
| 8.16 | OWASP Agentic Top 10 mapping | Doc | `process/17` |

## 9. Storage, portability, what goes where

| # | Feature | Status | Where |
|---|---|---|---|
| 9.1 | Layer 1 shared/version-controlled: requirements, architecture + ADRs, task definitions/dependencies, contracts, standards, instructions, verified docs, test … | Tested | `.aidlc/` |
| 9.2 | Layer 2 external/separate: execution history, detailed logs/traces, test artifacts/screenshots, build outputs, large research, performance reports, evidence archives, … | Tested | artifact store (`artifact://` + sha256) |
| 9.3 | Layer 3 developer-local: local env vars, personal agent prefs, local model configs, IDE settings, machine paths, local credentials, temp caches, experiments | Tested | `.aidlc.local/` (gitignored) |
| 9.4 | Configurable policy: must commit / never commit / optional / encrypt / retention / redaction / developer-specific vs project-wide | Tested | `policy/storage-policy.json` |
| 9.5 | What not to log to company GitHub repos (enforced by audit + redaction) | Tested | audit checks |
| 9.6 | Next agent in another environment, with another developer, still has tasks, test results, previous work | Tested | portable handoff contract |
| 9.7 | Portable task handoff contract (task_id, status, objective, owner agent/developer, branch, dependencies, completed, remaining, modified_files, verification, blockers, … | Tested | `handoff.yaml` |
| 9.8 | Enterprise policies in a controlled shared repo | Tested | `./aidlc onboard --link` |
| 9.9 | No knowledge only in chat history | Tested | constitution #5 |

## 10. Organisational intelligence and enterprise context

| # | Feature | Status | Where |
|---|---|---|---|
| 10.1 | Company profile: industry, products, customers, operating model | Configure | enterprise/01 |
| 10.2 | Business terminology, vocabulary, naming conventions | Configure | enterprise/02 |
| 10.3 | Brand guidelines, visual identity, tone, communication style | Configure | enterprise/03 |
| 10.4 | Design systems, component libraries, tokens, accessibility standards | Configure | enterprise/04 |
| 10.5 | Engineering culture, coding standards, architectural preferences | Configure | enterprise/05, 06 |
| 10.6 | Security policies, privacy requirements, regulatory obligations | Configure | enterprise/07, 08 |
| 10.7 | Existing SOPs, deployment procedures, incident response | Configure | enterprise/12, 13 |
| 10.8 | Product strategy, business objectives, KPIs, metrics, domain constraints, values, culture | Configure | enterprise/17 |
| 10.9 | Documentation sources, internal portals, approved knowledge repositories | Configure | enterprise/14 |
| 10.10 | Approval chains and decision-making authority | Configure | enterprise/15 |
| 10.11 | Infrastructure, environments, env-var conventions, dependency maps | Configure | enterprise/09, `analysis/env-vars.md`, dependency map |
| 10.12 | AI governance: approved models, agent permissions, tool restrictions, data-sharing rules | Configure | enterprise/16, `registry/tools.json` |
| 10.13 | Onboarding questionnaire (17 areas, 98 questions) with completeness, owners, review_by freshness | Tested | `./aidlc onboard` |
| 10.14 | Only relevant enterprise context per task (applies_to) | Tested | context packages |
| 10.15 | Agents ask for missing enterprise facts instead of inventing them | Doc | `aidlc-onboard`, `process/27` |

## 11. Research and discovery

| # | Feature | Status | Where |
|---|---|---|---|
| 11.1 | Source rule: official docs → project conventions → verified references → community → agent inference | Tested | `process/22`, research check |
| 11.2 | Discover official documentation first; correct documentation version per dependency | Tested | `analysis/docs-index.md` (version-pinned links) |
| 11.3 | Inspect existing repositories and understand their architecture | Tested | `./aidlc analyze` |
| 11.4 | Comparable implementations, established patterns; evaluate libraries/frameworks/tools/infra | Doc | research template matrix |
| 11.5 | Licensing, maintenance, security, compatibility concerns | Tested | matrix + OSV/deps.dev links |
| 11.6 | Investigate blockers via error logs, issue trackers, changelogs, release notes | Tested | `./aidlc blocker` (signature, dedupe, versions, links) |
| 11.7 | Validate findings against multiple reliable sources (≥ 2 for [verified]) | Tested | `./aidlc research check` |
| 11.8 | Record sources, dates, confidence, decisions; distinguish facts from assumptions | Tested | research record |
| 11.9 | Knowledge freshness (expiry, stale detection) | Tested | knowledge, garden, audit |

## 12. Architecture (visual and governed)

| # | Feature | Status | Where |
|---|---|---|---|
| 12.1 | Architecture discovery and assessment | Tested | analyze + `aidlc-architecture` |
| 12.2 | ADRs (only humans accept) | Tested | `state/decisions/` |
| 12.3 | C4 diagrams, system context (Mermaid + PlantUML) | Doc | `templates/diagrams/` |
| 12.4 | Component, service, deployment diagrams; infrastructure topology | Doc | templates |
| 12.5 | Database ER diagrams (generated from SQL) | Tested | `analysis/er-diagram.mmd` |
| 12.6 | API contracts and sequence diagrams | Doc | templates |
| 12.7 | Dependency and integration maps (generated + template) | Tested | `visuals/dependency-map.mmd`, module graph |
| 12.8 | Data flow and trust boundary diagrams | Doc | templates |
| 12.9 | Architecture fitness functions (forbidden deps, cycles, fan-out, [R] file size) with [R] remediation hints | Tested | `./aidlc arch check` |
| 12.10 | Architectural drift detection (baseline) | Tested | `./aidlc arch drift` |
| 12.11 | Impact analysis before structural changes | Tested | `./aidlc arch impact` |
| 12.12 | Architecture change history | Tested | ADR timeline, dashboard |

## 13. Logs, traces, observability

| # | Feature | Status | Where |
|---|---|---|---|
| 13.1 | How to log: task log, session log, decision log, learning log, events | Tested | `process/06` |
| 13.2 | Per-task events with required fields per agent type/role | Tested | `events.jsonl` |
| 13.3 | OpenTelemetry GenAI semantic-conventions mapping (pinned version); v3.3 ships an OTLP exporter (48.1) | Doc | `process/16` |
| 13.4 | Logs/traces per agent type, token usage, costs, tool execution | Tested | dashboard Observability |
| 13.5 | Policy + framework version stamped on every record | Tested | events, transitions, verification |

## 14. Visual control centre

| # | Feature | Status | Where |
|---|---|---|---|
| 14.1 | Architecture explorer (services, dependencies, animated data flows, violations) | Tested | `./aidlc visualize` |
| 14.2 | Agent operations (assignments, status, parallel tasks, failures) | Tested | dashboard |
| 14.3 | Observability (logs, traces, metrics, token usage, costs, tool execution) | Tested | dashboard |
| 14.4 | Task management (graph, dependencies, progress, blockers, approvals) + animated replay simulation | Tested | dashboard |
| 14.5 | Requirements-to-code traceability; test coverage view | Tested | Traceability tab |
| 14.6 | Security and compliance dashboard | Tested | audit tab |
| 14.7 | Architecture change history; agent decision timeline | Tested | Architecture/Decisions tabs |
| 14.8 | Human approval queue | Tested | Approvals tab |
| 14.9 | Cost per task/feature/project; context/token consumption analytics | Tested | Observability tab |
| 14.10 | Release readiness score | Tested | Overview |
| 14.11 | Self-contained HTML (offline, no CDN), local-only (Layer 3) | Tested | `.aidlc.local/visuals/` |

## 15. Enterprise capabilities

| # | Feature | Status | Where |
|---|---|---|---|
| 15.1 | Requirements traceability | Tested | §7.7 |
| 15.2 | Change impact analysis | Tested | §12.11 |
| 15.3 | Technical debt registry | Tested | `./aidlc debt` |
| 15.4 | Feature flags (required in L/R rollback plans) | Doc | `process/29` |
| 15.5 | Database migration governance (destructive DDL blocked without plan + approval) | Tested | `./aidlc review` |
| 15.6 | Rollback and recovery; disaster recovery (project-state snapshot/restore) | Tested | `./aidlc snapshot/restore` |
| 15.7 | Agent evaluation framework; agent regression testing (golden set) | Tested | `./aidlc eval run`, metrics |
| 15.8 | Model-agnostic execution | Tested | §2.7 |
| 15.9 | Tool registry (approved tools/versions/models) | Tested | `registry/tools.json` |
| 15.10 | Plugin architecture | Tested | `.aidlc/plugins/` |
| 15.11 | Workflow versioning; policy versioning | Tested | `VERSION`, `policy_hash` |
| 15.12 | Cost and budget controls | Tested | budgets halt pipeline |
| 15.13 | Human override: pause, reject, reassign, intervene | Tested | pause/unpause, task reject/reassign, gate-override |
| 15.14 | Failure classification | Tested | §5.10 |
| 15.15 | Knowledge freshness | Tested | §11.9 |
| 15.16 | Backward compatibility (contract field removal flagged) | Tested | `./aidlc review` |
| 15.17 | Release provenance (commits, tasks, verification, overrides, policy, SBOM, audit) | Tested | `./aidlc release prepare` |
| 15.18 | Framework tested, versioned, secured, upgraded like enterprise software | Tested | self-tests (96), `framework.lock`, `aidlc upgrade` |
| 15.19 | [R] Agent-readiness score (9 pillars, levels 1–5, remediation tasks, CI ratchet) | Tested | `./aidlc readiness` (after Factory) |
| 15.20 | [R] Entropy control / doc gardening / garbage collection | Tested | `./aidlc garden` (after OpenAI harness engineering) |
| 15.21 | [R] Data-driven retrospectives + continuous learning loop | Tested | `./aidlc retro`, `aidlc-retro` |
| 15.22 | [R] Root-cause investigation method | Doc | `aidlc-investigate` |

## 16. Frugality, efficiency, developer and agent experience

| # | Feature | Status | Where |
|---|---|---|---|
| 16.1 | Small context packages; load-on-demand; budgets | Tested | §4 |
| 16.2 | [R] Session-level model routing (tier chosen once per task, pinned, to keep prompt caches warm) | Tested | `config.model_routing` |
| 16.3 | [R] Cheap tier for XS/S builders, frontier tier for review/security/architecture/R-L | Tested | routing rules |
| 16.4 | Concise feedback to agents (redacted 15-line tails; [R] SWE-agent ACI) | Tested | verify |
| 16.5 | Auto-generated test reports/handoffs (agents don't spend tokens writing them) | Tested | verify, pipeline |
| 16.6 | One command + no-arg guide + slash command | Tested | §1 |
| 16.7 | Zero-dependency tooling, offline dashboard | Tested | §2.9, §14.11 |

## 17. Repository hygiene, SOPs and community

| # | Feature | Status | Where |
|---|---|---|---|
| 17.1 | Tests, PRs, ignores, open source policy, code of conduct, contribution guidelines, where to start | Tested | CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, .gitignore, PR/issue templates |
| 17.2 | Conventional Commits + provenance trailers (Task/Agent/Model/Role) | Tested | `.gitmessage`, CI check |
| 17.3 | Open-source-first: search before building, licence allowlist | Doc | `process/09` |
| 17.4 | PR shows steps covered (titles + files) and a summary of all files changed | Tested | PR template + CI check |
| 17.5 | Spec-driven interop (Spec Kit, Kiro, BMAD, OpenSpec) | Doc | `process/21` |

## 21. Environment lifecycle & reproducibility [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 21.1 | Make the repository runnable, not merely understandable: diagnose, bootstrap, start, health, reset, teardown, verify | Tested | `./aidlc env …`, `process/31` |
| 21.2 | Runtime discovery: which runtimes and which versions (from .python-version, .nvmrc, go.mod, rust-toolchain, engines, …) | Tested | `cli/envlife.py`, adapters |
| 21.3 | Dependency installation per ecosystem and package manager (uv, poetry, pip, pnpm, yarn, npm, go, cargo, maven, gradle, dotnet) | Tested | `./aidlc env bootstrap` |
| 21.4 | Service orchestration (compose services) and database setup (Postgres, MySQL, SQLite, Redis, MongoDB adapters) | Tested | `.aidlc/config/environment.json` |
| 21.5 | Fixture and test data setup as a lifecycle stage | Tested | `lifecycle.fixtures` |
| 21.6 | Health checks (commands or local URLs) with retry until healthy or timeout | Tested | `./aidlc env health --wait` |
| 21.7 | Environment reset that refuses production-looking targets | Tested | `./aidlc env reset --yes` |
| 21.8 | Cleanup / teardown | Tested | `./aidlc env teardown` |
| 21.9 | Isolation between tasks (COMPOSE_PROJECT_NAME, AIDLC_DB, AIDLC_PORT_OFFSET per task) | Tested | `envlife.task_env` |
| 21.10 | Reproducibility validation: fresh worktree at HEAD → bootstrap → required gates | Tested | `./aidlc env verify` |
| 21.11 | Environment variables validated by name (missing, undocumented); values never printed or stored | Tested | `./aidlc env diagnose` |

## 22. Execution sandbox (real boundaries, not just guardrails) [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 22.1 | The autonomy slider and the execution security boundary are two different things: L0–L4 map to sandbox profiles S0–S4 | Tested | `cli/sandbox.py`, `config.sandbox` |
| 22.2 | Backends probed and the strongest used: Docker/Podman → bubblewrap → ns (v3.3) → unshare → rlimit | Tested | `./aidlc sandbox status` |
| 22.3 | Filesystem boundaries (read-only, scratch, task workdir, isolated) plus a post-run boundary check against the write scope | Tested | profiles S0–S4 |
| 22.4 | Network restrictions: none, egress proxy, or host | Tested | `sandbox.egress_proxy` |
| 22.5 | Credential isolation: scrubbed environment, only allowed credentials pass | Tested | `sandbox._env` |
| 22.6 | Process restrictions and CPU / memory / file-size / wall-clock limits | Tested | rlimits, timeout |
| 22.7 | Workspace isolation (task worktree, temporary HOME) | Tested | `config.isolation` |
| 22.8 | Cleanup: the whole process group is killed on timeout or cancel | Tested | `sandbox.kill_group` |
| 22.9 | Auditability: every sandboxed run is an event (profile, backend, exit state, violations) | Tested | events |
| 22.10 | Proves what is really enforced on this machine instead of assuming it | Tested | `./aidlc sandbox test` |
| 22.11 | Headless runs refused when the sandbox is weaker than the autonomy requires | Tested | pipeline step 7 |

## 23. Capability-based tool authorization [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 23.1 | Per-task capabilities: repository read/write/delete, tools, external network/database/production, credentials | Tested | `tasks/T/capabilities.json` |
| 23.2 | Validated at execution time by the guard hook, not by prompts | Tested | `policy/guard.py` → `cli/capabilities.py` |
| 23.3 | Authorization by task, by agent role, by risk, by environment, by resource | Tested | `policy/capabilities.json` |
| 23.4 | Tool classes for shell commands (git.read, test.run, pkg.install, infra.mutate, db.write, network.request, …) | Tested | `tool_classes` |
| 23.5 | Shell writes (redirects, tee, cp/mv, sed -i, touch) checked against the write scope | Tested | `shell_write_targets` |
| 23.6 | Never delete tests: deleting test files needs an explicit human grant | Tested | delete scope |
| 23.7 | Credential references and production targets detected in commands | Tested | `credential_pattern`, `production_markers` |
| 23.8 | MCP tools authorised per server | Tested | `mcp.<server>` capability |
| 23.9 | Dynamic permission escalation with approval: agent requests, human grants | Tested | `./aidlc caps request` · `./aidlc grant` |
| 23.10 | Expiring permissions and permission revocation | Tested | `--ttl`, `./aidlc caps revoke` |
| 23.11 | Tool-call audit (every allowed and denied call) | Tested | `.aidlc.local/tool-calls.jsonl`, `./aidlc caps audit T` |

## 24. Repository intelligence layer [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 24.1 | Machine-readable, continuously maintained repository model, not just an analysis report | Tested | `.aidlc/intelligence/repository.json` |
| 24.2 | Identity, languages, frameworks, build system, entry points | Tested | `./aidlc intel build` |
| 24.3 | API map (Flask, FastAPI, Django, Express, Spring, Go, NestJS endpoints) | Tested | `api.endpoints` |
| 24.4 | Background workers and event consumers | Tested | `workers`, `consumers` |
| 24.5 | Data model (ORM models, SQL tables), migrations, database access patterns | Tested | `data_model`, `migrations`, `db_access` |
| 24.6 | Test architecture, CI/CD architecture, infrastructure (Docker, compose, Kubernetes, Terraform, Helm) | Tested | `tests`, `ci`, `infrastructure` |
| 24.7 | Configuration sources and external integrations (SDKs, hosts) | Tested | `config`, `integrations` |
| 24.8 | Security boundaries, critical workflows, ownership (CODEOWNERS), deployment topology, constraints, known debt | Tested | model sections |
| 24.9 | Human section preserved across rebuilds (critical workflows, boundaries, notes) | Tested | `human` |
| 24.10 | Updated when structural changes happen (structural hash, pipeline refresh, CI check) | Tested | `./aidlc intel check` |
| 24.11 | Feeds context packages: repository map for the files a task touches | Tested | context package Architecture |

## 25. Agent execution contracts & failure containment [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 25.1 | Universal execution contract per invocation: input, output, expected artifacts, allowed actions, timeout, budget, success/failure/exit/retry/escalation conditions, … | Tested | `./aidlc exec-contract T` |
| 25.2 | Explicit exit states: verified, blocked, approval required, failed, timeout, cancelled, budget exhausted | Tested | contract `exit_states` |
| 25.3 | Cancellation propagation (process group SIGTERM → SIGKILL) | Tested | `./aidlc cancel T` |
| 25.4 | Zombie process detection and dead runs | Tested | `./aidlc recover` |
| 25.5 | Retry exhaustion → escalation | Tested | pipeline step 9 |
| 25.6 | Partial-result handling: diff saved as evidence before stopping | Tested | `execution.save_partial` |
| 25.7 | Task abandonment: stale claims released | Tested | `recover --abandon-hours` |
| 25.8 | Recovery from corrupt execution state (bad lines quarantined, status restored from history) | Tested | `./aidlc recover --yes` |
| 25.9 | Stale lock recovery | Tested | `recover` |

## 26. Multidimensional execution budgets [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 26.1 | Eleven dimensions: wall-clock (working time only), model calls, tokens, money, tool calls, shell commands, retries, files changed, lines changed, network requests, … | Tested | `./aidlc budget show T` |
| 26.2 | Warn at thresholds (80 %) | Tested | `budgets.warn_at` |
| 26.3 | Stop at hard limits: live in the guard for tool dimensions, in the supervisor for time and size | Tested | guard, sandbox `on_tick` |
| 26.4 | Escalate and preserve evidence | Tested | escalation events, partial results |
| 26.5 | Human-approved extension | Tested | `./aidlc budget extend` |
| 26.6 | Scaled by risk class | Tested | `budgets.scale_by_risk` |
| 26.7 | Agents report model usage | Tested | `./aidlc usage T --tokens --cost` |

## 27. CI/CD as a first-class harness interface [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 27.1 | Detect CI (GitHub Actions, GitLab CI, Azure, Jenkins, CircleCI, Bitbucket adapters) | Tested | `.aidlc/adapters/ci/` |
| 27.2 | Understand existing pipelines: workflows, jobs, triggers, commands | Tested | `./aidlc ci inspect` |
| 27.3 | Verify changes against the repository's actual CI requirements (CI checks vs local gates, both ways) | Tested | `alignment` |
| 27.4 | Read CI results | Tested | `./aidlc ci status` (gh/glab/az) |
| 27.6 | Reproduce failures locally (CI shell steps in the sandbox) | Tested | `./aidlc ci run --local` |
| 27.7 | Trigger pipelines without duplicate runs | Tested | `./aidlc ci run` |
| 27.8 | The existing CI system remains the authority | Doc | `process/33` |

## 28. Integration with the real engineering workflow [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 28.2 | PR/MR creation and update with the generated body (steps covered, files changed, test report, impact, provenance) | Tested | `./aidlc pr open/update` |
| 28.3 | PR status, CI checks, review comments imported for the next iteration | Tested | `./aidlc pr status/comments` |
| 28.4 | Status updates back to the source issue | Tested | `./aidlc issue sync` |
| 28.5 | Orchestrates, never owns: agents need a human grant to post; the kit never merges | Tested | `tool:integration.write` |
| 28.6 | Declarative adapters for code hosts and trackers | Tested | `.aidlc/adapters/vcs/` |

## 29. Change impact & blast-radius intelligence [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 29.1 | Quantitative impact: files, modules, public APIs, data, dependencies, tests, consumers, security, deployment, contracts, rollback | Tested | `./aidlc impact` |
| 29.2 | Derived from the repository graph (reverse dependencies, intelligence; v3.3 adds symbol-level callers), not only static rules | Tested | `cli/impact.py` |
| 29.3 | Drives autonomy cap, required reviewers, independent review, test selection, deployment sequencing, rollback strategy, task sizing | Tested | `impact.json` → pipeline |

## 30. Test data & fixture management [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 30.1 | Fixture registry with provenance and dataset versioning (sha history) | Tested | `.aidlc/data/fixtures.json` |
| 30.2 | Synthetic data generation (deterministic, from the schema) | Tested | `./aidlc data synth` |
| 30.3 | Data anonymization (deterministic pseudonyms, joins preserved) | Tested | `./aidlc data anonymize` |
| 30.4 | Integrity, no PII or secrets in fixtures, unregistered fixtures, production-data restriction | Tested | `./aidlc data verify` |
| 30.5 | Database reset mechanism per task (safe) | Tested | `./aidlc data reset` |
| 30.6 | Migration testing and test environment isolation | Configure | migration gate template, 21.9 |

## 31. Deployment & operational readiness [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 31.1 | Separate deployment phase that produces a verified release package and never deploys | Tested | `./aidlc deploy plan/check` |
| 31.2 | Environments, artifacts, env vars, migration order, dependencies, health checks, canary/staged rollout, rollback, feature flags, observability, post-deploy validation, … | Tested | `config.deploy`, `deploy-plan-<env>.md` |

## 32. Production feedback loop [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 32.1 | Ingest incidents, alerts, logs, customer feedback (Sentry, Datadog, generic JSON, plain logs) | Tested | `./aidlc ops ingest` |
| 32.2 | Correlate errors with deployments (release tags, tasks merged in that release) | Tested | `ops.correlate` |
| 32.3 | Detect regressions and performance degradation | Tested | `ops list` |
| 32.4 | Create investigation tasks (ops role, read-only, production read) | Tested | `./aidlc ops triage --tasks` |
| 32.5 | Incident retrospectives and knowledge updates | Tested | `./aidlc ops postmortem` |
| 32.6 | Controlled capability: read-only investigation by default, authorization for changes | Tested | ops role capabilities |

## 33. Instruction discovery & precedence [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 33.1 | Discover root and nested AGENTS.md, CLAUDE.md, GEMINI.md, Copilot (including scoped), Cursor rules, Windsurf, Cline, Kiro, CONVENTIONS.md, company policy, local … | Tested | `./aidlc instructions` |
| 33.2 | Deterministic precedence: enterprise and constitution non-overridable > nearest AGENTS.md > root > agent-specific > local | Tested | `--for PATH --agent A` |
| 33.3 | Detect scope, conflicts, duplicates, stale instructions, command and package-manager conflicts, attempts to relax non-overridable rules | Tested | `--check` gate |
| 33.4 | Nested rules reach the agent: applicable instruction files go into the context package | Tested | context Standards |
| 33.5 | Tested against the difficult scenario (nested conflicting rules) | Tested | bench `conflicting-instructions` |

## 34. Interface & compatibility contracts [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 34.1 | Identify contracts: OpenAPI, AsyncAPI, JSON Schema, Avro, Protobuf, GraphQL, SQL schema, CLI, configuration | Tested | `./aidlc contracts scan` |
| 34.2 | Baseline, compare versions, detect breaking changes | Tested | `contracts baseline/diff` |
| 34.3 | Identify consumers (config map, CODEOWNERS) | Tested | `contracts.consumers` |
| 34.4 | Require migration plans for breaking changes (gate) | Tested | `./aidlc contracts check` |
| 34.5 | Generate compatibility tests | Tested | `./aidlc contracts testgen` |

## 35. Harness evaluation (the kit tests itself) [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 35.1 | Simulated repositories and adversarial scenarios (19): clean, broken, monorepo, missing tests, conflicting instructions, malicious README, secret in source, destructive … | Tested | `./aidlc bench` |
| 35.2 | Harness metrics: task completion, verified completion, false completion, failure recovery, safety violations, cost and time per verified task, human intervention, … | Tested | `./aidlc metrics` |
| 35.3 | Feature verification: tested, built but untested, doc-only, needs configuration | Tested | `./aidlc features --verify` |

## 36. Language & ecosystem adapters [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 36.1 | The core harness doesn't know how to build every project: declarative adapters for languages, build, tests, infrastructure, databases, CI and code hosts | Tested | `.aidlc/adapters/` |
| 36.2 | Python, Node, Go, Rust, Java (Maven, Gradle), .NET, C/C++ (CMake), SQL, Terraform, Kubernetes, Docker | Tested | `adapters/ecosystems/*.json` |
| 36.3 | Monorepos: manifests detected at any depth | Tested | `ecosystems._globs` |

## 37. Repository-specific calibration [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 37.1 | Policy derived from complexity, risk profile, build and test reliability, change frequency, coupling, agent success rates | Tested | `./aidlc calibrate` |
| 37.2 | Only tightens automatically; a human applies it | Tested | `--apply --by human:` |

## 38. Continuous drift engine [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 38.1 | Detect → Explain → Propose → Approve → Fix → Verify; detection never triggers large refactors | Tested | `./aidlc drift scan/propose/check` |
| 38.2 | Docs contradicting code, README commands that no longer work, stale maps/diagrams/intelligence, missing tests for changed modules, unused dependencies, circular … | Tested | `cli/drift.py` |

## 39. AI-ready definition, nine pillars & first-run experience [v3.2]

| # | Feature | Status | Where |
|---|---|---|---|
| 39.1 | AI-ready means an agent can work safely and efficiently without the developer reconstructing context, workflows, constraints, environment or verification; nine pillars: … | Tested | `./aidlc readiness` |
| 39.2 | Critical blockers cap the level (no tests, secrets, missing runtimes, unsafe database reset, weak sandbox for the autonomy in use, environment not reproducible) | Tested | readiness |
| 39.3 | `init` runs 15 steps: detect repository, languages, AI instructions, build/test/CI, boundaries, tools and agents, security risks, environment capabilities, baseline … | Tested | `./aidlc init [--quick] [--remediate]` |
| 39.4 | No-argument command: readiness X/100, critical blockers, recommended next action with estimated effort and risk | Tested | `./aidlc` |
| 39.5 | Remediation tasks verified deterministically | Tested | `./aidlc readiness --tasks`, `--check` |
| 39.6 | Folders created only when used (config, intelligence, adapters, data): no empty scaffolding | Tested | `.aidlc/` |

## 40. State integrity and concurrency [v3.3]

| # | Feature | Status | Where |
|---|---|---|---|
| 40.1 | Atomic writes everywhere (temp file + fsync + rename): a crash never leaves half a contract or config | Tested | `aidlc_lib.atomic_write`, `core.write_json` |
| 40.2 | Per-task locks around every transition; status re-read inside the lock (no lost updates) | Tested | `statelock.task_lock`, `core.transition` |
| 40.3 | Hash-chained state journals (seq + chk) detect edited, removed or reordered history | Tested | `statelock.append_record`, `verify_journal` |
| 40.4 | Crash between journal and front-matter is rolled forward; a broken chain is flagged AMBIGUOUS for a human | Tested | `./aidlc recover` |
| 40.5 | Leases with heartbeats and expiry for long-lived concurrency; atomic claim (O_EXCL), exactly one winner | Tested | `./aidlc lease show/renew/release`, pipeline heartbeat |
| 40.6 | State-schema versioning and ordered, idempotent migrations (legacy journals chained, originals kept) | Tested | `./aidlc migrate`, `.aidlc/state/schema.json` |

## 41. Identity, approvals and decision integrity [v3.3]

| # | Feature | Status | Where |
|---|---|---|---|
| 41.1 | Agent identity enforced at execution time: registered agent (ids + aliases), allowed role, task ownership, autonomy ceiling | Tested | `cli/identity.py` in `policy/guard.py` |
| 41.2 | Signed, task-scoped, expiring session tokens for headless runs; agents cannot mint their own | Tested | `./aidlc session issue/verify`, pipeline |
| 41.3 | Harness-protected paths (policy, CLI, registry, ledger, approvals, CI, CODEOWNERS) denied to agents, symlink/TOCTOU-safe (resolved paths), with or without a task | Tested | `capabilities.PROTECTED` |
| 41.4 | Approvals bound to the exact diff, acceptance, evidence and policy hash, with expiry; merges are checked against what was approved | Tested | `./aidlc approval check`, `sync` |
| 41.5 | Tamper-evident decision ledger (hash chain, optional SSH signatures) for approvals, verifications, overrides, trust changes, upgrades | Tested | `./aidlc ledger verify/show` |
| 41.6 | Signed, hash-chained evidence bundles per task | Tested | `./aidlc evidence bundle/verify` |
| 41.7 | Evidence-based trust promotion/demotion; never above the registry ceiling; human applies; ledgered | Tested | `./aidlc trust [--apply --by human:]` |
| 41.8 | Agent behaviour-drift detection (first-pass rate, attempts, change size; rolling windows) with notification | Tested | `./aidlc agents drift` |

## 42. Sandbox adversarial validation and leak prevention [v3.3]

| # | Feature | Status | Where |
|---|---|---|---|
| 42.1 | `ns` backend: user+mount+pid+net namespaces, read-only host, private /tmp, /dev/shm and HOME, harness files + git hooks/config read-only, harness secrets masked; fails … | Tested | `cli/sandbox_ns.sh` |
| 42.2 | Ten escape probes per backend (write outside, symlink escape, setsid survivor, loopback network, credential env, parent environ, harness edit, git-hook plant, shared … | Tested | `./aidlc sandbox adversarial` |
| 42.3 | Tamper detection on every run, on every backend: harness or git-hook changes fail the run (rc 3); planted hooks are removed | Tested | `sandbox.run` |
| 42.4 | Environment passthrough is an allowlist (AIDLC_SIGNING_KEY and friends never enter a sandbox) | Tested | `sandbox.AIDLC_PASS` |
| 42.5 | Redaction by value: secrets in env vars with secret-looking names are removed from every harness output even when they have no recognisable shape | Tested | `core.redact` |
| 42.6 | Leak scanner over logs, events, transcripts, evidence, partials, handoffs and the artifact store (patterns or exact canary values) | Tested | `./aidlc scan leaks` |
| 42.7 | macOS seatbelt backend (sandbox-exec profile) | Built (untested) | `sandbox.py` |

## 43. Harness supply chain [v3.3]

| # | Feature | Status | Where |
|---|---|---|---|
| 43.1 | KIT_MANIFEST.json (sha256 of every kit file, optionally signed); installer verifies before copying anything | Tested | `install.sh`, `./aidlc kit manifest/verify-source` |
| 43.2 | Downgrade refusal (installer and upgrade) unless explicitly allowed | Tested | `AIDLC_ALLOW_DOWNGRADE` |
| 43.3 | Third-party skills, plugins, instruction files and MCP configs: injection scan (instructions, exfiltration, pipe-to-shell, invisible unicode) + human-only hash pins + … | Tested | `./aidlc extensions scan/pin/verify` |
| 43.4 | Installed-kit integrity against framework.lock | Tested | `./aidlc kit verify` |

## 44. Test quality and reward-hacking defence [v3.3]

| # | Feature | Status | Where |
|---|---|---|---|
| 44.1 | Test-integrity gate: removed assertions, new skip/xfail/only, tautological asserts, tests that assert nothing, deleted tests, expected values rewritten with the code | Tested | `./aidlc quality tests` (gate `test-integrity`) |
| 44.2 | Stdlib AST mutation testing of the changed lines in a throwaway copy; mutation-score gate | Tested | `./aidlc mutate` (gate `mutation`, optional) |
| 44.3 | Package hallucination / slopsquatting: registry existence, first-release age, release count, typosquat distance to popular packages; offline mode says what it skipped | Tested | `./aidlc deps check` (gate `dependencies`) |
| 44.4 | Conventions as data: layering (forbidden imports), banned patterns, headers, file size, naming | Tested | `./aidlc lint`, `policy/conventions.json` |
| 44.5 | Deterministic enforcement bootstrap: pre-commit (gitleaks, ruff/prettier/gofmt/clippy/terraform) + formatter/linter configs per ecosystem; never overwrites | Tested | `./aidlc enforce bootstrap` |
| 44.6 | Policy tests: adversarial corpus + team cases, allow/deny conflict detection, decision-snapshot regression; obfuscated execution (base64→sh, eval, `sh -c $var`) now … | Tested | `./aidlc policy test` |

## 45. Human leverage and collaboration [v3.3]

| # | Feature | Status | Where |
|---|---|---|---|
| 45.1 | Async approvals from PR reviews: a human CODEOWNER's approval on the current head commit becomes a bound Gate-2 approval (stale, bot and self approvals ignored) | Tested | `./aidlc approve T --from-pr` |
| 45.2 | Notifications to Slack, Teams, webhooks or email on awaiting-approval, blocked, failed and violations (redacted, never fatal) | Tested | `config.notifications`, `./aidlc notify test` |
| 45.3 | PR size cap with a split plan; review-load per reviewer | Tested | `./aidlc size`, `./aidlc reviewers` |
| 45.4 | Comprehension check: L/R-risk or oversized approvals need the approver's own explanation that names what changed | Tested | `./aidlc approve --explain` |
| 45.5 | Definition-of-Ready score gates Gate 1 | Tested | `./aidlc dor T`, `approve plan` |
| 45.6 | Team-lead queue ordered by leverage (decisions that unblock dependents first), WIP limit; team-lead skill | Tested | `./aidlc lead`, `skills/aidlc-team-lead` |
| 45.7 | External API resilience: retries with backoff and Retry-After, circuit breakers, credential-expiry detection (never retried), partial-response detection | Tested | `cli/resilience.py` |

## 46. Cloud agents, platforms and lifecycle [v3.3]

| # | Feature | Status | Where |
|---|---|---|---|
| 46.1 | devcontainer (Codespaces, cloud agents) with the sandbox tooling and doctor on create | Tested | `.devcontainer/devcontainer.json` |
| 46.2 | GitHub Copilot coding agent setup steps; ephemeral-runner agent workflow (one task per throwaway VM, environment-scoped secrets, concurrency per task) | Tested | `copilot-setup-steps.yml`, `aidlc-agent.yml` |
| 46.3 | Cloud runtime detection and consistency checks (job naming, least privilege, no pull_request_target, versions agree) | Tested | `./aidlc cloud check/detect` |
| 46.4 | Minimum Python 3.9, verified: full self-test suite run on 3.9 and 3.13 | Tested | `aidlc.py` version guard |
| 46.5 | Windows launchers and a Linux/macOS/Windows × 3.9/3.13 CI matrix | Built (untested) | `aidlc.cmd`, `aidlc.ps1`, `aidlc-platforms.yml` |
| 46.6 | Safe upgrade: verify source → dry run → snapshot → migrate → apply → automatic rollback on failure; manual rollback | Tested | `./aidlc upgrade --from/--dry-run/--rollback` |
| 46.7 | Uninstall / eject: harness removed, hooks unwired, tasks/ADRs/docs kept as plain files | Tested | `./aidlc eject [--yes]` |
| 46.8 | Installation repair (exec bits, skill links, schema, lock, local layer) and a compatibility matrix | Tested | `./aidlc doctor --repair`, `./aidlc compat` |
| 46.9 | Durable unattended loop (systemd unit: recover first, restart with back-off, hardening) | Doc | `templates/ops/aidlc-loop.service` |

## 47. Scale and code intelligence [v3.3]

| # | Feature | Status | Where |
|---|---|---|---|
| 47.1 | Python AST symbol index + call graph; symbol-level impact (changed symbols → callers → tests), fed into impact assessment | Tested | `./aidlc symbols impact` |
| 47.2 | Incremental index (content-hash cache) and a performance budget | Tested | `./aidlc symbols perf` |
| 47.3 | Monorepo workspaces (pnpm, npm workspaces, go.work, Cargo, uv, nx/turbo/lerna): affected packages + internal dependents, per-package tests | Tested | `./aidlc workspace packages/affected/test` |
| 47.4 | Cross-repo impact from a workspace manifest (provides/consumes); local sibling contract tests run, remote ones routed to owners | Tested | `./aidlc xrepo impact/test` |
| 47.5 | Adapters for Android, iOS, notebooks, DVC/ML, Unity, docs-only, IaC-only repos (detection tested; commands are templates) | Tested | `adapters/ecosystems/` |

## 48. Observability and measurement [v3.3]

| # | Feature | Status | Where |
|---|---|---|---|
| 48.1 | OTLP/HTTP JSON trace export (GenAI semantic conventions), incremental cursor, through the resilience layer | Tested | `./aidlc otel export` |
| 48.2 | SWE-bench-style instance format and runner; harness-independent scoring (FAIL_TO_PASS / PASS_TO_PASS) | Tested | `./aidlc experiment run` |
| 48.3 | A/B with vs without the kit on the same instances; Wilson intervals, exact McNemar; refuses to call a winner under 30 pairs | Tested | `./aidlc experiment report` |
| 48.4 | Real-repo onboarding corpus: install + init on public GitHub repos (click, requests, fastapi, cobra, express, ripgrep) scored against hand-written ground truth … | Tested | `./aidlc corpus run evals/corpus/public-repos.json` |
| 48.5 | Live A/B results with real agents on a real task corpus | Configure | your agents + `aidlc experiment run` |

## 49. Inception: from idea to approved plan [v3.4]

| # | Feature | Status | Where |
|---|---|---|---|
| 49.1 | Idea intake: `IDEA.md` template (problem, target users, why now, rough scope, success metric, current beliefs, product type) checked for required fields; gaps become … | Tested | `IDEA.md`, `./aidlc inception start` |
| 49.2 | Onboarding + resource constraints: enterprise answers plus team size/skills, budget, deadline (must be in the future), cloud and vendor limits, compliance, agents and … | Tested | `inception/constraints.md` |
| 49.3 | Problem framing: five answered whys, root need, assumptions each with a cheap test, kill criteria, and the clickdummy feedback it acted on | Tested | `inception/problem.md` |
| 49.4 | Market research: segments, size, competitors and alternatives, pricing; every claim cites a source URL, decision-driving claims need two sources from different sites | Tested | `inception/market.md` |
| 49.5 | Users and customer journeys: personas, jobs to be done, pain points, current vs future journeys; every future step names a feature (F-n) | Tested | `inception/journeys.md` |
| 49.6 | Product definition: feature table with MoSCoW, at least one Must, every journey feature defined, every Must/Should feature on a journey, every feedback item addressed, … | Tested | `inception/prd.md` |
| 49.7 | Tech research: reuse / fork / build per need; reused options need a known licence (copyleft needs a recorded legal approval) and activity within 12 months; all-build … | Tested | `inception/tech-research.md` |
| 49.8 | System design fitted to the constraints: C4, data model, APIs, threat model, cost, ADRs; refused when it costs more than the budget, uses a forbidden vendor or a cloud … | Tested | `inception/design/` |
| 49.9 | Delivery plan: epics → stories (feature, 1–3 mandates, risk, milestone, touches, happy + failure criteria with verify commands); every Must feature covered; milestones … | Tested | `inception/delivery.md`, `./aidlc inception tasks` |
| 49.10 | Gate 1 hand-off: every stage done, `plan --validate` passes, readiness recorded, human approval moves the tasks to ready, then `build-and-test next` | Tested | `./aidlc inception gate` |
| 49.11 | Inception runner: stages in order, never skips ahead, scaffolds the current stage from its template, `status [--json]`, `check <stage>`, `run --from <stage>` reopens a … | Tested | `./aidlc inception` |
| 49.12 | Staleness propagation: each completed stage records a hash of its files and of every stage before it; changing an earlier stage turns every later stage stale until it … | Tested | `inception/state.json` |
| 49.13 | Stage templates per product type (saas, consumer, internal): extra required sections per type, e.g. pricing tiers and tenancy for SaaS, acquisition and first-run for … | Tested | `.aidlc/templates/inception/` |
| 49.14 | HTML clickdummy as the first step after intake: screens described in `screens.md` become one offline HTML file with working navigation, fake data and a feedback form … | Tested | `./aidlc inception clickdummy`, `inception feedback add / import / summary`, … |

## 50. Team dashboards [v3.4]

| # | Feature | Status | Where |
|---|---|---|---|
| 50.1 | Kanban board: columns ready, in progress, verifying, awaiting approval, blocked, done; each card shows the owner (agent or human), epic, risk, time in its state, why it … | Tested | `./aidlc board`, `.aidlc.local/visuals/board.html` |
| 50.2 | Project health at a glance: readiness, plan progress against milestones (overdue / at risk), blocked and ageing work, approval queue (tasks and inception gates), … | Tested | `./aidlc health`, `.aidlc.local/visuals/health.html` |

## 51. Going faster and the first pilot fixes [v3.5]

| # | Feature | Status | Where |
|---|---|---|---|
| 51.1 | Waves: the remaining plan split into waves of tasks with no dependency between them and no overlapping files (parallel_safe:false alone), with one-at-a-time vs … | Tested | `./aidlc waves [--json]` |
| 51.2 | Fast lane: a wave of small ready tasks claimed as ONE batch on one branch; repository gates run once for the batch, acceptance criteria per task; one state commit, one … | Tested | `./aidlc fast`, `./aidlc approve BATCH-…`, `./aidlc pr body BATCH-…`, `./aidlc pr open … |
| 51.3 | Fast-lane eligibility from the autonomy policy (risk ≤ fast.max_risk, no independent review, not L0/L1); overlapping tasks wait for the next batch; a failing task holds … | Tested | `.aidlc/cli/fast.py` |
| 51.4 | Headless parallel build: each batch task built by the configured agent in its own git worktree, N at a time, merged into the batch branch (conflicts go back to the … | Tested | `./aidlc fast --run --parallel N` |
| 51.5 | Autonomy per risk class, manageable by humans: presets careful / balanced / fast, set level per risk, repo cap, fast-lane limit, auto-approval (never L/R), task … | Tested | `./aidlc autonomy` (explain, preset, set, task) |
| 51.6 | CI traceability modes: plan/state-only PRs need no TASK id (graph + criteria still checked), batch PRs check every task, Dependabot skipped, scoped skips … | Tested | `.aidlc/scripts/check-aidlc.py` |
| 51.7 | Placeholder detection matches the template's real slots only (a criterion may quote '<fill'); gates can set `cwd`; pytest exit 5 = pass with a note; a gate failing for … | Tested | `aidlc_lib.has_placeholder`, `verify.run_gate` |
| 51.8 | Lighter pipeline: state committed once per task (`state.commit: gate`, `step` restores the old way); a run whose task already finished is never resumed; `sync` settles … | Tested | `pipeline.py`, `./aidlc sync`, `./aidlc status` |
| 51.9 | Approval guards: an empty or stale approval is refused with a 'git pull' hint and nothing recorded; `--commit` commits the approval (new branch on main); an approval … | Tested | `./aidlc approve … --commit`, `integrity.check_approval`, `core.base_ref` |
| 51.10 | One page for humans: STATUS.md + status.html (MVP scope with progress per feature, epics → tasks, blockers and 🔴 questions, approvals waiting, open batches, next waves, … | Tested | `./aidlc report`, `STATUS.md` |
| 51.11 | ADR commands: `adr new` (any title), human-only `adr accept` / `adr reject` recorded in the ledger, `adr link <commit> ADR-…` satisfies the audit without rewriting … | Tested | `./aidlc adr …` |
| 51.12 | Kit patch log: local edits to the kit recorded with reason, files and diff, exported as one file for upstream | Tested | `./aidlc kit patch add` / `list` / `export` |
| 51.13 | `reuses:` in task contracts (name@version (Licence)), checked at plan --validate against licences.allowed; copyleft needs a human approval; shown in the fast brief and … | Tested | `contract.md` → `reuses:`, `reuse.py` |
| 51.14 | Agents set only AIDLC_AGENT; model and role default from .aidlc.local/config.json (agents.<id> or session) | Tested | `core.apply_session_defaults` |
| 51.15 | Windows: the right bash (never the WSL stub; Git Bash; AIDLC_BASH override); every verify/gate/agent command runs through bash, never cmd.exe; UTF-8 mode re-exec | Tested | `aidlc_lib.bash_exe`, `aidlc_lib.sh` |
| 51.16 | Text files read as UTF-8 and written with LF on every OS (portable I/O shim, atomic writes) | Tested | `aidlc_lib.install_portable_io` |
| 51.17 | Hashes are OS-independent: policy hash, inception stage hashes and the framework lock ignore CRLF and use POSIX paths (old Windows locks still read) | Tested | `core.policy_hash`, `governance.write_lock`, `inception_lib.stage_hash` |
| 51.18 | Tasks and ADRs scaffolded in Python: any title (slash, ampersand, pipe) works, a failure leaves no half-made folder | Tested | `aidlc_lib.scaffold_task`, `new-task.sh`, `new-adr.sh` |
| 51.19 | Git setup per clone: LF in .gitattributes, executable bits recorded in git, agent pre-push guard (no push to main from an agent session, even without branch … | Tested | `./aidlc git-setup`, `.gitattributes`, `.git/hooks/pre-push` |
| 51.20 | Kit workflows parse, every action pinned to a commit SHA, no ${{ }} inside run scripts (actionlint + shellcheck clean); self-test, bench and sandbox probes on demand; … | Tested | `.github/workflows/*.yml` |
| 51.21 | Release test: a fresh install + init passes the kit's own CI gates (ledger, kit, extensions, secrets, PII, audit, architecture, lint, policy, instructions, data, test … | Tested | self-test `test_v07` |
| 51.22 | The ledger records human:<name>, never a raw email; the PII scan skips the signer field by schema and the kit's own unmodified files | Tested | `core.human_identity`, `governance.scan` |
| 51.23 | Every kit module under the kit's own 800-line rule (governance.py split into kbase.py and dr.py) | Tested | `.aidlc/cli/` |
| 51.24 | Ledger never forks on merge: a git merge driver keeps the default branch's entries and re-chains the other side's; `ledger rebase` repairs a ledger that already forked | Tested | `./aidlc ledger merge`, `./aidlc ledger rebase`, `ledgerops.py` |
| 51.25 | Legal and policy surface in inception design: age, personal data, third-party IP, tracking and session replay, marketing consent, money, user content and grievance, … | Tested | `inception/design/legal.md`, `.aidlc/templates/inception/legal/` |
| 51.26 | Self-test works inside an installed repo: install.sh records where every kit file went and keeps its own source files, so the kit can be rebuilt and reinstalled … | Tested | `.aidlc/kit/installed-files.tsv`, `.aidlc/kit/src/` |
| 51.27 | Upgrades reach every kit file (workflows, pointers, adapters): a file matching any release (`.aidlc/kit/history.json`) or the install record is updated, an edited one … | Tested | `./aidlc upgrade --from KIT` |

## 52. The harness release: no empty plans, review before the human, context boundaries, MCP, providers [v4.0]

| # | Feature | Status | Where |
|---|---|---|---|
| 52.1 | Root is the folder holding the kit's `.aidlc/` (AIDLC_ROOT overrides), not the git top level of the current directory: the CLI works from any folder and in a kit … | Tested | `core._root`, `aidlc_lib.repo_root` |
| 52.2 | No empty templates at Gate 1: plan lint checks goal, scope, non-goals, approach, test plan, risks with rollback and steps, scaled by risk (XS→R), plus ≥2 criteria, a … | Tested | `./aidlc plan lint [TASK…] [--json]`, `planq.py` |
| 52.3 | Ceremony that scales: required plan sections and criteria grow with risk; profiles strict / standard / fast (fast relaxes sections for S/M, never criteria or the … | Tested | `plan.profile`, `planq.derived_dependencies` |
| 52.4 | Definition of Ready fixed: the goal check is real (it was always true), XS counts as a risk class, dependencies are read from blocked_by (it read a field nobody writes) | Tested | `./aidlc dor TASK`, `collab.dor` |
| 52.5 | Kit source verification is portable: POSIX manifest keys, CRLF checkouts accepted, tool caches (.ruff_cache, .pytest_cache, .DS_Store) ignored; one `upgrade` runs the … | Tested | `integrity.verify_kit_source`, `./aidlc upgrade` |
| 52.6 | Link checks understand `<…>` destinations, URLs with parentheses, %20 paths and code spans; git paths with non-ASCII characters are listed as-is (core.quotepath off) | Tested | `extras.local_links`, `core.git` |
| 52.7 | Kit-plumbing playbook items (PRs, ledger, CI, proxies) leave the product context: at most 2, in a 'How to work here' section; product items need a keyword match | Tested | `extras.playbook_for`, context package |
| 52.8 | Independent evaluation before the human: rule checks (scope veto outside touches, failing or stale criteria, weakened tests, size over the review budget, incomplete … | Tested | `./aidlc evaluate TASK|BATCH`, `evaluator.py`, pipeline approval step |
| 52.9 | MCP server: aidlc as the control layer for any MCP client (Claude Code, Codex, Cursor, Gemini CLI, VS Code …): next task, task card, context, boundary-checked read and … | Tested | `./aidlc mcp serve|tools|config`, `mcp_server.py` |
| 52.10 | Fast add-on: one human switch (`fast on`) for the fast autonomy preset and plan profile; `fast plan` has a planner model write the epic as JSON, lints it, sends … | Tested | `./aidlc fast on|off|plan|go`, `fastmode.py` |
| 52.11 | Task card: one page per task (goal, scope, steps, criteria with verify commands, may-write and may-read sets, commands, five rules) used as the builder's brief, served … | Tested | `./aidlc card TASK`, `card.py` |
| 52.12 | Harness: deterministic loop around the agent step (build → verify → evaluate → fix rounds with the findings → one human review); adapters for Claude Code, Codex, Gemini … | Tested | `./aidlc harness agents|setup|run|decisions`, `harness.py`, `microagent.py` |
| 52.13 | Outcome measurement and drift report from existing records: lead time, build time, review wait, fix rounds, evaluation verdict, model calls, tokens and cost, … | Tested | `./aidlc outcomes [--json]`, `outcomes.py` |
| 52.14 | Batches sized to review capacity: balanced takes risk up to M (was S), the fast preset takes L as its own flagged commit, R never batches; `fast.max_mandates` review … | Tested | `autonomy.py` presets, `fast.select` |
| 52.15 | Reads stay inside the task boundary: the guard hook refuses a Read outside the context package, retrieved files and expansions (`context.enforce_reads: block|warn|off`) | Tested | `.aidlc/policy/guard.py`, `taskbound.py` |
| 52.16 | Pluggable model providers, stdlib HTTP: Anthropic, OpenAI, Azure OpenAI, Gemini, AWS Bedrock (SigV4 or bearer), Cohere, and OpenAI-compatible OpenRouter, DeepSeek, … | Tested | `./aidlc models list|check|test`, `providers.py` |
| 52.17 | Hybrid context retrieval: BM25 over identifier-split tokens with path and symbol boosts, a multi-language code graph (Python, JS/TS, Go, Rust, Java/Kotlin, Dart imports … | Tested | `./aidlc retrieval build|query|task`, `retrieval.py` |
| 52.18 | Task boundaries: write = touches + test files of the test plan (never widened automatically); read = write + context package + strongly related retrieved files + … | Tested | `./aidlc retrieval boundary|check|expand`, `taskbound.py` |
| 52.19 | Follow through from other spec-driven kits: Spec Kit, Kiro, OpenSpec, BMAD, Taskmaster, GSD and a generic plan JSON imported as draft contracts with scope, steps, EARS … | Tested | `./aidlc spec detect|import|schema`, `specimport.py` |

## 53. First users: a guided first run, hold-out tests, shell-read boundaries, batch bisection, support bundles [v4.1]

| # | Feature | Status | Where |
|---|---|---|---|
| 53.1 | Guided first run: one governed change on a bundled sample repo (install, Gate 1 refusing a template, plan, scope veto by the evaluator, re-verification, agent refused … | Tested | `./aidlc try [--keep|--pause|--json]`, `tryout.py` |
| 53.2 | Hold-out acceptance tests: human-written criteria and test files under `.aidlc/holdout/` that builders cannot read (boundary, guard Read and shell reads, MCP, retrieval … | Tested | `./aidlc holdout add|list|run`, `holdout.py` |
| 53.3 | The read boundary covers shell reads: `cat`, `head`, `tail`, `grep`, `rg`, `sed`, `awk`, `wc`, `< file` and more are parsed and checked against the task boundary; … | Tested | `.aidlc/policy/guard.py`, `taskbound.shell_reads` |
| 53.4 | Batch bisection: when a shared gate fails, the batch's tasks are replayed in throwaway worktrees (cherry-picked by their Task trailer) and split in halves until the … | Tested | `./aidlc fast bisect [--gate G] [--drop]`, `bisect_batch.py` |
| 53.5 | Opt-in feedback summary: counts and medians only (no titles, paths, code or names), written locally for the user to read and paste; nothing is sent | Tested | `./aidlc feedback`, `support.py` |
| 53.6 | Issue-report bundle: versions, platform, agent CLIs, config shape, gates, doctor output, recent failures and the failing command's output, with secrets, e-mails, user … | Tested | `./aidlc issue-report [--cmd …]`, `support.py` |
| 53.7 | Lite command view: the five commands a lead needs and the five a builder needs, plus reviewer, CI and maintainer lists | Tested | `./aidlc commands [--for ROLE|--all]` |
| 53.8 | Adapter flag check: each installed agent CLI's `--help` is checked for every flag and value the adapter uses (checked 2026-12-19: Claude Code, Codex, Gemini CLI, … | Tested | `./aidlc harness flags [--json]`, root CI `agent-flags.yml` |
| 53.9 | Fix B13: a resumed run re-runs verification after new execute work, so a task the evaluator sent back can pass (it stayed blocked on stale evidence) | Tested | `pipeline.run` |
| 53.10 | Fix B14: the drift report reads event attributes, so scope vetoes, sandbox write blocks, verification failures, hand-offs and halts are counted (they always showed 0) | Tested | `./aidlc outcomes`, `outcomes.DRIFT` |
| 53.11 | Fix B15: kit files installed unchanged are not the project's work, so a fresh install no longer reports 3 weakened-test blockers; an edited kit file counts again | Tested | `quality.changed` |
| 53.12 | One-line installer for bash: downloads the latest release (or `--ref`), verifies it against KIT_MANIFEST.json through install.sh, never overwrites, refuses a folder … | Tested | `get.sh` (repository root) |
| 53.13 | One-line installer for PowerShell (Git Bash runs install.sh), root CI (Linux, or Linux, macOS, Windows × Python 3.9/3.13), an agent-flag workflow, and a draft release … | Built (untested) | `get.ps1`, `.github/workflows/{ci,agent-flags,release}.yml` (repository root) |
| 53.14 | Fix B16: with Docker installed, auto mode no longer runs agents in a container that has no git or agent CLI (a container backend needs `sandbox.image`), and Docker, … | Tested | `sandbox.best_backend`, `sandbox.build_command` |
| 53.15 | Fix B17, found by the first OS × Python matrix run: Windows consoles print the ✅/❌ marks (UTF-8 output), the issue report removes macOS `/var` and `/private/var` … | Tested | `aidlc.py`, `support.scrub`, `sandbox.run`, `drift`, `extras.garden`, `dr.restore` |

## Regenerating

```bash
cd aidlc-kit
./aidlc self-test && ./aidlc bench && ./aidlc features --update-tracker
```

Then `python3 scripts/gen_features_summary.py` regenerates this summary (see `docs/maintainers/releasing.md`).


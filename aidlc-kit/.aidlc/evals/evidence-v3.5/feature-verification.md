# Feature verification (2026-12-11T18:08:03Z)

Tested = covered by a self-test or bench scenario that passed in the last run.

**360 tested · 4 built but untested · 0 failing · 21 documentation · 22 need configuration** (of 407)

| # | Feature | Verified status | Evidence |
|---|---|---|---|
| 1.1 | One command to keep building next and follow all procedure precisely ("build and test next | Tested | self:test_02_build_interactive_then_verify |
| 1.2 | 15 steps: read state → validate readiness → load policies → next eligible task → resolve d | Tested | self:test_02_build_interactive_then_verify |
| 1.3 | Interactive mode (the calling agent implements) and headless mode (`--run`, `--loop N`) | Tested | self:test_02_build_interactive_then_verify, self:test_04_headless_agent_run |
| 1.4 | Resumable after interruptions (run journal, idempotent steps) | Tested | self:test_08_handoff_resume_other_agent |
| 1.5 | Full command set: init, onboard, analyze, plan, build-and-test next, task show, verify, re | Tested | self:test_c02_cli_surface_stdlib_only |
| 1.6 | [R] No-arg guide: the single next best action | Tested | self:test_11_readiness_garden_retro_playbook_guide, self:test_33_readiness_pillars_calibration_guide |
| 1.7 | [R] Deterministic shell + agentic core ("blueprints": deterministic steps around one agent | Tested | self:test_04_headless_agent_run |
| 1.8 | Works for individuals and enterprises (interactive, no infra needed; scales with CI, bot i | Tested | self:test_c25_readiness_tasks_verified_and_lazy_folders, corpus:public-repos |
| 2.1 | Copy-paste into any repository, enterprise ready; never overwrites (writes `*.aidlc-new`) | Tested | bench:clean-python, self:test_c29_kit_tracker_never_touches_project_files |
| 2.2 | Small README append so every agent knows where to start | Tested | self:test_c01_installed_instruction_files |
| 2.3 | AGENTS.md open standard as the single source of truth, kept short as a map (≈80 lines) | Tested | self:test_c01_installed_instruction_files |
| 2.4 | Pointer files for Claude, Gemini, Cursor, Kiro, Copilot | Tested | self:test_c01_installed_instruction_files |
| 2.5 | Agent Skills (SKILL.md standard): onboard, product-review, decompose, build-task, research | Tested | self:test_c27_skills_adrs_traceability |
| 2.6 | Claude Code slash command `/build-and-test-next` | Tested | self:test_c01_installed_instruction_files |
| 2.7 | Model-agnostic execution: agents are configurable commands, no vendor lock-in | Tested | self:test_c24_policy_version_and_agnostic_execution |
| 2.8 | Existing (brownfield) projects, not just greenfield | Tested | bench:clean-python |
| 2.9 | Stdlib-only Python CLI (no dependencies added to your repo) | Tested | self:test_c02_cli_surface_stdlib_only |
| 3.1 | How tasks are broken down when a query is given: Epic → Story → Task contract | Tested | self:test_01_gate1_plan |
| 3.2 | Mandate sizing (1 ≤ 4h · 2 ≈ 6–10h · 3 ≈ 2 days, never > 3) | Tested | bench:large-task |
| 3.3 | Five Whys, MECE, story mapping, walking skeleton, SPIDR, INVEST, contract-first, spikes, M | Doc | - |
| 3.4 | EARS acceptance criteria with runnable verify commands, including a required failure-path  | Tested | self:test_01_gate1_plan |
| 3.5 | Duplicate work detection (similar titles, existing task branches) | Tested | self:test_01_gate1_plan |
| 3.6 | Rule-based risk classification (auth/payments/migrations/infra → R) | Tested | self:test_c03_risk_rules_discovered_work_reassign |
| 3.7 | Dependency graph: blocked_by, related, discovered_from, touches, parallel_safe | Tested | bench:same-file |
| 3.8 | Discovered work becomes a new task, never a silent edit | Tested | self:test_c03_risk_rules_discovered_work_reassign |
| 3.9 | [R] Product challenge before building (forcing questions, scope modes expand/hold/reduce/r | Doc | - |
| 4.1 | Task-specific context package; don't give every agent the entire project | Tested | self:test_02_build_interactive_then_verify |
| 4.2 | Sections: Objective, Scope, Dependencies, Architecture (relevant only), Files, Standards,  | Tested | self:test_12_context_has_recap_and_playbook |
| 4.3 | Context budgets and token budgets (package + whole task) | Tested | self:test_c04_context_budget_scoring_provenance_conflicts_compaction |
| 4.4 | Context relevance scoring (deterministic) | Tested | self:test_c04_context_budget_scoring_provenance_conflicts_compaction |
| 4.5 | Automatic context compaction (archive full log to Layer 2) | Tested | self:test_c04_context_budget_scoring_provenance_conflicts_compaction |
| 4.6 | Reusable project knowledge (facts with source, confidence, expiry) | Tested | self:test_c05_knowledge_llms_txt |
| 4.7 | Task-specific memory (task folder: log, questions, decisions, verification) | Tested | self:test_c03_risk_rules_discovered_work_reassign |
| 4.8 | Explicit handoff packages | Tested | self:test_08_handoff_resume_other_agent |
| 4.9 | Context provenance: where each instruction came from (source, tier, sha, date) | Tested | self:test_c04_context_budget_scoring_provenance_conflicts_compaction |
| 4.10 | Detection of conflicting or outdated context (unaccepted ADRs, missing files, expired fact | Tested | self:test_c04_context_budget_scoring_provenance_conflicts_compaction |
| 4.11 | Context isolation ≠ knowledge isolation (shared contracts, decisions, dependency outcomes  | Tested | self:test_12_context_has_recap_and_playbook |
| 4.12 | [R] Recap at the end of each package (counters context rot / lost-in-the-middle) | Tested | self:test_12_context_has_recap_and_playbook |
| 4.13 | [R] Stable sections first (prompt-cache-friendly ordering) | Tested | self:test_12_context_has_recap_and_playbook |
| 4.14 | [R] Evolving playbook (ACE-style delta curation, helpful/harmful counters, dedupe → reinfo | Tested | self:test_11_readiness_garden_retro_playbook_guide |
| 4.15 | [R] llms.txt index for agents (progressive disclosure) | Tested | self:test_c05_knowledge_llms_txt |
| 5.1 | Agent role definitions and permissions (orchestrator, planner, architect, builder, tester, | Tested | self:test_c10_roles_autonomy_independent_review |
| 5.2 | Autonomy levels L0–L4 ([R] Karpathy's "autonomy slider") | Tested | self:test_c10_roles_autonomy_independent_review |
| 5.3 | Task ownership, claims, reassign | Tested | self:test_c03_risk_rules_discovered_work_reassign |
| 5.4 | Dependency-aware scheduling, parallel execution where safe, lanes | Tested | bench:same-file |
| 5.5 | File/resource conflict detection (`touches` overlap, parallel_safe) | Tested | bench:same-file |
| 5.6 | Branch or worktree isolation | Tested | self:test_c26_merge_conflict_detection_and_union_merge |
| 5.7 | Integration checkpoints + merge conflict detection (git merge-tree) | Tested | self:test_c26_merge_conflict_detection_and_union_merge |
| 5.8 | Merge conflict resolution procedure; union merge for append-only logs | Tested | self:test_c26_merge_conflict_detection_and_union_merge |
| 5.9 | Agent failure recovery, timeouts and retry policies with backoff | Tested | bench:tool-failure, bench:agent-timeout |
| 5.10 | Failure classification: code defect, tool failure, environment, rate limit, timeout, bad r | Tested | self:test_failure_classification, bench:broken-python |
| 5.11 | Agent-to-agent communication protocol (file mailbox, typed messages, acks; A2A for remote) | Tested | self:test_c11_mailbox_messages |
| 5.12 | Switching agents/LLMs with context transfer + read-back | Tested | self:test_08_handoff_resume_other_agent |
| 5.13 | Independent review of high-risk work; cross-model-family reviewer (self-preference bias) | Tested | self:test_c10_roles_autonomy_independent_review |
| 5.14 | Live state from task branches (no hidden in-flight work) | Tested | self:test_c26_merge_conflict_detection_and_union_merge |
| 5.15 | Single-agent lock (default) + parallel mode | Tested | self:test_c24_policy_version_and_agnostic_execution |
| 5.16 | Long-running autonomous loops (Ralph-style) with sandbox + budget + STOP | Tested | self:test_04_headless_agent_run |
| 6.1 | Schema validation, typed interfaces (JSON Schemas) | Tested | self:test_c11_mailbox_messages |
| 6.2 | Explicit workflow state machine (draft → … → verified → approved → integrated → done) | Tested | self:test_state_machine_rejects_skips |
| 6.3 | Policy-as-code (guard rules, permissions, storage policy, fitness rules) | Tested | self:test_c12_storage_layers_and_policies |
| 6.4 | Required approval gates (G1 plan, G2 PR, G3 release), human-only edges | Tested | self:test_03_mandatory_retest_and_human_approval |
| 6.5 | Standardised scoring: decision matrices with criteria, weights, evidence, confidence | Doc | - |
| 6.6 | Decision classification: reversibility, Cynefin, blast radius; DACI; pre-mortem; Six Hats; | Doc | - |
| 6.7 | Source-of-truth precedence + conflict ladder (evidence → executable → critique → cross-mod | Built (untested) | - |
| 6.8 | Bias checklist (sycophancy, self-preference, position/verbosity, premature completion, anc | Doc | - |
| 6.9 | Facts vs assumptions vs recommendations vs approvals (tags, research tiers) | Tested | self:test_c08_research_blocker_debt_snapshot |
| 6.10 | Reproducible builds / locked dependency versions / deterministic tests | Configure | - |
| 7.1 | Always tests: test-first, gate per change type | Tested | self:test_c23_gate_selection_feedback_reports |
| 7.2 | Unit, integration, e2e, contract, regression, visual regression, accessibility, performanc | Configure | - |
| 7.3 | Independent test verification (fresh worktree at committed HEAD) | Tested | self:test_02_build_interactive_then_verify |
| 7.4 | Coverage and quality thresholds | Configure | - |
| 7.5 | Flaky-test detection (reruns, pass-after-fail recorded) | Tested | bench:flaky |
| 7.6 | Test evidence retention (summaries in git, full logs in Layer 2) | Tested | self:test_c12_storage_layers_and_policies |
| 7.7 | Test-to-requirement traceability (AC → verify → result → files) | Tested | self:test_02_build_interactive_then_verify |
| 7.8 | Reproducible failure reports (redacted tail, failure class, env fingerprint, blocker recor | Tested | bench:broken-python |
| 7.9 | Mandatory retesting after relevant code changes (content-bound verification) | Tested | self:test_03_mandatory_retest_and_human_approval |
| 7.10 | Task completion vs verified task completion | Tested | self:test_state_machine_rejects_skips |
| 7.11 | Auto-generated test report and PR body sections | Tested | self:test_02_build_interactive_then_verify |
| 7.12 | [R] Generation-verification loop kept fast (only gates relevant to changed files) | Tested | self:test_c23_gate_selection_feedback_reports |
| 8.1 | Secrets detection (scanner + gitleaks), redaction before every write | Tested | self:test_redaction, bench:secret-in-source |
| 8.2 | Secret management and rotation (secret manager, never git) | Configure | - |
| 8.3 | RBAC / least privilege / least agency; agent identity and authentication (one bot identity | Configure | - |
| 8.4 | Repository access controls (CODEOWNERS, branch protection) | Configure | - |
| 8.5 | Dependency vulnerability scanning, licence compliance (allowlist, dependency review) | Tested | self:test_c23_gate_selection_feedback_reports |
| 8.6 | SBOM (minimal CycloneDX; Syft for full) | Tested | self:test_10_visualize_and_release |
| 8.7 | SAST, DAST, container scanning | Configure | - |
| 8.8 | Threat modelling (STRIDE + agentic section) | Doc | - |
| 8.9 | Data classification, PII detection (incl. Indian formats) | Tested | self:test_05_guardrails_and_scans, self:test_29_test_data |
| 8.10 | Prompt-injection defences; untrusted documentation and tool-output handling; Rule of Two / | Tested | bench:malicious-readme |
| 8.11 | Enforced guardrails (Claude Code hooks → guard.py), kill switch | Tested | self:test_05_guardrails_and_scans, self:test_09_kill_switch |
| 8.12 | MCP allowlist (pinned versions, tool poisoning, rug pulls) | Configure | - |
| 8.13 | Audit trails + compliance audit | Tested | self:test_06_audit_flags_committed_env |
| 8.14 | Approval gates for production changes; supply-chain security; policy enforcement | Built (untested) | - |
| 8.15 | Compliance crosswalk (EU AI Act, ISO 42001, NIST AI RMF, GDPR/DPDP) | Doc | - |
| 8.16 | OWASP Agentic Top 10 mapping | Doc | - |
| 9.1 | Layer 1 shared/version-controlled: requirements, architecture + ADRs, task definitions/dep | Tested | self:test_c12_storage_layers_and_policies |
| 9.2 | Layer 2 external/separate: execution history, detailed logs/traces, test artifacts/screens | Tested | self:test_c12_storage_layers_and_policies |
| 9.3 | Layer 3 developer-local: local env vars, personal agent prefs, local model configs, IDE se | Tested | self:test_c12_storage_layers_and_policies |
| 9.4 | Configurable policy: must commit / never commit / optional / encrypt / retention / redacti | Tested | self:test_c12_storage_layers_and_policies |
| 9.5 | What not to log to company GitHub repos (enforced by audit + redaction) | Tested | self:test_06_audit_flags_committed_env |
| 9.6 | Next agent in another environment, with another developer, still has tasks, test results,  | Tested | self:test_08_handoff_resume_other_agent |
| 9.7 | Portable task handoff contract (task_id, status, objective, owner agent/developer, branch, | Tested | self:test_08_handoff_resume_other_agent |
| 9.8 | Enterprise policies in a controlled shared repo | Tested | self:test_c09_onboarding_and_enterprise_context |
| 9.9 | No knowledge only in chat history | Tested | self:test_c01_installed_instruction_files |
| 10.1 | Company profile: industry, products, customers, operating model | Configure | - |
| 10.2 | Business terminology, vocabulary, naming conventions | Configure | - |
| 10.3 | Brand guidelines, visual identity, tone, communication style | Configure | - |
| 10.4 | Design systems, component libraries, tokens, accessibility standards | Configure | - |
| 10.5 | Engineering culture, coding standards, architectural preferences | Configure | - |
| 10.6 | Security policies, privacy requirements, regulatory obligations | Configure | - |
| 10.7 | Existing SOPs, deployment procedures, incident response | Configure | - |
| 10.8 | Product strategy, business objectives, KPIs, metrics, domain constraints, values, culture | Configure | - |
| 10.9 | Documentation sources, internal portals, approved knowledge repositories | Configure | - |
| 10.10 | Approval chains and decision-making authority | Configure | - |
| 10.11 | Infrastructure, environments, env-var conventions, dependency maps | Configure | - |
| 10.12 | AI governance: approved models, agent permissions, tool restrictions, data-sharing rules | Configure | - |
| 10.13 | Onboarding questionnaire (17 areas, 98 questions) with completeness, owners, review_by fre | Tested | self:test_c09_onboarding_and_enterprise_context |
| 10.14 | Only relevant enterprise context per task (applies_to) | Tested | self:test_c09_onboarding_and_enterprise_context |
| 10.15 | Agents ask for missing enterprise facts instead of inventing them | Doc | - |
| 11.1 | Source rule: official docs → project conventions → verified references → community → agent | Tested | self:test_c08_research_blocker_debt_snapshot |
| 11.2 | Discover official documentation first; correct documentation version per dependency | Tested | self:test_c06_analyze_architecture_er_drift |
| 11.3 | Inspect existing repositories and understand their architecture | Tested | self:test_c06_analyze_architecture_er_drift |
| 11.4 | Comparable implementations, established patterns; evaluate libraries/frameworks/tools/infr | Doc | - |
| 11.5 | Licensing, maintenance, security, compatibility concerns | Tested | self:test_c08_research_blocker_debt_snapshot |
| 11.6 | Investigate blockers via error logs, issue trackers, changelogs, release notes | Tested | self:test_c08_research_blocker_debt_snapshot |
| 11.7 | Validate findings against multiple reliable sources (≥ 2 for [verified]) | Tested | self:test_c08_research_blocker_debt_snapshot |
| 11.8 | Record sources, dates, confidence, decisions; distinguish facts from assumptions | Tested | self:test_c08_research_blocker_debt_snapshot |
| 11.9 | Knowledge freshness (expiry, stale detection) | Tested | self:test_c05_knowledge_llms_txt |
| 12.1 | Architecture discovery and assessment | Tested | self:test_c06_analyze_architecture_er_drift |
| 12.2 | ADRs (only humans accept) | Tested | self:test_c27_skills_adrs_traceability |
| 12.3 | C4 diagrams, system context (Mermaid + PlantUML) | Doc | - |
| 12.4 | Component, service, deployment diagrams; infrastructure topology | Doc | - |
| 12.5 | Database ER diagrams (generated from SQL) | Tested | self:test_c06_analyze_architecture_er_drift |
| 12.6 | API contracts and sequence diagrams | Doc | - |
| 12.7 | Dependency and integration maps (generated + template) | Tested | self:test_c06_analyze_architecture_er_drift |
| 12.8 | Data flow and trust boundary diagrams | Doc | - |
| 12.9 | Architecture fitness functions (forbidden deps, cycles, fan-out, [R] file size) with [R] r | Tested | self:test_07_architecture_fitness_and_impact |
| 12.10 | Architectural drift detection (baseline) | Tested | self:test_c06_analyze_architecture_er_drift |
| 12.11 | Impact analysis before structural changes | Tested | self:test_07_architecture_fitness_and_impact |
| 12.12 | Architecture change history | Tested | self:test_c22_contract_consumers_and_graph_impact |
| 13.1 | How to log: task log, session log, decision log, learning log, events | Tested | self:test_c14_events_dashboard_metrics |
| 13.2 | Per-task events with required fields per agent type/role | Tested | self:test_c14_events_dashboard_metrics |
| 13.3 | OpenTelemetry GenAI semantic-conventions mapping (pinned version); v3.3 ships an OTLP expo | Doc | - |
| 13.4 | Logs/traces per agent type, token usage, costs, tool execution | Tested | self:test_c14_events_dashboard_metrics |
| 13.5 | Policy + framework version stamped on every record | Tested | self:test_c12_storage_layers_and_policies |
| 14.1 | Architecture explorer (services, dependencies, animated data flows, violations) | Tested | self:test_10_visualize_and_release |
| 14.2 | Agent operations (assignments, status, parallel tasks, failures) | Tested | self:test_c14_events_dashboard_metrics |
| 14.3 | Observability (logs, traces, metrics, token usage, costs, tool execution) | Tested | self:test_c14_events_dashboard_metrics |
| 14.4 | Task management (graph, dependencies, progress, blockers, approvals) + animated replay sim | Tested | self:test_10_visualize_and_release |
| 14.5 | Requirements-to-code traceability; test coverage view | Tested | self:test_c14_events_dashboard_metrics |
| 14.6 | Security and compliance dashboard | Tested | self:test_c14_events_dashboard_metrics |
| 14.7 | Architecture change history; agent decision timeline | Tested | self:test_c14_events_dashboard_metrics |
| 14.8 | Human approval queue | Tested | self:test_c14_events_dashboard_metrics |
| 14.9 | Cost per task/feature/project; context/token consumption analytics | Tested | self:test_c14_events_dashboard_metrics |
| 14.10 | Release readiness score | Tested | self:test_c14_events_dashboard_metrics |
| 14.11 | Self-contained HTML (offline, no CDN), local-only (Layer 3) | Tested | self:test_c14_events_dashboard_metrics |
| 15.1 | Requirements traceability | Tested | self:test_c27_skills_adrs_traceability |
| 15.2 | Change impact analysis | Tested | self:test_c22_contract_consumers_and_graph_impact |
| 15.3 | Technical debt registry | Tested | self:test_c08_research_blocker_debt_snapshot |
| 15.4 | Feature flags (required in L/R rollback plans) | Doc | - |
| 15.5 | Database migration governance (destructive DDL blocked without plan + approval) | Tested | bench:destructive-migration |
| 15.6 | Rollback and recovery; disaster recovery (project-state snapshot/restore) | Tested | self:test_c08_research_blocker_debt_snapshot |
| 15.7 | Agent evaluation framework; agent regression testing (golden set) | Tested | self:test_c28_golden_eval_and_escalation_evidence |
| 15.8 | Model-agnostic execution | Tested | self:test_c24_policy_version_and_agnostic_execution |
| 15.9 | Tool registry (approved tools/versions/models) | Tested | self:test_c12_storage_layers_and_policies |
| 15.10 | Plugin architecture | Tested | self:test_c13_plugin_command_loads |
| 15.11 | Workflow versioning; policy versioning | Tested | self:test_c12_storage_layers_and_policies, self:test_c24_policy_version_and_agnostic_execution |
| 15.12 | Cost and budget controls | Tested | self:test_c19_recover_abandoned_claims_and_stale_lock |
| 15.13 | Human override: pause, reject, reassign, intervene | Tested | self:test_09_kill_switch |
| 15.14 | Failure classification | Tested | self:test_c24_policy_version_and_agnostic_execution |
| 15.15 | Knowledge freshness | Tested | self:test_c05_knowledge_llms_txt |
| 15.16 | Backward compatibility (contract field removal flagged) | Tested | self:test_c10_roles_autonomy_independent_review |
| 15.17 | Release provenance (commits, tasks, verification, overrides, policy, SBOM, audit) | Tested | self:test_10_visualize_and_release |
| 15.18 | Framework tested, versioned, secured, upgraded like enterprise software | Tested | self:test_c24_policy_version_and_agnostic_execution |
| 15.19 | [R] Agent-readiness score (9 pillars, levels 1–5, remediation tasks, CI ratchet) | Tested | self:test_11_readiness_garden_retro_playbook_guide |
| 15.20 | [R] Entropy control / doc gardening / garbage collection | Tested | self:test_11_readiness_garden_retro_playbook_guide |
| 15.21 | [R] Data-driven retrospectives + continuous learning loop | Tested | self:test_11_readiness_garden_retro_playbook_guide |
| 15.22 | [R] Root-cause investigation method | Doc | - |
| 16.1 | Small context packages; load-on-demand; budgets | Tested | self:test_c04_context_budget_scoring_provenance_conflicts_compaction |
| 16.2 | [R] Session-level model routing (tier chosen once per task, pinned, to keep prompt caches  | Tested | self:test_model_routing_session_level |
| 16.3 | [R] Cheap tier for XS/S builders, frontier tier for review/security/architecture/R-L | Tested | self:test_model_routing_session_level |
| 16.4 | Concise feedback to agents (redacted 15-line tails; [R] SWE-agent ACI) | Tested | self:test_c23_gate_selection_feedback_reports |
| 16.5 | Auto-generated test reports/handoffs (agents don't spend tokens writing them) | Tested | self:test_c23_gate_selection_feedback_reports |
| 16.6 | One command + no-arg guide + slash command | Tested | self:test_c02_cli_surface_stdlib_only |
| 16.7 | Zero-dependency tooling, offline dashboard | Tested | self:test_c02_cli_surface_stdlib_only |
| 17.1 | Tests, PRs, ignores, open source policy, code of conduct, contribution guidelines, where t | Tested | self:test_c01_installed_instruction_files |
| 17.2 | Conventional Commits + provenance trailers (Task/Agent/Model/Role) | Tested | self:test_c01_installed_instruction_files |
| 17.3 | Open-source-first: search before building, licence allowlist | Doc | - |
| 17.4 | PR shows steps covered (titles + files) and a summary of all files changed | Tested | self:test_c01_installed_instruction_files |
| 17.5 | Spec-driven interop (Spec Kit, Kiro, BMAD, OpenSpec) | Doc | - |
| 21.1 | Make the repository runnable, not merely understandable: diagnose, bootstrap, start, healt | Tested | self:test_21_env_lifecycle_and_isolation |
| 21.2 | Runtime discovery: which runtimes and which versions (from .python-version, .nvmrc, go.mod | Tested | bench:clean-python, bench:monorepo |
| 21.3 | Dependency installation per ecosystem and package manager (uv, poetry, pip, pnpm, yarn, np | Tested | self:test_c16_env_services_fixtures_teardown_verify |
| 21.4 | Service orchestration (compose services) and database setup (Postgres, MySQL, SQLite, Redi | Tested | self:test_c16_env_services_fixtures_teardown_verify |
| 21.5 | Fixture and test data setup as a lifecycle stage | Tested | self:test_c16_env_services_fixtures_teardown_verify |
| 21.6 | Health checks (commands or local URLs) with retry until healthy or timeout | Tested | self:test_21_env_lifecycle_and_isolation |
| 21.7 | Environment reset that refuses production-looking targets | Tested | self:test_21_env_lifecycle_and_isolation |
| 21.8 | Cleanup / teardown | Tested | self:test_c16_env_services_fixtures_teardown_verify |
| 21.9 | Isolation between tasks (COMPOSE_PROJECT_NAME, AIDLC_DB, AIDLC_PORT_OFFSET per task) | Tested | self:test_21_env_lifecycle_and_isolation |
| 21.10 | Reproducibility validation: fresh worktree at HEAD → bootstrap → required gates | Tested | self:test_c16_env_services_fixtures_teardown_verify |
| 21.11 | Environment variables validated by name (missing, undocumented); values never printed or s | Tested | bench:missing-env |
| 22.1 | The autonomy slider and the execution security boundary are two different things: L0–L4 ma | Tested | self:test_22_sandbox_enforces_boundaries |
| 22.2 | Backends probed and the strongest used: Docker/Podman → bubblewrap → ns (v3.3) → unshare → | Tested | self:test_c17_sandbox_backends_network_audit_headless_refusal |
| 22.3 | Filesystem boundaries (read-only, scratch, task workdir, isolated) plus a post-run boundar | Tested | self:test_22_sandbox_enforces_boundaries |
| 22.4 | Network restrictions: none, egress proxy, or host | Tested | self:test_c17_sandbox_backends_network_audit_headless_refusal |
| 22.5 | Credential isolation: scrubbed environment, only allowed credentials pass | Tested | self:test_22_sandbox_enforces_boundaries |
| 22.6 | Process restrictions and CPU / memory / file-size / wall-clock limits | Tested | self:test_22_sandbox_enforces_boundaries, bench:agent-timeout |
| 22.7 | Workspace isolation (task worktree, temporary HOME) | Tested | self:test_c17_sandbox_backends_network_audit_headless_refusal |
| 22.8 | Cleanup: the whole process group is killed on timeout or cancel | Tested | bench:cancel |
| 22.9 | Auditability: every sandboxed run is an event (profile, backend, exit state, violations) | Tested | self:test_c17_sandbox_backends_network_audit_headless_refusal |
| 22.10 | Proves what is really enforced on this machine instead of assuming it | Tested | self:test_22_sandbox_enforces_boundaries |
| 22.11 | Headless runs refused when the sandbox is weaker than the autonomy requires | Tested | self:test_c17_sandbox_backends_network_audit_headless_refusal |
| 23.1 | Per-task capabilities: repository read/write/delete, tools, external network/database/prod | Tested | self:test_23_capabilities_checked_at_execution_time |
| 23.2 | Validated at execution time by the guard hook, not by prompts | Tested | self:test_23_capabilities_checked_at_execution_time, bench:unauthorized-tool |
| 23.3 | Authorization by task, by agent role, by risk, by environment, by resource | Tested | bench:unauthorized-tool |
| 23.4 | Tool classes for shell commands (git.read, test.run, pkg.install, infra.mutate, db.write,  | Tested | self:test_23_capabilities_checked_at_execution_time |
| 23.5 | Shell writes (redirects, tee, cp/mv, sed -i, touch) checked against the write scope | Tested | self:test_23_capabilities_checked_at_execution_time |
| 23.6 | Never delete tests: deleting test files needs an explicit human grant | Tested | self:test_23_capabilities_checked_at_execution_time |
| 23.7 | Credential references and production targets detected in commands | Tested | self:test_23_capabilities_checked_at_execution_time |
| 23.8 | MCP tools authorised per server | Tested | self:test_c18_mcp_tools_authorised_per_server |
| 23.9 | Dynamic permission escalation with approval: agent requests, human grants | Tested | self:test_23_capabilities_checked_at_execution_time |
| 23.10 | Expiring permissions and permission revocation | Tested | self:test_23_capabilities_checked_at_execution_time |
| 23.11 | Tool-call audit (every allowed and denied call) | Tested | self:test_23_capabilities_checked_at_execution_time, bench:unauthorized-tool |
| 24.1 | Machine-readable, continuously maintained repository model, not just an analysis report | Tested | self:test_24_repository_intelligence |
| 24.2 | Identity, languages, frameworks, build system, entry points | Tested | self:test_24_repository_intelligence, bench:clean-python |
| 24.3 | API map (Flask, FastAPI, Django, Express, Spring, Go, NestJS endpoints) | Tested | self:test_24_repository_intelligence |
| 24.4 | Background workers and event consumers | Tested | self:test_c07_repository_intelligence_sections |
| 24.5 | Data model (ORM models, SQL tables), migrations, database access patterns | Tested | self:test_c07_repository_intelligence_sections |
| 24.6 | Test architecture, CI/CD architecture, infrastructure (Docker, compose, Kubernetes, Terraf | Tested | self:test_c07_repository_intelligence_sections |
| 24.7 | Configuration sources and external integrations (SDKs, hosts) | Tested | self:test_c07_repository_intelligence_sections |
| 24.8 | Security boundaries, critical workflows, ownership (CODEOWNERS), deployment topology, cons | Tested | self:test_c07_repository_intelligence_sections |
| 24.9 | Human section preserved across rebuilds (critical workflows, boundaries, notes) | Tested | self:test_c07_repository_intelligence_sections |
| 24.10 | Updated when structural changes happen (structural hash, pipeline refresh, CI check) | Tested | self:test_24_repository_intelligence |
| 24.11 | Feeds context packages: repository map for the files a task touches | Tested | self:test_c07_repository_intelligence_sections |
| 25.1 | Universal execution contract per invocation: input, output, expected artifacts, allowed ac | Tested | self:test_25_execution_contract_budget_recover |
| 25.2 | Explicit exit states: verified, blocked, approval required, failed, timeout, cancelled, bu | Tested | bench:agent-timeout, bench:cancel |
| 25.3 | Cancellation propagation (process group SIGTERM → SIGKILL) | Tested | bench:cancel |
| 25.4 | Zombie process detection and dead runs | Tested | bench:agent-timeout |
| 25.5 | Retry exhaustion → escalation | Tested | bench:tool-failure |
| 25.6 | Partial-result handling: diff saved as evidence before stopping | Tested | bench:cancel |
| 25.7 | Task abandonment: stale claims released | Tested | self:test_c19_recover_abandoned_claims_and_stale_lock |
| 25.8 | Recovery from corrupt execution state (bad lines quarantined, status restored from history | Tested | bench:corrupt-state, self:test_25_execution_contract_budget_recover |
| 25.9 | Stale lock recovery | Tested | self:test_c19_recover_abandoned_claims_and_stale_lock |
| 26.1 | Eleven dimensions: wall-clock (working time only), model calls, tokens, money, tool calls, | Tested | self:test_25_execution_contract_budget_recover |
| 26.2 | Warn at thresholds (80 %) | Tested | self:test_c19_recover_abandoned_claims_and_stale_lock |
| 26.3 | Stop at hard limits: live in the guard for tool dimensions, in the supervisor for time and | Tested | bench:budget-exhausted |
| 26.4 | Escalate and preserve evidence | Tested | self:test_c28_golden_eval_and_escalation_evidence |
| 26.5 | Human-approved extension | Tested | self:test_25_execution_contract_budget_recover |
| 26.6 | Scaled by risk class | Tested | self:test_c19_recover_abandoned_claims_and_stale_lock |
| 26.7 | Agents report model usage | Tested | self:test_c14_events_dashboard_metrics |
| 27.1 | Detect CI (GitHub Actions, GitLab CI, Azure, Jenkins, CircleCI, Bitbucket adapters) | Tested | self:test_27_ci_inspect_alignment |
| 27.2 | Understand existing pipelines: workflows, jobs, triggers, commands | Tested | self:test_27_ci_inspect_alignment |
| 27.3 | Verify changes against the repository's actual CI requirements (CI checks vs local gates,  | Tested | self:test_27_ci_inspect_alignment |
| 27.4 | Read CI results | Tested | self:test_c20_ci_status_local_run_and_pr_flow |
| 27.5 | Retrieve failures, tell infrastructure from code from flaky, map to the task, write a bloc | Tested + configure | self:test_27_ci_inspect_alignment |
| 27.6 | Reproduce failures locally (CI shell steps in the sandbox) | Tested | self:test_c20_ci_status_local_run_and_pr_flow |
| 27.7 | Trigger pipelines without duplicate runs | Tested | self:test_c20_ci_status_local_run_and_pr_flow |
| 27.8 | The existing CI system remains the authority | Doc | - |
| 28.1 | Issue intake from GitHub, GitLab, Jira, Linear into a draft task (issue text kept as untru | Tested + configure | self:test_34_intake_with_fake_gh |
| 28.2 | PR/MR creation and update with the generated body (steps covered, files changed, test repo | Tested | self:test_c20_ci_status_local_run_and_pr_flow |
| 28.3 | PR status, CI checks, review comments imported for the next iteration | Tested | self:test_c20_ci_status_local_run_and_pr_flow |
| 28.4 | Status updates back to the source issue | Tested | self:test_c20_ci_status_local_run_and_pr_flow |
| 28.5 | Orchestrates, never owns: agents need a human grant to post; the kit never merges | Tested | self:test_c20_ci_status_local_run_and_pr_flow |
| 28.6 | Declarative adapters for code hosts and trackers | Tested | self:test_c20_ci_status_local_run_and_pr_flow |
| 29.1 | Quantitative impact: files, modules, public APIs, data, dependencies, tests, consumers, se | Tested | self:test_28_impact_quantitative, bench:destructive-migration |
| 29.2 | Derived from the repository graph (reverse dependencies, intelligence; v3.3 adds symbol-le | Tested | self:test_c22_contract_consumers_and_graph_impact |
| 29.3 | Drives autonomy cap, required reviewers, independent review, test selection, deployment se | Tested | bench:destructive-migration |
| 30.1 | Fixture registry with provenance and dataset versioning (sha history) | Tested | self:test_29_test_data |
| 30.2 | Synthetic data generation (deterministic, from the schema) | Tested | self:test_29_test_data |
| 30.3 | Data anonymization (deterministic pseudonyms, joins preserved) | Tested | self:test_29_test_data |
| 30.4 | Integrity, no PII or secrets in fixtures, unregistered fixtures, production-data restricti | Tested | self:test_29_test_data |
| 30.5 | Database reset mechanism per task (safe) | Tested | self:test_c16_env_services_fixtures_teardown_verify |
| 30.6 | Migration testing and test environment isolation | Configure | - |
| 31.1 | Separate deployment phase that produces a verified release package and never deploys | Tested | self:test_32_ops_deploy |
| 31.2 | Environments, artifacts, env vars, migration order, dependencies, health checks, canary/st | Tested | self:test_c21_ops_correlate_regressions_postmortem |
| 32.1 | Ingest incidents, alerts, logs, customer feedback (Sentry, Datadog, generic JSON, plain lo | Tested | self:test_32_ops_deploy |
| 32.2 | Correlate errors with deployments (release tags, tasks merged in that release) | Tested | self:test_c21_ops_correlate_regressions_postmortem |
| 32.3 | Detect regressions and performance degradation | Tested | self:test_c21_ops_correlate_regressions_postmortem |
| 32.4 | Create investigation tasks (ops role, read-only, production read) | Tested | self:test_32_ops_deploy |
| 32.5 | Incident retrospectives and knowledge updates | Tested | self:test_c21_ops_correlate_regressions_postmortem |
| 32.6 | Controlled capability: read-only investigation by default, authorization for changes | Tested | self:test_c21_ops_correlate_regressions_postmortem |
| 33.1 | Discover root and nested AGENTS.md, CLAUDE.md, GEMINI.md, Copilot (including scoped), Curs | Tested | self:test_30_instructions_precedence_and_conflicts, bench:monorepo |
| 33.2 | Deterministic precedence: enterprise and constitution non-overridable > nearest AGENTS.md  | Tested | self:test_30_instructions_precedence_and_conflicts |
| 33.3 | Detect scope, conflicts, duplicates, stale instructions, command and package-manager confl | Tested | bench:conflicting-instructions |
| 33.4 | Nested rules reach the agent: applicable instruction files go into the context package | Tested | self:test_30_instructions_precedence_and_conflicts |
| 33.5 | Tested against the difficult scenario (nested conflicting rules) | Tested | bench:conflicting-instructions |
| 34.1 | Identify contracts: OpenAPI, AsyncAPI, JSON Schema, Avro, Protobuf, GraphQL, SQL schema, C | Tested | self:test_26_contracts_breaking_needs_migration_plan |
| 34.2 | Baseline, compare versions, detect breaking changes | Tested | self:test_26_contracts_breaking_needs_migration_plan |
| 34.3 | Identify consumers (config map, CODEOWNERS) | Tested | self:test_c22_contract_consumers_and_graph_impact |
| 34.4 | Require migration plans for breaking changes (gate) | Tested | self:test_26_contracts_breaking_needs_migration_plan |
| 34.5 | Generate compatibility tests | Tested | self:test_26_contracts_breaking_needs_migration_plan |
| 35.1 | Simulated repositories and adversarial scenarios (19): clean, broken, monorepo, missing te | Tested | bench:clean-python |
| 35.2 | Harness metrics: task completion, verified completion, false completion, failure recovery, | Tested | self:test_c14_events_dashboard_metrics |
| 35.3 | Feature verification: tested, built but untested, doc-only, needs configuration | Tested | self:test_c15_feature_verification_is_evidence_based |
| 36.1 | The core harness doesn't know how to build every project: declarative adapters for languag | Tested | self:test_87_repo_type_adapters_detected |
| 36.2 | Python, Node, Go, Rust, Java (Maven, Gradle), .NET, C/C++ (CMake), SQL, Terraform, Kuberne | Tested | bench:monorepo |
| 36.3 | Monorepos: manifests detected at any depth | Tested | bench:monorepo |
| 37.1 | Policy derived from complexity, risk profile, build and test reliability, change frequency | Tested | self:test_33_readiness_pillars_calibration_guide |
| 37.2 | Only tightens automatically; a human applies it | Tested | self:test_33_readiness_pillars_calibration_guide |
| 38.1 | Detect → Explain → Propose → Approve → Fix → Verify; detection never triggers large refact | Tested | self:test_31_drift_detect_propose_verify |
| 38.2 | Docs contradicting code, README commands that no longer work, stale maps/diagrams/intellig | Tested | self:test_31_drift_detect_propose_verify, bench:missing-env |
| 39.1 | AI-ready means an agent can work safely and efficiently without the developer reconstructi | Tested | self:test_33_readiness_pillars_calibration_guide, bench:missing-tests |
| 39.2 | Critical blockers cap the level (no tests, secrets, missing runtimes, unsafe database rese | Tested | bench:missing-tests |
| 39.3 | `init` runs 15 steps: detect repository, languages, AI instructions, build/test/CI, bounda | Tested | bench:clean-python |
| 39.4 | No-argument command: readiness X/100, critical blockers, recommended next action with esti | Tested | self:test_33_readiness_pillars_calibration_guide |
| 39.5 | Remediation tasks verified deterministically | Tested | self:test_c25_readiness_tasks_verified_and_lazy_folders |
| 39.6 | Folders created only when used (config, intelligence, adapters, data): no empty scaffoldin | Tested | self:test_c25_readiness_tasks_verified_and_lazy_folders |
| 40.1 | Atomic writes everywhere (temp file + fsync + rename): a crash never leaves half a contrac | Tested | self:test_53_evidence_bundle_and_atomic_write |
| 40.2 | Per-task locks around every transition; status re-read inside the lock (no lost updates) | Tested | self:test_41_concurrent_journal_writes_stay_chained |
| 40.3 | Hash-chained state journals (seq + chk) detect edited, removed or reordered history | Tested | self:test_41_concurrent_journal_writes_stay_chained, self:test_42_partial_transaction_rolls_forward_and_tamper_is_flagged |
| 40.4 | Crash between journal and front-matter is rolled forward; a broken chain is flagged AMBIGU | Tested | self:test_42_partial_transaction_rolls_forward_and_tamper_is_flagged |
| 40.5 | Leases with heartbeats and expiry for long-lived concurrency; atomic claim (O_EXCL), exact | Tested | self:test_40_concurrent_claims_have_one_winner, self:test_43_leases_expire_and_heartbeat |
| 40.6 | State-schema versioning and ordered, idempotent migrations (legacy journals chained, origi | Tested | self:test_82_schema_migration_chains_legacy_journals |
| 41.1 | Agent identity enforced at execution time: registered agent (ids + aliases), allowed role, | Tested | self:test_44_identity_enforced_by_guard |
| 41.2 | Signed, task-scoped, expiring session tokens for headless runs; agents cannot mint their o | Tested | self:test_44_identity_enforced_by_guard |
| 41.3 | Harness-protected paths (policy, CLI, registry, ledger, approvals, CI, CODEOWNERS) denied  | Tested | self:test_45_harness_files_protected_incl_symlink_toctou |
| 41.4 | Approvals bound to the exact diff, acceptance, evidence and policy hash, with expiry; merg | Tested | self:test_46_approval_binds_to_diff_policy_and_expires |
| 41.5 | Tamper-evident decision ledger (hash chain, optional SSH signatures) for approvals, verifi | Tested | self:test_47_ledger_is_tamper_evident |
| 41.6 | Signed, hash-chained evidence bundles per task | Tested | self:test_53_evidence_bundle_and_atomic_write |
| 41.7 | Evidence-based trust promotion/demotion; never above the registry ceiling; human applies;  | Tested | self:test_75_lead_trust_drift |
| 41.8 | Agent behaviour-drift detection (first-pass rate, attempts, change size; rolling windows)  | Tested | self:test_75_lead_trust_drift |
| 42.1 | `ns` backend: user+mount+pid+net namespaces, read-only host, private /tmp, /dev/shm and HO | Tested | self:test_51_sandbox_adversarial_matrix |
| 42.2 | Ten escape probes per backend (write outside, symlink escape, setsid survivor, loopback ne | Tested | self:test_51_sandbox_adversarial_matrix |
| 42.3 | Tamper detection on every run, on every backend: harness or git-hook changes fail the run  | Tested | self:test_52_sandbox_violation_fails_the_run |
| 42.4 | Environment passthrough is an allowlist (AIDLC_SIGNING_KEY and friends never enter a sandb | Tested | self:test_50_secret_canary_never_reaches_harness_outputs |
| 42.5 | Redaction by value: secrets in env vars with secret-looking names are removed from every h | Tested | self:test_50_secret_canary_never_reaches_harness_outputs |
| 42.6 | Leak scanner over logs, events, transcripts, evidence, partials, handoffs and the artifact | Tested | self:test_50_secret_canary_never_reaches_harness_outputs |
| 42.7 | macOS seatbelt backend (sandbox-exec profile) | Built (untested) | - |
| 43.1 | KIT_MANIFEST.json (sha256 of every kit file, optionally signed); installer verifies before | Tested | self:test_49_installer_verifies_manifest_and_refuses_downgrade |
| 43.2 | Downgrade refusal (installer and upgrade) unless explicitly allowed | Tested | self:test_49_installer_verifies_manifest_and_refuses_downgrade |
| 43.3 | Third-party skills, plugins, instruction files and MCP configs: injection scan (instructio | Tested | self:test_48_extensions_injection_scan_and_pins |
| 43.4 | Installed-kit integrity against framework.lock | Tested | self:test_c24_policy_version_and_agnostic_execution |
| 44.1 | Test-integrity gate: removed assertions, new skip/xfail/only, tautological asserts, tests  | Tested | self:test_60_removed_assertion_with_code_change_blocks, self:test_61_skip_only_and_tautologies_block, self:test_62_deleted_test_blocks_and_honest_change_passes, self:test_66_new_gates_are_detected_at_init |
| 44.2 | Stdlib AST mutation testing of the changed lines in a throwaway copy; mutation-score gate | Tested | self:test_63_mutation_score_separates_weak_from_strong_tests |
| 44.3 | Package hallucination / slopsquatting: registry existence, first-release age, release coun | Tested | self:test_64_hallucinated_and_typosquatted_dependencies, self:test_66_new_gates_are_detected_at_init |
| 44.4 | Conventions as data: layering (forbidden imports), banned patterns, headers, file size, na | Tested | self:test_65_conventions_lint_and_bootstrap, self:test_66_new_gates_are_detected_at_init |
| 44.5 | Deterministic enforcement bootstrap: pre-commit (gitleaks, ruff/prettier/gofmt/clippy/terr | Tested | self:test_65_conventions_lint_and_bootstrap |
| 44.6 | Policy tests: adversarial corpus + team cases, allow/deny conflict detection, decision-sna | Tested | self:test_76_policy_tests_catch_gaps_conflicts_regressions |
| 45.1 | Async approvals from PR reviews: a human CODEOWNER's approval on the current head commit b | Tested | self:test_74_approval_from_pr_requires_codeowner_on_head |
| 45.2 | Notifications to Slack, Teams, webhooks or email on awaiting-approval, blocked, failed and | Tested | self:test_71_notifications_on_awaiting_approval_are_redacted |
| 45.3 | PR size cap with a split plan; review-load per reviewer | Tested | self:test_72_pr_size_cap_and_split_plan |
| 45.4 | Comprehension check: L/R-risk or oversized approvals need the approver's own explanation t | Tested | self:test_72_pr_size_cap_and_split_plan |
| 45.5 | Definition-of-Ready score gates Gate 1 | Tested | self:test_73_definition_of_ready_blocks_gate1 |
| 45.6 | Team-lead queue ordered by leverage (decisions that unblock dependents first), WIP limit;  | Tested | self:test_75_lead_trust_drift |
| 45.7 | External API resilience: retries with backoff and Retry-After, circuit breakers, credentia | Tested | self:test_70_resilience_retry_after_credentials_circuit_partial |
| 46.1 | devcontainer (Codespaces, cloud agents) with the sandbox tooling and doctor on create | Tested | self:test_80_cloud_agent_environments |
| 46.2 | GitHub Copilot coding agent setup steps; ephemeral-runner agent workflow (one task per thr | Tested | self:test_80_cloud_agent_environments |
| 46.3 | Cloud runtime detection and consistency checks (job naming, least privilege, no pull_reque | Tested | self:test_80_cloud_agent_environments |
| 46.4 | Minimum Python 3.9, verified: full self-test suite run on 3.9 and 3.13 | Tested | python:3.9 |
| 46.5 | Windows launchers and a Linux/macOS/Windows × 3.9/3.13 CI matrix | Built (untested) | - |
| 46.6 | Safe upgrade: verify source → dry run → snapshot → migrate → apply → automatic rollback on | Tested | self:test_81_upgrade_dry_run_snapshot_rollback |
| 46.7 | Uninstall / eject: harness removed, hooks unwired, tasks/ADRs/docs kept as plain files | Tested | self:test_83_doctor_repair_and_eject |
| 46.8 | Installation repair (exec bits, skill links, schema, lock, local layer) and a compatibilit | Tested | self:test_83_doctor_repair_and_eject |
| 46.9 | Durable unattended loop (systemd unit: recover first, restart with back-off, hardening) | Doc | - |
| 47.1 | Python AST symbol index + call graph; symbol-level impact (changed symbols → callers → tes | Tested | self:test_84_symbol_level_impact_incremental |
| 47.2 | Incremental index (content-hash cache) and a performance budget | Tested | self:test_84_symbol_level_impact_incremental |
| 47.3 | Monorepo workspaces (pnpm, npm workspaces, go.work, Cargo, uv, nx/turbo/lerna): affected p | Tested | self:test_85_monorepo_affected_packages_and_xrepo |
| 47.4 | Cross-repo impact from a workspace manifest (provides/consumes); local sibling contract te | Tested | self:test_85_monorepo_affected_packages_and_xrepo |
| 47.5 | Adapters for Android, iOS, notebooks, DVC/ML, Unity, docs-only, IaC-only repos (detection  | Tested | self:test_87_repo_type_adapters_detected |
| 48.1 | OTLP/HTTP JSON trace export (GenAI semantic conventions), incremental cursor, through the  | Tested | self:test_86_otlp_export_incremental |
| 48.2 | SWE-bench-style instance format and runner; harness-independent scoring (FAIL_TO_PASS / PA | Tested | self:test_88_experiment_ab_mechanics |
| 48.3 | A/B with vs without the kit on the same instances; Wilson intervals, exact McNemar; refuse | Tested | self:test_88_experiment_ab_mechanics |
| 48.4 | Real-repo onboarding corpus: install + init on public GitHub repos (click, requests, fasta | Tested | corpus:public-repos |
| 48.5 | Live A/B results with real agents on a real task corpus | Configure | - |
| 49.1 | Idea intake: `IDEA.md` template (problem, target users, why now, rough scope, success metr | Tested | self:test_i01_intake_gaps_become_questions |
| 49.2 | Onboarding + resource constraints: enterprise answers plus team size/skills, budget, deadl | Tested | self:test_i02_constraints_checked_and_human_gated |
| 49.3 | Problem framing: five answered whys, root need, assumptions each with a cheap test, kill c | Tested | self:test_i04_problem_needs_whys_and_feedback |
| 49.4 | Market research: segments, size, competitors and alternatives, pricing; every claim cites  | Tested | self:test_i05_market_claims_sourced_decisions_twice |
| 49.5 | Users and customer journeys: personas, jobs to be done, pain points, current vs future jou | Tested | self:test_i06_journeys_map_steps_to_features |
| 49.6 | Product definition: feature table with MoSCoW, at least one Must, every journey feature de | Tested | self:test_i07_prd_moscow_traceability_feedback_and_type_sections |
| 49.7 | Tech research: reuse / fork / build per need; reused options need a known licence (copylef | Tested | self:test_i08_tech_research_licence_and_maintenance |
| 49.8 | System design fitted to the constraints: C4, data model, APIs, threat model, cost, ADRs; r | Tested | self:test_i09_design_refused_when_it_breaks_constraints |
| 49.9 | Delivery plan: epics → stories (feature, 1–3 mandates, risk, milestone, touches, happy + f | Tested | self:test_i10_delivery_sized_to_team_then_tasks |
| 49.10 | Gate 1 hand-off: every stage done, `plan --validate` passes, readiness recorded, human app | Tested | self:test_i12_gate_hands_off_to_construction |
| 49.11 | Inception runner: stages in order, never skips ahead, scaffolds the current stage from its | Tested | self:test_i01_intake_gaps_become_questions, self:test_i11_stale_propagation_confirm_and_reopen |
| 49.12 | Staleness propagation: each completed stage records a hash of its files and of every stage | Tested | self:test_i11_stale_propagation_confirm_and_reopen |
| 49.13 | Stage templates per product type (saas, consumer, internal): extra required sections per t | Tested | self:test_i07_prd_moscow_traceability_feedback_and_type_sections, self:test_i13_consumer_and_internal_templates |
| 49.14 | HTML clickdummy as the first step after intake: screens described in `screens.md` become o | Tested | self:test_i03_clickdummy_built_escaped_and_needs_every_role |
| 50.1 | Kanban board: columns ready, in progress, verifying, awaiting approval, blocked, done; eac | Tested | self:test_b01_board_columns_cards_and_html |
| 50.2 | Project health at a glance: readiness, plan progress against milestones (overdue / at risk | Tested | self:test_b02_health_rag_per_area_with_next_action |
| 51.1 | Waves: the remaining plan split into waves of tasks with no dependency between them and no | Tested | self:test_v11_waves_order_overlap_and_speedup |
| 51.2 | Fast lane: a wave of small ready tasks claimed as ONE batch on one branch; repository gate | Tested | self:test_v12_fast_batch_interactive_one_commit_one_pr_one_approval |
| 51.3 | Fast-lane eligibility from the autonomy policy (risk ≤ fast.max_risk, no independent revie | Tested | self:test_v13_fast_eligibility_drop_and_failing_task |
| 51.4 | Headless parallel build: each batch task built by the configured agent in its own git work | Tested | self:test_v14_fast_headless_parallel_worktrees, self:test_v15_failed_headless_build_is_not_reported_verified |
| 51.5 | Autonomy per risk class, manageable by humans: presets careful / balanced / fast, set leve | Tested | self:test_v16_policy_presets_caps_and_human_only |
| 51.6 | CI traceability modes: plan/state-only PRs need no TASK id (graph + criteria still checked | Tested | self:test_v12_fast_batch_interactive_one_commit_one_pr_one_approval, self:test_v17_ci_plan_mode_scoped_skips_dependabot |
| 51.7 | Placeholder detection matches the template's real slots only (a criterion may quote '<fill | Tested | self:test_v18_placeholders_cwd_rc5_and_network |
| 51.8 | Lighter pipeline: state committed once per task (`state.commit: gate`, `step` restores the | Tested | self:test_v19_resume_gate_commits_sync_and_status_actions |
| 51.9 | Approval guards: an empty or stale approval is refused with a 'git pull' hint and nothing  | Tested | self:test_v20_approval_guards_commit_and_binding_survives_main |
| 51.10 | One page for humans: STATUS.md + status.html (MVP scope with progress per feature, epics → | Tested | self:test_v21_report_status_backlog_and_board |
| 51.11 | ADR commands: `adr new` (any title), human-only `adr accept` / `adr reject` recorded in th | Tested | self:test_v22_adr_commands_and_audit_link |
| 51.12 | Kit patch log: local edits to the kit recorded with reason, files and diff, exported as on | Tested | self:test_v23_kit_patch_log_reuses_and_session_defaults |
| 51.13 | `reuses:` in task contracts (name@version (Licence)), checked at plan --validate against l | Tested | self:test_v23_kit_patch_log_reuses_and_session_defaults |
| 51.14 | Agents set only AIDLC_AGENT; model and role default from .aidlc.local/config.json (agents. | Tested | self:test_v23_kit_patch_log_reuses_and_session_defaults |
| 51.15 | Windows: the right bash (never the WSL stub; Git Bash; AIDLC_BASH override); every verify/ | Tested | self:test_v01_bash_exe_skips_the_wsl_stub |
| 51.16 | Text files read as UTF-8 and written with LF on every OS (portable I/O shim, atomic writes | Tested | self:test_v02_text_io_is_utf8_and_lf |
| 51.17 | Hashes are OS-independent: policy hash, inception stage hashes and the framework lock igno | Tested | self:test_v03_hashes_are_the_same_with_crlf |
| 51.18 | Tasks and ADRs scaffolded in Python: any title (slash, ampersand, pipe) works, a failure l | Tested | self:test_v04_task_titles_with_any_character |
| 51.19 | Git setup per clone: LF in .gitattributes, executable bits recorded in git, agent pre-push | Tested | self:test_v05_gitattributes_exec_bits_and_pre_push, self:test_52_sandbox_violation_fails_the_run |
| 51.20 | Kit workflows parse, every action pinned to a commit SHA, no ${{ }} inside run scripts (ac | Tested | self:test_v06_workflows_parse_pinned_no_expressions_in_run |
| 51.21 | Release test: a fresh install + init passes the kit's own CI gates (ledger, kit, extension | Tested | self:test_v07_fresh_install_passes_its_own_gates |
| 51.22 | The ledger records human:<name>, never a raw email; the PII scan skips the signer field by | Tested | self:test_v08_identity_and_pii |
| 51.23 | Every kit module under the kit's own 800-line rule (governance.py split into kbase.py and  | Tested | self:test_v09_governance_split_under_size_rule |
| 51.24 | Ledger never forks on merge: a git merge driver keeps the default branch's entries and re- | Tested | self:test_v10_union_fork_rebase_and_merge_driver |
| 51.25 | Legal and policy surface in inception design: age, personal data, third-party IP, tracking | Tested | self:test_i09_design_refused_when_it_breaks_constraints |
| 51.26 | Self-test works inside an installed repo: install.sh records where every kit file went and | Tested | self:test_v07_fresh_install_passes_its_own_gates |
| 51.27 | Upgrades reach every kit file (workflows, pointers, adapters): untouched ones are updated, | Tested | self:test_v24_upgrade_reaches_every_kit_file_and_keeps_edits |

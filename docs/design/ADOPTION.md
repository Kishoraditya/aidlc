# What aidlc v4 takes from each of the 60 approaches

**Bottom line:** aidlc keeps what it already does best (approvals bound to evidence, a hash-chained ledger, risk-graded
autonomy, sandbox profiles, context provenance) and adopts the four habits the field converged on: ceremony that
scales with risk, verification before a human looks, batching at review rather than at build, and a fresh,
bounded context per task. No single approach is copied whole; AWS AI-DLC remains the lifecycle skeleton only.

Source of the 60 rows: an internal review and AI-first SDLC benchmark (2026-12-19), which read each source on the
dates it lists. The public, extended version with 100+ entries and sources is [`COMPARISON.md`](../../COMPARISON.md). Columns "aidlc is better at" and "they are better at" are judgements from that
review [reasoning]; the "v4 adopts" column names the code or doc that implements it in this branch [source: this repo].

Legend for the last column: a module in `.aidlc/cli/`, a process doc in `.aidlc/process/`, or "not adopted" with why.

## AI labs, big tech and commercial harnesses

| # | Approach | aidlc is better at | They are better at | v4 adopts (where) |
|---|---|---|---|---|
| 1 | Anthropic Claude Code (agent teams, long-running harness) | human-only approvals bound to the diff; audit ledger | separate evaluator agent; file-owned teammates; progress file per agent | evaluator before Gate 2 (`evaluator.py`); task card as the progress anchor (`card.py`); MCP so teammates ask the tracker (`mcp_server.py`) |
| 2 | OpenAI Codex harness engineering / ExecPlans | approvals and evidence; sandbox profiles | living plans with milestones and decision logs; ~100-line AGENTS.md as a map; agent-to-agent review | steps + dependencies sections in every contract (`templates/task-contract.md`, `planq.py`); agent review panel (`evaluator.py`); slimmer builder brief (`card.py`) |
| 3 | Gemini CLI Conductor | governance, risk tiers | spec.md + plan.md per track; automated review against the plan; revert by task | review lens "scope" checks the diff against the contract (`evaluator.py`); one commit per task in batches (unchanged fast lane) |
| 4 | Google Antigravity | ledger, risk autonomy | plan artifact reviewed before code; screenshots/recordings as evidence | plan lint before Gate 1 (`planq.py`); evidence store already exists (`aidlc evidence add`) — recordings left to adopters |
| 5 | Google Jules | audit, approvals | Planning Critic before coding; CI fixer | fast plan lint-feedback loop = a deterministic planning critic (`fastmode.lint_items`); fix loop with findings (`harness.run_task`) |
| 6 | GitHub Copilot mission control | per-task contracts, verification | plan mode asks questions first; batch similar reviews | questions.md via MCP (`aidlc_question`); batched review per wave (fast lane, `fast.max_mandates`) |
| 7 | Microsoft Azure SRE Agent | dev-side governance | one agent per stage; RBAC on production | role-based adapters per stage (`harness setup --builder/--reviewer/--planner`); prod stays human (unchanged Gate 3) |
| 8 | AWS Kiro | ledger, autonomy, sandbox | requirements → design → tasks approved per phase; DAG waves; property tests from requirements | risk-scaled plan sections and design link for R (`planq.py`); property/integration test warning for M+ (`planq.py`); Kiro import (`specimport.py`) |
| 9 | AWS AI-DLC workflows | evidence binding, ledger, Windows | 11 profiles; poc/bugfix skip stages; learned rules | plan profiles strict/standard/fast (`plan.profile`); playbook split product vs process (`extras.playbook_for`) |
| 10 | Cursor (plan mode, Bugbot) | governance | editable plan files; best-of-N; Bugbot review + autofix | evaluator + fix loop (`evaluator.py`, `harness.py`); best-of-N not adopted (cost; one builder + one reviewer is the default) |
| 11 | Cognition Devin | audit | DeepWiki/Codemaps; coordinator splits into child VMs; self-review | code graph + BM25 retrieval (`retrieval.py`); worktree per task (existing fast `--parallel`) |
| 12 | Factory Droids | ledger | spec mode read-only, then plan; spec approved with an autonomy level; readiness score | fast plan writes drafts only; autonomy already per risk (`autonomy.py`); readiness exists |
| 13 | Amp | approvals | handoff to a fresh goal-scoped thread instead of compaction; Oracle second model | task card as the fresh brief (`card.py`); reviewer of another family, flagged otherwise (`evaluator.py`) |
| 14 | Augment Code | provenance, approvals | semantic index of code/commits/docs served over MCP | hybrid retrieval (`retrieval.py`) + MCP search tool (`aidlc_search`) |
| 15 | Replit Agent 4 | audit | isolated copy per task; many tasks at once; apply/dismiss per task | worktree per task (existing); drop one task from a batch without failing it (existing `fast drop`) |
| 16 | JetBrains Air | — (on par: both record approvals and verification) | many vendors' agents through one protocol (ACP) | adapters for 10 agent CLIs + MCP server (`harness.py`, `mcp_server.py`) |
| 17 | GitLab Duo Agent Platform | governance | issue → MR flows; security analyst agent | review lens "security" (`evaluator.py`); intake from issues exists |
| 18 | Atlassian Rovo Dev | ledger | subtasks in parallel sandboxes from a Jira item; draft PR then self-review | spec import keeps the tracker's structure (`specimport.py`); evaluator = self-review before peers |

## Companies at scale, consultancies and research

| # | Approach | aidlc is better at | They are better at | v4 adopts (where) |
|---|---|---|---|---|
| 19 | Stripe Minions | ledger, approvals | blueprints (fixed steps + agent steps); directory rules; CI capped at 2 rounds | harness = blueprint (`harness.py` DECISIONS); fix rounds capped (default 2) |
| 20 | Spotify Honk | approvals | stop hook on verifiers; LLM judge vetoes ~25% for scope | scope veto (rules) + scope lens (model) (`evaluator.py`) |
| 21 | Uber software factory / uReview | governance | context graph; confidence-filtered review comments; revert rate and cost per merged PR | confidence filter (`review.min_confidence`); outcomes with revert rate and cost (`outcomes.py`) |
| 22 | Airbnb test migration | audit | per-file state machine; each stage's checks pass before the next | already a state machine; plan lint and evaluator as stage checks |
| 23 | Shopify Roast | audit | YAML workflow; replace AI steps by code once understood | decision table: rules first, model only as fallback (`harness decisions`) |
| 24 | Google LLM migrations | audit | weekly output capped to review capacity | review budget per batch (`fast.max_mandates`) and per task (`review.budget_lines`) |
| 25 | Meta Forum | ledger | "bar at verification, not compilation"; PRs carry test plans | targeted verify per criterion (`planq.py`); test plan required from S |
| 26 | Thoughtworks on SDD | governance | warns of spec bloat | criteria count is advice above 2 (not a quota); fast profile relaxes sections (`planq.py`) |
| 27 | McKinsey agentic PDLC | evidence | one testable spec for agent, tests and reviewer; risk-tiered gates | the task card is that spec (`card.py`); risk tiers in planq + autonomy |
| 28 | Accenture | ledger (more concrete) | digital thread requirement → approval | traceability already; spec import keeps source keys (`specimport.py`) |
| 29 | Deloitte AO-DLC | governance | orchestrators assign and merge | harness orchestrates batches (`fastmode.go`) |
| 30 | BCG agentic software factory | — (closest relative) | hidden end-to-end tests; autonomy earned | evaluator never sees hidden tests either — not adopted yet (needs a held-out test store; listed in limits) |
| 31 | EPAM AI/Run | evidence | multi-agent QA | reviewer panel lenses (`evaluator.py`) |
| 32 | Infosys | governance | warns against whole-codebase context | task boundary + guard (`taskbound.py`, `guard.py`) |
| 33 | Capgemini agentic harness | ledger | producer never verifies, verifier never merges; WIP limits | evaluator separate from builder; same-family flag; WIP limit exists (`aidlc lead`) |
| 34 | Google DORA 2025 | governance | small batches, fast rollback | rollback line required in risks (`planq.py`); batches sized (`fast.max_mandates`) |
| 35 | METR uplift update | — | measured speed (task length) | outcomes: lead/build/review time per task (`outcomes.py`) |
| 36 | Kent Beck augmented coding | governance | plan.md of tests; tiny commits; watch for deleted tests | steps section; test-integrity in evaluator (`quality.test_integrity`) |

## Open-source frameworks and practitioners

| # | Approach | aidlc is better at | They are better at | v4 adopts (where) |
|---|---|---|---|---|
| 37 | GitHub Spec Kit | ledger, sandbox, verification | constitution → specify → clarify → plan → tasks; cross-artifact analyze | Spec Kit import (`specimport.py`); plan lint = cross-artifact check (`planq.py`) |
| 38 | BMAD Method | approvals, evidence | Fast Lane for small, Full Depth for big; tickets carry the spec | ceremony by risk + fast profile (`planq.py`, `fastmode.py`); BMAD import |
| 39 | OpenSpec | evidence | change folders with spec deltas; "fluid not rigid" | OpenSpec import; fast profile |
| 40 | Tessl | governance | every capability linked to a test | targeted verify per criterion (`planq.py`) |
| 41 | Taskmaster AI | governance | PRD → tasks with complexity; next/ready over a JSON store and MCP | Taskmaster import; MCP `aidlc_next` (`mcp_server.py`) |
| 42 | Beads / Gas Town | approvals | graph store; atomic claims; Refinery batches merges and bisects failures | MCP over task state; batch verification once with per-task criteria (existing); bisect left as a limit |
| 43 | gstack | ledger | design doc then CEO/design/eng reviews; review panel | reviewer panel lenses (`evaluator.py`) |
| 44 | Superpowers | governance | plans of 2–5 minute steps written for zero context; fresh subagent per task; review per task | steps section required from M (`planq.py`); task card (`card.py`); evaluator per task |
| 45 | Agent OS | ledger | standards discovered from code, injected when relevant | product-only playbook ranking (`extras.playbook_for`) |
| 46 | Ruflo / Claude Flow | verification (theirs is self-reported) | swarms, vector memory | embeddings optional in retrieval; swarms not adopted (unverified claims) |
| 47 | SuperClaude | verification | modes and commands | not adopted (no verification step to learn from) |
| 48 | Ralph loop | governance | fresh context per loop; tests as backpressure | fix loop with findings, fresh brief each round (`harness.py`) |
| 49 | Aider | governance | repo map; architect/editor split | retrieval + code graph (`retrieval.py`); Aider adapter (`harness.py`) |
| 50 | Cline / Roo / Kilo | ledger | subtasks isolated, only a summary returns | handoff + task card; MCP tools for subtasks |
| 51 | OpenHands SDK | governance | delegation with a concurrency limit | OpenHands adapter; `--parallel` limit |
| 52 | mini-SWE-agent | everything around the loop | a ~100-line loop that scores >74% SWE-bench Verified | built-in loop ported from its design (`microagent.py`) + adapter for the real `mini` |
| 53 | GSD | ledger | waves; fresh subagent per task; main context kept small; verify subagent | GSD import; waves (existing); evaluator as the verify subagent |
| 54 | Vibe Kanban / Conductor.build | audit | workspace per task; review one diff at a time | worktree per task (existing); board (existing) |
| 55 | Graphite | governance | stacked small PRs; stack-aware merge queue | one commit per task inside a batch PR (existing); stacking not adopted |
| 56 | CodeRabbit | governance | code graph; 50+ linters feed review | deterministic findings feed the reviewer prompt (`evaluator._prompt`) |
| 57 | Harper Reed | governance | spec.md → prompt_plan.md → todo.md | contract + steps + card |
| 58 | Andrej Karpathy | — | autonomy slider; context window as the lever | autonomy presets (existing); context budget + boundary |
| 59 | Simon Willison | governance | subagents protect main context; author reviews first | task card; evaluator before human |
| 60 | Addy Osmani | governance | second-model review; small commits | reviewer of another family; one commit per task |

## The stitched result, by the review's "Behind" rows

| Dimension (review) | Was | v4 |
|---|---|---|
| Ceremony that scales | fast lane XS/S only; same plan depth for all | plan sections by risk; profiles; batches to M (L in fast); fast on/plan/go |
| Plan depth at Gate 1 | template text passed | plan lint blocks templates; steps for M+; targeted verify |
| Context retrieval | glob + keyword, Python AST | BM25 + multi-language graph + optional embeddings; boundary; guard on reads |
| Throughput and review load | one PR per task outside XS/S | review budget per batch; evaluator per task; one review per wave |
| Independent verification | builder's own tests | rules + model panel; scope veto; fix loop |
| Where state lives | files and commits | unchanged storage, fewer commits (state.commit gate, batches); Temporal decision in process/42 |
| Outcome measurement | empty usage | `outcomes` from existing records |
| Size and learnability | 41 docs | task card + MCP: builders need one page |

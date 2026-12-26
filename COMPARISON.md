# aidlc compared with 109 AI-first development approaches

**Bottom line:** most tools in this list are good *builders* (agents, IDEs, CLIs) or good *point controls* (review bots, guard hooks, sandboxes). aidlc is neither of those alone: it is the governed lifecycle around them. None of the tools we read combines plans that cannot pass Gate 1 as templates, an evaluator that runs before a human reads anything, hold-out tests the builder cannot read, per-task read and write boundaries, human-only approvals bound to the diff and fresh evidence, risk-scaled batching, and the same gates and approvals across ten agent CLIs and any MCP client (the pre-tool guard runs in Claude Code and over MCP), in a stdlib-only kit you copy into a repository. It is weaker on ease of start, reach, polish and proof: it has no public benchmark yet, live provider and adapter runs are untested, and it is one maintainer's project.

How to read this: **They do better** and **aidlc does better** are judgements made from each source on the date given [reasoning, not measurement]. Where a vendor wrote the source, the row says so. Corrections are welcome: open an issue with a source.

- Rows 1 to 60 come from the v4 review (read 19 Dec 2026); the full adoption notes are in [`docs/design/ADOPTION.md`](docs/design/ADOPTION.md).
- Rows 61 to 109 were researched for this file on 19 Dec 2026.


## Where aidlc fits

Most tools in this space do one of four jobs. aidlc does the fourth and works beside the other three.

| Kind of tool | Examples | What it does | How aidlc relates |
|---|---|---|---|
| Spec and planning toolkits | GitHub Spec Kit, OpenSpec, Kiro, BMAD Method, AWS AI-DLC Workflows | Write specs, plans and steering prompts that the agent is asked to follow | aidlc can import their plans; it then checks the plan in code at Gate 1 and holds the agent to it afterwards |
| Coding agents | Claude Code, Codex CLI, Cursor, Copilot coding agent, Devin, Gemini CLI | Write and run the code | aidlc drives them and does not replace them |
| Review bots | CodeRabbit, Qodo, Greptile | Comment on a finished pull request | aidlc's evaluator runs before your review and can block; a bot can still review the PR afterwards |
| Enforced gates | aidlc; in parts, ledgers like Tracekit or Provenrail and policy layers like Agentic Control Plane | Refuse or block a step in code rather than asking the agent to behave | Plan lint at Gate 1, the task boundary, the scope veto, hold-out tests, and approvals bound to the diff |

These are our own readings of each tool's documentation, and tools change quickly. Corrections are welcome as an
issue or a pull request. What aidlc enforces for each agent, and where it can only check afterwards, is in
[Agents, MCP and model providers](docs/guides/agents-mcp-providers.md#what-is-enforced-for-each-agent).

## All approaches

| # | Approach | Kind | They do better | aidlc does better | Source |
|---|---|---|---|---|---|
| 1 | Anthropic Claude Code (agent teams, long-running harness) | Commercial agent or platform | separate evaluator agent; file-owned teammates; progress file per agent | human-only approvals bound to the diff; audit ledger | [link](https://code.claude.com/docs/en/agent-teams) |
| 2 | OpenAI Codex harness engineering / ExecPlans | Commercial agent or platform | living plans with milestones and decision logs; ~100-line AGENTS.md as a map; agent-to-agent review | approvals and evidence; sandbox profiles | [link](https://www.openai.com/index/harness-engineering) |
| 3 | Gemini CLI Conductor | Commercial agent or platform | spec.md + plan.md per track; automated review against the plan; revert by task | governance, risk tiers | [link](https://github.com/gemini-cli-extensions/conductor) |
| 4 | Google Antigravity | Commercial agent or platform | plan artifact reviewed before code; screenshots/recordings as evidence | ledger, risk autonomy | [link](https://developers.googleblog.com/en/build-with-google-antigravity-our-new-agentic-development-platform/) |
| 5 | Google Jules | Commercial agent or platform | Planning Critic before coding; CI fixer | audit, approvals | [link](https://jules.google/docs/changelog) |
| 6 | GitHub Copilot mission control | Commercial agent or platform | plan mode asks questions first; batch similar reviews | per-task contracts, verification | [link](https://github.blog/ai-and-ml/github-copilot/how-to-orchestrate-agents-using-mission-control/) |
| 7 | Microsoft Azure SRE Agent | Commercial agent or platform | one agent per stage; RBAC on production | dev-side governance | [link](https://techcommunity.microsoft.com/blog/AppsonAzureBlog/what%E2%80%99s-new-in-azure-sre-agent-at-microsoft-ignite-2026/4573607) |
| 8 | AWS Kiro | Commercial agent or platform | requirements → design → tasks approved per phase; DAG waves; property tests from requirements | ledger, autonomy, sandbox | [link](https://kiro.dev/docs/specs/) |
| 9 | AWS AI-DLC workflows | Commercial agent or platform | 11 profiles; poc/bugfix skip stages; learned rules | evidence binding, ledger, Windows | [link](https://github.com/awslabs/aidlc-workflows) |
| 10 | Cursor (plan mode, Bugbot) | Commercial agent or platform | editable plan files; best-of-N; Bugbot review + autofix | governance | [link](https://cursor.com/blog/dynamic-planning-agents) |
| 11 | Cognition Devin | Commercial agent or platform | DeepWiki/Codemaps; coordinator splits into child VMs; self-review | audit | [link](https://cognition.com/blog/one-year-of-building-together) |
| 12 | Factory Droids | Commercial agent or platform | spec mode read-only, then plan; spec approved with an autonomy level; readiness score | ledger | [link](https://docs.factory.com/autonomy-and-safety/specification-mode) |
| 13 | Amp | Commercial agent or platform | handoff to a fresh goal-scoped thread instead of compaction; Oracle second model | approvals | [link](https://ampcode.com/news/handoff) |
| 14 | Augment Code | Commercial agent or platform | semantic index of code/commits/docs served over MCP | provenance, approvals | [link](https://www.augmentcode.com/changelog/context-engine-mcp-in-ga) |
| 15 | Replit Agent 4 | Commercial agent or platform | isolated copy per task; many tasks at once; apply/dismiss per task | audit | [link](https://docs.replit.com/core-concepts/agent/task-system) |
| 16 | JetBrains Air | Commercial agent or platform | many vendors' agents through one protocol (ACP) | — (on par: both record approvals and verification) | [link](https://blog.jetbrains.com/blog/2026/09/22/introducing-jetbrains-air/) |
| 17 | GitLab Duo Agent Platform | Commercial agent or platform | issue → MR flows; security analyst agent | governance | [link](https://about.gitlab.com/blog/gitlab-duo-agent-platform-is-generally-available/) |
| 18 | Atlassian Rovo Dev | Commercial agent or platform | subtasks in parallel sandboxes from a Jira item; draft PR then self-review | ledger | [link](https://www.atlassian.com/blog/development/120-prs-two-weeks-rovo-dev-in-jira) |
| 19 | Stripe Minions | Practice, consultancy or research | blueprints (fixed steps + agent steps); directory rules; CI capped at 2 rounds | ledger, approvals | [link](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2) |
| 20 | Spotify Honk | Practice, consultancy or research | stop hook on verifiers; LLM judge vetoes ~25% for scope | approvals | [link](https://engineering.atspotify.com/2025/12/feedback-loops-background-coding-agents-part-3) |
| 21 | Uber software factory / uReview | Practice, consultancy or research | context graph; confidence-filtered review comments; revert rate and cost per merged PR | governance | [link](https://www.uber.com/blog/efficient-software-factory/) |
| 22 | Airbnb test migration | Practice, consultancy or research | per-file state machine; each stage's checks pass before the next | audit | [link](https://airbnb.tech/?p=366) |
| 23 | Shopify Roast | Practice, consultancy or research | YAML workflow; replace AI steps by code once understood | audit | [link](https://shopify.engineering/introducing-roast) |
| 24 | Google LLM migrations | Practice, consultancy or research | weekly output capped to review capacity | audit | [link](https://arxiv.org/abs/2504.09691) |
| 25 | Meta Forum | Practice, consultancy or research | "bar at verification, not compilation"; PRs carry test plans | ledger | [link](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/) |
| 26 | Thoughtworks on SDD | Practice, consultancy or research | warns of spec bloat | governance | [link](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html) |
| 27 | McKinsey agentic PDLC | Practice, consultancy or research | one testable spec for agent, tests and reviewer; risk-tiered gates | evidence | [link](https://www.mckinsey.com/industries/technology-media-and-telecommunications/our-insights/beyond-the-copilot-scaling-the-agentic-product-development-life-cycle) |
| 28 | Accenture | Practice, consultancy or research | digital thread requirement → approval | ledger (more concrete) | [link](https://www.accenture.com/gb-en/services/cloud/application-transformation/genwizard) |
| 29 | Deloitte AO-DLC | Practice, consultancy or research | orchestrators assign and merge | governance | [link](https://www.deloitte.com/us/en/services/consulting/articles/agentic-ai-impact-on-software-engineering.html) |
| 30 | BCG agentic software factory | Practice, consultancy or research | hidden end-to-end tests; autonomy earned | — (closest relative) | [link](https://www.bcgplatinion.com/insights/the-agentic-software-factory) |
| 31 | EPAM AI/Run | Practice, consultancy or research | multi-agent QA | evidence | [link](https://www.epam.com/insights/ai/blogs/the-future-of-sdlc-is-ai-native-development) |
| 32 | Infosys | Practice, consultancy or research | warns against whole-codebase context | governance | [link](https://www.infosys.com/iki/perspectives/agentic-ai-software-development.html) |
| 33 | Capgemini agentic harness | Practice, consultancy or research | producer never verifies, verifier never merges; WIP limits | ledger | [link](https://blog.orbis.capgemini.com/your-first-agentic-harness) |
| 34 | Google DORA 2025 | Practice, consultancy or research | small batches, fast rollback | governance | [link](https://cloud.google.com/blog/products/ai-machine-learning/introducing-doras-inaugural-ai-capabilities-model) |
| 35 | METR uplift update | Practice, consultancy or research | measured speed (task length) | — | [link](https://metr.org/blog/2026-02-24-uplift-update/) |
| 36 | Kent Beck augmented coding | Practice, consultancy or research | plan.md of tests; tiny commits; watch for deleted tests | governance | [link](https://newsletter.kentbeck.com/p/augmented-coding-beyond-the-vibes) |
| 37 | GitHub Spec Kit | Open-source framework or practitioner method | constitution → specify → clarify → plan → tasks; cross-artifact analyze | ledger, sandbox, verification | [link](https://github.github.com/spec-kit/) |
| 38 | BMAD Method | Open-source framework or practitioner method | Fast Lane for small, Full Depth for big; tickets carry the spec | approvals, evidence | [link](https://github.com/bmad-code-org/BMAD-METHOD) |
| 39 | OpenSpec | Open-source framework or practitioner method | change folders with spec deltas; "fluid not rigid" | evidence | [link](https://github.com/Fission-AI/OpenSpec) |
| 40 | Tessl | Open-source framework or practitioner method | every capability linked to a test | governance | [link](https://tessl.io/blog/tessl-launches-spec-driven-framework-and-registry/) |
| 41 | Taskmaster AI | Open-source framework or practitioner method | PRD → tasks with complexity; next/ready over a JSON store and MCP | governance | [link](https://github.com/eyaltoledano/claude-task-master/releases) |
| 42 | Beads / Gas Town | Open-source framework or practitioner method | graph store; atomic claims; Refinery batches merges and bisects failures | approvals | [link](https://github.com/gastownhall/gastown) |
| 43 | gstack | Open-source framework or practitioner method | design doc then CEO/design/eng reviews; review panel | ledger | [link](https://github.com/garrytan/gstack) |
| 44 | Superpowers | Open-source framework or practitioner method | plans of 2–5 minute steps written for zero context; fresh subagent per task; review per task | governance | [link](https://github.com/obra/superpowers) |
| 45 | Agent OS | Open-source framework or practitioner method | standards discovered from code, injected when relevant | ledger | [link](https://buildermethods.com/agent-os) |
| 46 | Ruflo / Claude Flow | Open-source framework or practitioner method | swarms, vector memory | verification (theirs is self-reported) | [link](https://github.com/ruvnet/ruflo) |
| 47 | SuperClaude | Open-source framework or practitioner method | modes and commands | verification | [link](https://github.com/SuperClaude-Org/SuperClaude_Framework) |
| 48 | Ralph loop | Open-source framework or practitioner method | fresh context per loop; tests as backpressure | governance | [link](https://ghuntley.com/ralph/) |
| 49 | Aider | Open-source framework or practitioner method | repo map; architect/editor split | governance | [link](https://aider.chat/docs/usage/modes.html) |
| 50 | Cline / Roo / Kilo | Open-source framework or practitioner method | subtasks isolated, only a summary returns | ledger | [link](https://docs.cline.bot/features/deep-planning) |
| 51 | OpenHands SDK | Open-source framework or practitioner method | delegation with a concurrency limit | governance | [link](https://docs.openhands.dev/sdk/guides/agent-delegation) |
| 52 | mini-SWE-agent | Open-source framework or practitioner method | a ~100-line loop that scores >74% SWE-bench Verified | everything around the loop | [link](https://github.com/SWE-agent/mini-SWE-agent) |
| 53 | GSD | Open-source framework or practitioner method | waves; fresh subagent per task; main context kept small; verify subagent | ledger | [link](https://www.mintlify.com/gsd-build/get-shit-done) |
| 54 | Vibe Kanban / Conductor.build | Open-source framework or practitioner method | workspace per task; review one diff at a time | audit | [link](https://www.conductor.build/workflows/run-parallel-claude-codes) |
| 55 | Graphite | Open-source framework or practitioner method | stacked small PRs; stack-aware merge queue | governance | [link](https://graphite.com/blog/introducing-graphite-agent-and-pricing) |
| 56 | CodeRabbit | Open-source framework or practitioner method | code graph; 50+ linters feed review | governance | [link](https://docs.coderabbit.ai/guides/code-review-overview.md) |
| 57 | Harper Reed | Open-source framework or practitioner method | spec.md → prompt_plan.md → todo.md | governance | [link](https://harper.blog/2025/02/16/my-llm-codegen-workflow-atm/) |
| 58 | Andrej Karpathy | Open-source framework or practitioner method | autonomy slider; context window as the lever | — | [link](https://www.latent.space/p/s3) |
| 59 | Simon Willison | Open-source framework or practitioner method | subagents protect main context; author reviews first | governance | [link](https://simonwillison.net/guides/agentic-engineering-patterns/) |
| 60 | Addy Osmani | Open-source framework or practitioner method | second-model review; small commits | governance | [link](https://addyosmani.com/blog/ai-coding-workflow/) |
| 61 | OpenAI Codex CLI (open source) | Agent CLI | fast local agent with OS sandbox modes (read-only / workspace-write) and approval policies built in; cloud tasks | one policy and ledger across Codex and every other agent; approvals bound to evidence; plan gate | [link](https://developers.openai.com/codex/agent-approvals-security.md) |
| 62 | Gemini CLI (open source) | Agent CLI | headless mode for scripts and CI, extensions, free tier, approval modes (default / auto_edit / yolo / plan) | a governed lifecycle around it; evaluator before review; scope enforcement | [link](https://geminicli.com/docs/cli/headless/) |
| 63 | OpenCode | Agent CLI | provider-agnostic terminal agent with a client/server design and many models | approvals, ledger, risk-scaled ceremony, hold-out tests | [link](https://raw.githubusercontent.com/sst/opencode/HEAD/README.md) |
| 64 | Block Goose | Agent CLI | extensible on-machine agent with MCP extensions and shareable recipes | governance of what the agent changes and who approves it | [link](https://github.com/block/goose) |
| 65 | SWE-agent (Princeton) | Research agent | agent-computer interface designed for code editing; strong research baseline | a production process: plans, gates, approvals, outcomes | [link](https://princeton-nlp.github.io/SWE-agent/background/aci) |
| 66 | Plandex | Agent CLI | plans across large multi-file tasks with a sandbox of pending diffs before they touch the repo | plan quality is checked by code at Gate 1; human-only approvals; batches | [link](https://github.com/plandex-ai/plandex) |
| 67 | Qwen Code | Agent CLI | open-source CLI tuned for Qwen3-Coder models; GitHub Action integration | model-agnostic governance; drives Qwen Code through an adapter or MCP | [link](https://qwenlm.github.io/qwen-code-docs) |
| 68 | Mistral Vibe (Devstral) | Agent CLI | minimal open-source CLI with Mistral's coding models; ACP support | approvals, evidence and scope control around any model | [link](https://docs.mistral.ai/mistral-vibe/overview) |
| 69 | GitHub Copilot coding agent | Cloud agent | assign an issue, get a draft PR from a cloud sandbox, inside GitHub's permissions and branch rules | approvals bound to diff and fresh verification; risk-scaled batching; works on any forge | [link](https://docs.github.com/copilot/concepts/coding-agent/about-copilot-coding-agent) |
| 70 | JetBrains Junie | IDE agent | deep IDE integration (inspections, refactorings, test runners) for JetBrains users | editor-independent governance; hold-out tests; ledger | [link](https://jetbrains.com/junie) |
| 71 | Windsurf (Cognition) | IDE agent | Cascade agent with rich IDE context and flows | governance and measured outcomes that do not depend on one IDE | [link](https://windsurf.com/cascade) |
| 72 | Zed (agent panel, ACP) | Editor + protocol | fast editor that runs external agents (Claude, Codex, Gemini) through the Agent Client Protocol | the rules those agents follow: plans, boundaries, approvals | [link](https://zed.dev/acp) |
| 73 | Warp (ADE, Oz) | Agentic development environment | terminal-first ADE, open-sourced in April 2026, with Oz for orchestrating cloud agents from issue to PR | evidence-bound human approvals and a hash-chained ledger | [link](https://www.warp.dev/newsroom/2026/4/28/warp-open-sources-its-agentic-development-environment) |
| 74 | Trae SOLO (ByteDance) | IDE agent | end-to-end 'context engineer' mode that plans and builds whole features in the IDE | governance, auditability, scope enforcement | [link](https://www.trae.ai/blog/product_solo) |
| 75 | Continue (checks, CI agents) | Open-source agent + CI | source-controlled AI checks that run on every PR and can be enforced in CI | a whole lifecycle (plan → build → evaluate → approve), not only PR checks | [link](https://docs.continue.dev/mission-control/beyond-checks) |
| 76 | Lovable | App builder | prompt-to-app for non-developers with an agent mode and hosting | teams with existing repos, review and compliance needs | [link](https://docs.lovable.dev/features/agent-mode) |
| 77 | Bolt.new (StackBlitz) | App builder | full-stack apps built, run and deployed in the browser | governed change in an existing codebase | [link](https://support.bolt.new/building/intro-bolt) |
| 78 | Linear agents | Tracker integration | delegate an issue to a coding agent from the tracker; sessions visible in Linear | aidlc governs what the agent does after it is delegated (and imports plans from trackers) | [link](https://linear.app/docs/linear-cloud-coding-agent) |
| 79 | GitHub Agentic Workflows (gh-aw) | CI agent workflows | agents defined in Markdown run in GitHub Actions with read-only defaults and 'safe outputs' for writes | plans, per-task boundaries and human approvals bound to evidence across the lifecycle | [link](https://github.github.com/gh-aw/reference/safe-outputs/) |
| 80 | Qodo | Code review / quality | multi-agent review, test generation, mined rules across repos | review happens after a plan gate and scope veto, so fewer findings reach review | [link](https://docs.qodo.ai/core-concepts/qodo-platform-core-capabilities) |
| 81 | Greptile | Code review | review grounded in a graph of the whole codebase | deterministic evaluation before any model review; approvals bound to evidence | [link](https://www.greptile.com/docs/how-greptile-works/graph-based-codebase-context) |
| 82 | Tabnine (code review agent) | Code review | reviews against a team's own rules; private deployment for enterprises | end-to-end lifecycle control; open source | [link](https://sdtimes.com/ai/tabnines-new-code-review-agent-validates-code-based-on-a-dev-teams-unique-best-practices-and-standards/) |
| 83 | Sourcery | Code review | fast PR review and security scanning | governance before review, measured drift | [link](https://sourcery.ai) |
| 84 | Claude Agent SDK | Agent SDK | build custom agents with Claude Code's tools, hooks, permissions and subagents | a ready process for software delivery; aidlc can run inside an SDK agent via MCP | [link](https://code.claude.com/docs/en/agent-sdk/overview.md) |
| 85 | OpenAI Agents SDK | Agent SDK | handoffs, guardrails and tracing for multi-agent apps | software-lifecycle governance out of the box | [link](https://openai.github.io/openai-agents-python/llms.txt) |
| 86 | LangGraph | Agent framework | graph state machines with interrupts for human-in-the-loop and durable execution | no framework to learn: a copy-in kit with SDLC rules already written | [link](https://docs.langchain.com/oss/python/langgraph/human-in-the-loop) |
| 87 | CrewAI | Agent framework | role-based crews and event-driven flows | software-delivery controls (plan gate, scope, evidence, approvals) | [link](https://docs.crewai.com/en/introduction.md) |
| 88 | Microsoft Agent Framework (AutoGen + Semantic Kernel) | Agent framework | enterprise agent runtime with workflows, telemetry and Azure integration | repo-native governance with no runtime to operate | [link](https://devblogs.microsoft.com/foundry/introducing-microsoft-agent-framework-the-open-source-engine-for-agentic-ai-apps/) |
| 89 | MetaGPT | Research framework | SOP-driven roles (PM, architect, engineer) producing documents and code | SOPs enforced by code (plan lint, gates) rather than by role prompts | [link](https://arxiv.org/html/2308.00352v7) |
| 90 | ChatDev | Research framework | communicative agents in a waterfall-style virtual software company | real repositories, human approvals, measured outcomes | [link](https://arxiv.org/html/2307.07924v5) |
| 91 | Agentless | Research method | shows a fixed localize → repair → validate pipeline can rival agents on SWE-bench | aidlc's deterministic outer loop follows the same lesson and adds governance | [link](https://arxiv.org/abs/2407.01489) |
| 92 | AutoCodeRover | Research agent | program-structure-aware search (AST) for issue fixing | lifecycle governance; aidlc's retrieval uses a code graph for the same reason | [link](https://arxiv.org/abs/2404.05427v3) |
| 93 | Temporal | Durable execution | workflows that resume exactly where they stopped, with retries and timers, at scale | no cluster to run; aidlc's journal is enough for one repo (Temporal can call aidlc's MCP tools as activities) | [link](https://docs.temporal.io/ai) |
| 94 | Dagger container-use | Agent sandbox | each agent gets its own container and git branch, in parallel | governance of what comes out of the container | [link](https://dagger.io/blog/agent-container-use) |
| 95 | E2B | Agent sandbox | cloud micro-VM sandboxes for running agent code safely | no service needed; local sandbox profiles plus policy | [link](https://e2b.dev) |
| 96 | Daytona | Agent sandbox | fast, stateful sandboxes for AI-generated code | same as above | [link](https://daytona.io/) |
| 97 | Provenrail / Provenrail Guard | Governance point tool | signed, hash-chained records of agent tool calls; a Claude Code plugin that blocks destructive commands | the whole lifecycle: plans, evidence, approvals, batches | [link](https://github.com/pofky/provenrail) |
| 98 | Tracekit | Governance point tool | allow / deny / hold tool calls for approval, with an offline-verifiable signed record | approvals of plans and diffs, not only tool calls | [link](https://github.com/Cygnux-Labs/Tracekit) |
| 99 | Chock | Governance point tool | governance-as-code compiled into pre-tool hooks, git hooks and a CI gate | evidence-bound approvals, task boundaries, evaluator | [link](https://github.com/open-coder-ai/chock) |
| 100 | Mneme | Governance point tool | ADRs turned into checks that block an edit before it is written | ADRs are one input among many (plan gate, scope, tests) | [link](https://github.com/MnemeHQ/mneme) |
| 101 | Agentic Control Plane | Governance point tool | one allow/ask/deny policy across Claude Code, Codex and Cursor with spend caps | lifecycle state, plan gate and approvals bound to diffs | [link](https://github.com/agentic-control-plane/acp-install) |
| 102 | Proofpane | Governance gateway | runtime gateway enforcing allow/deny/human-review policy with a verifiable audit | repo-native and free; covers planning and evaluation too | [link](https://proofpane.com) |
| 103 | Kodama | Agent control plane | RBAC, short-lived execution tokens and approval gates for containerised agents | no control plane to host; per-task boundaries | [link](https://github.com/optimiware/kodama) |
| 104 | cc-safety-net | Guard hook | pre-execution hook for 16 agent CLIs blocking destructive git/filesystem commands and secret reads | aidlc's guard does the same plus task boundaries and hold-out protection | [link](https://github.com/kenryu42/cc-safety-net) |
| 105 | pstack (Lauren Tan) | Skill pack | easy start; agents must show evidence of success; `/arena` competing attempts | a formal approval step and enforcement in code, not advice | [link](https://www.theneuron.ai/explainer-articles/pstack-explained-lauren-tans-system-for-trustworthy-ai-agents/) |
| 106 | Thoughtworks: harness engineering | Practice | the guides-before, sensors-after model and the warning against spec bloat | aidlc implements that model; its lite command view answers the bloat warning | [link](https://martinfowler.com/articles/harness-engineering.html) |
| 107 | Uvik SDD benchmark 2026 (vendor) | Benchmark | measured: spec arms merged 40-42 of 50 tickets vs 36, with about half the review defects; no gain on small fixes | aidlc's risk-scaled ceremony matches the finding; aidlc has no public benchmark yet | [link](https://uvik.net/blog/spec-driven-development-benchmark/) |
| 108 | SWE-bench Verified | Benchmark | the standard public measure of issue-fixing agents | aidlc measures delivery in your repo (outcomes) rather than a fixed set | [link](https://swebench.com/verified) |
| 109 | Permit.io harness permission comparison (vendor) | Research | a side-by-side of how harnesses handle permissions, hooks failing open and opt-in audit | aidlc's single policy across agents is the answer to that gap | [link](https://www.permit.io/blog/agent-harnesses-compared-permissions-2026) |

## What aidlc took from them

v4 and v4.1 adopted one idea from many of these rows. The main ones:

| Idea | From | In aidlc |
|---|---|---|
| Evaluator agent before the human | Anthropic harness, Cursor Bugbot, Codex review | `evaluator.py`, runs in every approval step |
| Plans that cannot be templates | Kiro, Spec Kit, Jules planning critic | `planq.py` at Gate 1 |
| Hidden acceptance tests | BCG agentic software factory | `holdout.py` (v4.1) |
| Bisect a failing batch | Gas Town Refinery, merge queues | `bisect_batch.py` (v4.1) |
| Fresh brief per task, not compaction | Amp handoff, Claude Code agent teams | `card.py` |
| Batch at review, not at build | Copilot mission control, Stripe Minions | fast lane, `fast.max_mandates` |
| Deterministic outer loop | Agentless, Stripe blueprints | `pipeline.py`, `harness.py` |
| One protocol for many agents | JetBrains Air (ACP), Zed | adapters + `mcp_server.py` |
| Evidence of success, not claims | pstack, Antigravity | fresh verification bound to approval |
| Adapter drift checks | (gap found while checking adapters) | `harness flags` (v4.1) |


## Where aidlc is the wrong choice

- You want the fastest possible solo prototype and no review: use an agent CLI or an app builder (Lovable, Bolt) directly.
- You only want planning documents: Spec Kit, OpenSpec or Kiro are lighter and more widely known (aidlc imports them later if you need governance).
- You only want PR review comments: CodeRabbit, Qodo or Greptile need no change to your repository.
- You need central scheduling of hundreds of agents across many repositories: run a workflow engine (Temporal) or a hosted control plane, and call aidlc's MCP tools from it.
- You need a vendor with support contracts today: aidlc is an open-source project with one maintainer.


## Method and limits

- Each row was read from the linked source; several sources are vendors describing their own product. Feature claims about commercial tools change often: check the source's date.
- The positioning table compares what each kind of tool does out of the box; most tools can be extended with hooks or plugins.
- No row is a measurement of quality. The only measured comparison cited is the Uvik benchmark (vendor). aidlc has no public benchmark yet; one is on the roadmap.


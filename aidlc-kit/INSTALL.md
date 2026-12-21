# aidlc v4.1: install in any repository

A tool-agnostic, enterprise-ready **AI-Driven Development Lifecycle** for repos where many AI agents and humans build together.
It works with Claude Code, OpenAI Codex, Gemini CLI, Kiro, Cursor, GitHub Copilot, and anything that reads `AGENTS.md` or Agent Skills.
Runtime needs: `bash`, `git` and Python 3.9+ (stdlib only, so nothing to pip install for the kit itself). The installer verifies the kit against `KIT_MANIFEST.json` before copying anything.

## Install (never overwrites your files)

```bash
cd your-repo
bash /path/to/aidlc-kit/install.sh .
./aidlc init          # 15-step first run: detect repo/languages/instructions/CI/agents/risks, env + sandbox, baseline, intelligence, readiness
./aidlc               # readiness X/100, critical blockers, the single next action
./aidlc onboard       # enterprise context questionnaire (or --link to a shared enterprise repo)
./aidlc doctor        # setup checks
./aidlc readiness     # nine pillars (Understand → Improve), critical blockers, recommended autonomy
./aidlc env diagnose --write && ./aidlc env verify   # make the repo runnable and prove it reproduces
./aidlc sandbox test  # what isolation this machine really enforces (install bubblewrap/Docker for L3/L4)
./aidlc sandbox adversarial   # 10 escape probes per backend → prevented / detected / MISSED (evidence, not claims)
./aidlc enforce bootstrap     # pre-commit + formatter/linter config per ecosystem (never overwrites)
./aidlc cloud check   # devcontainer, Copilot setup steps and the ephemeral agent workflow agree
./aidlc calibrate     # repository-specific autonomy/verification policy (human applies)
./aidlc inception start --type saas   # NEW PRODUCT: idea → clickdummy + feedback → research → PRD → design → delivery → Gate 1
./aidlc inception     # current stage, what is missing; stages are checked, human-gated and go stale when earlier ones change
./aidlc plan "<request>"  →  ./aidlc plan --validate  →  ./aidlc approve plan all --by human:<you>   # one change in an existing product
./aidlc build-and-test next   # the one command (agents run it before and after implementing)
./aidlc waves ; ./aidlc fast  # FASTER: small independent tasks as one batch (one branch, gates once, one PR, one approval)
./aidlc autonomy              # what agents may do per risk class; presets careful|balanced|fast (human-only changes)
./aidlc report                # STATUS.md + status.html: MVP scope, plan, blockers, approvals, health (for humans)
./aidlc visualize     # control centre: .aidlc.local/visuals/control-centre.html (+ board.html, health.html)
./aidlc board         # Kanban: owners, blockers and since when, step times, PRs with CI/review, evidence
./aidlc health        # project health at a glance: red/amber/green per area with the one next action (--strict for CI)
./aidlc               # no arguments: the single next best action
./aidlc garden        # weekly: broken links, stale docs, orphan modules, debt → cleanup tasks
./aidlc retro         # after a batch: data-driven retrospective; ./aidlc learn add "..." feeds the playbook
./aidlc lead          # what needs a human now, ordered by how much work it unblocks
./aidlc upgrade --from <new kit> --dry-run   # then without --dry-run (snapshot + auto-rollback); from 3.4 or older run it twice; ./aidlc eject to leave cleanly
```
Windows: use **Git Bash** (from Git for Windows) as the shell for `./aidlc`; the kit handles bash, UTF-8, LF line
endings and path hashing itself (process/41 §6). Existing files get a `*.aidlc-new` copy for you to merge. The kit's own feature tracker and history go to `.aidlc/kit/` (never your root); your project gets an empty `CHANGELOG.md`. `.gitignore` and `README.md` are appended once. Skills are linked into `.claude/skills/`.

## What the kit does and doesn't do for you

| ✅ Works as soon as it's installed | ⚙️ You must turn on or configure |
|---|---|
| Process, roles, templates, skills, schemas | **Branch protection** on `main` + required `aidlc` checks + CODEOWNERS |
| Task graph, ready work, parallel lanes, claims (`ready.py`) | **One identity/token per agent** (bot accounts or GitHub Apps), least privilege |
| Acceptance gating (`ready.py --verify` + CI) | **Sandbox/container** for L3/L4 autonomy (Claude `/sandbox`, devcontainer, VM) |
| Guardrails in Claude Code (`.claude/settings.json` → `guard.py`) | Hooking `guard.py` into **other harnesses** (their hook system or a wrapper) |
| Mailbox, handoff capsules, events log, metrics | An **OTel backend** if you want runtime traces (Langfuse, Phoenix, Grafana…) |
| CI: traceability, secrets, tests, deps/licences, guard self-test | The `quality` CI job and `AGENTS.md` §2 commands for **your stack** |
| Kill switch (`./aidlc pause`) | MCP servers: add each one to `policy/mcp-allowlist.yaml`, pinned |
| One-command pipeline, verification, approvals, audit, release provenance | **Headless agents** in `.aidlc.local/config.json` if you want `--run` |
| Control centre dashboard (local HTML) | Answers to the **enterprise questionnaire** (only humans know them) |
| Sandbox profiles S0–S4, capabilities, budgets, execution contracts | **bubblewrap or Docker** for real filesystem isolation; an **egress proxy** for L3/L4 |
| CI, issue and PR adapters (GitHub, GitLab, Jira, Linear) | `gh`/`glab` CLIs or `JIRA_*`/`LINEAR_API_KEY` env vars; human grants for agent posting |
| Deploy plans, ops ingestion, test-data registry | `deploy.environments` (health, smoke, dashboards) in config |
| Layer-2 evidence store (local dir) | Sync `~/.aidlc-artifacts/` to S3/GCS/Artifactory for team-wide evidence |
| Identity checks, approval binding, hash-chained state + ledger, leak redaction | A **signing key** (`integrity.signing_key`, SSH) kept off agent machines; `identity.require_token` for strict mode |
| Test-integrity, dependency, conventions gates; mutation testing (optional) | `policy/conventions.json` rules for your codebase; `quality.min_mutation_score` per risk |
| Approvals from PR reviews, notifications, PR size cap, DoR, team-lead queue | `config.notifications` (Slack/Teams/webhook/SMTP), `pr.max_lines`, `dor.min_score` |
| devcontainer, Copilot setup steps, ephemeral agent workflow | A GitHub environment `aidlc-agents` holding your model API key |

> Instructions alone are advisory. The kit makes the important rules **enforced** (hooks, CI, verify gate), but only
> branch protection, scoped tokens and sandboxes on your side close the loop. No guardrail is perfect: regex hooks can
> be evaded, so layer them (`process/17`).

## Checklist after installing

- [ ] Fill in `.aidlc/state/project-context.md`, `AGENTS.md` §2, `.aidlc/agents/registry.yaml` (your agents and models)
- [ ] Adapt the `quality` job in `.github/workflows/aidlc.yml`. Set `AIDLC_REQUIRE_TRAILERS: "1"` once agents add trailers
- [ ] Replace `@OWNER` in `.github/CODEOWNERS`, and set the contacts in `SECURITY.md` / `CODE_OF_CONDUCT.md` (or use the full Contributor Covenant 2.1)
- [ ] Add a `LICENSE` if missing
- [ ] GitHub: protect `main` (PR, 1+ approval, CODEOWNERS, `aidlc` checks, no force push). Create bot identities per agent
- [ ] `pip install pre-commit && pre-commit install && pre-commit install --hook-type commit-msg`
- [ ] Self-test: `python3 .aidlc/policy/guard.py cmd "git push -f origin main"` should print a block reason
- [ ] Review `policy/guard-rules.json` (network allowlist, protected branches) and `policy/permissions.yaml`
- [ ] A human sets `ADR-0001` to `accepted`
- [ ] `./aidlc extensions pin --by human:<you>` after reviewing any third-party skills/plugins/instruction files
- [ ] Register every agent you run (ids or aliases) in `.aidlc/agents/registry.yaml`; headless config entries can set `registry_id`
- [ ] First prompt: **"Read AGENTS.md. Using AI-DLC, <your request>."** or **"Read AGENTS.md, then do TASK-0001."**

## The one command

`./aidlc build-and-test next` runs a 15-step governed pipeline: read state → readiness → policies → next eligible task →
dependencies → minimal context package → agent selection → isolated branch → **execute** → verification → approval request →
integration check → evidence → portable handoff → next task. Interactive by default (the agent that runs it implements step 9 and runs
it again). `--run` executes a configured headless agent (`.aidlc.local/config.json`), and `--loop N` keeps going. Every run is journaled and
resumable (`./aidlc resume`). Full reference: `.aidlc/process/28-workflow-and-cli.md`.

## What's inside

```
AGENTS.md  CLAUDE.md  GEMINI.md  .cursor/  .kiro/  .github/copilot-instructions.md   ← one source of truth + pointers
CONTRIBUTING.md  CODE_OF_CONDUCT.md  SECURITY.md  CHANGELOG.md  .gitmessage (trailers)
.editorconfig  .pre-commit-config.yaml  .env.example
aidlc                          ← the CLI launcher (→ .aidlc/cli/, stdlib Python, no dependencies)
.claude/settings.json          ← deny rules + PreToolUse hook → .aidlc/policy/guard.py
.claude/commands/              ← /build-and-test-next slash command
.gitattributes                 ← union merge for append-only AI-DLC logs (parallel branches don't conflict)
.github/  PR + issue templates, CODEOWNERS, dependabot, workflows/aidlc.yml
.aidlc/
  CONSTITUTION.md              ← the 14 principles
  VERSION · framework.lock     ← framework versioning + integrity
  cli/                         ← aidlc CLI: core (state machine, layers, redaction) · context · analyze · verify · pipeline · governance · extras (readiness, garden, retro, learn, routing) · dashboard ·
                                  inception (+ inception_lib, inception_checks, clickdummy) · board · health ·
                                  fast · autonomy · report · adr · ledgerops · gitsetup · kitpatch · reuse · kbase · dr
  enterprise/_templates/       ← 17-area organisational-intelligence questionnaire
  registry/tools.json          ← approved tools/versions/models
  adapters/                    ← ecosystems (19) · databases (5) · ci (6) · vcs (4): declarative, extend by adding JSON
  config/                      ← environment.json (lifecycle) · calibration.json (created when used)
  intelligence/                ← repository.json · interfaces.json · ci.json (machine-readable model, created when used)
  plugins/                     ← extensions (COMMANDS, on_run hooks)
  tests/                       ← 136 self-tests (./aidlc self-test) + 19 bench scenarios (./aidlc bench)
  00-start-here.md             ← the map
  process/01–41                ← lifecycle · decomposition toolkit · context · testing · git/PR · logging ·
                                  architecture · security · OSS · gates · multi-agent · DoD · decisions/conflicts/biases ·
                                  roles & autonomy · communication & handoff · observability · enforced guardrails ·
                                  unblocked/parallel/long-running work · metrics & evals · compliance · interop · research & discovery ·
                                  testing matrix · architecture governance · context packages · storage & portability ·
                                  enterprise onboarding · workflow & CLI · enterprise capabilities · research synthesis ·
                                  execution infrastructure · repository intelligence · delivery & operations · harness evaluation ·
                                  integrity & supply chain · test quality · human leverage · cloud & lifecycle · measurement ·
                                  inception & dashboards · fast lane, autonomy & Windows
  skills/                      ← Agent Skills: onboard · product-review · decompose · build-task · research · architecture ·
                                  investigate · handoff · review · resolve-conflict · security-check · retro · team-lead · inception · fast
  agents/registry.yaml         ← which agents/models may work here (A2A-card compatible)
  policy/                      ← permissions.yaml · capabilities.json · guard-rules.json · guard.py · mcp-allowlist.yaml · storage-policy.json
  schemas/                     ← message · event · handoff (JSON Schema)
  templates/                   ← contract · context pack · acceptance.json · questions · test report · ADR · PRD ·
                                  tech design · story · threat model · conflict record · handoff (md/json) · session log · post-mortem · research record ·
                                  diagrams/ (C4 Mermaid + PlantUML, sequence, data-flow/trust, deployment, integration map) ·
                                  inception/ (IDEA, constraints, screens, problem, market, journeys, PRD, tech research, design, delivery; saas · consumer · internal extras)
  state/                       ← project-context · architecture · backlog · learning-log · decisions/ · tasks/ · logs/ · mailbox/
  evals/                       ← golden set for agent/prompt/model changes
  scripts/                     ← ready · new-task · new-adr · new-session · lock · handoff · msg · log-event · metrics · loop · check-aidlc
```

## Feature tracker

`FEATURES.md` (installed as `.aidlc/kit/FEATURES.md`) lists every kit feature with its status, where it lives and six evidence-computed dimensions. Release evidence (self-test on 3.9/3.13, bench, real-repo corpus, sandbox probes) is in `.aidlc/evals/evidence-v3.5/` (the last tagged release); v4.x evidence is produced by the root CI workflow.

## Licence, credits and sources

aidlc is MIT-licensed (`.aidlc/LICENSE`, installed with the kit). It is independent and not affiliated with AWS.

- AI-DLC methodology: AWS Labs, <https://github.com/awslabs/aidlc-workflows> (MIT-0)
- AGENTS.md <https://agents.md> · Agent Skills <https://agentskills.io> · A2A <https://a2a-protocol.org> · MCP <https://modelcontextprotocol.io>
- Anthropic engineering: *Effective context engineering for AI agents*; *Effective harnesses for long-running agents*
- OWASP Top 10 for Agentic Applications (2026) · OWASP MCP Security Cheat Sheet · Meta "Agents Rule of Two" · Simon Willison's "lethal trifecta"
- OpenTelemetry GenAI semantic conventions · Beads (`bd`) · Ralph loop (G. Huntley) · GitHub Spec Kit · Kiro · BMAD-METHOD · OpenSpec
- Research adopted in v3.1 (`process/30`): Karpathy (autonomy slider, tight leash) · Garry Tan's gstack · OpenAI harness engineering · Stripe Minions · Factory Agent Readiness · DORA 2025 · ACE · Chroma Context Rot · SWE-agent ACI · METR · cache-aware model routing
- Conventional Commits · Keep a Changelog · SemVer · Contributor Covenant · C4 · ADRs (Nygard) · EARS · INVEST · SPIDR · Cynefin · DACI

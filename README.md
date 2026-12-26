# aidlc

**Governance for AI coding agents: plans that can't be empty, work checked before you review it, and approvals that
stay with you.**

aidlc is a copy-in kit that turns any git repository into a governed workspace for AI coding agents and the humans
who review them. It drives the agent you already use (Claude Code, Codex, Gemini CLI, OpenCode, Cursor, Aider and
others, or any MCP client) through one lifecycle: plan → Gate 1 → build inside a boundary → verify → evaluate → one
human review → merge. Stdlib-only Python, offline, nothing to `pip install`, MIT-licensed.

> **Status: v4.1.0, looking for testers.** All 226 self-tests pass on Linux; the CI matrix runs them on macOS and Windows (Python 3.9 and
> 3.13). Not yet verified: live model-provider calls and live builds through agent adapters. See
> [what is tested](#what-is-tested-and-what-is-not) and [help us test](docs/contributing/testing-tasks.md).

aidlc is independent and not affiliated with AWS. It started from the
[AWS AI-DLC methodology](https://github.com/awslabs/aidlc-workflows) (MIT-0) and has since grown its own harness.

## See it work in about a minute

![aidlc try: Gate 1 refuses a template plan, the evaluator vetoes an out-of-scope edit, an agent is refused at approval and a human approves](docs/assets/demo/aidlc-try.svg)

```bash
git clone https://github.com/Kishoraditya/aidlc
cd aidlc/aidlc-kit
./aidlc try          # one governed change on a bundled sample repo: no model, no API key, no network
./aidlc try --pause  # the same, waiting for Enter after each step (for a demo or a screen recording)
```

`aidlc try` installs the kit into a throwaway sample repository and runs one change end to end: Gate 1 refuses a
template plan, a human approves a real one, a builder adds an edit outside its task and the evaluator vetoes it before
any human sees it, verification runs again, an agent tries to approve and is refused, and a human approves.

## Who it is for

- **Tech leads of small teams** who use coding agents daily and spend their day reviewing what agents did.
- **Consultancies and services teams** that need an audit trail of who approved what, against which evidence.
- **Regulated teams** (fintech, health) that need human-only approvals and tamper-evident records.

Use something lighter if you are prototyping alone and want no review step (use your agent directly), or you only
want planning documents (Spec Kit, OpenSpec or Kiro; aidlc can import them later). See
[COMPARISON.md](COMPARISON.md#where-aidlc-is-the-wrong-choice).

## What problem each part solves

| Problem | What aidlc does | Command |
|---|---|---|
| Agents start from empty or template plans and drift | Gate 1 refuses templates; required depth scales with risk (XS → R) | `./aidlc plan lint` |
| You review everything, including what a script could have caught | an evaluator runs rule checks (and an optional reviewer model) first | `./aidlc evaluate TASK` |
| "Done" is claimed, not shown | approval needs fresh verification of every criterion, bound to the diff | `./aidlc approve TASK` |
| Agents edit and read outside the task | per-task write and read boundaries, enforced on tool and shell reads | `./aidlc card TASK` |
| Tests get weakened, or the builder writes code to pass visible tests | test-integrity checks plus hold-out tests the builder cannot read | `./aidlc holdout add` |
| An agent approves its own work | approvals are refused in agent sessions and recorded in a hash-chained ledger; teams can take Gate 2 from GitHub reviews only | `./aidlc audit` |
| One review per tiny task | risk-scaled batches: one review per wave of small tasks; bisect a failing batch | `./aidlc fast on` |
| Every agent tool has its own rules | one plan gate, evaluator and approval over 10 agent CLIs and MCP; the pre-tool guard runs in Claude Code and over MCP ([what applies where](docs/guides/agents-mcp-providers.md#what-is-enforced-for-each-agent)) | `./aidlc mcp serve` |
| Nobody knows whether it made you faster | lead time, review wait, fix rounds, cost and a drift report | `./aidlc outcomes` |

## Questions people ask

**What is aidlc?** An open-source (MIT) governance kit for AI coding agents. You copy it into a git repository and it
runs every agent change through a checked plan (Gate 1), a task boundary, verification, an automatic evaluator and
one human review (Gate 2), with a hash-chained record of who approved what.

**Is it free?** Yes. It is MIT-licensed, runs offline and has no account, service or paid tier.

**Which agents does it work with?** Claude Code, Codex, Gemini CLI, OpenCode, Cursor, Aider and others through
adapters, and any MCP client through `./aidlc mcp serve`.

**Can an agent approve its own work?** Not from its own session. `aidlc approve` is refused when `AIDLC_AGENT` or the
agent harness's own marker (Claude Code, Gemini CLI, Codex and others) is set, the guard hook blocks the command and
its disguised forms, and the MCP server has no approve tool. A local tool cannot fully tell a person from a program
running as the same user, so for a guarantee set `approval.source` to `pr`: Gate 2 then comes only from a
CODEOWNER's review on GitHub, and GitHub does not let an author approve their own pull request. See
[SECURITY.md](SECURITY.md#limits-of-local-approvals).

**How is it different from Spec Kit, Kiro or a review bot?** Those help you write specs or review diffs. aidlc
governs the whole change: it refuses empty plans, keeps the agent inside the task, checks the work before you read it
and binds your approval to that exact diff. It can import Spec Kit, OpenSpec and Kiro plans. See
[COMPARISON.md](COMPARISON.md).

**Do I need an API key to try it?** No. `./aidlc try` runs a full governed change on a sample repo with no model and
no network.

## Install into your repository

```bash
cd your-repo
curl -fsSL https://raw.githubusercontent.com/Kishoraditya/aidlc/main/get.sh | bash     # or: bash path/to/aidlc/aidlc-kit/install.sh .
./aidlc init         # detects your stack, sets gates, scores readiness, proposes the next action
./aidlc              # where things stand and the single next action
./aidlc commands     # the five commands for your role
```

Windows (PowerShell, needs Git for Windows): `irm https://raw.githubusercontent.com/Kishoraditya/aidlc/main/get.ps1 | iex`.
The installer verifies every file against `KIT_MANIFEST.json`, never overwrites a file of yours (it writes
`*.aidlc-new` next to it) and refuses downgrades. Read the script before piping it into a shell.

Working alone or trying it out? `… | bash -s -- --profile solo` leaves out the team-only files (CODEOWNERS,
community files, enterprise templates, the kit's own tests). `--profile regulated` takes Gate 2 approvals only from PR
reviews. Already have an AGENTS.md, CI or CODEOWNERS? See [adding aidlc to an existing repository](docs/guides/existing-repo.md).

Full guide: [docs/getting-started.md](docs/getting-started.md).

## One governed change, in five commands

```bash
./aidlc plan "Add CSV export to the reports page"      # a planning brief your agent turns into task contracts
./aidlc plan lint                                      # Gate 1 refuses templates; fix until it passes
./aidlc approve plan all --by human:you                # Gate 1 (humans only)
./aidlc build-and-test next                            # your agent builds inside the task boundary; run again when done
./aidlc approve TASK-0001 --by human:you               # Gate 2, after verification and evaluation pass
```

No agent yet? Write the task yourself with `./aidlc task new --title "…" --touches "path,…"`, as in the
[tutorial](docs/tutorials/first-governed-change.md). With MCP, your agent does the middle steps itself:
`./aidlc mcp config claude` prints the snippet.
For a backlog of small tasks: `./aidlc fast on --by human:you`, then `./aidlc fast plan "…"` and `./aidlc fast go`.

Working in another folder or another tool? `./aidlc export TASK --out ../somewhere` copies one task's card,
contract, criteria, context package and the files it may change, with a RETURN.md that says how to bring the change
back so the gates still run. `--stdout` prints the same as one Markdown document to paste into a chat.

## Use aidlc as an MCP server

aidlc ships a stdlib-only MCP server (stdio). Any MCP client can then claim tasks, read inside the task boundary,
verify, evaluate and submit. There is **no approve tool**: approvals stay with humans on the command line.

1. Install the kit into your repository (above), then print the config for your client:

   ```bash
   ./aidlc mcp config claude     # Claude Code: .mcp.json, or the `claude mcp add` line it prints
   ./aidlc mcp config cursor     # Cursor: .cursor/mcp.json
   ./aidlc mcp config gemini     # Gemini CLI: .gemini/settings.json
   ./aidlc mcp config vscode     # VS Code: .vscode/mcp.json
   ./aidlc mcp config            # any other client: the standard mcpServers block
   ```

2. Paste the snippet into that file and set `AIDLC_AGENT` in it to the agent's name (for example
   `claude-code-1`), so the ledger records who did what. For Claude Code the one-liner is
   `claude mcp add aidlc -- python3 .aidlc/cli/aidlc.py mcp serve`.
3. Restart the client and ask the agent to call `aidlc_status`. `./aidlc mcp tools` lists every tool:

| Tool | What the agent can do |
|---|---|
| `aidlc_status`, `aidlc_waves` | see project state and the plan as waves |
| `aidlc_next`, `aidlc_task_card`, `aidlc_context` | claim the next ready task; read its card and context package |
| `aidlc_search`, `aidlc_read`, `aidlc_check_write`, `aidlc_expand` | search and read inside the boundary; check a write; ask to read more, with a reason |
| `aidlc_log`, `aidlc_question` | write progress notes; ask a human a question |
| `aidlc_verify`, `aidlc_evaluate`, `aidlc_submit` | verify, evaluate and hand back for human review |
| `aidlc_plan_lint`, `aidlc_fast`, `aidlc_handoff` | check plan depth; run the fast lane; hand off to another agent |

A typical session: you run `./aidlc plan …` and approve the plan; the agent calls `aidlc_next`, builds, calls
`aidlc_verify` and `aidlc_submit`; you run `./aidlc approve TASK-0001 --by human:you`. More in
[agents, MCP and model providers](docs/guides/agents-mcp-providers.md).

## Features at a glance

What it covers, by area. [FEATURES.md](FEATURES.md) lists each feature with whether a passing test covers it, and
which ones are built but not yet tested.

| Area | What you get |
|---|---|
| Planning | request → task contracts, Gate 1 plan lint that refuses templates, risk classes XS to R, imports from Spec Kit, Kiro, OpenSpec, BMAD, Taskmaster and GSD, an inception flow from idea to approved plan |
| Building | 10 agent adapters plus MCP, per-task read and write boundaries, context packages with token budgets, hybrid retrieval, parallel waves, hand-offs between agents |
| Checking | fresh verification of every criterion, an evaluator with rule checks and optional reviewer models, hold-out tests, test-integrity and reward-hacking checks |
| Approving | human-only approvals bound to the diff, criteria, verification and policy; a hash-chained ledger; `aidlc audit` and `aidlc explain` |
| Going faster | the fast lane: risk-scaled batches with one review per wave, batch bisection, autonomy levels L0 to L4 |
| Security | secret and PII scans, redaction on every write, a sandbox with adversarial tests, capability-based tool access, supply-chain checks on the kit itself |
| Models | pluggable providers (Anthropic, OpenAI, Gemini, Bedrock, OpenRouter, DeepSeek, Ollama and more), roles for planner, reviewer, triage and embeddings, cost per call |
| Measuring | `aidlc outcomes` for lead time, review wait, fix rounds and cost; drift reports; dashboards |
| Team and enterprise | brownfield analysis, architecture records and drift, compliance crosswalks, environment lifecycle, CI as a harness interface |
| First run | `aidlc try` on a bundled sample repository, `aidlc init` with stack detection, `feedback` and `issue-report` bundles |

## What is tested and what is not

| | State on 22 Dec 2026 |
|---|---|
| Self-tests | 226 pass on Linux; CI runs them on macOS and Windows, Python 3.9 and 3.13 (1 skipped outside this repository) (`./aidlc self-test`, about 10 minutes; the kit itself needs no pip install, but the bundled sample project's tests use pytest, so install pytest to run the self-test) |
| Guided first run | `./aidlc try` passes all 7 steps, in this repository and in an installed copy |
| Agent adapter flags | checked against `--help` of Claude Code 2.1.353, Codex CLI 0.179.0, Gemini CLI 0.74.1, OpenCode 1.19.6, Amp and mini-SWE-agent 3.1.0 (no model call) |
| Live builds through adapters | **not run**: needs your account and key |
| Model providers | wire formats tested against a local mock only; **no live call** |
| macOS, Python 3.9 | full self-test passed on GitHub's runners (macOS 3.9 and 3.13, Linux 3.9), 21 Dec 2026 |
| Windows | full self-test passes (214 of 214) on GitHub's runners, Python 3.9 and 3.13, 21 Dec 2026 (with PR #5) |
| `get.ps1` | written, **not run** |
| Root workflows | `ci` runs on every pull request (Linux) and every push to main (Linux, macOS, Windows); CodeQL on pull requests, main and weekly ([CI](docs/maintainers/ci.md)) |
| Real projects | one pilot on an older version (3.4); v4 has not run on a real backlog yet |

## Documentation

| Start here | Go deeper | Take part |
|---|---|---|
| [Philosophy](docs/philosophy.md) | [Architecture](docs/architecture.md) | [Contributing](CONTRIBUTING.md) |
| [Getting started](docs/getting-started.md) | [Agents, MCP and model providers](docs/guides/agents-mcp-providers.md) | [Backlog: tasks to pick up](backlog/README.md) |
| [Your first governed change](docs/tutorials/first-governed-change.md) | [The context layer](docs/context-layer.md) | [Good first contributions](docs/contributing/good-first-contributions.md) |
| [Concepts](docs/concepts.md) | [Fast lane and batches](docs/guides/fast-lane.md) | [Testing task list](docs/contributing/testing-tasks.md) |
| [Use cases](docs/use-cases.md) | [Governance](GOVERNANCE.md) | [Feedback](docs/feedback.md) |
| [Examples](docs/examples.md) | [Evaluation and hold-out tests](docs/guides/evaluation-and-holdout.md) | [Roadmap](ROADMAP.md) |
| [Troubleshooting](docs/troubleshooting.md) | [Best practices](docs/best-practices.md) | [Security](SECURITY.md) |
| [FAQ](docs/faq.md) | [Design decisions](docs/design/DECISIONS.md) | [Code of conduct](CODE_OF_CONDUCT.md) |
| [Support](SUPPORT.md) | [AI usage policy](AI_USAGE.md) | [AGENTS.md: rules for AI contributors](AGENTS.md) |
| [Environment variables](docs/guides/environment-variables.md) |  |  |

Reference: [FEATURES.md](FEATURES.md) (every feature with its test status), [COMPARISON.md](COMPARISON.md) (109 approaches),
[CHANGELOG](aidlc-kit/CHANGELOG.md), and the process documents in [`aidlc-kit/.aidlc/process/`](aidlc-kit/.aidlc/process/).
All docs: [docs/README.md](docs/README.md), also browsable in the [wiki](https://github.com/Kishoraditya/aidlc/wiki).

## Repository layout

| Path | What |
|---|---|
| [`aidlc-kit/`](aidlc-kit/) | the kit: this is what gets copied into your repository (verified by `KIT_MANIFEST.json`) |
| [`docs/`](docs/) | developer documentation |
| [`backlog/`](backlog/) | open tasks for contributors and AI agents, one file each |
| [`get.sh`](get.sh), [`get.ps1`](get.ps1) | one-line installers |
| [`scripts/`](scripts/) | maintainer scripts (regenerate the FEATURES.md summary) |
| [`.github/`](.github/) | CI for this repository, issue forms and the pull request template |

## Licence and credits

MIT, see [LICENSE](LICENSE). Methodology roots: AWS Labs
[aidlc-workflows](https://github.com/awslabs/aidlc-workflows) (MIT-0). The built-in agent loop is a stdlib port of
[mini-SWE-agent](https://github.com/SWE-agent/mini-SWE-agent)'s loop (MIT). Other sources are listed in
[`aidlc-kit/INSTALL.md`](aidlc-kit/INSTALL.md#licence-credits-and-sources) and [COMPARISON.md](COMPARISON.md).

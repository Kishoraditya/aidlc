# aidlc

**Governance for AI coding agents: plans that can't be empty, work checked before you review it, approvals only a
human can give.**

aidlc is a copy-in kit that turns any git repository into a governed workspace for AI coding agents and the humans
who review them. It drives the agent you already use (Claude Code, Codex, Gemini CLI, OpenCode, Cursor, Aider and
others, or any MCP client) through one lifecycle: plan → Gate 1 → build inside a boundary → verify → evaluate → one
human review → merge. Stdlib-only Python, offline, nothing to `pip install`, MIT-licensed.

> **Status: v4.1.0 pre-release, looking for testers.** 214 self-tests pass on Linux (Python 3.13). Not yet
> verified: live model-provider calls, live builds through agent adapters, Windows and macOS runs. See
> [what is tested](#what-is-tested-and-what-is-not) and [help us test](docs/contributing/testing-tasks.md).

aidlc is independent and not affiliated with AWS. It started from the
[AWS AI-DLC methodology](https://github.com/awslabs/aidlc-workflows) (MIT-0) and has since grown its own harness.

## See it work in about a minute

```bash
git clone https://github.com/Kishoraditya/aidlc
cd aidlc/aidlc-kit
./aidlc try          # one governed change on a bundled sample repo: no model, no API key, no network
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
| An agent approves its own work | approvals are human-only and recorded in a hash-chained ledger | `./aidlc audit` |
| One review per tiny task | risk-scaled batches: one review per wave of small tasks; bisect a failing batch | `./aidlc fast on` |
| Every agent tool has its own rules | one policy over 10 agent CLIs and an MCP server (no approve tool) | `./aidlc mcp serve` |
| Nobody knows whether it made you faster | lead time, review wait, fix rounds, cost and a drift report | `./aidlc outcomes` |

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

Full guide: [docs/getting-started.md](docs/getting-started.md).

## One governed change, in five commands

```bash
./aidlc plan "Add CSV export to the reports page"      # draft task contracts (or: ./aidlc fast plan with a planner model)
./aidlc plan lint                                      # Gate 1 refuses templates; fix until it passes
./aidlc approve plan all --by human:you                # Gate 1 (humans only)
./aidlc build-and-test next                            # your agent builds inside the task boundary; run again when done
./aidlc approve TASK-0001 --by human:you               # Gate 2, after verification and evaluation pass
```

With MCP, your agent does the middle steps itself: `./aidlc mcp config claude` prints the snippet.
For a backlog of small tasks: `./aidlc fast on --by human:you`, then `./aidlc fast plan "…"` and `./aidlc fast go`.

## What is tested and what is not

| | State on 19 Dec 2026 |
|---|---|
| Self-tests | 214 pass on Linux, Python 3.13 (1 skipped outside this repository) (`./aidlc self-test`, about 10 minutes) |
| Guided first run | `./aidlc try` passes all 7 steps, in this repository and in an installed copy |
| Agent adapter flags | checked against `--help` of Claude Code 2.1.353, Codex CLI 0.179.0, Gemini CLI 0.74.1, OpenCode 1.19.6, Amp and mini-SWE-agent 3.1.0 (no model call) |
| Live builds through adapters | **not run**: needs your account and key |
| Model providers | wire formats tested against a local mock only; **no live call** |
| macOS, Python 3.9 | full self-test passed on GitHub's runners (macOS 3.9 and 3.13, Linux 3.9), 20 Dec 2026 |
| Windows | `./aidlc try` passed on GitHub's runners (3.9 and 3.13); the full self-test has **not completed** there yet |
| `get.ps1` | written, **not run** |
| Root workflows | `ci` ran on Linux, macOS and Windows; all three workflows now run only when started by hand ([CI](docs/maintainers/ci.md)) |
| Real projects | one pilot on an older version (3.4); v4 has not run on a real backlog yet |

## Documentation

| Start here | Go deeper | Take part |
|---|---|---|
| [Getting started](docs/getting-started.md) | [Architecture](docs/architecture.md) | [Contributing](CONTRIBUTING.md) |
| [Your first governed change](docs/tutorials/first-governed-change.md) | [The context layer](docs/context-layer.md) | [Good first contributions](docs/contributing/good-first-contributions.md) |
| [Concepts](docs/concepts.md) | [Fast lane and batches](docs/guides/fast-lane.md) | [Testing task list](docs/contributing/testing-tasks.md) |
| [Use cases](docs/use-cases.md) | [Agents, MCP and model providers](docs/guides/agents-mcp-providers.md) | [Feedback](docs/feedback.md) |
| [Examples](docs/examples.md) | [Evaluation and hold-out tests](docs/guides/evaluation-and-holdout.md) | [Roadmap](ROADMAP.md) |
| [Troubleshooting](docs/troubleshooting.md) | [Best practices](docs/best-practices.md) | [Security](SECURITY.md) |
| [FAQ](docs/faq.md) | [Design decisions](docs/design/DECISIONS.md) | [Code of conduct](CODE_OF_CONDUCT.md) |

Reference: [FEATURES.md](FEATURES.md) (439 features with status), [COMPARISON.md](COMPARISON.md) (109 approaches),
[CHANGELOG](aidlc-kit/CHANGELOG.md), and the process documents in [`aidlc-kit/.aidlc/process/`](aidlc-kit/.aidlc/process/).
All docs: [docs/README.md](docs/README.md).

## Repository layout

| Path | What |
|---|---|
| [`aidlc-kit/`](aidlc-kit/) | the kit: this is what gets copied into your repository (verified by `KIT_MANIFEST.json`) |
| [`docs/`](docs/) | developer documentation |
| [`get.sh`](get.sh), [`get.ps1`](get.ps1) | one-line installers |
| [`releases/`](releases/) | zips of earlier releases (v2 to v3.5) |
| [`scripts/`](scripts/) | maintainer scripts (regenerate the FEATURES.md summary) |
| [`.github/`](.github/) | CI for this repository, issue forms and the pull request template |

## Licence and credits

MIT, see [LICENSE](LICENSE). Methodology roots: AWS Labs
[aidlc-workflows](https://github.com/awslabs/aidlc-workflows) (MIT-0). The built-in agent loop is a stdlib port of
[mini-SWE-agent](https://github.com/SWE-agent/mini-SWE-agent)'s loop (MIT). Other sources are listed in
[`aidlc-kit/INSTALL.md`](aidlc-kit/INSTALL.md#licence-credits-and-sources) and [COMPARISON.md](COMPARISON.md).

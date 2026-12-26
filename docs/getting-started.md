# Getting started

**Bottom line:** you need bash, git and Python 3.9+. Run `./aidlc try` first (one minute, no key), install into your
repository with one command, run `./aidlc init`, then learn five commands. A model key is optional: everything up to
"an agent builds the change" works without one, and your agent (Claude Code, Codex, …) can use its own account.

## 1. Requirements

| Need | Why | Check |
|---|---|---|
| bash | every gate and verify command runs through bash (Git Bash on Windows, never `cmd.exe`) | `bash --version` |
| git 2.30+ | state, branches, worktrees, diffs | `git --version` |
| Python 3.9+ | the kit is stdlib-only Python | `python3 --version` |
| An agent (optional) | Claude Code, Codex CLI, Gemini CLI, OpenCode, Aider, Goose, Cursor agent, Amp, OpenHands, mini-SWE-agent, or any MCP client | `./aidlc harness agents` |
| A model key (optional) | only for `fast plan` (planner), the reviewer panel, the built-in `micro` builder, or embeddings | `./aidlc models list` |

Nothing is installed with pip. Your project's own test tools (pytest, jest, go test, …) are what the gates run. To run aidlc's own self-test, install pytest first: the bundled sample project's tests use it.

## 2. See the loop before you install anything

```bash
git clone https://github.com/Kishoraditya/aidlc
cd aidlc/aidlc-kit
./aidlc try            # add --pause to step through it, --keep to keep the sample repo
```

Expected ending:

```text
✅ 7/7 steps as expected in 14s.
```

If a step shows ❌, run `./aidlc issue-report` and open a bug report: `aidlc try` is the promise the docs make.

## 3. Install into your repository

```bash
cd your-repo                          # must be a git repository
curl -fsSL https://raw.githubusercontent.com/Kishoraditya/aidlc/main/get.sh | bash
# or, from a clone:   bash /path/to/aidlc/aidlc-kit/install.sh .
# or, a pinned tag:   curl -fsSL …/get.sh | bash -s -- --ref v4.1.0
```

What the installer does:

1. Verifies every kit file against `KIT_MANIFEST.json` and refuses a downgrade.
2. Copies the kit (`aidlc`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.aidlc/`, hooks, workflows). An existing file of
   yours is never overwritten: the kit's version is written next to it as `*.aidlc-new` for you to merge.
3. Appends once to `.gitignore`, `.gitattributes` and `README.md`, links the skills into `.claude/skills/`, and sets
   the git commit template.

Windows: open PowerShell in your repository and run
`irm https://raw.githubusercontent.com/Kishoraditya/aidlc/main/get.ps1 | iex`, then use `.\aidlc.cmd` or Git Bash.

## 4. Initialise

```bash
git add -A && git commit -m "chore: install aidlc"
./aidlc init
git add -A && git commit -m "chore: aidlc init"
./aidlc
```

`init` runs 15 checks: your stack, existing AI instructions, build and test commands, CI, architecture boundaries,
installed agents, secrets and risky paths, the sandbox, a baseline run of your tests, readiness score, blockers, and
what needs a human approval. `./aidlc` with no arguments then prints the readiness score, critical blockers and the
single next action.

Look at the gates it configured in `.aidlc/config.json` (`gates`). Your unit test command is usually right; fix it
there if not.

## 5. The five commands

```bash
./aidlc commands            # lead and builder views; --for reviewer|ci|maintainer; --all for everything
```

| You | Command | What it does |
|---|---|---|
| lead | `./aidlc plan "<request>"` | turns a request into draft task contracts (goal, scope, criteria, touches) |
| lead | `./aidlc approve plan all --by human:<you>` | Gate 1: plans that pass `plan lint` become ready |
| builder | `./aidlc build-and-test next` | claims the next ready task and writes its context package; run it again after building |
| lead | `./aidlc approve TASK --by human:<you>` | Gate 2: approve a verified, evaluated change |
| lead | `./aidlc outcomes` | lead time, review wait, fix rounds, cost and drift |

There are about 130 commands; you do not need them to start. The rest are for audits, CI and the harness.

## 6. Your first real task

Follow [the tutorial](tutorials/first-governed-change.md). In short:

```bash
./aidlc task new --title "Add CSV export" --touches "src/reports/export.py,tests/test_export.py" --risk S
$EDITOR .aidlc/state/tasks/TASK-0001/contract.md          # goal, scope, approach, test plan
$EDITOR .aidlc/state/tasks/TASK-0001/acceptance.json      # ≥2 criteria, one a failure path, each with a targeted verify command
./aidlc plan lint                                         # until it passes
./aidlc approve plan all --by human:you
./aidlc build-and-test next                               # hand the context package to your agent
# … the agent implements and commits with a "Task: TASK-0001" trailer …
./aidlc build-and-test next                               # verify → evaluate → awaiting approval
./aidlc approve TASK-0001 --by human:you
```

## 7. Connect your agent

Pick one:

- **MCP** (Claude Code, Codex, Cursor, Gemini CLI, VS Code, any MCP client): `./aidlc mcp config claude` prints the
  server entry. The agent gets `aidlc_next`, `aidlc_task_card`, `aidlc_read`, `aidlc_submit` and more; there is no
  approve tool.
- **Headless adapter**: `./aidlc harness setup --builder claude` (or `codex`, `gemini`, `opencode`, `aider`, `goose`,
  `cursor`, `amp`, `openhands`, `mini`), then `./aidlc harness run --task TASK-0001`. Check the flags first with
  `./aidlc harness flags`.
- **Interactive**: run `./aidlc build-and-test next` yourself and point your agent at the context package it prints.

Details: [Agents, MCP and model providers](guides/agents-mcp-providers.md).

## 8. Optional: model roles

Only needed for `fast plan`, the reviewer panel, the `micro` builder and embeddings.

```bash
export ANTHROPIC_API_KEY=…                                  # each provider's usual variable
export AIDLC_MODEL_PLANNER=anthropic/<model-id>
export AIDLC_MODEL_REVIEWER=openai/<model-id>              # a different family from the builder is better
./aidlc models check && ./aidlc models test --role planner # one short call on your account
```

Or set `models.roles` in `.aidlc.local/config.json` (machine-local, never committed). aidlc has no model id built in.

## 9. Bring an existing plan

```bash
./aidlc spec detect                  # Spec Kit, Kiro, OpenSpec, BMAD, Taskmaster, GSD, plan JSON
./aidlc spec import --dry-run        # then without --dry-run: draft contracts, still subject to plan lint and Gate 1
```

## 10. Upgrade, roll back, remove

```bash
./aidlc upgrade --from /path/to/new/aidlc-kit      # files you edited get *.aidlc-new; --dry-run first
./aidlc upgrade --rollback                         # restore the pre-upgrade snapshot
./aidlc eject                                      # dry run; --yes removes the harness, keeps tasks/ADRs/docs as plain files
```

## Next

- [Concepts](concepts.md) explains gates, risk classes and evidence.
- [Best practices](best-practices.md) covers the first two weeks.
- Stuck? [Troubleshooting](troubleshooting.md), then `./aidlc issue-report`.

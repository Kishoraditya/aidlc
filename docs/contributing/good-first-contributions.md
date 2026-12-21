# Good first contributions

**Bottom line:** you do not need to know the codebase to help. Most of these tasks are understanding, running and
reporting; each says how long it takes, what you need and what "done" looks like. Pick one, comment on (or open) the
matching issue so nobody duplicates it, and ask questions in the issue: there are no silly ones.

Labels on GitHub: `good first issue`, `test-report`, `docs`, `adapter`.

## Understanding (30 to 60 minutes each)

| # | Task | You need | Done when |
|---|---|---|---|
| U1 | Run `./aidlc try --pause` and write down every step whose "why" line you did not understand | Python 3.9+, git | an issue listing the unclear steps, with the wording you expected |
| U2 | Follow [getting started](../getting-started.md) in a scratch repository; note every place you had to guess | a scratch repo | a docs issue or PR fixing those places |
| U3 | Read [concepts](../concepts.md) and the [architecture](../architecture.md) diagram; explain the pipeline in your own words in five sentences | — | a discussion post; we use the best ones to improve the docs |
| U4 | Pick one process document in `aidlc-kit/.aidlc/process/` and check that the commands it names exist (`./aidlc <cmd> --help`) | — | an issue listing stale commands, or none |
| U5 | Check five rows of [COMPARISON.md](../../COMPARISON.md) against their sources | a browser | an issue with corrections and dates, or "checked, still right" |

## Testing (1 to 3 hours each)

Every scenario in the [testing task list](testing-tasks.md) is a contribution. The most wanted:

| # | Task | You need |
|---|---|---|
| T1 | S1 install and first run on **Windows** (Git for Windows) | Windows |
| T2 | S1 on **macOS** | a Mac |
| T3 | S4 one adapter end to end with your agent (Claude Code, Codex, Gemini CLI, …) | that agent, your account |
| T4 | S5 `models test` for your provider | a key, a few cents |
| T5 | S8 `aidlc try` inside your own repository's CI | GitHub Actions or similar |
| T6 | `./aidlc harness flags` with Aider, Goose, Cursor agent or OpenHands installed | that CLI |

## Small code changes (2 to 4 hours, with a test)

| # | Task | Where |
|---|---|---|
| C1 | add a read tool to the shell-read parser (for example `less +F`, `tac`, `zcat`) with a test case | `taskbound.shell_reads`, `test_v41.TestShellReads` |
| C2 | a clearer message when `plan lint` finds a whole-suite verify command (show the criterion and a targeted example) | `planq.py` |
| C3 | `./aidlc commands --for` a new role (for example `security`) with five commands | `support.py` |
| C4 | an adapter for an agent CLI aidlc does not drive yet, with its flags in `--help` checked | `harness.py` `ADAPTERS` |
| C5 | `./aidlc feedback --json` output | `support.py` |

Before you start a code task, read [CONTRIBUTING.md](../../CONTRIBUTING.md) (stdlib only, a test for every change,
`./aidlc kit manifest`).

## How to ask for help

Comment on the issue with what you tried and what you saw. If you are blocked for more than an hour, say so: that is
useful information about the docs.

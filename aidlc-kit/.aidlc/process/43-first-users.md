# 43. First users (v4.1): a ten-minute first run, hidden tests, shell-read boundaries, bisection, support

**Bottom line:** v4.1 changes nothing about what is governed. It makes the governance visible in ten minutes
(`aidlc try`), closes three gaps the comparison of 100 tools found (tests the builder can read, reads through the
shell, a failing batch with no culprit), and gives users and maintainers a way to talk without telemetry.

| Need | Command | Module | Notes |
|---|---|---|---|
| See the whole loop before installing anything in your repo | `./aidlc try` | `tryout.py` | sample calculator, no model or key; `--pause` for a live demo |
| Know which five commands matter | `./aidlc commands` | `support.py` | per role: lead, builder, reviewer, ci, maintainer |
| Tests the builder cannot read or game | `./aidlc holdout add|list|run` | `holdout.py` | written by a human, run by the evaluator, reported by id and EARS |
| Keep shell reads inside the task | guard hook | `taskbound.shell_reads`, `policy/guard.py` | `context.enforce_reads` applies; hold-out paths always refused |
| Find what broke a batch | `./aidlc fast bisect [--gate G] [--drop]` | `bisect_batch.py` | worktrees, cherry-picks by Task trailer, halves, interactions |
| Tell the maintainers how it went | `./aidlc feedback` | `support.py` | counts and medians only, written locally, nothing sent |
| Report a bug with what is needed | `./aidlc issue-report [--cmd …]` | `support.py` | secrets, e-mails, user name and repo path removed |
| Notice an agent CLI that changed its flags | `./aidlc harness flags` | `harness.py` | weekly in the aidlc repository's CI |

## Hold-out tests

Put criteria in with `./aidlc holdout add TASK --ears "WHEN … THE … SHALL …" --verify "<command>"` (a human; agent
sessions are refused). Put any test file the command runs under `.aidlc/holdout/` (or add globs to config
`holdout.paths`). The evaluator runs every hold-out criterion before the human review; one failure is a blocker. Output
stays in `.aidlc.local/holdout/` on the machine that ran it. A builder can still run arbitrary code: for untrusted
headless runs, use a sandbox profile that hides `.aidlc/holdout/` (process 17).

## Shell reads

The parser covers the common read tools and `< file`. It skips the first positional argument of tools whose first
argument is a pattern or script (grep, rg, sed, awk, jq). It does not expand variables or globs and does not see files
opened by code. A folder search is allowed unless the folder contains `.aidlc/holdout/` and the command does not
exclude it.

## Bisection

For n tasks and k culprits, about 2·k·log2(n) gate runs. Subsets that fail to cherry-pick count as failing. If the
gate fails on the merge base itself, no task is blamed. If every task's own commits pass, the failure is reported as
coming from shared or state commits, or a flaky gate. `--drop` reverts the culprit's commits in one revert commit and
returns the task to the queue; it never rewrites history, approves, merges or pushes.

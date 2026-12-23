# Troubleshooting, and the trials and errors behind it

**Bottom line:** most problems are one of four things: you are running a human command from a shell where
`AIDLC_AGENT` is set, the evidence is stale because a file changed after verification, the plan still holds template
text, or a path is outside the task's boundary. The message says which. If it does not, run `./aidlc doctor`, then
`./aidlc issue-report --cmd "<the command>"` and open a bug report with the file it writes.

## First steps for any problem

```bash
./aidlc doctor                 # health of the install (doctor --repair offers fixes)
./aidlc explain TASK-0007      # why a task is in its state, and what it waits for
./aidlc status                 # tasks per state, the approval queue, what is next
./aidlc issue-report --cmd "./aidlc build-and-test next --task TASK-0007"   # a scrubbed bundle for a bug report
```

## Messages you will see

| Message (start of it) | What it means | What to do |
|---|---|---|
| `approvals/overrides are human-only (… is set: this looks like an agent session)` | your shell has `AIDLC_AGENT` or an agent harness's marker (such as `CLAUDECODE`) set, for example because you ran the command from inside the agent | run it in your own terminal, outside the agent (or `unset AIDLC_AGENT AIDLC_TASK AIDLC_ROLE` in a shell you opened yourself) |
| `cannot approve: verification is not fresh (files changed since verification …)` | the approval would not match the code you would approve | `./aidlc verify TASK` (or `build-and-test next`) then approve |
| `Goal is empty or still the template`, `Scope 'In:' is empty …` | Gate 1 found template text | write the section; `./aidlc plan lint TASK` shows every gap at once |
| `… a failure path …` / `whole-suite verify` | criteria need one failure-path criterion, and from M a targeted test per criterion | add an `IF … THEN … SHALL` criterion; point `verify` at one test |
| `evaluation blocked the task: scope: changed outside touches: …` | the change touched a file the plan did not allow | remove that edit from the task's commits, or ask a human to change `touches` (a plan change) |
| `evaluation blocked …: criteria: verification not fresh` | evidence is older than the code | run the pipeline again; since v4.1 it re-verifies automatically |
| `… outside the read boundary: expand with a reason …` | the agent tried to read a file the task does not need | `./aidlc retrieval expand TASK PATH --reason "…"`, or follow the card |
| `… hold-out acceptance material …` | something tried to read a hold-out test | expected for builders; humans read them outside an agent session |
| `kit verification failed: modified or missing: …` | the kit you are installing from was edited or is incomplete | download it again; if you are developing the kit, run `./aidlc kit manifest` after your change |
| `downgrade refused: kit X < installed Y` | installing an older kit over a newer one | use the newer kit, or `AIDLC_ALLOW_DOWNGRADE=1` if you really mean it |
| `no eligible task (nothing ready, all blocked, or duplicates)` | no task passed Gate 1, or dependencies are not integrated | `./aidlc plan lint`, `./aidlc approve plan all --by human:you`, `./aidlc waves` |
| `approve plan all` refused with a `git pull` hint | your copy is behind origin, or nothing is waiting for approval | `git pull`, then try again |
| `R-class work never runs above L2` | regulated work keeps a human in the loop | expected; build R tasks interactively |
| `no model configured for role 'planner' …` | `fast plan`, the reviewer panel or `micro` need a model | set `AIDLC_MODEL_<ROLE>` or `models.roles` ([guide](guides/agents-mcp-providers.md#model-roles)) |

## Trials and errors: what we hit while building and testing v4 and v4.1

These are real problems found on 19 Dec 2026 while dry-running the docs and `aidlc try`. Each is fixed or explained
here so you do not lose time on it.

| What we saw | Cause | Fixed in | If you see it on an older version |
|---|---|---|---|
| A task the evaluator sent back kept failing with "verification not fresh", forever | the resumed run skipped the verify step because it was marked done in the earlier run | v4.1 (B13) | `./aidlc resume --abort`, then `./aidlc build-and-test next` starts a fresh run |
| `./aidlc outcomes` always showed 0 scope vetoes and 0 halts | the drift table read event fields from the wrong place | v4.1 (B14) | upgrade; counts from v4.0 runs are kept and now show |
| A fresh install showed 3 "weakened-test findings" | the kit's own test files counted as your project's changes | v4.1 (B15) | upgrade, or ignore findings under `.aidlc/tests/` |
| On a machine with Docker, every headless build failed with "agent failed 3× (unknown)" | auto mode ran the agent inside a container image with no git and no agent CLI | v4.1 (B16) | set `"sandbox": {"backend": "ns"}` (or `bwrap`), or set `sandbox.image` to an image that has git and your agent CLI |
| On Windows, `./aidlc try` or the installer stopped with `UnicodeEncodeError: 'charmap' codec` | the console's cp1252 encoding cannot print ✅ | v4.1 (B17) | run `export PYTHONUTF8=1` in Git Bash first |
| `./aidlc garden` stopped with `Invalid isoformat string: '...Z'` on Python 3.9 or 3.10 | those versions cannot read a trailing `Z` | v4.1 (B17) | use Python 3.11+ |
| `./aidlc restore` stopped with `extractall() got an unexpected keyword argument 'filter'` | your Python 3.9 patch release predates tarfile's safety filter | v4.1 (B17) | upgrade Python, or `tar -xzf` the snapshot by hand after checking its contents |
| GitHub showed the `release` workflow as failed on every push | a YAML error in `release.yml`, so GitHub could not read its trigger | v4.1 | cosmetic: no release ran |
| The Codex adapter failed with an unknown option `--full-auto` | codex-cli 0.179 removed the flag | v4.1 (adapter now `--sandbox workspace-write`) | `./aidlc harness flags` shows which adapters are affected |
| The installer said "AI-DLC v3 installed" on a v4 kit | a stale message | v4.1 | cosmetic |
| `pip install aider-chat` failed on Python 3.13 (`pkgutil.ImpImporter`) | Aider's pinned dependencies predate 3.13 | not ours | install Aider with Python 3.12 or `pipx --python 3.12`; the aidlc adapter only needs `aider` on `PATH` |
| A drive-by edit stayed a scope violation after it was reverted in a new commit | the scope check looks at every commit of the task, not only the net diff | by design | remove the edit from the task's commits (amend or squash) so the history matches the plan |
| The unit gate failed on a machine without pytest | `init` picked `python3 -m pytest -q` for a Python repo | by design | install pytest, or change the `unit` gate command in `.aidlc/config.json` |

## Platform notes

- **Windows.** Use Git for Windows; aidlc runs every command through Git Bash, never `cmd.exe` and never the WSL
  stub. `.gitattributes` keeps LF line endings; hashes ignore CRLF. On 20 Dec 2026 `./aidlc try` passed on GitHub's
  Windows runners (Python 3.9 and 3.13); the full self-test has not yet completed there. Please send a
  [platform test report](contributing/testing-tasks.md#s3-platform-check).
- **macOS.** The full self-test passes on GitHub's macOS runners with Python 3.9 and 3.13 (20 Dec 2026), using the
  `sandbox-exec` backend. `./aidlc sandbox status` shows which backend is active and its strength.
- **Python 3.9.** The full self-test passes on Python 3.9 (Linux 3.9.25, macOS 3.9.13) and 3.13 (20 Dec 2026).

## Git and state

| Problem | Fix |
|---|---|
| The ledger forked after a merge (`ledger verify` fails) | `./aidlc ledger rebase` re-chains it; the merge driver normally prevents this (`./aidlc git-setup`) |
| State commits clutter history | `state.commit: gate` (default since v3.5) makes one state commit per task, one per batch |
| An approval was lost after merging main | an approval survives a merge when the task's own changes are identical; otherwise verify and approve again |
| Upgrading from 3.4 or older did not update workflows | run `./aidlc upgrade --from <kit>` twice (the first pass runs the old upgrader) |
| You want aidlc out of the repository | `./aidlc eject` (dry run), then `--yes`; tasks, ADRs and docs stay as plain files |

## Still stuck

1. `./aidlc issue-report --cmd "<the failing command>"` writes `.aidlc.local/issue-report-….md` with secrets,
   e-mails, your user name and the repo path removed. Read it.
2. Open a [bug report](https://github.com/Kishoraditya/aidlc/issues/new/choose) and attach it.
3. Security problem (an agent approving, a boundary escape, a ledger edit going unnoticed)? Do not open a public
   issue: see [SECURITY.md](../SECURITY.md).

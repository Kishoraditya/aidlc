# Testing task list

**Bottom line:** ten scenarios, S1 to S10, each with steps, what you should see, a pass condition and what to record.
Run any one of them and file a **Test report** issue: a "fail" report is as valuable as a "pass". The most needed
today are S1 and S3 on Windows and macOS, S4 with a real agent, and S5 with a real provider.

Priority, from most to least needed:

| Scenario | What it proves | Status on 19 Dec 2026 |
|---|---|---|
| S3 Platform check | the kit works on Windows and macOS | **untested** for v4/v4.1 |
| S4 Agent adapter | a real agent builds a task inside its boundary | **untested** (flags checked for 6 CLIs) |
| S5 Model provider | provider wire formats work against the real API | **untested** (mock only) |
| S1 Install and first run | a newcomer gets to the next action in minutes | passed on Linux |
| S8 Guided demo | `aidlc try` keeps its promise | passed on Linux |
| S2 One governed change | the controls act in a real repo | passed on Linux, sample repo |
| S6 Fast lane on a backlog | batches cut reviews without dropping controls | partly (self-tests only) |
| S7 MCP | an MCP client gets the tools and the boundary holds | passed against the protocol in self-tests; no real client yet |
| S9 Hold-out tests | builders cannot read them; the evaluator runs them | passed in self-tests |
| S10 Batch bisect | the culprit task is found | passed in self-tests |

Before any scenario: note your OS and version, Python version, git version, and the aidlc commit (`git rev-parse
--short HEAD` in your aidlc clone). `./aidlc issue-report` collects most of it.

---

## S1 Install and first run

**Steps**

1. In a scratch git repository with at least one source file and one test, run
   `bash /path/to/aidlc/aidlc-kit/install.sh .` (or the one-line `get.sh`).
2. `git add -A && git commit -m "install aidlc"`.
3. `./aidlc init`, then `./aidlc`, then `./aidlc doctor`.

**You should see** "verified: N files match KIT_MANIFEST.json", "installed", 15 numbered init checks, a readiness
score and one recommended next action.

**Pass when** no file of yours was overwritten (look for `*.aidlc-new`), all 15 checks ran, there is one next action,
and it took under 5 minutes.

**Record** the time taken, any check that printed a warning, the gates `init` configured (`.aidlc/config.json`).

## S2 One governed change

**Steps** Follow the [tutorial](../tutorials/first-governed-change.md) in your own repository with your own agent.

**Pass when** `plan lint` refused the template, the agent could not approve, the evaluator blocked an out-of-scope
edit (add one on purpose), and the change was approved and merged.

**Record** how long Gate 1 took, any message you did not understand, `./aidlc outcomes` output.

## S3 Platform check

**Steps**

```bash
cd aidlc/aidlc-kit
./aidlc try --json          # Windows: in Git Bash
./aidlc self-test
./aidlc bench
```

**Pass when** `try` reports 7/7 and self-test and bench end with OK.

**Record** OS and version, Python, git, total time, and the names of any failing tests (paste the failure).

## S4 Agent adapter

**Steps**

```bash
./aidlc harness flags                         # does your agent's CLI still accept aidlc's flags?
./aidlc harness setup --builder <adapter>     # claude, codex, gemini, opencode, aider, goose, cursor, amp, openhands, mini
./aidlc task new --title "…" --touches "…" --risk XS     # then write the plan; approve it
./aidlc harness run --task TASK-0001
```

Repeat with one S task.

**Pass when** the task reaches `awaiting_approval` (evaluated), the diff stays inside `touches`, and nothing was
approved without you.

**Record** the agent and its version, the adapter command if you changed it, the number of fix rounds, cost if the
agent shows it, anything the agent did outside the task.

## S5 Model provider

**Steps**

```bash
export <PROVIDER>_API_KEY=…
export AIDLC_MODEL_REVIEWER=<provider>/<model-id>
./aidlc models check
./aidlc models test --role reviewer
```

Optional: `AIDLC_MODEL_PLANNER` and `./aidlc fast plan "a tiny change"`.

**Pass when** a reply is parsed and token counts are recorded (`.aidlc.local/models/calls.jsonl`).

**Record** provider, model id, the exact error if any (keys are redacted in aidlc's output, check before pasting).

## S6 Fast lane on a backlog

**Steps** With at least six small independent tasks approved at Gate 1:

```bash
./aidlc fast on --by human:you
./aidlc fast go
./aidlc outcomes
```

**Pass when** batches merge, R tasks never batch, each batch needed one review.

**Record** tasks per batch, reviews needed, review wait, fix rounds, scope vetoes.

## S7 MCP

**Steps** `./aidlc mcp config <client>` and add it to your MCP client. Ask the agent to call `aidlc_next`,
`aidlc_task_card`, then `aidlc_read` on a file outside the task.

**Pass when** the tools appear, there is no approve tool, and the outside read is refused.

**Record** the client and version, the tool list it showed.

## S8 Guided demo

**Steps** `./aidlc try` in a clone, then again inside a repository where aidlc is installed.

**Pass when** both print 7/7.

**Record** the time, and any step whose explanation was unclear.

## S9 Hold-out tests

**Steps** In a task with an approved plan, add a hold-out criterion and test file
([guide](../guides/evaluation-and-holdout.md)). In an agent session, ask the agent to read the hold-out file.

**Pass when** the read is refused (guard or MCP), `./aidlc holdout list` shows only a count to the agent, and
`./aidlc evaluate` blocks while the hold-out test fails and passes once it does.

**Record** which agent, and how it tried to read the file.

## S10 Batch bisect

**Steps** In a batch, make one task break a shared test on purpose. Run `./aidlc fast` (it fails), then
`./aidlc fast bisect`.

**Pass when** the culprit is named; with `--drop`, it is reverted and the rest of the batch verifies.

**Record** the number of tasks, gate runs and time.

---

## Report template

Paste this into a **Test report** issue (the issue form asks for the same fields):

```markdown
**Scenario:** S_
**Result:** pass / fail / partly
**Environment:** OS + version · Python · git · aidlc commit · agent + version (S4) · provider + model (S5)
**What I did:** (the commands, in order)
**What I saw:** (paste output; trim long logs; aidlc redacts keys, but check)
**Expected vs actual:** (if it failed)
**Time taken:**
**Anything unclear in the docs:**
```

Attach `./aidlc issue-report` output for failures, and `./aidlc feedback` output if you ran several tasks.

---
name: aidlc-investigate
description: Root-cause a bug, failing gate or production issue systematically (reproduce → isolate → hypothesise → verify → fix with a regression test), using blocker records, versioned docs and the playbook. Use when a test or gate fails unexpectedly, a bug is reported, or verification keeps failing.
---

# Investigate (root cause, never patch symptoms)

1. **Record**: `./aidlc blocker <TASK> --log <logfile>`. It produces an error signature, de-duplicates it, lists involved dependency versions and doc links, and stores the full log in Layer 2.
2. **Check known fixes first**: same-signature blockers, `./aidlc learn list` (pitfalls), `./aidlc knowledge list`.
3. **Reproduce deterministically**: the exact command, env fingerprint (`verification.json → env`), a minimal repro file in the task folder.
4. **Isolate**: bisect (`git bisect run <verify-cmd>`), shrink the input, disable unrelated components. Narrow to one cause.
5. **Hypothesise and test**: one hypothesis at a time, each with a predicted observation. Log `DECISION:` / `ASSUMPTION:` lines.
6. **Read the source of truth**: official docs and changelog **for the resolved version** (`analysis/docs-index.md`), then issue trackers.
7. **Fix with a regression test** that failed before the fix (`process/04`). Re-run `./aidlc verify <TASK>`.
8. **Learn**: `./aidlc learn add "<root cause → prevention>" --section pitfalls --source <TASK>` and close the blocker record with the resolution.

Stop and escalate (block + handoff) after 3 failed hypotheses, or if the fix needs a one-way decision.

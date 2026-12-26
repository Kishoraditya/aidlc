# Design note: task state outside product commits, and a global install

Status: proposal, not built (December 2026). Tracked as [BL-013](../../backlog/BL-013-keep-task-state-outside-product-commits.md).
Both changes touch how evidence and approvals are bound to commits, so they need a design that keeps `aidlc audit`
and `aidlc approval check` giving the same answers before any code changes.

## The problem

Task state (contract, acceptance, logs, context package, evidence, ledger lines) is committed on the task branch
with the product change. An outside audit measured 1,264 lines of state for a 14-line product change. Reviewers see
noise, and teams that do not squash-merge keep it in history.

## Why it is not a quick move to `.aidlc.local/`

`.aidlc.local/` is gitignored and per developer. Three things read the state from git today:

1. **Approval binding.** `approval-binding.json` records the diff hash and the task directory's hashes. A second
   machine (CI, a reviewer) must see the same files to re-check the binding.
2. **Evidence bundles.** `aidlc evidence bundle` hashes files in the task directory and chains the bundle into the
   ledger. A bundle that names files nobody else has cannot be verified.
3. **PR-sourced approvals** (`approval.source: pr`). CI reads the task's state from the PR head to check CODEOWNERS
   approval.

Moving state to an ignored folder breaks all three for everyone but the author.

## Options

| Option | How | Keeps audit working? | Cost |
|---|---|---|---|
| A. Split commits (recommended first step) | state goes in its own commit on the task branch, marked `aidlc-state:`; the PR view and `aidlc review` hide it; squash-merge folds it away | yes, nothing moves | S |
| B. State branch | state lives on `aidlc/state` (or `refs/aidlc/*`), the product branch carries one pointer file with the state commit's hash | yes, if CI fetches the ref | M |
| C. git notes | state attached to product commits as notes | partly: notes are not pushed or fetched by default, and many hosts do not show them | M |
| D. `.aidlc.local/` only | ephemeral files (context packages, run logs, caches) move out of git; binding inputs stay | yes for the files that stay | S |

Recommendation: do D now for files no check reads (context packages, retrieval caches, crash files, run logs), then A.
Keep B as the option for teams that want product branches with no state at all, behind a config flag, with a
self-test that runs one task in each mode and compares `aidlc audit` output (BL-013's acceptance criterion).

## Global install

Today every repo carries its own copy of the CLI under `.aidlc/cli/`. That makes the repo self-contained (CI and new
clones need nothing installed) and pins the rules a task was approved under to the repo's history.

A global install (one CLI on `PATH`, only state and config in the repo) would cut about 100 files from each repo.
The cost is that the rules in force are no longer in the repo: a task approved under kit 4.1 could be re-checked by a
machine running 4.3. The design would need:

- the repo to pin a kit version and hash in `.aidlc/framework.lock` (it already records one), and the global CLI to
  refuse to run against a lock it does not match, or fetch that version;
- CI to install the pinned version, not the latest;
- `aidlc audit` to report the CLI's hash next to the policy hash.

Until then, the `solo` install profile is the lighter option, and `aidlc export TASK` covers working on a task from
another folder.

# CI for this repository (maintainers)

**Bottom line:** since 20 Dec 2026 the workflows in `.github/workflows/` run only when a maintainer starts
them by hand. Nothing runs on a push, a pull request, a tag or a schedule, so nothing uses Actions minutes unasked.
Start a run from the Actions tab, or turn the automatic triggers back on as below.

## Run a workflow by hand

Actions tab → pick the workflow → **Run workflow** → choose the branch (or tag) under "Use workflow from".

| Workflow | What it does | Inputs |
|---|---|---|
| `ci` | manifest check, `aidlc try`, full self-test | `matrix` off: Linux, Python 3.13 only. On: Linux, macOS and Windows × Python 3.9 and 3.13. `os`: limit the matrix, for example `["windows-latest"]` |
| `agent-flags` | installs the agent CLIs and runs `./aidlc harness flags` | none |
| `codeql` | CodeQL code scanning (Python and workflow files, security-extended queries); results under Security → Code scanning | none |
| `release` | on a `v*` tag only: VERSION check, self-test, zip, checksums, file list, draft release | pick the tag; on a branch it stops at the VERSION check |

From a terminal: `gh workflow run ci --ref <branch> -f matrix=true -f os='["windows-latest"]'`.

## Turn the automatic runs back on

Each file has its original triggers as comments under `on:`. Remove the `#` from those lines:

- `ci.yml`: `pull_request:` (Linux on every pull request) and `push: branches: [main]` (full matrix on main).
- `agent-flags.yml`: the weekly `schedule:` (Mondays 06:17 UTC).
- `release.yml`: `push: tags: ["v*"]` (a draft release for each pushed tag).
- `codeql.yml`: `push` to main, `pull_request` and a weekly `schedule` (Mondays 04:23 UTC).

## Minutes

While the repository is private, GitHub counts macOS minutes 10× and Windows 2× against the free allowance, and a
full matrix run is about 20 to 30 minutes of runner time before that multiplier. Public repositories get standard
runners free. If GitHub refuses to start jobs with "recent account payments have failed or your spending limit needs
to be increased", the fix is in the account's Billing settings, not in the code.

## Status of the last runs (20 Dec 2026, PR #4)

- Linux (Python 3.13 and 3.9) and macOS (3.13 and 3.9): the full self-test passed.
- Windows (3.9 and 3.13): `./aidlc try` passed. The full self-test has not completed there yet; the last fix (Git
  Bash for the test helper) has not been run.

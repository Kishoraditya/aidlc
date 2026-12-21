# CI for this repository (maintainers)

**Bottom line:** the workflows in `.github/workflows/` run automatically again since 21 Dec 2026. This repository is
public, so GitHub's standard runners cost nothing. Every workflow can also be started by hand.

## What runs when

| Workflow | Runs on | What it does |
|---|---|---|
| `ci` | every pull request (Linux, Python 3.13); every push to `main` (Linux, macOS, Windows × Python 3.9 and 3.13); by hand | manifest check, `aidlc try`, full self-test |
| `codeql` | every pull request; every push to `main`; Mondays 04:23 UTC; by hand | CodeQL code scanning (Python and workflow files, security-extended queries); results under Security → Code scanning |
| `agent-flags` | Mondays 06:17 UTC; by hand | installs the agent CLIs and runs `./aidlc harness flags` |
| `wiki` | a push to `main` that changes docs or root Markdown; by hand | rebuilds the wiki from `docs/` and the root files (`scripts/build_wiki.py`) |
| `backlog-sync` | a push to `main` that changes `backlog/BL-*.md`, `.github/labels.yml` or the script; pull requests touching them (tests and dry run only); by hand | one issue per backlog task, labels from `.github/labels.yml` ([project board](project-board.md)) |
| `backlog-from-board` | a backlog issue assigned, unassigned, closed or reopened; a planned task labelled `accepted`; by hand | updates task files from the board in one bot pull request ([project board](project-board.md)) |
| `release` | a pushed `v*` tag; by hand | VERSION check, self-test, zip, checksums, file list, draft release |

The full matrix stays off pull requests to keep them quick. To run it on a branch: Actions tab → `ci` → **Run
workflow** → tick `matrix`, or from a terminal:

```bash
gh workflow run ci --ref <branch> -f matrix=true                      # Linux, macOS and Windows
gh workflow run ci --ref <branch> -f matrix=true -f os='["windows-latest"]'
```

## Pausing the automatic runs

To go back to runs by hand only, comment out the trigger lines under `on:` in each file and keep
`workflow_dispatch:`. Do this on a private fork or copy: there, macOS minutes count 10× and Windows 2× against the
free allowance, and a full matrix run is about 20 to 30 minutes of runner time before that multiplier.

Dependabot (`.github/dependabot.yml`) opens a weekly pull request when a pinned action has a new release.

GitHub may also start its own checks that are not files in this repository (for example "Code scanning AI findings"
on pull requests). Those come from the Advanced Security settings, not from these workflows.

## Status of the last runs

- 20 Dec 2026 (private repository, PR #4): Linux (Python 3.13 and 3.9) and macOS (3.13 and 3.9) passed the full
  self-test. Windows (3.9 and 3.13) passed `./aidlc try`; the full self-test had not completed there.
- 21 Dec 2026 (public repository): the full matrix passes. Linux, macOS and Windows, Python 3.9 and 3.13, 214 of 214
  self-tests each. Windows needed the fixes in PR #5 (BL-001); its self-test takes about 35 minutes there.

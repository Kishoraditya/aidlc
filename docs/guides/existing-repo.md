# Adding aidlc to an existing repository

The installer never overwrites a file. Where your repo already has a file the kit ships, it writes the kit's version
next to it as `<file>.aidlc-new` and tells you. Merging those few files is the whole brownfield job, and it usually
takes ten minutes.

## 1. Pick a profile

| Profile | Use it when | What changes |
|---|---|---|
| `solo` | one person, or trying aidlc out | leaves out CONTRIBUTING, CODE_OF_CONDUCT, CODEOWNERS, issue templates, `.aidlc/enterprise/` and the kit's own tests (about 40 fewer files) |
| `team` (default) | a team with pull-request review | everything |
| `regulated` | approvals must leave a trail outside the repo | everything, and Gate 2 approvals come only from PR reviews by CODEOWNERS (`approval.source: pr`) |

```bash
curl -fsSL https://raw.githubusercontent.com/Kishoraditya/aidlc/main/get.sh | bash -s -- --profile solo
# or, from a downloaded kit:
bash path/to/aidlc-kit/install.sh --profile solo .
```

The profile is recorded in `.aidlc/kit/profile`, so `aidlc upgrade` and a reinstall keep it. Pass another to change it.
The gates are the same in every profile.

## 2. Merge the `.aidlc-new` files

`git status` lists them. The usual ones:

| File you already had | What to take from the `.aidlc-new` copy |
|---|---|
| `AGENTS.md` | keep your rules; add the boot sequence (§0) and the non-negotiables table (§1), or link to the kit's copy |
| `CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md` | add one line that points at `AGENTS.md` |
| `.claude/settings.json` | merge the `deny` rules and the `PreToolUse` hook: that hook is the pre-tool guard for Claude Code |
| `.github/CODEOWNERS` | add an owner for `/.aidlc/` and `/.github/workflows/`; nothing in the kit's copy is active until you uncomment it |
| `.github/pull_request_template.md` | add the "steps covered" and "files changed" sections, or keep yours |
| `.pre-commit-config.yaml` | add the aidlc hooks to your `repos:` list |
| `CONTRIBUTING.md`, `SECURITY.md` | keep yours; the kit's versions are examples |

Delete each `.aidlc-new` file once merged. `.gitignore` and `.gitattributes` are merged for you (appended once), and
`README.md` gets a short "how this repo is built" section appended once.

## 3. Let it read the code before the first task

```bash
./aidlc init          # detects your test, lint and type-check commands and makes them the gates
./aidlc doctor        # what is missing in the environment
./aidlc intel build   # a map of modules, ownership and contracts, used to scope tasks
./aidlc readiness     # a score with the one change that helps most
```

Check `.aidlc/config.json → gates` after `init`. Detection is a guess: a gate that runs the wrong command blocks every
task, and one that runs nothing passes every task.

## 4. Start with one small task

Plan one change you would normally do in an hour, run it through both gates, and read the PR it produces. Teams that
start with a whole epic spend the first day fighting gate settings instead of learning the loop.

## Things to know on an existing codebase

- **State commits.** Task state (contracts, logs, evidence) is committed with the work, so a small change can carry a
  large state diff. Squash-merge task PRs. Keeping state out of product commits is planned: see
  [the design note](../design/state-and-global-install.md).
- **Scope vetoes on shared files.** The evaluator vetoes edits outside a task's `touches`. On a codebase where small
  changes touch shared helpers, list those helpers in the task, or split the task.
- **Nested instructions.** Your existing nested `AGENTS.md` files keep working: `./aidlc instructions --for <path>`
  shows which rules apply where, and `--check` flags conflicts.
- **Removing it.** `./aidlc eject` takes the kit out and leaves your task history readable.

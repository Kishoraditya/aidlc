# 05 — Git, Branches, Commits and PRs

## Branches

- `main` is protected: no direct pushes, PR + passing CI + ≥ 1 human approval required.
- Branch name: `<type>/TASK-####-short-slug`, e.g. `feat/TASK-0042-ingest-pdf`.
- Types: `feat` `fix` `docs` `refactor` `test` `chore` `perf` `ci` `build` `security`.

## Commits: Conventional Commits

```
<type>(<scope>): <imperative summary> [TASK-####]

<why, not what. Reference ADRs. Note breaking changes.>

BREAKING CHANGE: <description>          # if any, triggers a MAJOR bump
Co-Authored-By: <agent name> <email>     # agents always attribute themselves
```

- Commit small and often, with one logical change per commit.
- Never commit secrets, generated artefacts, `.env`, large binaries or local state (see `.gitignore`).
- Pre-commit hooks must pass (`.pre-commit-config.yaml`). Never use `--no-verify`.

## Pull Requests

- **One task (or one approved task group) per PR**, ideally < 400 changed lines.
- Use `.github/pull_request_template.md`. Mandatory sections:
  1. **Steps/tasks covered**: titles + IDs + files per step
  2. **Summary of all files changed** (added / modified / deleted, one line each)
  3. **Test report** (or a link to `test-report.md`)
  4. Risk class, rollback plan (R-class), ADRs, doc change classification
- Open as **Draft** while CI runs, and mark Ready when all gates are green.
- Agents **do not merge their own PRs** and **do not approve** them. Humans do (Gate 2).
- Agents don't poll PRs. A human notifies the agent when there are review comments.
- Address every review comment: fix it, or reply with a reason. Re-request review.
- Merge strategy: **squash merge**, with the squash title following Conventional Commits.

## Releases

- SemVer. `CHANGELOG.md` follows [Keep a Changelog](https://keepachangelog.com).
- Tags `vX.Y.Z`. Release notes are generated from commits and reviewed by a human (Gate 3).

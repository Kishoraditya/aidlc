# Changelog

The kit's changelog lives with the kit, because it installs into projects: [aidlc-kit/CHANGELOG.md](aidlc-kit/CHANGELOG.md).

Repository-level changes (docs, community files, workflows) are listed here.

## [Unreleased]

### Added
- Project board support, both ways: `backlog-sync` keeps one issue per backlog task and the labels in
  `.github/labels.yml` in step; `backlog-from-board` writes claims, finished work and accepted planned tasks back to
  the task files in a pull request; a Planned task issue form; setup steps in `docs/maintainers/project-board.md`.

### Changed
- The wiki mirrors the docs, rebuilt by the `wiki` workflow on every docs change (edit `docs/`, not the wiki).
- Dependabot keeps the pinned GitHub Actions current; code-of-conduct reports have an email contact.
- CI, CodeQL, the weekly agent-flag check and tag releases run automatically again (21 Dec 2026); standard runners are
  free on the public repository.

### Added
- Public repository with a clean first commit (21 Dec 2026).
- Philosophy page, MCP setup in the README, a contributor backlog of 18 tasks, `AGENTS.md` for AI contributors,
  an AI usage policy, governance and support pages, `CODEOWNERS`, `.editorconfig` and `CITATION.cff`.

# Contributing

Thanks for contributing! This repo runs an **AI-DLC (AI-Driven Development Lifecycle)**, so humans and
AI agents follow the same process. Agents: read [`AGENTS.md`](AGENTS.md). Humans: read this, then
[`.aidlc/00-start-here.md`](.aidlc/00-start-here.md).

## Quick path

1. **Find or create a task.** Open an issue (feature or bug template) or pick a `ready` task in
   [`.aidlc/state/backlog.md`](.aidlc/state/backlog.md). New work: `.aidlc/scripts/new-task.sh "Title" feat 1 S`.
2. **Branch:** `feat/TASK-####-short-slug` from `main`.
3. **Set up:** `make setup` (see `AGENTS.md` §2 for every command).
4. **Test first:** write a failing test for the acceptance criteria, then implement.
5. **Run the gates locally:** `make lint typecheck test security`. Install hooks with `pre-commit install`.
6. **Commit** with [Conventional Commits](https://www.conventionalcommits.org): `feat(api): add pdf upload [TASK-0042]`.
7. **Fill in** `.aidlc/state/tasks/TASK-####/test-report.md`.
8. **Open a PR** with the template. Every section is required. CI runs `check-aidlc.py`.
9. **Review:** at least one human approval (CODEOWNERS). Address every comment. Squash-merge.

## What makes a PR mergeable

- One task (≤ 3 mandates of work), ideally < 400 changed lines
- All CI green: traceability, secret scan, lint, types, tests, dependency/licence review
- Test report present and honest about gaps
- Architecture/ADR/CHANGELOG updated where applicable
- No secrets, no real personal data, no non-allowlisted licences

## Working with AI agents

- You stay accountable for code you merge, whoever or whatever wrote it.
- Agents must not approve or merge their own PRs.
- Answer agent questions in the task's `questions.md` so the answer is kept.
- If an agent repeats a mistake, add a line to `.aidlc/state/learning-log.md`, or a rule to `AGENTS.md`.

## Changing the process itself

Process docs live in `.aidlc/process/`. Classify your change as **A**dditive, **C**larifying,
contradicting (**X**) or **R**epealing. X and R need an ADR and lead approval.

## Code of conduct and security

Participation is governed by our [Code of Conduct](CODE_OF_CONDUCT.md). Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md).

## Licence

By contributing, you agree your contributions are licensed under the repository's [LICENSE](LICENSE).

# Contributing to aidlc

**Bottom line:** the most useful contribution right now is a **test report**: run one scenario from the
[testing task list](docs/contributing/testing-tasks.md) on your machine and tell us what happened. Code
contributions are welcome too; the kit is stdlib-only Python, every change needs a self-test, and "tested" means a
test passed, not that it looks right.

New here? Start with [good first contributions](docs/contributing/good-first-contributions.md): small, well-defined
tasks, most of them reading, running and reporting.

## Ways to help, in order of value today

1. **Test reports** for scenarios S1 to S10, especially on Windows and macOS, and with real agents and providers.
2. **Docs fixes**: anything that was unclear, wrong or missing while you followed the docs.
3. **Comparison corrections**: a row in [COMPARISON.md](COMPARISON.md) that misdescribes a tool, with a source.
4. **Adapters**: an agent CLI whose flags changed or that aidlc does not drive yet (`harness.py`).
5. **Bug fixes** with a failing test first.
6. **Features** from the [backlog](backlog/README.md) (each task has scope and acceptance criteria) or the
   [roadmap](ROADMAP.md); please open an issue before a large change.

Using an AI agent? Welcome. Read [AGENTS.md](AGENTS.md) and [AI_USAGE.md](AI_USAGE.md), and disclose it in the pull
request.

## Set up

```bash
git clone https://github.com/Kishoraditya/aidlc
cd aidlc/aidlc-kit
python3 --version                 # 3.9 or newer
./aidlc try                       # 7/7 steps: your setup works
./aidlc self-test                 # about 10 minutes; needs git and bash; pytest for a few tests
```

Everything runs from `aidlc-kit/`. The kit's own CLI works on its own source tree.

## Rules for code in the kit

- **Stdlib only.** No third-party imports in `.aidlc/cli`, `.aidlc/scripts` or `.aidlc/policy`. The kit installs into
  repositories that must not grow dependencies.
- **Modules under 800 lines.** Split by responsibility (`commands_v4.py` shows how commands are registered).
- **Every behaviour change has a self-test** in `.aidlc/tests/` that drives the real CLI in a throwaway repository
  (`test_framework.make_repo()`). Bug fixes start with a failing test.
- **"Tested" means a test passed.** If you add a feature, add it to `aidlc-kit/FEATURES.md` and map its test in
  `features.py` (`COVERAGE`). Do not mark anything Tested by hand.
- **Portable.** Shell commands go through `aidlc_lib.sh()` (bash on Windows, never `cmd.exe`); paths are POSIX in
  records; text is UTF-8 with LF.
- **Human-only stays human-only.** Never add a path by which an agent can approve, widen its own boundary, or edit
  approval records, the ledger or the harness.
- **Regenerate the manifest** after any change to the kit tree: `./aidlc kit manifest`. CI checks it with
  `./aidlc kit verify-source .`.
- **Docstrings say why.** Each module opens with what it does, why it exists and its honest limits.

## Making a change

```bash
git switch -c fix/short-name
# write the failing test, make it pass
./aidlc kit manifest
cd .aidlc/tests && python3 -m unittest test_v41 -v && cd ../..   # your module's tests first
./aidlc self-test                                               # then everything
./aidlc try --json                                              # the first-run promise still holds
```

Commit messages: [Conventional Commits](https://www.conventionalcommits.org/) (`fix: …`, `feat: …`, `docs: …`).
Open a pull request with the template filled in: what changed, why, how you tested it, and what you could not test.

## Docs

Docs live in `docs/` (for people working with aidlc) and `aidlc-kit/.aidlc/process/` (reference documents that
install into projects). Write plainly: the point first, then the steps; commands that were actually run; say what
is untested.

## Reviews and response times

- A first reply on issues and pull requests within 3 days.
- Maintainer review checks: tests pass, the manifest matches, the change keeps human-only actions human-only, docs
  updated, CHANGELOG entry under `[Unreleased]`.

## Licence

By contributing you agree that your contribution is licensed under the [MIT licence](LICENSE).

## Code of conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md).

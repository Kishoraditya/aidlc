# Backlog: work anyone can pick up

**Bottom line:** every file here is one task, written so that a person or an AI agent can pick it up without
asking: why it matters, what's in and out of scope, the files it likely touches, acceptance criteria and how to show
it's done. Pick one, say so on its issue, and open a pull request.

Smaller starter tasks (30 minutes to 4 hours) are in [good first contributions](../docs/contributing/good-first-contributions.md).
Test scenarios are in the [testing task list](../docs/contributing/testing-tasks.md). The [roadmap](../ROADMAP.md)
says why these tasks come in this order.

## How to pick up a task

1. Read the task file and [CONTRIBUTING.md](../CONTRIBUTING.md).
2. Find the issue titled with the task id (for example `BL-004: …`); every task file has one, created and kept in
   step by the `backlog-sync` workflow, and it shows on the [project board](../docs/maintainers/project-board.md).
   Comment that you're taking it; a maintainer assigns you, and the file is marked `claimed` for you. If nobody has
   posted on a claimed task for 14 days, it's free again.
3. Work on a branch named after the task: `bl-004-adapter-flags`.
4. Open a pull request that names the task id and says `Closes #<issue number>`, ticks each acceptance criterion it meets, and says what you couldn't
   test.
5. A maintainer reviews. Set `status: done` in the task file in the same pull request; when it merges, the issue
   closes and the task moves to Done on the board.

## For AI agents

Read [AGENTS.md](../AGENTS.md) first. In short: take only tasks marked `risk: XS` or `S` unless a maintainer asks,
stay inside the task's likely files, write the test first, say in the pull request that an agent did the work and
which one, and never edit approval, ledger or policy code to make a check pass.

## Fields

| Field | Meaning |
|---|---|
| `type` | `feature`, `test` (run something and report), `docs` or `chore` |
| `size` | S: under a day. M: a few days. L: a week or more, open an issue to agree the design first |
| `risk` | aidlc's own risk classes: XS, S, M, L, R. The same ones the kit uses for task contracts |
| `status` | `open`, `claimed`, `done` (kept in step with the issue: assigned means claimed, closed means done) |
| `needs` | accounts, platforms or budget you need |
| `issue` | optional: the issue number, when the task came from an accepted Planned task issue |

## Tasks

| Id | Task | Type | Size | Risk | You need |
|---|---|---|---|---|---|
| [BL-001](BL-001-windows-full-self-test-passes.md) | Windows: full self-test passes (done) | test | M | S | Windows 10/11, Git for Windows, Python 3.9 and 3.13 |
| [BL-002](BL-002-live-checks-of-three-model-providers.md) | Live checks of three model providers | test | S | S | an API key for one provider and a few cents, or Ollama locally |
| [BL-003](BL-003-end-to-end-builds-through-four-agent-adapters.md) | End-to-end builds through four agent adapters | test | M | M | Claude Code, Codex CLI, Gemini CLI or mini-SWE-agent, with your own account |
| [BL-004](BL-004-check-adapter-flags-for-aider-goose-cursor-agent.md) | Check adapter flags for Aider, Goose, Cursor agent and OpenHands | test | S | XS | one of those CLIs installed |
| [BL-005](BL-005-run-the-powershell-installer-on-windows.md) | Run the PowerShell installer on Windows | test | S | S | Windows with PowerShell and Git for Windows |
| [BL-006](BL-006-record-the-two-minute-demo.md) | Record the two-minute demo | docs | S | XS | a terminal recorder (asciinema or similar) |
| [BL-007](BL-007-claude-code-plugin-and-mcp-registry-listings.md) | Claude Code plugin and MCP registry listings | feature | M | S | a Claude Code install; an account on the registry you list in |
| [BL-008](BL-008-evidence-from-the-running-app-attached-to-accept.md) | Evidence from the running app attached to acceptance criteria | feature | L | M | a web app to test against |
| [BL-009](BL-009-write-task-status-back-to-imported-specs.md) | Write task status back to imported specs | feature | L | M | a Spec Kit, Kiro, OpenSpec or Taskmaster project |
| [BL-010](BL-010-capture-decisions-from-pull-request-reviews-as-a.md) | Capture decisions from pull request reviews as ADRs | feature | M | S | GitHub CLI for live tests (optional) |
| [BL-011](BL-011-lite-install-profile.md) | Lite install profile | feature | M | S | none |
| [BL-012](BL-012-signed-releases-and-an-sbom.md) | Signed releases and an SBOM | chore | M | M | a signing key held by a maintainer (never in the repository) |
| [BL-013](BL-013-keep-task-state-outside-product-commits.md) | Keep task state outside product commits | feature | L | M | none |
| [BL-014](BL-014-best-of-n-attempts-merged-by-the-evaluator.md) | Best-of-N attempts merged by the evaluator | feature | L | M | an agent CLI and a budget for N runs |
| [BL-015](BL-015-read-word-excel-and-pdf-files-in-inception-resea.md) | Read Word, Excel and PDF files in inception research | feature | M | S | sample files |
| [BL-016](BL-016-public-benchmark-plain-agent-spec-kit-and-aidlc.md) | Public benchmark: plain agent, Spec Kit and aidlc fast | test | L | S | a token budget and one agent CLI |
| [BL-017](BL-017-openssf-baseline-level-1.md) | OpenSSF Baseline level 1 | chore | M | S | none |
| [BL-018](BL-018-turn-automatic-ci-back-on.md) | Turn automatic CI back on (done) | chore | S | S | maintainer access |

## Proposing a new task

Open a **Planned task** issue with the problem first. When a maintainer labels it `accepted`, a bot pull request
adds the file here with the next free id. You can also add a file by hand, copying the fields from any task above. Keep each task small enough for one pull request.

# Philosophy

**Bottom line:** coding agents are good builders and poor judges of their own work. aidlc lets them build and does
the checking they can't be trusted to do: it refuses empty plans, keeps each agent inside its task, checks the
evidence before a person reads the change, and leaves approval to humans only. Everything it decides is a file you can
read, diff and audit.

## The problem we start from

Teams that use coding agents every day hit the same four problems:

1. **Plans are thin or empty.** An agent handed a template fills it with placeholders and starts coding anyway.
   The work then drifts from what was asked.
2. **Review is the bottleneck.** The agent is fast; the person reading its diff is not. Much of what that person
   checks (scope creep, weakened tests, stale test runs) a script could have caught.
3. **"Done" is claimed, not shown.** An agent says the tests pass. Nobody checks that they ran on this code.
4. **Knowledge lives in chat.** Why a choice was made is in a conversation that the next agent, or the next
   person, never sees.

aidlc exists to fix those four problems without asking a team to change its agent, its editor or its hosting.

## What we believe

| Belief | What it means in the kit |
|---|---|
| **Humans decide, agents propose.** | Approvals, overrides and policy changes refuse agent sessions. The MCP server has no approve tool. |
| **Evidence beats claims.** | A task is verified only by `aidlc verify`, bound to the exact files it ran on. An approval goes stale when the code changes. |
| **Machines check first, people review last.** | The evaluator runs rule checks, hold-out tests and an optional reviewer model before anyone is asked to read. |
| **Ceremony scales with risk.** | An XS typo fix and an R-class (repealing) change don't get the same process. Batches of small tasks share one review. |
| **Least context, least permission.** | Each task gets the files it needs and no more, as read and write boundaries that the kit enforces. |
| **The repository is the memory.** | Plans, decisions, logs and approvals are files in git. No chat history is ever required. |
| **Govern the agent you have.** | aidlc drives Claude Code, Codex, Gemini CLI and others through adapters or MCP. It doesn't replace them. |
| **Honest about limits.** | "Tested" means a test passed. Untested features are labelled as untested in the README and `FEATURES.md`. |
| **Boring technology.** | Stdlib-only Python, offline, nothing to install. A governance layer shouldn't add a supply-chain risk. |

The binding version of these beliefs is the [constitution](../aidlc-kit/.aidlc/CONSTITUTION.md): 14 principles, each
paired with the code that enforces it.

## What aidlc is not

- **Not a coding agent.** It has a tiny built-in builder (`micro`) for when nothing else is installed, but its job is
  to govern builders.
- **Not a spec-writing tool.** Spec Kit, Kiro and OpenSpec write good specs; aidlc can import them and then govern
  the build.
- **Not a workflow engine.** State is files plus a local run journal. A Temporal-style engine is a later option
  for teams with many repositories ([decision D2](design/DECISIONS.md)).
- **Not for solo prototyping.** If nobody reviews the work, the gates only slow you down. Use your agent directly.

## Trade-offs we chose

| We chose | Over | Because | Cost |
|---|---|---|---|
| Files in git | a database or service | reviewable, portable, works offline | state commits in your history (batched since v3.5) |
| Stdlib only | rich libraries | installs anywhere, no new dependencies | more code of our own, for example a small YAML reader |
| Rule checks first | model review first | deterministic, free, explainable | rules miss what only judgement catches, so the reviewer model is optional on top |
| One copy-in kit | a hosted product | your code and records stay with you | upgrades go through `aidlc upgrade` |
| Human-only approval | full autonomy | accountability that holds up in audits | a person stays in the loop at Gate 1 and Gate 2 |

## How this shapes contributions

Every change to aidlc is judged against these beliefs. A change that lets an agent approve, widen its own boundary,
or mark a feature Tested by hand won't be merged, however useful it looks. A change that removes a review the evidence
shows to be pointless is welcome. See [CONTRIBUTING.md](../CONTRIBUTING.md) and the [backlog](../backlog/README.md).

## Where the ideas came from

aidlc started from the [AWS AI-DLC methodology](https://github.com/awslabs/aidlc-workflows) and borrows openly
from Spec Kit, Kiro, OpenSpec, BMAD, Taskmaster, mini-SWE-agent and others. [COMPARISON.md](../COMPARISON.md) lists
109 approaches with sources and says where each one is the better choice.

# aidlc documentation

Pick the page for what you want to do. Every page opens with the point, then the steps.

## Learn

| Page | For |
|---|---|
| [Getting started](getting-started.md) | install, first run, the five commands, then your first real task |
| [Tutorial: your first governed change](tutorials/first-governed-change.md) | a full walk-through in your own repository, with expected output |
| [Philosophy](philosophy.md) | why aidlc exists, what it believes, what it is not, the trade-offs it chose |
| [Concepts](concepts.md) | gates, risk classes, contracts, EARS criteria, autonomy, evidence, the ledger |
| [Use cases](use-cases.md) | which setup fits a solo developer, a team lead, a consultancy, a regulated team, a monorepo |
| [Examples](examples.md) | copy-paste recipes: fast lane, hold-out tests, bisect, spec import, MCP, providers |
| [FAQ](faq.md) | short answers to the questions testers ask first |

## Use

| Page | For |
|---|---|
| [Adding aidlc to an existing repository](guides/existing-repo.md) | install profiles, merging `.aidlc-new` files, the first task on existing code |
| [Fast lane and batches](guides/fast-lane.md) | fewer reviews for small work, batch bisection |
| [Agents, MCP and model providers](guides/agents-mcp-providers.md) | driving Claude Code, Codex, Gemini CLI and others; MCP; provider roles |
| [Evaluation and hold-out tests](guides/evaluation-and-holdout.md) | what the evaluator checks, reviewer models, hidden tests |
| [Best practices](best-practices.md) | how to get the most from it in the first two weeks |
| [Environment variables](guides/environment-variables.md) | every variable aidlc reads, including the agent markers that block approvals |
| [Troubleshooting](troubleshooting.md) | real errors we hit, what they mean, how to fix them |

## Understand

| Page | For |
|---|---|
| [Architecture](architecture.md) | the layers, the modules, the state model and the trust model, with diagrams |
| [The context layer](context-layer.md) | retrieval, task boundaries, the task card, expansions, shell reads |
| [Design decisions](design/DECISIONS.md) and [adoption notes](design/ADOPTION.md) | why it is built this way, and what it took from 60 other approaches |
| [State and global install (proposal)](design/state-and-global-install.md) | why task state is committed today, and the options for moving it |
| [Process documents](../aidlc-kit/.aidlc/process/) | the 43 reference documents the kit installs (`00-start-here.md` first) |

## Take part

| Page | For |
|---|---|
| [Contributing](../CONTRIBUTING.md) | how to work on aidlc itself |
| [Backlog](../backlog/README.md) | 18 ready-to-pick tasks for people and AI agents, each with scope and acceptance criteria |
| [AGENTS.md](../AGENTS.md) and [AI usage policy](../AI_USAGE.md) | rules for AI agents that contribute, and how to disclose AI help |
| [Governance](../GOVERNANCE.md) and [support](../SUPPORT.md) | who decides what, and where to get help |
| [Good first contributions](contributing/good-first-contributions.md) | small, well-defined tasks for newcomers, most of them reading and testing |
| [Testing task list](contributing/testing-tasks.md) | scenarios S1 to S10 with pass conditions and a report template |
| [Feedback](feedback.md) | where to say what worked and what did not |
| [Maintainers: releasing](maintainers/releasing.md), [publishing](maintainers/publishing.md), [CI](maintainers/ci.md), [project board](maintainers/project-board.md) | release steps, repository settings, running and re-enabling CI, how issues and tasks reach the board |

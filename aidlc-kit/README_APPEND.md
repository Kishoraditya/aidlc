
---

## 🤖 AI-DLC: how this repo is built (humans + AI agents)

This repository follows an **AI-Driven Development Lifecycle (AI-DLC)**. AI agents plan, decompose, build and
test, and humans approve at three gates (plan → PR → release).

**AI agents (Claude Code, Codex, Gemini, Kiro, Cursor, Copilot…): start at [`AGENTS.md`](AGENTS.md)**, before anything else.
**Everyone: one command does the next piece of work, with every gate enforced: `./aidlc build-and-test next`.**

| I want to… | Go to |
|---|---|
| Understand the process (2 min) | [`.aidlc/00-start-here.md`](.aidlc/00-start-here.md) |
| See what's being worked on | [`.aidlc/state/backlog.md`](.aidlc/state/backlog.md) |
| Understand the architecture | [`.aidlc/state/architecture.md`](.aidlc/state/architecture.md) · [decisions](.aidlc/state/decisions/) |
| Turn an idea into an approved plan | `./aidlc inception start --type saas` then `./aidlc inception` ([how](.aidlc/process/40-inception-and-dashboards.md)) |
| See progress / what's next | `./aidlc report` → STATUS.md · `./aidlc board` (Kanban) · `./aidlc health` · control centre: `./aidlc visualize` |
| Go faster | `./aidlc waves` (what runs side by side) · `./aidlc fast` (small tasks as one batch: one PR, one approval) |
| Principles that govern all work | [`.aidlc/CONSTITUTION.md`](.aidlc/CONSTITUTION.md) |
| Company standards, brand, security, approvals | [`.aidlc/enterprise/`](.aidlc/enterprise/) (`./aidlc onboard`) |
| Approve work (humans) | `./aidlc approve TASK-#### --by human:<you>` after PR review |
| Start a task | `.aidlc/scripts/new-task.sh "Title" feat 1 S` |
| Hand work to another agent or model | `python3 .aidlc/scripts/handoff.py write TASK-#### --from <me>` |
| Stop all agents now | `./aidlc pause` (kill switch) |
| See whether it's working | `python3 .aidlc/scripts/metrics.py` |
| Agent roles, permissions, guardrails | [roles](.aidlc/process/14-agent-roles-and-autonomy.md) · [security](.aidlc/process/17-agent-security-and-guardrails.md) · [registry](.aidlc/agents/registry.yaml) |
| Contribute | [`CONTRIBUTING.md`](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Security](SECURITY.md) |

**Rules in one line:** no code without a task contract + acceptance criteria · load only the task's context pack · tests first, and only
gates mark work done · branch → PR → human review · log decisions (ADRs) and events · communicate through files · search open source before building ·
guardrails are enforced, not hoped for · stop and ask at gates.

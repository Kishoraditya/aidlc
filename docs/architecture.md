# Architecture

**Bottom line:** aidlc is a deterministic harness. Code runs the loop (select, check, verify, evaluate, retry,
record) and a model is called only where rules cannot decide: writing plan text, implementing, and judging a diff.
Everything lives in the repository as files plus a machine-local folder; there is no server. Agents reach it through
a CLI, a guard hook and an MCP server; humans reach it through the same CLI, the PR and generated reports.

## The pieces

```mermaid
flowchart TB
  subgraph Humans
    H[lead / reviewer]
  end
  subgraph Agents
    A1[Claude Code, Codex, Gemini CLI, OpenCode, Aider, Goose, Cursor, Amp, OpenHands, mini]
    A2[any MCP client]
    A3[built-in micro loop]
  end
  subgraph "aidlc in your repository"
    CLI[./aidlc CLI<br/>aidlc.py, commands*.py]
    MCP[MCP server<br/>mcp_server.py, no approve tool]
    G[guard hook<br/>policy/guard.py]
    PIPE[pipeline<br/>pipeline.py, fast.py, harness.py]
    PLAN[planning<br/>planq.py, specimport.py, fastmode.py]
    CTX[context layer<br/>context.py, retrieval.py, taskbound.py, card.py]
    VER[verification + evaluation<br/>verify.py, quality.py, evaluator.py, holdout.py]
    GOV[governance<br/>governance.py, integrity.py, ledgerops.py, identity.py, capabilities.py]
    SBX[sandbox<br/>sandbox.py, execution.py]
    MEAS[measurement<br/>outcomes.py, report.py, dashboard.py, otel.py]
    PROV[model providers<br/>providers.py]
    ST[(.aidlc/state in git<br/>contracts, criteria, ledger, approvals)]
    LOC[(.aidlc.local<br/>journals, keys, logs)]
  end
  H --> CLI
  A1 --> G
  A1 --> CLI
  A2 --> MCP --> CLI
  A3 --> PROV
  CLI --> PIPE & PLAN & GOV & MEAS
  PIPE --> CTX & VER & SBX
  PLAN --> PROV
  VER --> PROV
  G --> CTX
  PIPE & GOV & VER --> ST
  PIPE --> LOC
```

## Layers

| Layer | Modules | Responsibility | Calls a model? |
|---|---|---|---|
| Entry | `aidlc.py`, `commands.py`, `commands_v4.py`, `mcp_server.py`, `policy/guard.py` | parse commands; serve MCP tools; check every agent tool call before it runs | no |
| Planning | `planq.py`, `specimport.py`, `specformats.py`, `fastmode.py`, `inception*.py` | contracts, plan lint (Gate 1 depth), imports from other spec kits, inception stages | only `fast plan` (planner role) |
| Orchestration | `pipeline.py` (15 steps), `fast.py`, `bisect_batch.py`, `harness.py`, `microagent.py` | select the next task, claim it, build its context, run the builder, verify, evaluate, request approval, hand off | the builder step only |
| Context | `context.py`, `retrieval.py`, `taskbound.py`, `card.py`, `symbols.py`, `intel.py` | the minimum context per task, hybrid retrieval, read and write boundaries | embeddings, if configured |
| Verification | `verify.py`, `quality.py`, `evaluator.py`, `holdout.py` | gates once, criteria fresh, test integrity, scope veto, hold-out tests, reviewer panel | the reviewer panel, if configured |
| Governance | `governance.py`, `integrity.py`, `ledgerops.py`, `identity.py`, `capabilities.py`, `statelock.py`, `autonomy.py` | human-only approvals, the ledger, identities, capability checks, locks and leases, autonomy policy | no |
| Execution safety | `sandbox.py`, `execution.py`, `resilience.py` | sandbox backends and profiles, budgets, retries, circuit breakers | no |
| Measurement | `outcomes.py`, `report.py`, `dashboard.py`, `board.py`, `health.py`, `otel.py`, `features.py` | outcomes and drift, status pages, boards, traces, the feature tracker | no |
| Providers | `providers.py` | stdlib HTTP for Anthropic, OpenAI, Azure, Gemini, Bedrock, Cohere and OpenAI-compatible endpoints | it is the model layer |
| Support | `tryout.py`, `support.py`, `lifecycle.py`, `kitpatch.py` | guided first run, feedback and bug bundles, install/upgrade/eject | no |

Every module is stdlib-only Python and stays under 800 lines (a rule the kit checks on itself).

## The pipeline (`./aidlc build-and-test next`)

```mermaid
sequenceDiagram
  participant H as Human
  participant P as pipeline.py
  participant B as Builder agent
  participant V as verify.py
  participant E as evaluator.py
  participant L as ledger
  P->>P: 1-3 read state, readiness, policies
  P->>P: 4-5 select a ready task, check dependencies, claim (lease)
  P->>P: 6 context package + boundary
  P->>P: 7-8 pick agent and tools, workspace (branch or worktree)
  P->>B: 9 execute (interactive: "your turn"; headless: adapter in a sandbox)
  B-->>P: commits with a Task trailer
  P->>V: 10 verify: gates once, each criterion at the committed tree
  V-->>P: verified / failed (back to 9)
  P->>E: 11 evaluate: scope, criteria, hold-out, tests, size, plan, reviewer model
  E-->>P: pass / block (back to 9, same run)
  P->>H: 11 approval requested
  H->>L: approve (bound to diff, criteria, verification, policy)
  P->>P: 12-15 integration checks, evidence, handoff, next
```

Each step is idempotent and recorded in a run journal (`.aidlc.local/runs/`), so `./aidlc resume` continues where a
run stopped. Since v4.1, new execute work clears the later steps of a resumed run, so a task the evaluator sent back
is verified again.

## The fast lane

`./aidlc fast` claims a wave of independent tasks (no dependency, no overlapping `touches`, risk up to the preset's
limit) as one batch on one branch. Repository gates run once for the batch, criteria per task, the evaluator per
task, then one PR and one human approval for the batch, still bound to each task's evidence. When a shared gate
fails, `./aidlc fast bisect` replays the tasks' commits in worktrees to find the culprit. See
[fast lane](guides/fast-lane.md).

## State model

Task states (enforced by `core.transition`; humans only for the approval transitions):

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> ready: Gate 1 (human)
  ready --> claimed
  claimed --> context_ready
  context_ready --> executing
  executing --> implemented
  implemented --> verifying
  verifying --> verified
  verifying --> executing: verification failed
  verified --> awaiting_approval
  verified --> executing: evaluation blocked
  awaiting_approval --> approved: Gate 2 (human)
  approved --> integrated: merged
  integrated --> done: sync
  draft --> dropped
  ready --> blocked
```

Files: [concepts → task contract](concepts.md#task-contract). Storage layers: git (`.aidlc/state/`), the artifact
store (large logs), and `.aidlc.local/` (machine-local).

## Trust model

| Actor | Trusted to | Not trusted to | Enforced by |
|---|---|---|---|
| Human (`human:<name>`) | approve plans and changes, change autonomy, accept ADRs, override a gate with a reason | — | git identity; every act in the ledger |
| Builder agent | edit files inside `touches`, run commands its capabilities allow | approve, widen its own boundary, edit approvals or the harness, read hold-out tests | guard hook, capabilities, identity tokens, sandbox, evaluator |
| Reviewer model | report findings with confidence | decide alone: findings feed the evaluator, the human approves | evaluator thresholds, same-family warning |
| MCP client | everything a builder may do through tools | approve (no such tool) | `mcp_server.py` calls the CLI, same rules |
| The kit itself | — | to be unmodified: verified against `KIT_MANIFEST.json`; edited kit files need a human pin | `integrity.py`, installer |

The guard is a safety net, not a sandbox: it parses tool calls and the common shell read commands, and cannot see
everything a program does. For unattended runs (L3/L4), use a sandbox profile and a scoped token (process
documents [17](../aidlc-kit/.aidlc/process/17-agent-security-and-guardrails.md) and
[31](../aidlc-kit/.aidlc/process/31-execution-infrastructure.md)).

Sandbox backends, strongest first: Docker or Podman, bubblewrap, Linux namespaces (`ns`), macOS `sandbox-exec`,
`unshare`, and resource limits only. `./aidlc sandbox status` shows which work on your machine, and
`./aidlc sandbox adversarial` tries ten escapes against each. In `auto` mode a container backend is used only when
you set `sandbox.image` to an image that has git and your agent CLI, because the default image has neither. Every
backend that mounts your repository hides `.aidlc.local/identity.key`, `ledger.key` and `data-salt` from the agent.

## Where models are called

`./aidlc harness decisions` prints every decision point, the rule that decides it and the model fallback. In short:
writing plan text (`fast plan`, planner role), implementing (builder agent or `micro`), judging a diff (reviewer
panel, optional), and failure triage when rules say "unknown". Everything else, including which task is next, what
the agent may read, whether tests were weakened and whether a change may be approved, is decided by code.

## Extending it

| You want to | Do this |
|---|---|
| a new agent CLI | add an entry to `ADAPTERS` in `harness.py` (command reads the prompt on stdin), run `./aidlc harness flags` |
| a new model provider | add it to the provider table in `providers.py` (OpenAI-compatible ones need only a base URL and key variable) |
| a new spec format | add a detector and parser in `specformats.py`, map it in `specimport.py`, add a test |
| a new gate | add it to `gates` in `.aidlc/config.json` (command, `when` globs, `required`) |
| a new command | register it in `commands_v4.py` (or a new registry module) and keep modules under 800 lines |
| your own plugin | `.aidlc/plugins/` (see `00-start-here.md`) |

## Design records

[Design decisions](design/DECISIONS.md) (why no Temporal, why our own outer loop, why stdlib-only),
[adoption notes](design/ADOPTION.md) (what came from which of 60 approaches), and process documents
[42](../aidlc-kit/.aidlc/process/42-harness-v4.md) and [43](../aidlc-kit/.aidlc/process/43-first-users.md).

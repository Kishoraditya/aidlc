# Use cases

**Bottom line:** the same kit fits a solo developer, a team lead, a consultancy and a regulated team; what changes is
the autonomy preset, how agents connect, and which controls you lean on. Pick the row closest to you and start there.

| You are | Start with | Lean on | Skip at first |
|---|---|---|---|
| A solo developer using Claude Code or Codex | `./aidlc try`, then MCP (`./aidlc mcp config claude`) and the balanced preset | plan lint, scope veto, fresh verification | inception, dashboards, enterprise onboarding |
| A tech lead of 2 to 20 developers | `fast on` for small work, one review per wave | the evaluator, batches, `outcomes`, `report` | the 43 process docs (link them, don't read them) |
| A consultancy building client software | the ledger and evidence bundles per client repo | `approve --explain`, `evidence bundle`, `audit` | the fast preset until the client agrees |
| A regulated team (fintech, health) | the careful preset; R-class rules for sensitive paths | hold-out tests, ADR-linked R plans, sandbox profiles, CODEOWNER approvals | auto-approval, L3/L4 autonomy |
| A team already on Spec Kit, Kiro, OpenSpec, BMAD, Taskmaster or GSD | `./aidlc spec import` | Gate 1 on the imported drafts, then the build controls | rewriting your planning habits |
| A platform team running many agents | MCP as the control layer, headless adapters in CI | one policy over all agents, `harness flags`, OpenTelemetry export | a workflow engine, until you need cross-repo scheduling |
| A monorepo | install in the sub-project folder (`AIDLC_ROOT` if needed) | per-task `touches`, `workspace` commands | — |

## Solo developer with one agent

```bash
bash ~/aidlc/aidlc-kit/install.sh . && ./aidlc init
./aidlc mcp config claude            # add to Claude Code; the agent now calls aidlc_next / aidlc_submit
./aidlc plan "Rate-limit the login endpoint"
./aidlc plan lint && ./aidlc approve plan all --by human:me
# tell the agent: "use aidlc to take the next task"
./aidlc approve TASK-0001 --by human:me
```

What you get: the agent works from a written plan, stays inside its files, and cannot call a task done without the
criteria passing. Expect one more minute per task at Gate 1 and less rework after.

## Team lead, many small tasks

```bash
./aidlc fast on --by human:lead
./aidlc fast plan "Q1 polish: 12 small UI fixes from the issue list"
./aidlc approve plan all --by human:lead
./aidlc fast go                      # waves of independent tasks; one review per wave
./aidlc outcomes                     # review wait, fix rounds, drift
./aidlc report                       # STATUS.md and status.html for the team
```

## Consultancy, per client

- One install per client repository; enterprise standards via `./aidlc onboard --link <shared-standards-repo>`.
- `approve --explain "<your summary>"` for L/R changes, so the ledger holds your reasoning in your words.
- `./aidlc evidence bundle TASK` for acceptance meetings; `./aidlc audit` before each release.

## Regulated team

- `./aidlc autonomy preset careful --by human:lead`.
- Add `risk_rules` so `payments/**`, `auth/**`, `migrations/**` are always R (R needs a linked ADR or design).
- Write hold-out tests for the behaviours an auditor will ask about.
- Use CODEOWNER approvals from PR reviews (`approve TASK --from-pr`) and a sandbox profile for any headless agent.
- `./aidlc evidence bundle` and `./aidlc ledger verify` give an auditable trail; map controls with
  [process 20](../aidlc-kit/.aidlc/process/20-compliance-crosswalk.md).

## Bringing a plan from another kit

```bash
./aidlc spec detect                      # finds specs/…, .kiro/specs/…, openspec/changes/…, docs/stories/…, .taskmaster/…
./aidlc spec import --dry-run
./aidlc spec import
./aidlc plan lint                        # imported drafts must still pass Gate 1; a missing failure path is never invented
```

## Platform team, many agents

- Give every agent an identity (`AIDLC_AGENT`) and a bot token; branch protection on main.
- Run `./aidlc harness flags` weekly (the repository's `agent-flags` workflow does this for aidlc itself, when a maintainer runs it).
- Export traces with `./aidlc otel` to your collector; watch `outcomes` per team.
- If you need central scheduling across hundreds of repositories, call aidlc's MCP tools from a workflow engine
  (see [design decision D2](design/DECISIONS.md)).

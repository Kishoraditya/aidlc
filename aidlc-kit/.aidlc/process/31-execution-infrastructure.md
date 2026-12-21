# 31 · Execution infrastructure: environment, sandbox, capabilities, budgets, contracts, recovery

**Bottom line:** an agent gets a runnable environment, a technical boundary that matches its autonomy, an explicit
list of what it may touch, hard limits on eleven dimensions, and a contract that says how it must stop.
Autonomy (L0–L4) says what the agent may *decide*. The sandbox (S0–S4) says what it *can do*. They are separate on purpose.

## Environment lifecycle (`aidlc env`)
| Stage | What it does | Notes |
|---|---|---|
| `diagnose [--write]` | runtimes + versions, package managers, services, databases, env vars, blockers | `--write` proposes `.aidlc/config/environment.json`; humans own it |
| `bootstrap` | install dependencies + fixtures | per ecosystem adapter |
| `start` / `teardown` | services up / down | compose project is per task |
| `health [--wait S]` | commands or **local** URLs until healthy | |
| `reset --yes` | reset local/test state | refuses production-looking `DATABASE_URL` etc. |
| `verify` | fresh worktree at HEAD → bootstrap → required gates | proves reproducibility |
Isolation variables in every command: `AIDLC_TASK`, `COMPOSE_PROJECT_NAME=aidlc-<task>`, `AIDLC_DB=app_<task>`, `AIDLC_SQLITE`, `AIDLC_PORT_OFFSET`.

## Sandbox profiles (`aidlc sandbox status|test|run`)
| Autonomy | Profile | Filesystem | Network (commands) | Needs backend |
|---|---|---|---|---|
| L0 | S0 | read-only | none | any |
| L1 | S1 | scratch only | none | any |
| L2 | S2 | task write scope | none (agent process: host) | any |
| L3 | S3 | isolated workdir | none / egress proxy | bubblewrap or container |
| L4 | S4 | isolated, extended | egress proxy | bubblewrap or container |
Every backend scrubs the environment (credentials pass only if allowed), applies CPU/memory/file-size limits, kills the
whole process group on timeout or cancel, and checks afterwards that only allowed paths changed. `aidlc sandbox test`
prints what is actually enforced on this machine. Headless runs are refused when the backend is too weak.

## Capabilities (`aidlc caps …`, `aidlc grant`)
Generated per task at the context step: role (`policy/capabilities.json`) − risk denials − always-deny + human grants.
The guard hook checks **every tool call** at execution time: tool class of each shell segment, write scope (files and
shell redirections), test deletion, credentials referenced, production markers, MCP server, network, database.
Agents ask with `aidlc caps request T <cap> --reason`; humans grant with expiry (`aidlc grant T tool:pkg.install --ttl 2h --by human:ana`)
and can revoke at any time. `infra.mutate`, `git.destructive`, `remote.shell`, `privilege.escalate`, `production:write` are never granted.
Audit: `.aidlc.local/tool-calls.jsonl` (`aidlc caps audit T`).

## Budgets (`aidlc budget show|extend`, `aidlc usage`)
wall-clock (working time only) · model calls · tokens · cost · tool calls · shell commands · retries · files changed ·
lines changed · network requests · concurrent agents. Scaled by risk class. Warn at 80 %, hard stop at 100 % (guard for
tool dimensions; supervisor for time/size; pipeline before each run), evidence saved, human extends.

## Execution contract (`aidlc exec-contract T`)
Input · output / expected artifacts · allowed actions · must / must-not · timeout · budgets · success / failure conditions ·
exit states (verified, blocked, approval_required, failed, timeout, cancelled, budget_exhausted) · retry (on / never on) ·
escalation · cancellation · side effects. The agent prompt points at it; the supervisor enforces it.

## Cancel and recover
`aidlc cancel T` stops the process group, saves the partial diff and releases the claim.
`aidlc recover [--yes]` finds zombies, dead runs, stale journals, abandoned claims, stale locks and corrupt state
(bad JSON lines are quarantined, invalid statuses restored from history). Corrupt state is checked first.

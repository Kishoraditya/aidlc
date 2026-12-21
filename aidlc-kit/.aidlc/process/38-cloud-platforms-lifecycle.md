# 38. Cloud agents, platforms and kit lifecycle (v3.3)

## Cloud and remote agents
| Runtime | File | Notes |
|---|---|---|
| Codespaces / devcontainers / cloud agents | `.devcontainer/devcontainer.json` | installs bubblewrap + util-linux, runs `aidlc doctor` on create, `recover` on start |
| GitHub Copilot coding agent | `.github/workflows/copilot-setup-steps.yml` | job must be named `copilot-setup-steps`; read-only permissions |
| Headless agent on ephemeral runners | `.github/workflows/aidlc-agent.yml` | one task per throwaway VM; keys in a GitHub *environment*; concurrency per task; opens a PR, never merges |
`aidlc cloud check` validates all three agree (versions, permissions, no `pull_request_target`). `aidlc cloud detect` records
where a run happened. The ephemeral VM protects the *host*; the in-job sandbox still protects the repo and its secrets.

## Platforms
Python 3.9+ (the full self-test suite passes on 3.9 and 3.13 on Linux). Linux: all sandbox backends. macOS: `seatbelt`
backend (untested). Windows: `aidlc.cmd` / `aidlc.ps1`, shell gates need Git Bash, no OS sandbox (untested).
`.github/workflows/aidlc-platforms.yml` runs the matrix when you enable it.

## Lifecycle
- `aidlc upgrade --from DIR --dry-run` → plan + migrations; without `--dry-run`: verify source, snapshot, apply, migrate,
  automatic rollback on failure. `aidlc upgrade --rollback` restores the last snapshot.
- `aidlc eject [--yes]`: removes the harness (CLI, policy, workflows, hooks), unwires guard hooks so your agents keep working,
  keeps tasks, ADRs, docs and history as plain files.
- `aidlc doctor --repair [--yes]`: exec bits, skill links, local layer, schema, lock, unmerged `*.aidlc-new` files.
- Durable unattended loops: `templates/ops/aidlc-loop.service` (recover first, restart with back-off).

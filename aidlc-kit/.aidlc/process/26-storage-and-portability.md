# 26 — Repository, Storage and Portability Strategy

Policy file: `.aidlc/policy/storage-policy.json` (enforced by `aidlc audit`, `.gitignore`, redaction and the guard). Change via ADR.

## Three layers

| Layer | Where | Holds |
|---|---|---|
| **1 · Shared, version-controlled** | git (`.aidlc/`, `docs/`, code) | requirements/specs, architecture + ADRs, task contracts/acceptance/status history/handoffs, API & DB contracts, coding standards, reusable instructions, verified implementation docs, test **specifications and summaries**, verification **records**, per-task events (metadata, redacted), small analysis outputs |
| **2 · External / separately stored** | artifact store (`artifacts.path`, default `~/.aidlc-artifacts/<repo>/`; sync to S3/GCS/Artifactory/CI artifacts) | full gate/test logs, agent transcripts and traces (OTel backend), screenshots/videos/coverage HTML, build outputs, large research documents, performance reports, historical evidence archives, snapshots, cost/usage exports. Git stores the `artifact://` URI + sha256 |
| **3 · Developer-local** | `.aidlc.local/` (gitignored), `.env`, IDE | local env vars and credentials, personal agent preferences and model configs, machine paths, run journals, temp context caches, uncommitted experiments, guard denials log, dashboard HTML |
| **Enterprise policies** | controlled shared repo linked via `aidlc onboard --link <path>` (e.g. git submodule `enterprise/`) | org-wide standards, brand, security policy, approval chains, maintained by their owners |
| **Secrets** | secret manager (Vault, AWS/GCP SM, Doppler, 1Password) | never in git (even encrypted, unless an ADR approves SOPS/age + KMS) |

## Default destinations

| Data | Destination |
|---|---|
| Architecture decisions | Git (`state/decisions/`) |
| Task status and dependencies | Task contract front-matter + `state.jsonl` in git (shared task store = git; Beads/Jira can mirror) |
| Test summaries | Git (`test-report.md`, `verification.json`) with artifact references |
| Full execution logs | Layer 2 (content-addressed) |
| Screenshots and reports | Layer 2 |
| Secrets | Secret manager |
| `.env` files | Local only |
| Developer preferences | `.aidlc.local/config.json` |
| Enterprise policies | Controlled shared repo |
| Temporary agent files | `.aidlc.local/scratch/` or system temp |

## Configurable policy questions (answered in storage-policy.json)
What must be committed · what must never be committed · what is optional · what must be encrypted · what is retained and for how long ·
what is redacted before writing · what is developer-specific vs project-wide. Defaults are shipped and teams tighten them.

## Portability: what the next agent/developer always gets (from git alone)
What was requested (contract + intent), what was completed and what remains (acceptance passes), why decisions were made (log + ADRs),
which files changed, which tests passed/failed and what isn't verified (verification.json + test-report), blockers and pending dependencies,
and the next exact action: all in **`handoff.yaml`**, the portable handoff contract (`portable: true`, `requires_full_history: false`).
Run journals are local (Layer 3) and only speed up resumption on the same machine. Nothing required for continuity lives there.

## Concurrency without conflicts
Per-task files (one folder per task), per-task events, and `merge=union` for append-only `*.jsonl` and `log.md` (`.gitattributes`),
so parallel branches merge their state without conflicts.

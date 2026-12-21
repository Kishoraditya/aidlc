# Project Context

> **Fill this in once per project.** Agents read it every task. Keep it under ~150 lines.
> Change classes: agents may make A/C edits. X/R edits need an ADR.

## Product
- **Name:** <project>
- **One-liner:** <what it does, for whom>
- **Users / personas:** …
- **North-star metric:** …
- **Stage:** prototype | MVP | production

## Stack
| Layer | Choice | Version | ADR |
|---|---|---|---|
| Language | Python | 3.12 | ADR-0002 |
| Framework | … | | |
| Data | … | | |
| Infra / IaC | Docker, OpenTofu | | |
| CI | GitHub Actions | | |
| LLM / AI | … (provider configurable by env var) | | |

## Commands (single source of truth: keep `AGENTS.md` §2 in sync)
```bash
make setup | make lint | make typecheck | make test | make security | make run
```

## Repo layout
```
src/        # application code
tests/      # mirrors src/
docs/       # human docs
.aidlc/     # process + state (this system)
```

## Conventions
- Naming, error-handling pattern, logging helper, config loading (env vars only, `.env.example`)
- File header / watermark (if required): `<e.g. "© <org> · <author>">`

## Constraints
- Budget / free-tier only / data residency / compliance regimes (GDPR, DPDP, SOC2…)

## Environments
| Env | URL / host | Deploy | Who approves |
|---|---|---|---|
| local | localhost / *.localhost | `make run` | — |
| staging | | CI on main | auto |
| prod | | tag `v*` | Lead (Gate 3) |

## People
| Role | Name | Decides on |
|---|---|---|
| Lead / PO | | Gates 1 & 3, ADRs |
| Reviewers | | Gate 2 |
| Experts | | security / payments / data |

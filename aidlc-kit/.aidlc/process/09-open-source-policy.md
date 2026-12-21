# 09 — Open Source First

> The best code is code you don't have to write. The second best is well-maintained code that already exists.

## Before building anything non-trivial

1. **Search**: this repo (existing modules), then package registries (PyPI/npm/crates), GitHub, awesome-lists, Hugging Face, and MCP registries.
2. **Compare** at least 2–3 options in a decision matrix (in the task log, or an ADR if it's a new core dependency).
3. **Decide**: Use as-is → wrap or configure → fork if ~80% fits → build only if nothing fits (write down why).

## Evaluation criteria

| Criterion | Pass bar |
|---|---|
| Licence | On the allowlist |
| Maintenance | Commit < 3 months ago, issues get responses |
| Adoption | Meaningful users/stars for its niche, and used in production by someone |
| Docs | Install, API docs, examples |
| Security | No open critical CVEs; supply chain checked (osv.dev) |
| Footprint | Minimal transitive dependencies |

## Licence allowlist (default, change via ADR)

- ✅ **Allowed:** MIT, MIT-0, Apache-2.0, BSD-2/3-Clause, ISC, Zlib, Unlicense, CC0, PSF, MPL-2.0 (file-level copyleft, OK to use unmodified)
- ⚠️ **Needs ADR + legal check:** LGPL, EPL, CDDL, SSPL, BUSL/BSL, Elastic, "Commons Clause", any custom licence
- ❌ **Blocked for distributed or SaaS code:** GPL, AGPL (unless the project itself is GPL/AGPL)

## Dependency hygiene

- Pin versions (lockfiles committed). Dependabot/Renovate enabled.
- One dependency per job: don't add a second HTTP client or ORM.
- Record each new runtime dependency in `architecture.md` → Cross-cutting, or in an ADR.

## Giving back

If we fix a bug in an upstream project, open the upstream PR and link it in the task log.

# 22 — Research and Discovery Methodology

## Source hierarchy (always in this order)

**Official documentation (for the resolved version) → existing project conventions → verified engineering references → community discussions → agent inference.**

| Tier | Examples | May support a `[verified]` claim? |
|---|---|---|
| `official` | Vendor docs for the *exact version in the lockfile*, specs/RFCs, official changelogs and release notes, API references | Yes |
| `project` | This repo's code, ADRs, contracts, tests, enterprise context, previous research records | Yes |
| `verified` | Peer-reviewed papers, maintainers' posts, well-known references (OWASP, NIST, MDN) | Yes |
| `community` | Stack Overflow, forums, blogs, issue comments by non-maintainers | Only as corroboration |
| `inference` | The agent's reasoning | Never. Must be labelled |

## Procedure (`aidlc research new "<question>" [--task T]`)

1. **Frame** the question and why it matters (what decision it unblocks).
2. **Inspect the repo first**: `aidlc analyze`, then `repo-map.md`, `module-graph.mmd`, `docs-index.md`, existing ADRs and research.
3. **Pin versions**: take each dependency's resolved version from `analysis/dependencies.json` and read docs **for that version**
   (registry links in `docs-index.md`; a versioned-docs MCP such as Context7 can fetch version-scoped docs).
4. **Comparable implementations**: established patterns, reference architectures, OSS projects solving the same problem.
5. **Evaluate options** with the weighted matrix in the research template: fit, licence (allowlist), maintenance (last release, issues), security (CVEs via OSV/deps.dev links), compatibility with our versions.
6. **Cross-validate**: every `[verified]` finding needs ≥ 2 independent sources. Contradictions are recorded, not hidden.
7. **Record** sources with tier, URL/path, version, access date and confidence (H/M/L), then run `aidlc research check <file>`.
8. **Conclude** with a confidence level and what would change it. One-way decisions go to an ADR. Reusable facts go to `aidlc knowledge add "…" --source … --expires …`.

Large research outputs (PDFs, crawls, benchmark data) go to the **Layer-2 store** (`aidlc evidence add`). The record in git keeps the summary and the link.

## Blocker investigation (`aidlc blocker TASK --log <file>`)

The command creates `blocker-<signature>.md` with: a normalised **error signature** (de-duplicates across tasks), a failure class,
**dependencies involved with resolved versions and version-pinned docs/advisory links**, an issue-tracker search link, and a checklist:
reproduce deterministically, check the official docs for that version, check the changelog/release notes between the last working
version and this one, search issue trackers, check project history (`git log -S`), use the community last, then record the root cause
and workaround as a knowledge fact tagged with the signature, so the next agent finds it instantly.

## Knowledge freshness

Facts carry `verified_on` and `expires`. Context packages flag expired facts and stale enterprise docs (`review_by`). `aidlc knowledge stale` lists them.

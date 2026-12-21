---
name: aidlc-research
description: Research a technical question, library choice, or blocker the AI-DLC way, using the source hierarchy (official versioned docs → project conventions → verified references → community → inference), cross-validation, and a recorded research file with sources, dates and confidence. Use before choosing dependencies or patterns, when docs/version questions arise, or when investigating errors.
---

# Research and discovery

1. `./aidlc research new "<question>" [--task TASK-####]` creates the record from the template.
2. Look in the repo first: `./aidlc analyze`, `analysis/repo-map.md`, `module-graph.mmd`, existing ADRs, `knowledge/facts.jsonl`, previous research.
3. Pin versions from `analysis/dependencies.json` and read **official docs for that version** (`analysis/docs-index.md` links; a versioned-docs MCP if one is allow-listed).
4. Find comparable implementations/established patterns, and evaluate options in the weighted matrix (fit, licence allowlist, maintenance, security/CVEs, compatibility).
5. For errors: `./aidlc blocker TASK --log <file>`, then official docs for the version, changelog/release notes, issue tracker, project history, community last.
6. Tag findings `[verified]` (≥ 2 independent sources), `[single-source]`, `[assumption]`, `[inference]`. Record tier, URL, version, access date, confidence.
7. `./aidlc research check <file>` must pass. Write the conclusion + confidence + what would change it. One-way decision → ADR.
8. Save reusable facts: `./aidlc knowledge add "<fact>" --source <url|path> --confidence H --tags a,b --expires YYYY-MM-DD`.
9. Large artifacts (PDFs, crawls, benchmarks) → `./aidlc evidence add TASK <file>` (Layer 2). Never paste them into git.

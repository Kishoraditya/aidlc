---
id: R-000
question: "<question>"
task:
date: YYYY-MM-DD
status: open        # open | concluded
---

# Research R-000: <question>

## Why we need to know
## Source hierarchy applied
official docs (for the resolved version) → existing project conventions → verified engineering references → community → agent inference

## Sources
| # | Tier | URL / path | Version | Accessed | Confidence | Notes |
|---|------|-----------|---------|----------|------------|-------|
| S1 | official | https:// | x.y.z | YYYY-MM-DD | H | |
| S2 | project | path/in/repo | — | YYYY-MM-DD | H | |

## Findings (tag every line)
- [verified] <claim>: S1, S2        ← needs ≥ 2 independent sources
- [single-source] <claim>: S1
- [assumption] <claim>
- [inference] <reasoning>

## Options evaluated (if choosing a library/tool/pattern)
| Criterion (weight) | Option A | Option B | Option C |
|---|---|---|---|
| Fit (3) | | | |
| Licence (2) | | | |
| Maintenance / last release (2) | | | |
| Security (CVEs, supply chain) (3) | | | |
| Compatibility with our versions (2) | | | |
| **Weighted total** | | | |

## Conclusion, confidence (H/M/L) and what would change it
## Decision → ADR-#### (if one-way) · knowledge facts added (`aidlc knowledge add`)

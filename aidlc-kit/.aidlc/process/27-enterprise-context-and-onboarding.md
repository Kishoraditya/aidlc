# 27 — Organisational Intelligence: enterprise context and onboarding

Agents produce enterprise-grade work only when they know the enterprise. `aidlc onboard` installs a **17-area questionnaire**
into `.aidlc/enterprise/` (or a linked controlled repo) and tracks completeness and freshness.

| # | Area | Covers |
|---|---|---|
| 01 | Company profile | industry, products, customers, operating model, stakeholders, markets |
| 02 | Glossary & naming | domain vocabulary, forbidden/confusable terms, naming conventions |
| 03 | Brand & communication | brand guidelines, visual identity, tone, copy approval, localisation |
| 04 | Design system | component library, tokens, accessibility standard, browsers/devices, visual baselines |
| 05 | Engineering standards | languages/frameworks, style, logging/errors, testing culture, review norms, values |
| 06 | Architecture principles | styles, mandatory patterns, integration/API standards, data ownership, golden paths, fitness functions |
| 07 | Security & privacy | policies, data classification, PII/PHI/PCI, secrets manager, identity, threat modelling, vuln SLAs |
| 08 | Regulatory compliance | regimes in scope, residency, evidence retention, AI-system obligations, DPO |
| 09 | Infrastructure & environments | clouds, IaC, environments, CI/CD, runtime standards, env-var conventions, cost limits |
| 10 | Development workflow | branching, PR rules, commit conventions, releases, ticketing, estimation |
| 11 | Testing & quality | required tests by change type, thresholds, test data, SLOs, flaky policy, DoD additions |
| 12 | Operations & incidents | observability stack, SLOs, incident process, backups, DR (RPO/RTO), rollback |
| 13 | SOPs & procedures | runbooks, change management, access for humans **and agents**, data requests |
| 14 | Documentation sources | authoritative portals, approved/forbidden sources, version rules, research storage |
| 15 | Approval chains | who approves what by risk, ADR authority, experts, spending authority, break-glass |
| 16 | AI governance | approved models per data class, agent permissions/autonomy, tool/MCP restrictions, data sharing, disclosure |
| 17 | Product strategy & KPIs | objectives/OKRs, north-star + KPIs, roadmap themes, domain constraints, non-goals, culture & values |

## How it's used
- Each file has front-matter: `owner`, `source` (the authoritative master: this file is a summary), `classification`, `applies_to`, `version`, `review_by`.
- **Context packages include only the relevant parts** (`applies_to` vs the task's file types), so a CSS task gets brand + design system and a migration gets data + security.
- `aidlc onboard --print` lists open questions for an agent to ask the humans. `--interactive` asks in the terminal. `--link <path>` points to a shared enterprise repo (one source of truth for many repos).
- Freshness: `review_by` dates are checked by `aidlc audit` and flagged in context packages.
- Never paste secrets or customer data into these files. Link to systems of record instead.

## Agents asking the right questions
During Inception the planner checks the relevant areas. If an answer that changes the design is missing (approval chain for an R-class change,
data classification for a new field, design-system rule for a new component), it writes a 🔴 question in `questions.md` instead of guessing.

---
name: aidlc-onboard
description: Onboard AI-DLC into a repository and capture enterprise context (company, glossary, brand, design system, engineering/architecture standards, security, compliance, infra, workflow, testing, operations, SOPs, documentation sources, approval chains, AI governance, strategy/KPIs). Use when setting up a new repo, when enterprise context is missing, or when the user asks about company standards.
---

# Onboard a repository and its organisation

1. `./aidlc init`: config with auto-detected gates, local layer, framework lock, brownfield analysis.
2. `./aidlc doctor`: fix ❌ items or report them (branch protection, pre-commit, gate tools).
3. `./aidlc onboard`: installs the 17-area questionnaire into `.aidlc/enterprise/` and shows completeness.
   If the organisation has a shared enterprise-context repo: `./aidlc onboard --link <path>` (e.g. a git submodule).
4. `./aidlc onboard --print` lists the unanswered questions. **Ask the humans**: never invent company facts. Prioritise the areas the current
   work needs (UI → brand/design system; data → security/compliance; infra → environments/SOPs/approvals; any AI feature → AI governance).
5. Write answers as short summaries **with a link to the authoritative source**. Set `owner`, `source`, `classification`, `applies_to`, `review_by`.
   No secrets or customer data.
6. Fill `.aidlc/state/project-context.md` and `architecture.md` (from `analysis/`), and propose ADR-0001 (adopt AI-DLC) for a human to accept.
7. Re-run `./aidlc onboard` and `./aidlc audit` and report completeness and the remaining gaps.

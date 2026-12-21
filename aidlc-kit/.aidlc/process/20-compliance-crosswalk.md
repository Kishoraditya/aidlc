# 20 — Compliance Crosswalk (AI governance)

> Not legal advice. Use this crosswalk to collect **evidence**. Confirm your obligations with counsel.

## Is the *development process* regulated?

Generally, coding assistants used for ordinary development fall in the EU AI Act's minimal-risk tier, and AI-generated code
by itself doesn't trigger high-risk obligations. **The product you build may be regulated**, though: Annex III use cases
and the Article 50 transparency duties for AI interactions and AI-generated content. Most remaining provisions became
enforceable on **2 August 2026**. ISO/IEC 42001 certification **does not** by itself prove EU AI Act conformity.

## Where this kit produces evidence

| Requirement theme | EU AI Act (if your product is in scope) | ISO/IEC 42001 | NIST AI RMF | Kit evidence |
|---|---|---|---|---|
| Risk management | Art. 9 | 6.1, 8.2 | MAP, MEASURE | Risk class per task, threat models, ADRs |
| Data governance | Art. 10 | A.7 | MAP 2 | `architecture.md` → Data table (PII, purpose, retention) |
| Technical documentation | Art. 11, Annex IV | 7.5 | GOVERN 1 | PRD, tech design, architecture, ADRs |
| Record-keeping / logs | Art. 12 | 9.1 | MEASURE 2 | `events.jsonl`, task logs, session logs, git history |
| Transparency | Art. 13, 50 | A.8 | GOVERN 4 | AI disclosure in PR and commit trailers. Your product's own AI disclosure UX |
| Human oversight | Art. 14 | A.9 | MANAGE 2 | Gates 1–3, autonomy levels, kill switch |
| Accuracy, robustness, cybersecurity | Art. 15 | A.6 | MEASURE 2.6–2.7 | Test reports, evals, security gates, OWASP mapping |
| Quality management system | Art. 17 | Clauses 4–10 | GOVERN | This whole process + metrics + retros |
| Post-market monitoring / incidents | Art. 72, 73 | 10.2 | MANAGE 4 | Post-mortems, learning log, observability |

## Data protection (GDPR / CCPA / India DPDP Act)

See `08-security-compliance.md`. Sending code or data to model providers is processing: record provider, region,
retention and training-use settings in an ADR (e.g. "ADR-00xx: LLM providers and data handling").

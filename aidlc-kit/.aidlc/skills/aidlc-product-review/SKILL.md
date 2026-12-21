---
name: aidlc-product-review
description: Challenge a feature idea or plan before building it (product + engineering review) with forcing questions, scope modes, and an explicit go/no-go, producing intent.md the planner uses. Use when a new feature or epic is proposed, before aidlc-decompose, or when scope feels unclear.
---

# Product and engineering review (before any tasks exist)

Run this before `./aidlc plan`. It's cheap, and it prevents building the wrong thing well.

## 1. Forcing questions (answer each in `EPIC-###/intent.md`; ask the human when you can't answer)
1. **Who exactly** has this problem, and how do they solve it today? (evidence, not assumption)
2. **What changes for them** when this ships? State it as a measurable outcome (`enterprise/17` KPIs).
3. **Why now?** What happens if we never build it?
4. **What is the smallest version** that proves the value (walking skeleton)?
5. **What would make this fail** in production? (pre-mortem: top 3)
6. **What must not change?** Contracts, data, brand, compliance constraints (enterprise context).

## 2. Pick a scope mode (record it)
- **Expand**: the idea is too small and a bigger, clearly better version exists. Propose it.
- **Hold**: the scope is right. Lock it.
- **Reduce**: cut to the smallest valuable slice and list what's deferred.
- **Reject/park**: the evidence doesn't support building it now. Record why.

## 3. Engineering review
- Run `./aidlc arch impact <area>` and the readiness pillars relevant to the area (`./aidlc readiness`).
- Identify one-way decisions (ADR needed), risk class (rule-based), data classification, and security/Rule of Two exposure.
- Name the verification strategy up front: how will each acceptance criterion be proven fast?

## 4. Output
`intent.md` with: problem, users, outcome metric, scope mode + deferred list, risks, one-way decisions, verification strategy, open 🔴 questions.
Then hand off to `aidlc-decompose`. Never write code in this skill.

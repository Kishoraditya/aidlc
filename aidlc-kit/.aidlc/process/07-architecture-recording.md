# 07 — Recording Architecture and Changing Documents

## Living architecture: `state/architecture.md`

A C4-lite map kept **in sync with the code**:
1. **Context**: system, users, external systems
2. **Containers**: services, DBs, queues (Mermaid diagram)
3. **Components**: key modules per container, with owner + path
4. **Data**: core entities and where they live
5. **Cross-cutting**: auth, observability, config, deployment
6. **Index of ADRs**

Any PR that changes a boundary, data model, external dependency, protocol or deployment shape **must** update this file in the same PR.

## ADRs (Architecture Decision Records)

- When: choosing or replacing a framework/library/vendor, a data model, an API style, a security approach, a process rule, or anything that's expensive to reverse.
- How: `.aidlc/scripts/new-adr.sh "title"` creates `state/decisions/ADR-####-title.md` from `templates/adr.md`.
- Status: `proposed → accepted | rejected → superseded by ADR-####`. **Only humans set `accepted`.**
- ADRs are immutable once accepted. To change one, write a new ADR that supersedes it.
- Include: context, options (decision matrix), decision, consequences, reversibility, review date.

## Document change classification (every change to a process or state doc)

| Class | Meaning | Approval |
|---|---|---|
| **A: Additive** | Adds new info, contradicts nothing | Agent may merge via normal PR |
| **C: Clarifying** | Rewords or makes precise without changing meaning | Normal PR |
| **X: Contradicting** | Changes an existing rule, fact or decision | **ADR + human approval** |
| **R: Repealing** | Removes a rule, section or decision | **ADR + human approval** |

Tag the PR (`doc-change: A|C|X|R`) and the commit body. When in doubt, classify **up** (C→X).

## Diagrams

Use Mermaid in markdown, so diagrams are versioned, diffable and agent-editable. Use no binary diagram files without a source.

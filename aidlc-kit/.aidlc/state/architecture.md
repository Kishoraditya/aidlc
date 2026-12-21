# Architecture (living document)

> Update in the **same PR** as any change to boundaries, data, dependencies or deployment. See `process/07-architecture-recording.md`.
> Last updated: YYYY-MM-DD by <agent/human> in <PR #>

## 1. System context
```mermaid
flowchart LR
  U[User] --> S[<System>]
  S --> X[(External service)]
```

## 2. Containers
| Container | Tech | Responsibility | Path |
|---|---|---|---|

## 3. Components (per container)
| Component | Path | Responsibility | Owner |
|---|---|---|---|

## 4. Data
| Entity | Store | Contains PII? | Purpose | Retention |
|---|---|---|---|---|

## 5. Cross-cutting
- **Auth:** … · **Config:** env vars only · **Observability:** structured logs + OTel · **Runtime deps:** …

## 6. ADR index
| ADR | Title | Status |
|---|---|---|
| ADR-0001 | Adopt AI-DLC / AI-first SDLC | accepted |

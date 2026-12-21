---
name: aidlc-architecture
description: Discover, document and govern architecture in an AI-DLC repo with C4/ER/sequence/data-flow/deployment diagrams as code, ADRs, fitness functions, drift detection and impact analysis. Use for architecture assessment of existing code, structural changes, new services/integrations, or when asked for architecture diagrams.
---

# Architecture discovery and governance

1. `./aidlc analyze`, then read `analysis/repo-map.md`, `module-graph.mmd`, `er-diagram.mmd`, `dependencies.json`, `env-vars.md`.
2. Update `.aidlc/state/architecture.md` (context → containers → components → data → cross-cutting) using the templates in
   `.aidlc/templates/diagrams/` (Mermaid C4, PlantUML C4, sequence, data flow + trust boundaries, deployment, integration map).
3. Before any structural change: `./aidlc arch impact <path>` and paste the result into the task log. Consider importers, open tasks, tests, contracts.
4. Encode rules as fitness functions in `.aidlc/config.json → fitness.forbidden` (layering, no cycles, fan-out), then run `./aidlc arch check`.
5. After agreement, `./aidlc arch baseline` + ADR. Use `./aidlc arch drift` to report new or removed cross-boundary dependencies.
6. Every decision that is expensive to reverse gets an ADR (`.aidlc/scripts/new-adr.sh "<title>"`) with options, weighted matrix, consequences and reversibility. Only humans accept.
7. `./aidlc visualize` regenerates diagrams and the control centre (Architecture tab: animated data flow, violations in red).

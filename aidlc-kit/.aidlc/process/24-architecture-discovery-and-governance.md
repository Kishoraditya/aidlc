# 24 — Architecture: discovery, diagrams, fitness functions, drift, impact

## Discovery and assessment (brownfield first)
`aidlc analyze` produces (in `.aidlc/state/analysis/`): repo map, dependency inventory with resolved versions, version-pinned docs index,
env-var inventory (names only), internal module graph (Mermaid), ER diagram from SQL, a minimal CycloneDX SBOM, and fitness results.
An architect agent turns this into `state/architecture.md` (C4-lite) and proposes ADRs for implicit decisions it finds.

## Diagram catalogue (diagrams as code, reviewed in PRs)

| Diagram | Source | Template / generator |
|---|---|---|
| System context / container / component (C4) | `architecture.md` | `templates/diagrams/c4-context.mmd`, `c4-container.puml` (PlantUML C4) |
| Module/dependency graph | code | generated: `analysis/module-graph.mmd` (`aidlc analyze`) |
| Dependency & integration map | manifests | generated: `visuals/dependency-map.mmd`; external integrations in `templates/diagrams/integration-map.mmd` |
| Database ER | SQL migrations | generated: `analysis/er-diagram.mmd` |
| API contracts + sequence diagrams | OpenAPI/schemas | `templates/diagrams/sequence.mmd` |
| Data flow + trust boundaries | threat model | `templates/diagrams/dataflow-trust.mmd` |
| Deployment / infrastructure topology | IaC/compose | `templates/diagrams/deployment.mmd` |
| Task graph, workflow states, ADR timeline | AI-DLC state | generated: `visuals/*.mmd` (`aidlc visualize`) |
| Animated views (task replay, data-flow) | AI-DLC state | control centre: `.aidlc.local/visuals/control-centre.html` |

Mermaid renders natively on GitHub/GitLab. PlantUML/Structurizr are fine where the enterprise standardises on them (C4-PlantUML).

## Fitness functions (`.aidlc/config.json → fitness`, gate `architecture`)
```json
"fitness": {"no_cycles": true, "max_fan_out": 25,
  "forbidden": [{"from": "src/domain/**", "to": "src/infra/**", "why": "hexagonal: domain must not depend on infrastructure"}]}
```
`aidlc arch check` fails on violations. For richer per-language rules, add gates for dependency-cruiser (JS/TS),
import-linter (Python) or ArchUnit (JVM). Performance budgets, bundle size and API-compatibility checks are fitness functions too: add them as gates.

## Drift detection
`aidlc arch baseline` records the accepted directory-level dependency graph (accept it via ADR). `aidlc arch drift` lists added/removed edges.
The dashboard shows drift, and new cross-boundary edges need an ADR or a fix.

## Impact analysis before structural change
`aidlc arch impact <path>` returns direct and transitive importers, open tasks touching them, likely tests and related contracts.
Planner and architect run it before decomposing a structural change, and paste the result into the task log.
`aidlc review` also flags backward-incompatible JSON/OpenAPI contract changes (removed fields) and destructive migrations.

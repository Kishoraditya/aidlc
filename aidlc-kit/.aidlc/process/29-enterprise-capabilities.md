# 29 — Enterprise Capabilities Matrix

| Capability | Why it matters | How it's provided |
|---|---|---|
| Requirements traceability | Every requirement maps to implementation and tests | EARS criteria → `verify` command → result → changed files (test report, dashboard Traceability tab) |
| Change impact analysis | Know what breaks before changing it | `aidlc arch impact <path>`, importers in context packages, review flags |
| Technical-debt registry | Track and prioritise accumulated debt | `aidlc debt add/list` → `state/tech-debt.md` (impact × interest ÷ effort). Discovered debt becomes tasks |
| Feature flags | Ship incomplete/risky work safely | Required in the rollback plan for L/R tasks. Flag inventory lives in the flag system (link it in enterprise/12). Flags get removal tasks |
| Database migration governance | Prevent destructive schema changes | `migrations/**` is risk R by rule. Review blocks DROP/TRUNCATE/RENAME without an expand→migrate→contract plan + rollback + human approval. `migration` gate |
| Rollback and recovery | Recover from failed deployments | Rollback section in every L/R contract, feature flags, release provenance identifies exactly what shipped |
| Disaster recovery | Recover system and project state | Product DR in enterprise/12 (RPO/RTO). Project state via `aidlc snapshot`/`restore` plus git remotes |
| Agent evaluation framework | Measure agent quality over time | Metrics (process/19), events per agent/model, `aidlc eval run` on golden tasks |
| Model-agnostic execution | Avoid vendor lock-in | Agents are shell commands in config, instructions in AGENTS.md + Agent Skills, schemas are model-neutral |
| Tool registry | Standardise approved tools and versions | `.aidlc/registry/tools.json` (checked at readiness) + `policy/mcp-allowlist.yaml` |
| Plugin architecture | Extend without modifying core | `.aidlc/plugins/*.py` with `COMMANDS` and `on_run(ctx)` hooks |
| Workflow versioning | Reproduce historical executions | `.aidlc/VERSION` + framework hash on every transition, verification and event. `aidlc upgrade` + ADR |
| Policy versioning | Know which rules governed a change | `policy_hash()` of constitution/AGENTS/process/policy/config recorded everywhere |
| Cost and budget controls | Prevent runaway agent spend | `budgets.task_tokens/task_cost_usd` halt the pipeline. Costs per task/role/model on the dashboard |
| Human override | Pause, reject, reassign, intervene | `aidlc pause/unpause`, `task reject/reassign/block`, `gate-override`, guard kill switch |
| Failure classification | Separate code defects from tool failures and bad requirements | `verify.classify_failure`: code_defect, tool_failure, environment, rate_limit, timeout, bad_requirement, flaky. It drives retries and blocking |
| Knowledge freshness | Detect stale docs and assumptions | Fact `expires`, enterprise `review_by`, doc-vs-code age checks in context packages, audit |
| Backward compatibility | Protect existing consumers | Review flags removed fields in JSON/OpenAPI contracts. `contract` gate. Deprecation via ADR |
| Release provenance | Know exactly what went into a release | `aidlc release prepare` → `releases/vX/provenance.json` (commits, tasks, verification heads, overrides, policy, SBOM, audit) |
| Agent regression testing | New prompts/models must not degrade quality | Golden set + `aidlc eval run`; required before changing AGENTS.md/skills/models (ADR) |
| Verified vs reported completion | "Done" must be proven | `implemented` vs `verified` states, stale-verification detection, approval refusal |

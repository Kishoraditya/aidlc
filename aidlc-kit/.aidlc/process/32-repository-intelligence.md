# 32 · Repository intelligence, impact, contracts, instructions, drift

**Bottom line:** the repository is described as data, kept current, and used to decide autonomy, reviewers and tests.

| Capability | Command | Output | Used by |
|---|---|---|---|
| Repository model | `aidlc intel build/show/check` | `.aidlc/intelligence/repository.json` | context packages, impact, deploy, calibration |
| Impact / blast radius | `aidlc impact T` | `tasks/T/impact.json` | autonomy cap, independent review, reviewers, tests to run, rollout |
| Contracts | `aidlc contracts scan/baseline/diff/check/testgen` | `.aidlc/intelligence/interfaces.json` | `contracts` gate, impact, deploy |
| Instructions | `aidlc instructions [--for P] [--check]` | precedence + findings | `instructions` gate, context packages |
| Drift | `aidlc drift scan/propose/check` | `.aidlc/state/drift.md` | draft tasks (Gate 1) |
| Ecosystems | `.aidlc/adapters/ecosystems/*.json` | detection + commands | env, gates, intelligence |

## Rules
- The model is generated; only its `human` section is edited by people. It is refreshed automatically when a task
  changes structural files, and `intel check` fails CI when it is stale.
- Impact levels: low · medium · high · critical (destructive migration or breaking contract is always critical).
  Autonomy cap: critical L1, high L2, medium L3, low L4. High/critical or security-sensitive → independent review.
- A breaking contract change needs `tasks/T/migration-plan.md` (versioning, consumers, deprecation window, rollout,
  rollback) or an accepted ADR referenced by the task.
- Instruction precedence: enterprise policy and the constitution are non-overridable; nearer `AGENTS.md` beats a
  farther one; agent-specific files apply only to their agent and scope; developer-local notes are lowest and can never relax a rule.
- Drift is never fixed automatically. Detect → explain → propose (draft task with `drift check --id` as its test) → human approves → agent fixes → detector verifies.

## Adding an ecosystem
Copy an adapter in `.aidlc/adapters/ecosystems/`, set `detect`, `runtime.version_files`, `install/build/test/lint/typecheck`
options (`when`, `if_dep`, `if_script`, `if_bin`), `source_globs`, `test_globs`. Run `aidlc init --force` to re-detect gates.

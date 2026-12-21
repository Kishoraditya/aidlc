# 28 — Workflow State Machine and the `aidlc` CLI

## States (verified ≠ implemented)
```
draft ─G1→ ready → claimed → context_ready → executing → implemented → verifying → verified → awaiting_approval ─G2→ approved → integrated → done
   side states: blocked · failed · dropped          code change after verify: verified/awaiting/approved → implemented (retest)
```
- Allowed transitions are enforced (`core.TRANSITIONS`). Human-only edges (approve, reopen, unblock, restore) refuse agent sessions.
- `--force` requires `--reason` and is listed by `aidlc audit` (principle 12).
- Every transition is appended to the task's `state.jsonl` with actor, reason, policy hash and framework version.
- Diagram: `.aidlc/state/visuals/workflow-states.mmd`.

## `./aidlc build-and-test next`: the one command
| # | Step | What happens |
|---|---|---|
| 1 | Read state | tasks, kill switch |
| 2 | Readiness | git/python, gates configured, tool registry, lock, enterprise context warning |
| 3 | Policies | policy hash + framework version recorded |
| 4 | Next eligible task | own in-flight task first, else first ready task (risk-first), skipping duplicates (existing branches) |
| 5 | Dependencies | must be integrated/done; budget check |
| 6 | Context package | built with budget, relevance and provenance. CONFLICT halts |
| 7 | Agent + tools | by role from config (`.aidlc.local/config.json` agents) or interactive |
| 8 | Isolation | task branch (or worktree), lock |
| 9 | Execute | interactive: the calling agent implements, then runs the same command again. Headless (`--run`): agent command with timeout, retries, failure classification |
| 10 | Verify | gates by change type + acceptance, flaky reruns, bound to file content, test report generated |
| 11 | Approval | Gate 2 request in the approval queue (or policy auto-approval class) |
| 12 | Integration | merge-tree conflict check against base |
| 13 | Evidence | log entry, state committed to the task branch |
| 14 | Handoff | portable `handoff.yaml/json`, lock released |
| 15 | Next | prints the next eligible tasks (`--loop N --run` continues) |

Every run has a journal in `.aidlc.local/runs/`. `aidlc resume` continues from the last completed step. A halt is safe: fix the cause and run the same command again.

## Command reference
| Command | Purpose |
|---|---|
| `aidlc init` | initialise: config with auto-detected gates, local layer, framework lock, analysis |
| `aidlc onboard [--print\|--interactive\|--link P]` | enterprise/project context discovery |
| `aidlc analyze` | brownfield discovery (deps + versioned docs, env vars, module graph, ER, SBOM, fitness) |
| `aidlc plan "<request>"` / `--validate` | Inception scaffold + planning brief / Gate-1 validation (duplicates, acceptance, graph) |
| `aidlc build-and-test next [--run] [--loop N] [--task T] [--agent A]` | execute the next eligible task end to end |
| `aidlc task new\|show\|list\|block\|unblock\|drop\|reassign\|reject` | task management + duplicate detection + rule-based risk |
| `aidlc context T` · `aidlc compact T` | context package · log compaction |
| `aidlc verify T [--worktree]` | independent verification |
| `aidlc review T [--agent A]` | deterministic review package + optional cross-family reviewer agent |
| `aidlc approve plan [EPIC\|all]` · `approve T` · `approve vX.Y.Z` | Gates 1 / 2 / 3 (human-only) |
| `aidlc gate-override T --gate G --reason R --by human:x` | recorded, fingerprint-bound override |
| `aidlc status` · `aidlc explain T\|ADR` | progress · decisions/timeline/evidence |
| `aidlc handoff T` · `aidlc resume [T --readback "…"] [--abort]` | portable handoff · resume interrupted/inherited work |
| `aidlc sync` | merged branches → integrated/done; merges without approval flagged |
| `aidlc audit` | compliance and evidence checks |
| `aidlc visualize` | Mermaid diagrams + the visual control centre |
| `aidlc arch check\|baseline\|drift\|impact P` | fitness functions, drift, impact analysis |
| `aidlc scan secrets\|pii` | deterministic scanners |
| `aidlc research new\|check` · `aidlc blocker T --log F` · `aidlc knowledge add\|list\|stale` | research, blockers, reusable knowledge |
| `aidlc debt add\|list` · `aidlc evidence add T F` | tech-debt registry · Layer-2 evidence |
| `aidlc release prepare\|tag vX` | readiness, SBOM, provenance → (human approval) → local tag |
| `aidlc snapshot` / `restore F` | disaster recovery of project state |
| `aidlc pause` / `unpause` | kill switch (human override) |
| `aidlc eval run --agent CMD` | agent/prompt/model regression on golden tasks |
| `aidlc upgrade --from KIT` · `aidlc lock` · `aidlc self-test` · `aidlc doctor` | framework lifecycle |

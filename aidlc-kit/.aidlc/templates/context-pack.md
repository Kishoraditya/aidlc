# Context Pack: TASK-0000

> Load **only** this. Expand below with a reason. Target total: ≤ 40% of the context window.

## Must read (in order)
1. `.aidlc/state/project-context.md` → sections: <Stack>, <Commands>
2. `.aidlc/state/architecture.md` → section: <Container/Component name>
3. `state/tasks/TASK-0000/contract.md`
4. ADRs: `ADR-0003-…`

## Code (files / symbols)
| Path | Why |
|------|-----|
| `src/…/module.py` → `ClassName.method` | function being changed |
| `tests/…/test_module.py` | existing tests to extend |

## Reference (on demand)
- Library docs: <name + version + link / MCP docs tool>
- Process: `.aidlc/process/04-testing-policy.md`

## Do NOT load
- `<large/generated dirs>`, `vendor/`, `dist/`, data dumps

## Expanded during work (append, with reason)
- `<path>`: needed because …

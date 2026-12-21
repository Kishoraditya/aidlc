# 06 — Logging and Traceability

The goal: **any human or agent can reconstruct what happened, why, and on what evidence**, without asking.

## The four logs

| Log | Location | Granularity | Written |
|---|---|---|---|
| **Session log** | `state/logs/YYYY-MM-DD-<agent>-<n>.md` | One agent session | Start + end of every session |
| **Task log** | `state/tasks/TASK-####/log.md` | One task, append-only | Every meaningful step |
| **Decision log** | `state/decisions/ADR-####-*.md` | One architectural/process decision | When a decision is made |
| **Learning log** | `state/learning-log.md` | One insight/mistake per line | After incidents, reviews, retros |

## Task log entry format (append-only, never rewrite history)

```markdown
### 2026-11-21 14:05 · claude-code · step: implement
- did: added `PdfLoader.parse()` + 6 unit tests
- why: AC-2 (multi-page PDFs) [source: contract.md]
- cmds: `make test` → 48 passed, 0 failed
- ASSUMPTION: scanned PDFs are out of scope (asked in questions.md Q3)
- next: integration test with fixture `tests/fixtures/3page.pdf`
```

## Tagging claims (epistemic hygiene)

`[source: path|url]` (fact from a named source) · `[reasoning]` (derived by the agent) · `[ASSUMPTION]` (unverified) · `[GUESS]` (avoid this; if you must, flag it for a human)

## Application/runtime logging (code standards)

- Structured JSON logs (`timestamp, level, service, trace_id, task?, event, ...`).
- Levels: `DEBUG` for development only, `INFO` for business events, `WARN` for recoverable problems, `ERROR` for failures needing action.
- **Never log** secrets, tokens, passwords, full PII or payment data. Mask them at the logger.
- Propagate `trace_id` across services (OpenTelemetry recommended).
- LLM/agent calls: log model, prompt version, token usage, latency and cost to an LLM observability tool (e.g. Langfuse, which is open source).

## Traceability chain (must be unbroken)

`Query → EPIC → STORY (AC) → TASK contract → commits [TASK-####] → PR → test report → release → CHANGELOG`
CI check `scripts/check-aidlc.py` verifies that the PR references an existing task with a filled test report.

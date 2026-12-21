# 16 — Observability: logs and traces per agent type

Two layers of telemetry:
1. **Process telemetry** (always on, file-based): `.aidlc/state/logs/events.jsonl`. This is cheap, works offline and is reviewable in PRs.
2. **Runtime telemetry** (optional, recommended for L3/L4 and for AI features in the product): OpenTelemetry traces
   using the **GenAI semantic conventions**, exported to any OTLP backend (Langfuse, Phoenix, Grafana, Datadog…).

> Status note: as of 2026 every `gen_ai.*` convention is still marked **Development** (not stable), and in June 2026
> (semconv v1.42.0) the GenAI conventions moved to a dedicated `semantic-conventions-genai` repo.
> **Pin the semconv version** in your instrumentation and set `OTEL_SEMCONV_STABILITY_OPT_IN` deliberately.

## Event schema (process telemetry)

One JSON object per line (`schemas/event.schema.json`). Write events with `python3 .aidlc/scripts/log-event.py`.

```json
{"ts":"2026-11-22T10:04:11Z","trace_id":"t-7f3a","span_id":"s-01","parent_span_id":null,
 "agent":"claude-code","model":"claude-opus-5-5","role":"builder","task":"TASK-0004",
 "event":"gate","name":"make test","status":"ok","duration_ms":8120,
 "tokens_in":0,"tokens_out":0,"cost_usd":0,"attrs":{"passed":48,"failed":0}}
```

`event` ∈ `session_start · session_end · plan · decision · tool · gate · build · test · review · security · handoff · message · block · error · release`

## Required fields per role

| Role | Must emit | Key `attrs` |
|---|---|---|
| orchestrator | `plan` (dispatch), `message`, `handoff` | `dispatched_to`, `ready_count`, `group` |
| planner | `plan`, `decision` | `tasks_created`, `questions_open`, `risk_class` |
| architect | `decision` | `adr`, `reversibility`, `options` |
| builder | `tool`, `build`, `gate` | `files_changed`, `attempt`, `command` |
| tester | `test`, `gate` | `passed`, `failed`, `coverage_changed_lines` |
| reviewer | `review` | `verdict` (approve-suggest/changes), `findings` |
| security | `security` | `scanner`, `high`, `critical`, `suppressed` |
| any | `session_start`/`session_end`, `error`, `block` | `reason`, `question_ref` |

## Mapping to OpenTelemetry GenAI conventions

| Our event | OTel span (GenAI semconv) | Key attributes |
|---|---|---|
| session (agent run) | `invoke_agent {agent}` | `gen_ai.agent.name`, `gen_ai.agent.id`, `gen_ai.operation.name=invoke_agent` |
| model call | `chat {model}` | `gen_ai.provider.name`, `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` |
| tool | `execute_tool {tool}` | `gen_ai.tool.name`, `gen_ai.tool.call.id` |
| task / gate | custom INTERNAL span | `aidlc.task.id`, `aidlc.role`, `aidlc.gate`, `aidlc.risk_class` |

Use `trace_id` = one per task attempt, so a whole task (plan → build → test → review) shows as one trace.

## Privacy and retention

- **Never** record prompt/response bodies containing secrets or personal data. Content capture is off by default.
- Events in git: keep metadata only. Full transcripts (if kept) go to the observability backend with a retention limit (e.g. 30–90 days).
- Logs are evidence for audits (ISO 42001 / EU AI Act record-keeping), so don't rewrite history. Append corrections instead.

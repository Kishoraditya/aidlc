"""OpenTelemetry export (v3.3): ship AI-DLC events as OTLP/HTTP JSON traces to any collector (Grafana Tempo,
Honeycomb, Datadog, Jaeger, Langfuse, Arize Phoenix, an otel-collector …). Stdlib only, no SDK needed.

Mapping (OpenTelemetry GenAI semantic conventions where they exist):
  trace  = one task run (AIDLC_TRACE_ID; hashed to 16 bytes)     span = one event (gate, transition, tool call, …)
  resource: service.name=aidlc, service.version, vcs.repository.name
  attributes: aidlc.task, aidlc.event, aidlc.role, gen_ai.agent.name, gen_ai.request.model, plus the event's attrs
  status: ERROR for fail/deny/blocked, OK otherwise

Export is incremental (cursor in .aidlc.local/otel-cursor.json), batched, redacted (events are redacted at write),
and goes through the resilience layer (retry, Retry-After, circuit breaker). Config:
  "otel": {"endpoint": "http://localhost:4318/v1/traces", "headers_env": "OTEL_EXPORTER_OTLP_HEADERS", "batch": 500}
or the standard OTEL_EXPORTER_OTLP_ENDPOINT / OTEL_EXPORTER_OTLP_TRACES_ENDPOINT environment variables.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone

from core import LOCAL, ROOT, VERSION, all_events, load_config, read_json, write_json

CURSOR = LOCAL / "otel-cursor.json"
ERROR = {"fail", "deny", "blocked", "error", "failed"}


def _hex(s: str, n: int) -> str:
    return hashlib.sha256(s.encode()).hexdigest()[: n * 2]


def _ns(ts: str) -> int:
    try:
        return int(datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp() * 1e9)
    except (TypeError, ValueError):
        return 0


def _attr(k: str, v) -> dict:
    if isinstance(v, bool):
        return {"key": k, "value": {"boolValue": v}}
    if isinstance(v, int):
        return {"key": k, "value": {"intValue": str(v)}}
    if isinstance(v, float):
        return {"key": k, "value": {"doubleValue": v}}
    return {"key": k, "value": {"stringValue": v if isinstance(v, str) else json.dumps(v)[:2000]}}


def to_otlp(events: list[dict]) -> dict:
    spans = []
    for e in events:
        start = _ns(e.get("ts", ""))
        dur = int(float((e.get("attrs") or {}).get("duration_ms", 0) or 0) * 1e6) or int(float((e.get("attrs") or {}).get("duration_s", 0) or 0) * 1e9)
        attrs = [_attr("aidlc.task", e.get("task", "")), _attr("aidlc.event", e.get("event", "")), _attr("aidlc.role", e.get("role", "")),
                 _attr("aidlc.status", e.get("status", "")), _attr("aidlc.policy", e.get("policy", "")),
                 _attr("gen_ai.agent.name", e.get("agent", "")), _attr("gen_ai.request.model", e.get("model", ""))]
        attrs += [_attr(f"aidlc.{k}", v) for k, v in (e.get("attrs") or {}).items() if v is not None]
        spans.append({"traceId": _hex(e.get("trace_id", "t-none"), 16), "spanId": _hex(e.get("span_id", "") + e.get("ts", ""), 8),
                      "parentSpanId": _hex(e.get("trace_id", "t-none") + "#root", 8) if e.get("event") != "run" else "",
                      "name": f"{e.get('event', '')}:{e.get('name', '')}".rstrip(":"), "kind": 1,
                      "startTimeUnixNano": str(start), "endTimeUnixNano": str(start + max(dur, 1_000_000)),
                      "attributes": attrs,
                      "status": {"code": 2 if str(e.get("status")) in ERROR else 1}})
    return {"resourceSpans": [{
        "resource": {"attributes": [_attr("service.name", "aidlc"), _attr("service.version", VERSION),
                                    _attr("vcs.repository.name", ROOT.name)]},
        "scopeSpans": [{"scope": {"name": "aidlc", "version": VERSION}, "spans": spans}]}]}


def endpoint() -> str | None:
    c = load_config().get("otel") or {}
    if c.get("endpoint"):
        return c["endpoint"]
    if os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"):
        return os.environ["OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"]
    if os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"].rstrip("/") + "/v1/traces"
    return None


def headers() -> dict:
    raw = os.environ.get((load_config().get("otel") or {}).get("headers_env", "OTEL_EXPORTER_OTLP_HEADERS"), "")
    out = {}
    for part in raw.split(","):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def export(dry_run: bool = False, all_: bool = False) -> dict:
    import resilience
    url = endpoint()
    evs = all_events()
    c0 = (read_json(CURSOR, {}) or {}) if not all_ else {}
    cur, done_ids = c0.get("ts", ""), set(c0.get("ids", []))
    new = [e for e in evs if e.get("ts", "") > cur or (e.get("ts", "") == cur and e.get("span_id") not in done_ids)] if cur else evs
    batch = int((load_config().get("otel") or {}).get("batch", 500))
    if dry_run or not url:
        return {"endpoint": url, "events": len(new), "sent": 0, "dry_run": True, "sample": to_otlp(new[:2]) if new else None,
                "why": None if url else "no endpoint: set otel.endpoint or OTEL_EXPORTER_OTLP_ENDPOINT"}
    sent = 0
    for i in range(0, len(new), batch):
        chunk = new[i:i + batch]
        resilience.http("POST", url, headers(), to_otlp(chunk), expect_json=False)
        sent += len(chunk)
        last = chunk[-1].get("ts", "")
        ids = [e.get("span_id") for e in new[: i + len(chunk)] if e.get("ts") == last]
        write_json(CURSOR, {"ts": last, "ids": ids, "sent_total": (read_json(CURSOR, {}) or {}).get("sent_total", 0) + len(chunk)})
    return {"endpoint": url, "events": len(new), "sent": sent, "dry_run": False}

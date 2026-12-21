#!/usr/bin/env python3
"""log-event.py: append a process event to .aidlc/state/logs/events.jsonl (schema: schemas/event.schema.json).

Usage:
  log-event.py --event gate --name "make test" --status ok --task TASK-0004 \
               [--agent claude-code --model claude-opus-5-5 --role builder] [--attrs '{"passed":48}'] \
               [--duration-ms 8120 --tokens-in 0 --tokens-out 0 --cost-usd 0]

Defaults for agent/model/role/task/trace come from env: AIDLC_AGENT, AIDLC_MODEL, AIDLC_ROLE, AIDLC_TASK, AIDLC_TRACE_ID.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(__file__))
from aidlc_lib import event_path, LOGS, append_jsonl, now  # noqa: E402

EVENTS = {"session_start", "session_end", "plan", "decision", "tool", "gate", "build", "test", "review",
          "security", "handoff", "message", "block", "error", "release", "docs"}
ROLES = {"orchestrator", "planner", "architect", "builder", "tester", "reviewer", "security", "doc-keeper", "release", "human"}


def main() -> None:
    """Validate arguments against the schema's enums and append the event."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--event", required=True, choices=sorted(EVENTS))
    ap.add_argument("--status", default="info", choices=["ok", "fail", "blocked", "skipped", "info"])
    ap.add_argument("--name", default="")
    ap.add_argument("--task", default=os.environ.get("AIDLC_TASK", ""))
    ap.add_argument("--agent", default=os.environ.get("AIDLC_AGENT", "unknown"))
    ap.add_argument("--model", default=os.environ.get("AIDLC_MODEL", ""))
    ap.add_argument("--role", default=os.environ.get("AIDLC_ROLE", "builder"), choices=sorted(ROLES))
    ap.add_argument("--trace-id", default=os.environ.get("AIDLC_TRACE_ID", ""))
    ap.add_argument("--parent-span-id", default=None)
    ap.add_argument("--attrs", default="{}")
    ap.add_argument("--duration-ms", type=int, default=0)
    ap.add_argument("--tokens-in", type=int, default=0)
    ap.add_argument("--tokens-out", type=int, default=0)
    ap.add_argument("--cost-usd", type=float, default=0.0)
    a = ap.parse_args()
    try:
        attrs = json.loads(a.attrs)
    except json.JSONDecodeError:
        sys.exit("--attrs must be JSON")
    evt = {"ts": now(), "trace_id": a.trace_id or f"t-{a.task or 'none'}", "span_id": "s-" + uuid.uuid4().hex[:8],
           "parent_span_id": a.parent_span_id, "agent": a.agent, "model": a.model, "role": a.role, "task": a.task,
           "event": a.event, "name": a.name, "status": a.status, "duration_ms": a.duration_ms,
           "tokens_in": a.tokens_in, "tokens_out": a.tokens_out, "cost_usd": a.cost_usd, "attrs": attrs}
    append_jsonl(event_path(a.task), evt)
    print(evt["span_id"])


if __name__ == "__main__":
    main()

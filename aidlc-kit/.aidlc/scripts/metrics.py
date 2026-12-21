#!/usr/bin/env python3
"""metrics.py: AI-DLC process metrics from repo state (process/19). No external services.

Usage: metrics.py [--json]

Reports: tasks by status, throughput (done), estimate mix, gate-stop count (blocked events/questions),
guard blocks, cost/tokens by role and model, review verdicts, handoff read-back success, discovered-work ratio.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(__file__))
from aidlc_lib import LOGS, load_tasks  # noqa: E402


def collect() -> dict:
    """Aggregate metrics from task contracts and the events log."""
    tasks = load_tasks()
    status = Counter(str(t.get("status")) for t in tasks.values())
    sizes = Counter(str(t.get("size_mandates")) for t in tasks.values())
    discovered = sum(1 for t in tasks.values() if t.get("discovered_from"))
    from aidlc_lib import all_event_files
    events = [json.loads(line) for f in all_event_files() for line in f.read_text().splitlines() if line.strip()]
    by = Counter(e.get("event") for e in events)
    cost_role: dict[str, float] = defaultdict(float)
    cost_model: dict[str, float] = defaultdict(float)
    tokens = 0
    for e in events:
        cost_role[e.get("role", "?")] += float(e.get("cost_usd") or 0)
        cost_model[e.get("model") or "?"] += float(e.get("cost_usd") or 0)
        tokens += int(e.get("tokens_in") or 0) + int(e.get("tokens_out") or 0)
    reviews = Counter(e.get("attrs", {}).get("verdict") for e in events if e.get("event") == "review")
    handoffs = [e for e in events if e.get("event") == "handoff" and e.get("name") == "accept"]
    gate_fail = sum(1 for e in events if e.get("event") == "gate" and e.get("status") == "fail")
    return {
        "tasks_total": len(tasks), "tasks_by_status": dict(status), "size_mix_mandates": dict(sizes),
        "discovered_work_ratio": round(discovered / len(tasks), 2) if tasks else 0,
        "events_by_type": dict(by), "gate_failures": gate_fail,
        "gate_stops_blocked": by.get("block", 0) + status.get("blocked", 0),
        "guard_blocks": sum(1 for e in events if str(e.get("name", "")).startswith("guard:")),
        "review_verdicts": {str(k): v for k, v in reviews.items()},
        "handoff_readback_ok": f"{sum(1 for e in handoffs if e.get('status') == 'ok')}/{len(handoffs)}",
        "tokens_total": tokens, "cost_usd_by_role": dict(cost_role), "cost_usd_by_model": dict(cost_model),
    }


def main() -> None:
    """Print metrics as a table or JSON."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    m = collect()
    if ap.parse_args().json:
        print(json.dumps(m, indent=2))
        return
    for k, v in m.items():
        print(f"{k:24} {v}")


if __name__ == "__main__":
    main()

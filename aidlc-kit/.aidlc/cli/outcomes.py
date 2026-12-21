"""outcomes.py: measure what the process costs and what it delivers, per task, without anyone typing numbers (v4).

Why: in the pilot `usage` existed but stayed empty, so nobody could say whether the kit made work faster. Uber tracks
cost per merged PR and revert rate; METR measures time on task. Everything here comes from records the kit already
writes: state transitions, verification and evaluation files, model-call logs, git history.

    ./aidlc outcomes [--days 30] [--json]     per task + medians; and where agents drifted (the drift report)

Per task: lead time (ready → awaiting approval), build time (claimed → implemented), human review wait
(awaiting_approval → approved), fix rounds (verification failures), evaluation verdict, model calls / tokens /
cost (providers' calls.jsonl + `aidlc usage`), lines changed, kit state commits, reverts.
Drift report: the ways builders left the plan, counted: scope vetoes, writes outside touches (sandbox), context
expansions, weakened-test findings, criteria edited after Gate 1, handoffs, halts by step.
"""
from __future__ import annotations

import json
import re
import statistics
from datetime import datetime, timezone

from core import LOCAL, all_events, git, history, load_all_tasks, load_config, read_json, say, task_dir


def _ts(s: str) -> datetime | None:
    try:
        return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _span(h: list[dict], a: set[str], b: set[str]) -> float | None:
    t0 = next((_ts(x["ts"]) for x in h if x.get("to") in a), None)
    t1 = next((_ts(x["ts"]) for x in reversed(h) if x.get("to") in b), None)
    return round((t1 - t0).total_seconds() / 3600, 2) if t0 and t1 and t1 >= t0 else None


def _calls() -> list[dict]:
    p = LOCAL / "models" / "calls.jsonl"
    out = []
    for ln in p.read_text(errors="replace").splitlines() if p.exists() else []:
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            pass
    return out


def per_task(days: int = 0) -> list[dict]:
    tasks = load_all_tasks()
    calls = _calls()
    base = load_config()["base_branch"]
    log = git("log", "--format=%H%x00%s%x00%b%x1e", "-n", "2000", base) or git("log", "--format=%H%x00%s%x00%b%x1e", "-n", "2000")
    commits = [c.split("\x00") for c in log.split("\x1e") if c.strip()]
    rows = []
    cutoff = datetime.now(timezone.utc).timestamp() - days * 86400 if days else 0
    for tid, t in tasks.items():
        h = history(tid)
        if not h:
            continue
        last = _ts(h[-1]["ts"])
        if cutoff and last and last.timestamp() < cutoff:
            continue
        d = task_dir(tid)
        mine = [c for c in commits if len(c) >= 3 and re.search(rf"{tid}\b", c[1] + c[2])]
        state_commits = sum(1 for c in mine if c[1].strip().startswith("chore(aidlc)"))
        reverts = sum(1 for c in mine if c[1].lower().startswith("revert"))
        try:                                      # `aidlc usage` reports + model-call events (cost includes providers' calls)
            import execution
            u = execution.usage(tid)
            usage = {"calls": u.get("model_calls", 0), "tokens": u.get("tokens", 0), "cost_usd": u.get("cost_usd", 0)}
        except Exception:
            usage = {}
        mc = [c for c in calls if c.get("task") == tid]
        ev = read_json(d / "evaluation.json", {}) or {}
        rows.append({
            "task": tid, "risk": t.get("risk_class"), "status": t["status"], "batch": t.get("batch") or "",
            "lead_h": _span(h, {"ready"}, {"awaiting_approval", "approved"}),
            "build_h": _span(h, {"claimed", "context_ready"}, {"implemented"}),
            "review_wait_h": _span(h, {"awaiting_approval"}, {"approved"}),
            "fix_rounds": sum(1 for x in h if x.get("from") == "verifying" and x.get("to") == "executing"),
            "eval": ev.get("verdict", ""),
            "model_calls": len(mc) + int(usage.get("calls") or 0),
            "tokens": sum(int(c.get("input_tokens") or 0) + int(c.get("output_tokens") or 0) for c in mc) + int(usage.get("tokens") or 0),
            "cost_usd": round(float(usage.get("cost_usd") or 0) or sum(float(c.get("cost_usd") or 0) for c in mc), 4),
            "state_commits": state_commits, "commits": len(mine), "reverts": reverts,
        })
    return rows


def _attr(e: dict, k: str):
    """Event attributes live under `attrs` (core.event); older records put them at the top level."""
    return e.get(k) if k in e else (e.get("attrs") or {}).get(k)


# v4.1 (B14): the v4.0 table matched fields that core.event never writes at the top level (verdict, exit_state), and
# event names nothing emits ("pipeline"), so every drift count but context expansions and guard reads stayed 0.
DRIFT = [("scope veto (changed outside touches)", lambda e: e.get("name") == "evaluation" and _attr(e, "verdict") == "block"
          and "scope" in (_attr(e, "blocking_rules") or [])),
         ("evaluation blocks (any rule)", lambda e: e.get("name") == "evaluation" and _attr(e, "verdict") == "block"),
         ("sandbox: write outside allowed paths", lambda e: e.get("event") == "sandbox" and _attr(e, "exit_state") == "boundary_violation"),
         ("context expansions", lambda e: e.get("name") == "context-expand"),
         ("reads outside the boundary (guard)", lambda e: e.get("name") in {"guard:read-outside-boundary", "guard:shell-read-outside-boundary"}),
         ("hold-out reads refused (guard)", lambda e: e.get("name") == "guard:holdout-read"),
         ("verification failures", lambda e: e.get("event") == "transition" and e.get("name") == "verifying->executing"),
         ("handoffs to another agent", lambda e: e.get("event") == "handoff" and e.get("name") == "accept"),
         ("pipeline halts", lambda e: e.get("event") == "block" and e.get("status") == "blocked")]


def drift() -> dict:
    ev = all_events()
    out = {name: sum(1 for e in ev if f(e)) for name, f in DRIFT}
    import quality
    try:
        out["weakened-test findings (this branch)"] = len([f for f in quality.test_integrity().get("findings", []) if f["severity"] == "block"])
    except Exception:
        out["weakened-test findings (this branch)"] = None
    return out


def _med(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return round(statistics.median(xs), 2) if xs else None


def run(a) -> int:
    rows = per_task(int(getattr(a, "days", 0) or 0))
    summ = {k: _med([r[k] for r in rows]) for k in ("lead_h", "build_h", "review_wait_h", "fix_rounds", "tokens", "cost_usd")}
    summ["tasks"] = len(rows)
    summ["state_commit_share"] = round(sum(r["state_commits"] for r in rows) / max(1, sum(r["commits"] for r in rows)), 2)
    summ["revert_rate"] = round(sum(1 for r in rows if r["reverts"]) / max(1, len(rows)), 2)
    dr = drift()
    if getattr(a, "json", False):
        say(json.dumps({"summary": summ, "tasks": rows, "drift": dr}, indent=2))
        return 0
    say(f"{'task':<10} {'risk':<4} {'status':<17} {'lead h':>7} {'build h':>8} {'review h':>9} {'fixes':>5} {'eval':<8} {'calls':>5} {'cost $':>7}")
    for r in rows:
        f = lambda v: "-" if v is None else v  # noqa: E731
        say(f"{r['task']:<10} {str(r['risk']):<4} {r['status']:<17} {f(r['lead_h']):>7} {f(r['build_h']):>8} {f(r['review_wait_h']):>9} "
            f"{r['fix_rounds']:>5} {r['eval'] or '-':<8} {r['model_calls']:>5} {r['cost_usd']:>7}")
    say(f"\nmedians: lead {summ['lead_h']} h · build {summ['build_h']} h · review wait {summ['review_wait_h']} h · "
        f"fix rounds {summ['fix_rounds']} · cost ${summ['cost_usd']} · state commits {summ['state_commit_share']:.0%} of task commits · "
        f"revert rate {summ['revert_rate']:.0%}")
    say("\nWhere agents drifted:")
    for k, v in dr.items():
        say(f"  {k:<42} {v if v is not None else '-'}")
    return 0

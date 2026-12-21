#!/usr/bin/env python3
"""ready.py: AI-DLC task-graph engine (what can be worked on now, safely, in parallel).

Usage:
  ready.py                       # list ready tasks + critical path
  ready.py --json                # machine-readable ready list (for orchestrators)
  ready.py --check               # validate graph: unknown deps, cycles, size > 3 (exit 1 on error)
  ready.py --lanes N             # split ready work into N non-overlapping lanes for parallel agents
  ready.py --claim TASK-0004 --agent codex   # set owner + in-progress (respects LOCK/overlaps)
  ready.py --verify TASK-0004    # run acceptance.json verify commands; ONLY this flips "passes"

A task is READY when: status == ready, all blocked_by are done, its `touches` don't overlap an
in-progress task, and the kill switch (.aidlc/state/STOP) is off. parallel_safe:false tasks get a lane to themselves.
"""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, __import__("os").path.dirname(__file__))
from aidlc_lib import event_path, AIDLC, ROOT, append_jsonl, LOGS, load_tasks, now, set_frontmatter  # noqa: E402
from aidlc_lib import SHELL, has_placeholder, sh  # noqa: E402  (portable shell: bash on Windows, never cmd.exe)

DONE = {"done", "integrated", "dropped"}
ACTIVE = {"claimed", "context_ready", "executing", "implemented", "verifying", "verified",
          "awaiting_approval", "approved", "in-progress", "in-review"}


def _stem(glob: str) -> str:
    """Literal prefix of a glob, before the first wildcard."""
    for i, ch in enumerate(glob):
        if ch in "*?[":
            return glob[:i]
    return glob


def overlaps(a: list[str], b: list[str]) -> bool:
    """True if any glob in ``a`` could touch the same files as one in ``b`` (prefix heuristic)."""
    for x in a:
        for y in b:
            sx, sy = _stem(x), _stem(y)
            if sx.startswith(sy) or sy.startswith(sx):
                return True
    return False


def check(tasks: dict) -> list[str]:
    """Validate the graph; return a list of error strings."""
    errors = []
    for tid, t in tasks.items():
        for dep in t["blocked_by"]:
            if dep not in tasks:
                errors.append(f"{tid}: unknown dependency {dep}")
        if isinstance(t.get("size_mandates"), int) and t["size_mandates"] > 3:
            errors.append(f"{tid}: size_mandates {t['size_mandates']} > 3, so split it")
    state: dict[str, int] = {}

    def visit(n: str, path: list[str]) -> None:
        state[n] = 1
        for d in tasks.get(n, {}).get("blocked_by", []):
            if d not in tasks:
                continue
            if state.get(d) == 1:
                errors.append("cycle: " + " -> ".join(path + [n, d]))
            elif not state.get(d):
                visit(d, path + [n])
        state[n] = 2

    for tid in tasks:
        if not state.get(tid):
            visit(tid, [])
    return errors


def ready(tasks: dict) -> list[dict]:
    """Return ready tasks ordered by (risk-first: R/L/M) then id."""
    if (AIDLC / "state" / "STOP").exists():
        return []
    active = [t for t in tasks.values() if t.get("status") in ACTIVE]
    out = []
    for t in tasks.values():
        if t.get("status") != "ready":
            continue
        if any(tasks.get(d, {}).get("status") not in DONE for d in t["blocked_by"]):
            continue
        if any(overlaps(t["touches"], a["touches"]) for a in active):
            continue
        out.append(t)
    order = {"R": 0, "L": 1, "M": 2, "S": 3, "XS": 4}
    return sorted(out, key=lambda t: (order.get(str(t.get("risk_class")), 5), t["id"]))


def critical_path(tasks: dict) -> tuple[int, list[str]]:
    """Longest remaining chain (sum of mandates) through not-done tasks."""
    memo: dict[str, tuple[int, list[str]]] = {}

    def best(n: str) -> tuple[int, list[str]]:
        if n in memo:
            return memo[n]
        t = tasks[n]
        own = int(t.get("size_mandates") or 1) if t.get("status") not in DONE else 0
        deps = [best(d) for d in t["blocked_by"] if d in tasks]
        top = max(deps, default=(0, []))
        memo[n] = (own + top[0], top[1] + ([n] if own else []))
        return memo[n]

    try:
        return max((best(n) for n in tasks), default=(0, []))
    except RecursionError:
        return (0, ["<cycle>"])


def lanes(items: list[dict], n: int) -> list[list[str]]:
    """Greedy split of ready tasks into n lanes with no touches overlap within a batch."""
    result: list[list[dict]] = [[] for _ in range(n)]
    for t in items:
        placed = [x for lane in result for x in lane]
        if t.get("parallel_safe", True) in (False, "false"):
            if not placed:          # a non-parallel-safe task (migration, lockfile, global config) runs ALONE
                result[0].append(t)
                break
            continue
        for lane in result:
            others = [x for lane2 in result for x in lane2]
            if not lane and not any(overlaps(t["touches"], o["touches"]) for o in others):
                lane.append(t)
                break
    return [[t["id"] for t in lane] for lane in result]


def verify(tasks: dict, tid: str) -> int:
    """Run each acceptance criterion's verify command and record passes (the only writer of 'passes')."""
    path = tasks[tid]["_dir"] / "acceptance.json"
    data = json.loads(path.read_text())
    failed = 0
    for c in data.get("criteria", []):
        cmd = c.get("verify", "")
        if not cmd or has_placeholder(cmd):
            print(f"  {c['id']}: no runnable verify command → passes=false")
            c["passes"] = False
            failed += 1
            continue
        rc = subprocess.run(sh(cmd), shell=SHELL, cwd=ROOT).returncode
        c["passes"] = rc == 0
        failed += rc != 0
        print(f"  {c['id']}: {'PASS' if rc == 0 else 'FAIL'}  ({cmd})")
    data["verified_at"] = now()
    path.write_text(json.dumps(data, indent=2) + "\n")
    append_jsonl(event_path(tid), {"ts": now(), "agent": "verify", "role": "tester", "task": tid,
                                          "event": "gate", "name": "acceptance", "status": "ok" if not failed else "fail",
                                          "attrs": {"criteria": len(data.get("criteria", [])), "failed": failed}})
    return 1 if failed else 0


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--lanes", type=int)
    ap.add_argument("--claim")
    ap.add_argument("--agent", default="unknown")
    ap.add_argument("--verify")
    a = ap.parse_args()
    tasks = load_tasks()

    if a.check:
        errs = check(tasks)
        print("\n".join(errs) if errs else f"✅ graph OK ({len(tasks)} tasks)")
        sys.exit(1 if errs else 0)
    if a.verify:
        sys.exit(verify(tasks, a.verify))
    if a.claim:
        if a.claim not in {t["id"] for t in ready(tasks)}:
            print(f"❌ {a.claim} is not ready (blocked, overlapping, wrong status, or STOP active)")
            sys.exit(1)
        # v3.3: claims go through the same lease + locked, hash-chained transition as `aidlc next`
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cli"))
        import statelock
        from core import transition
        try:
            statelock.acquire(a.claim, a.agent)
        except RuntimeError as e:
            print(f"❌ {e}")
            sys.exit(1)
        transition(a.claim, "claimed", a.agent, "claimed via ready.py")
        set_frontmatter(tasks[a.claim]["_dir"] / "contract.md", owner=a.agent)
        print(f"✅ {a.claim} claimed by {a.agent}. Commit this change so other agents see it.")
        return

    items = ready(tasks)
    if a.json:
        print(json.dumps([{k: v for k, v in t.items() if k != "_dir"} for t in items], default=str, indent=2))
        return
    if a.lanes:
        for i, lane in enumerate(lanes(items, a.lanes), 1):
            print(f"lane {i}: {', '.join(lane) or '—'}")
        return
    if (AIDLC / "state" / "STOP").exists():
        print("⛔ STOP file present: no work is ready until a human removes .aidlc/state/STOP")
    print(f"Ready ({len(items)}):")
    for t in items:
        print(f"  {t['id']}  [{t.get('risk_class')}/{t.get('size_mandates')}m]  {t.get('title')}")
    length, path = critical_path(tasks)
    print(f"Critical path: {length} mandates → {' → '.join(path) or '—'}")


if __name__ == "__main__":
    main()

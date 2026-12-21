"""holdout.py: hold-out acceptance tests the builder cannot read (v4.1).

Why: a builder that can read every test can write code that passes the tests rather than code that meets the need
(reward hacking). Teams that run agent "factories" keep a second set of acceptance tests out of the builder's sight
and run them only at evaluation. aidlc now does the same, with no new infrastructure:

    ./aidlc holdout add TASK --ears "WHEN … THE … SHALL …" --verify "<command>" [--kind happy|failure]   (human only)
    ./aidlc holdout list [TASK]          (human only: shows the criteria; an agent sees only the count)
    ./aidlc holdout run TASK             runs them (the evaluator does this before every human review)

Where they live: `.aidlc/holdout/TASK-####.json` (the criteria) and any test files under `.aidlc/holdout/`
(or the extra globs in config `holdout.paths`). How they stay hidden:
  * the task boundary refuses reads and writes of hold-out paths, even when a path is in `touches`;
  * the guard hook refuses Read and shell reads (cat, grep, …) of them, and logs `guard:holdout-read`;
  * the MCP read tool, retrieval index, context package and task card never include them;
  * `holdout list` refuses agent sessions; evaluation reports a failing hold-out criterion by id and EARS only, and
    keeps the command output in `.aidlc.local/holdout/` (machine-local, never committed).
Honest limit: a builder running arbitrary code (for example a Python one-liner that opens the file) is not stopped by
the guard. Use a sandbox profile that hides `.aidlc/holdout/` (process/17) for untrusted headless runs.
"""
from __future__ import annotations

import json
import subprocess
import time

from core import AIDLC, LOCAL, ROOT, event, is_agent_session, load_config, match_any, now, read_json, say, write_json
from aidlc_lib import SHELL, sh as portable

DIR = AIDLC / "holdout"


def globs() -> list[str]:
    """Paths that hold hold-out material (always the hold-out folder, plus config `holdout.paths`)."""
    extra = list((load_config().get("holdout") or {}).get("paths") or [])
    return [".aidlc/holdout/**", ".aidlc/holdout/*"] + extra


def is_holdout(rel: str) -> bool:
    rel = rel.replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    return rel.startswith(".aidlc/holdout/") or rel == ".aidlc/holdout" or match_any(rel, globs())


def criteria(tid: str) -> list[dict]:
    return list((read_json(DIR / f"{tid}.json", {}) or {}).get("criteria") or [])


def add(tid: str, ears: str, verify: str, kind: str = "happy") -> dict:
    if is_agent_session():
        raise SystemExit("❌ hold-out criteria are written by a human: an agent that wrote them could also read them")
    if not (AIDLC / "state" / "tasks" / tid).is_dir():
        raise SystemExit(f"❌ no task {tid}")
    if not ears.strip() or not verify.strip():
        raise SystemExit("❌ --ears and --verify are both required")
    rec = read_json(DIR / f"{tid}.json", {}) or {"task": tid, "criteria": []}
    cid = f"H-{len(rec['criteria']) + 1}"
    rec["criteria"].append({"id": cid, "ears": ears.strip(), "kind": kind, "verify": verify.strip(), "added": now()})
    DIR.mkdir(parents=True, exist_ok=True)
    write_json(DIR / f"{tid}.json", rec)
    event("holdout", "ok", tid, "holdout-add", id=cid)
    return rec["criteria"][-1]


def run_holdout(tid: str, timeout: int = 600) -> dict:
    """Run the task's hold-out criteria from the repository root. Output stays machine-local."""
    rows = []
    out_dir = LOCAL / "holdout" / tid
    for c in criteria(tid):
        t0 = time.time()
        try:
            p = subprocess.run(portable(c["verify"]), shell=SHELL, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
            rc, tail = p.returncode, (p.stdout + p.stderr)[-4000:]
        except subprocess.TimeoutExpired:
            rc, tail = 124, f"timed out after {timeout}s"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{c['id']}.log").write_text(tail, encoding="utf-8")
        rows.append({"id": c["id"], "ears": c.get("ears", ""), "result": "pass" if rc == 0 else "fail",
                     "seconds": round(time.time() - t0, 1)})
    rec = {"task": tid, "ts": now(), "total": len(rows), "failed": [r["id"] for r in rows if r["result"] != "pass"], "rows": rows}
    if rows:
        event("holdout", "fail" if rec["failed"] else "ok", tid, "holdout-run", total=len(rows), failed=len(rec["failed"]))
    return rec


def findings(tid: str) -> list[dict]:
    """Evaluator findings: one blocker per failing hold-out criterion (id and EARS only, never the command or output)."""
    if not criteria(tid):
        return []
    rec = run_holdout(tid)
    return [{"severity": "blocker", "rule": "holdout",
             "detail": f"hold-out criterion {r['id']} failed: {r['ears'][:140]} (the builder cannot see this test; "
                       "a human can read .aidlc.local/holdout/)"} for r in rec["rows"] if r["result"] != "pass"]


def run(a) -> int:
    act = a.action
    if act == "add":
        c = add(a.id, a.ears or "", a.verify or "", a.kind or "happy")
        say(f"✅ {a.id} {c['id']} added: {c['ears']}\n   Keep any test file it runs under .aidlc/holdout/ so builders cannot read it.")
        return 0
    if act == "list":
        tids = [a.id] if a.id else sorted(p.stem for p in DIR.glob("TASK-*.json"))
        for tid in tids:
            cs = criteria(tid)
            if is_agent_session():
                say(f"{tid}: {len(cs)} hold-out criteria (hidden from agents)")
                continue
            say(f"{tid}: {len(cs)} hold-out criteria")
            for c in cs:
                say(f"  {c['id']} [{c.get('kind', 'happy')}] {c['ears']}\n       verify: {c['verify']}")
        if not tids:
            say("no hold-out criteria yet: ./aidlc holdout add TASK --ears \"…\" --verify \"…\" (human)")
        return 0
    if act == "run":
        rec = run_holdout(a.id)
        if getattr(a, "json", False):
            print(json.dumps(rec, indent=1))
        else:
            for r in rec["rows"]:
                say(f"  {'✅' if r['result'] == 'pass' else '❌'} {r['id']} {r['ears'][:90]}")
            say(f"{'✅' if not rec['failed'] else '❌'} {rec['total'] - len(rec['failed'])}/{rec['total']} hold-out criteria pass")
        return 1 if rec["failed"] else 0
    raise SystemExit("usage: aidlc holdout add|list|run …")

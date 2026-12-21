"""dashboard.py: generate Mermaid diagrams (Layer 1) and the visual control centre (Layer 3, local HTML).

Diagrams written to .aidlc/state/visuals/:
  task-graph.mmd · workflow-states.mmd · module-graph.mmd · er-diagram.mmd · adr-timeline.mmd · dependency-map.mmd
Control centre: .aidlc.local/visuals/control-centre.html, a single self-contained file (no CDN, works offline).
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import analyze as an
import governance as gv
import verify as vf
from core import (AIDLC, LOCAL, STATE, TRANSITIONS, VERSION, git, history, load_all_tasks, load_config, now, overlay_branches,
                  policy_hash, read_frontmatter, read_json, read_task_file)

VIS = STATE / "visuals"
COLORS = {"draft": "#9aa0a6", "ready": "#4c8bf5", "claimed": "#7e57c2", "context_ready": "#7e57c2", "executing": "#f5a623",
          "implemented": "#f5a623", "verifying": "#f5a623", "verified": "#2e9e5b", "awaiting_approval": "#e8710a",
          "approved": "#1e8e3e", "integrated": "#137333", "done": "#0b5d23", "blocked": "#d93025", "failed": "#a50e0e", "dropped": "#bdbdbd"}


def _mid(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", s)


def mermaid_tasks(tasks: dict) -> str:
    lines = ["flowchart LR"]
    for tid, t in tasks.items():
        title = str(t.get("title", "")).replace('"', "'")[:40]
        lines.append(f'  {_mid(tid)}["{tid}<br/>{title}<br/><i>{t["status"]}</i>"]:::{t["status"]}')
    for tid, t in tasks.items():
        for d in t["blocked_by"]:
            if d in tasks:
                lines.append(f"  {_mid(d)} --> {_mid(tid)}")
    lines += [f"  classDef {k} fill:{v},color:#fff,stroke:#333" for k, v in COLORS.items()]
    return "\n".join(lines) + "\n"


def mermaid_states() -> str:
    lines = ["stateDiagram-v2", "  [*] --> draft"]
    for a, bs in TRANSITIONS.items():
        for b in sorted(bs):
            lines.append(f"  {a} --> {b}")
    lines.append("  done --> [*]")
    return "\n".join(lines) + "\n"


def mermaid_adrs() -> str:
    lines = ["timeline", "  title Architecture decisions"]
    for f in sorted((STATE / "decisions").glob("ADR-*.md")) if (STATE / "decisions").exists() else []:
        fm = read_frontmatter(f)
        lines.append(f"  {str(fm.get('date', '?'))[:10]} : {fm.get('id', f.stem[:8])} {str(fm.get('title', ''))[:40]} ({str(fm.get('status', '')).split('#')[0].strip()})")
    return "\n".join(lines) + "\n"


def mermaid_deps(deps: list[dict]) -> str:
    lines = ["mindmap", f"  root(({Path.cwd().name}))"]
    by = defaultdict(list)
    for d in deps:
        by[d["ecosystem"]].append(d)
    for eco, ds in by.items():
        lines.append(f"    {eco}")
        for d in ds[:40]:
            name = re.sub(r"[()\[\]{}]", "", d["name"])
            ver = d["resolved"] or d["spec"] or ""
            lines.append(f"      {name} {ver}".rstrip())
    return "\n".join(lines) + "\n"


def _history(t: dict) -> list[dict]:
    if t.get("_branch_state"):
        txt = git("show", f"{t['_branch_state']}:./.aidlc/state/tasks/{t['id']}/state.jsonl")
        return [json.loads(l) for l in txt.splitlines() if l.strip()]
    return history(t["id"])


def collect() -> dict:
    """Gather everything the control centre shows (live state overlaid from task branches)."""
    tasks = overlay_branches(load_all_tasks())
    from core import all_events
    events = all_events()[-5000:]
    approvals = [json.loads(l) for l in (STATE / "approvals.jsonl").read_text().splitlines() if l.strip()] if (STATE / "approvals.jsonl").exists() else []
    trows, tl = [], []
    cost_task, tok_task, ctx_task = Counter(), Counter(), {}
    for e in events:
        c = float(e.get("cost_usd") or 0) + float(e.get("attrs", {}).get("cost_usd", 0) or 0)
        k = int(e.get("tokens_in") or 0) + int(e.get("tokens_out") or 0)
        if e.get("task"):
            cost_task[e["task"]] += c
            tok_task[e["task"]] += k
        if e.get("name") == "context-package":
            ctx_task[e["task"]] = e.get("attrs", {}).get("used_tokens", 0)
    tl_items = []
    out_tasks = []
    for tid, t in tasks.items():
        ver = read_task_file(t, "verification.json", {}) or {}
        acc = read_task_file(t, "acceptance.json", {"criteria": []}) or {"criteria": []}
        fresh = (vf.is_fresh(tid)[0] if not t.get("_branch_state") else bool(ver.get("verified"))) if ver else False
        hist = _history(t)
        out_tasks.append({"id": tid, "title": t.get("title"), "status": t["status"], "risk": t.get("risk_class"),
                          "size": t.get("size_mandates"), "owner": t.get("owner"), "deps": t["blocked_by"], "touches": t["touches"],
                          "branch": t.get("branch"), "verified": bool(ver.get("verified")), "fresh": fresh,
                          "acc_pass": sum(1 for c in acc["criteria"] if c.get("passes")), "acc_total": len(acc["criteria"]),
                          "cost": round(cost_task[tid], 4), "tokens": tok_task[tid], "context_tokens": ctx_task.get(tid, 0),
                          "history": [{"ts": h["ts"], "to": h["to"], "by": h["by"], "forced": h.get("forced")} for h in hist]})
        for c in acc["criteria"]:
            res = next((a["result"] for a in ver.get("acceptance", []) if a["id"] == c["id"]), "not run")
            trows.append({"task": tid, "ac": c["id"], "kind": c.get("kind"), "ears": c.get("ears"), "verify": c.get("verify"),
                          "result": res, "files": ver.get("changed_files", [])[:6]})
        for h in hist:
            tl_items.append({"ts": h["ts"], "kind": "transition", "text": f"{tid}: {h['from']} → {h['to']} ({h['by']}){' FORCED' if h.get('forced') else ''}"})
        log = (t["_dir"] / "log.md").read_text() if (t["_dir"] / "log.md").exists() else ""
        for m in re.finditer(r"### (\S+) · ([^·]+) · step: (\w+)\n((?:- .*\n?)*)", log):
            for line in m.group(4).splitlines():
                if re.search(r"DECISION|ASSUMPTION|HALT", line):
                    tl_items.append({"ts": m.group(1), "kind": "decision", "text": f"{tid} [{m.group(2).strip()}]: {line.strip('- ')}"})
    for a in approvals:
        tl_items.append({"ts": a["ts"], "kind": "approval", "text": f"{a['kind']} {a['target']}: {a['status']} by {a.get('by', a.get('requested_by'))}"})
    adrs = []
    for f in sorted((STATE / "decisions").glob("ADR-*.md")) if (STATE / "decisions").exists() else []:
        fm = read_frontmatter(f)
        adrs.append({"id": fm.get("id", f.stem[:8]), "title": fm.get("title"), "status": str(fm.get("status", "")).split("#")[0].strip(),
                     "date": str(fm.get("date", ""))})
        tl_items.append({"ts": str(fm.get("date", "")), "kind": "adr", "text": f"{fm.get('id')}: {fm.get('title')} ({adrs[-1]['status']})"})
    agents = defaultdict(lambda: {"events": 0, "fails": 0, "last_task": "", "last_ts": "", "roles": set(), "cost": 0.0, "tokens": 0})
    for e in events:
        ag = agents[e.get("agent", "?")]
        ag["events"] += 1
        ag["fails"] += e.get("status") in {"fail", "blocked"}
        ag["last_task"], ag["last_ts"] = e.get("task") or ag["last_task"], e["ts"]
        ag["roles"].add(e.get("role", "?"))
        ag["cost"] += float(e.get("cost_usd") or 0)
        ag["tokens"] += int(e.get("tokens_in") or 0) + int(e.get("tokens_out") or 0)
    pending = {a["target"] for a in approvals if a["status"] == "pending"} - {a["target"] for a in approvals if a["status"] != "pending"}
    pending |= {tid for tid, t in tasks.items() if t["status"] == "awaiting_approval"}
    graph = read_json(STATE / "analysis" / "module-graph.json", {}) or {}
    coll = an.collapse(graph) if graph else {}
    fit = read_json(STATE / "analysis" / "fitness.json", {}) or {}
    viol = {(v.get("from", ""), v.get("to", "")) for v in fit.get("violations", [])}
    audit = read_json(STATE / "audit" / "latest.json", {}) or {}
    filled, total = gv.onboard_completeness()
    by_role, by_model = Counter(), Counter()
    for e in events:
        by_role[e.get("role", "?")] += float(e.get("cost_usd") or 0)
        by_model[e.get("model") or "?"] += float(e.get("cost_usd") or 0)
    return {
        "generated": now(), "framework": VERSION, "policy": policy_hash(), "repo": Path.cwd().name,
        "readiness": gv.readiness_score(tasks), "tasks": out_tasks, "colors": COLORS,
        "agents": [{"id": k, **{kk: (sorted(vv) if isinstance(vv, set) else vv) for kk, vv in v.items()}} for k, v in agents.items()],
        "approvals_pending": sorted(pending), "approvals": approvals[-200:],
        "trace": trows, "timeline": sorted(tl_items, key=lambda x: x["ts"])[-400:],
        "events": events[-600:], "adrs": adrs,
        "modules": {"nodes": sorted(set(coll) | {b for bs in coll.values() for b in bs}),
                    "edges": [[a, b] for a, bs in coll.items() for b in sorted(bs)],
                    "violations": [[a, b] for a, b in viol]},
        "fitness": fit, "drift": an.drift(graph) if graph else {}, "audit": audit,
        "analysis": read_json(STATE / "analysis" / "summary.json", {}) or {},
        "flaky": read_json(STATE / "flaky.json", {}) or {}, "debt": (read_json(STATE / "tech-debt.json", {"items": []}) or {})["items"],
        "enterprise": {"filled": filled, "total": total},
        "cost_by_role": dict(by_role), "cost_by_model": dict(by_model),
        "gates": [{"name": g["name"], "required": g["required"], "cmd": g["cmd"]} for g in load_config()["gates"]],
    }


def build() -> str:
    """Write diagrams + the control centre; return the HTML path."""
    VIS.mkdir(parents=True, exist_ok=True)
    tasks = load_all_tasks()
    (VIS / "task-graph.mmd").write_text(mermaid_tasks(tasks))
    (VIS / "workflow-states.mmd").write_text(mermaid_states())
    (VIS / "adr-timeline.mmd").write_text(mermaid_adrs())
    deps = read_json(STATE / "analysis" / "dependencies.json", []) or []
    if deps:
        (VIS / "dependency-map.mmd").write_text(mermaid_deps(deps))
    for f in ("module-graph.mmd", "er-diagram.mmd"):
        if (STATE / "analysis" / f).exists():
            (VIS / f).write_text((STATE / "analysis" / f).read_text())
    data = json.dumps(collect(), default=str).replace("</", "<\\/")
    html = (Path(__file__).parent / "dashboard.html").read_text().replace("/*__DATA__*/null", data)
    out = LOCAL / "visuals" / "control-centre.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html)
    return str(out)

"""report.py: one page for humans (feedback H1, H2): what we are building, how far along it is, what is stuck.

    ./aidlc report            write STATUS.md (repo root, commit it) + .aidlc.local/visuals/status.html,
                              and regenerate .aidlc/state/backlog.md from the same data
    ./aidlc report --print    print STATUS.md instead of writing it

Sections: MVP scope (PRD Must features → tasks → progress), plan (epics → tasks with status, owner, PR), next waves,
blockers and blocking questions (🔴), approvals waiting and recent, open batches, health and autonomy at a glance.
Everything comes from local state; nothing is fetched. `./aidlc sync` refreshes it.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

from core import LOCAL, ROOT, STATE, TASKS, load_all_tasks, now, overlay_branches, read_json, say

ORDER = ["draft", "ready", "claimed", "context_ready", "executing", "implemented", "verifying", "verified", "awaiting_approval",
         "approved", "integrated", "done", "blocked", "failed", "dropped"]
DONE = {"integrated", "done"}


def _features() -> tuple[str, list[dict]]:
    """(MVP scope text, PRD features) from inception/prd.md, if inception was used."""
    p = ROOT / "inception" / "prd.md"
    if not p.exists():
        return "", []
    try:
        import inception_checks as ic
        from inception_lib import _read, _section
        feats = [{"id": k, **v} for k, v in ic._features().items()]
        return _section(_read(p), "mvp scope").strip(), feats
    except Exception:
        return "", []


def _questions(tasks: dict) -> list[tuple[str, str]]:
    out = []
    for tid, t in tasks.items():
        q = TASKS / tid / "questions.md"
        if t["status"] in DONE | {"dropped"} or not q.exists():
            continue
        for m in re.finditer(r"^## (Q\d+ 🔴[^\n]*)$", q.read_text(encoding="utf-8", errors="ignore"), re.M):
            if "<" not in m.group(1):
                out.append((tid, m.group(1)))
    return out


def collect() -> dict:
    tasks = overlay_branches(load_all_tasks())
    live = {k: v for k, v in tasks.items() if v["status"] != "dropped"}
    mvp, feats = _features()
    for f in feats:
        mine = [t for t in live.values() if str(t.get("feature")) == f["id"]]
        f["tasks"] = [t["id"] for t in mine]
        f["done"] = sum(1 for t in mine if t["status"] in DONE)
    epics: dict[str, list[dict]] = {}
    for t in sorted(live.values(), key=lambda t: t["id"]):
        epics.setdefault(str(t.get("epic") or "(no epic)"), []).append(
            {"id": t["id"], "title": str(t.get("title") or ""), "status": t["status"], "owner": str(t.get("owner") or "") or "-",
             "risk": str(t.get("risk_class") or "-"), "milestone": str(t.get("milestone") or "") or "-", "pr": str(t.get("pr") or "") or "-",
             "feature": str(t.get("feature") or "") or "-", "batch": str(t.get("batch") or "") or ""})
    counts = {s: sum(1 for t in live.values() if t["status"] == s) for s in ORDER if any(t["status"] == s for t in live.values())}
    blocked = []
    for tid, t in live.items():
        if t["status"] in {"blocked", "failed"}:
            from core import history
            h = history(tid)
            blocked.append({"id": tid, "title": str(t.get("title")), "reason": (h[-1].get("reason") if h else "") or "no reason recorded",
                            "since": h[-1]["ts"] if h else ""})
    ap = [json.loads(x) for x in (STATE / "approvals.jsonl").read_text().splitlines() if x.strip()] if (STATE / "approvals.jsonl").exists() else []
    waiting = [tid for tid, t in live.items() if t["status"] == "awaiting_approval"]
    recent = [a for a in ap if a.get("status") in {"approved", "rejected", "accepted"}][-8:]
    try:
        import fast
        waves = [[t["id"] for t in w] for w in fast.plan_waves(tasks)][:4]
        batches = [b for b in (read_json(p, {}) for p in sorted(fast.BATCHES.glob("BATCH-*.json"))) if b.get("status") not in {"approved", "aborted"}] \
            if fast.BATCHES.exists() else []
    except Exception:
        waves, batches = [], []
    try:
        import health
        h = health.collect()
        health_sum = {"overall": h["overall"], "next": h["next"], "areas": [(a["area"], a["status"], a["summary"]) for a in h["areas"]]}
    except Exception:
        health_sum = {"overall": "unknown", "next": [], "areas": []}
    try:
        import autonomy
        p = autonomy.policy()
        auto = f"{p['preset']} · cap {p['max']} · " + " ".join(f"{r}:{autonomy._lo(p['by_risk'].get(r, 'L2'), p['max'])}" for r in autonomy.RISKS) + \
               f" · fast lane {'on' if p['fast'].get('enabled', True) else 'off'} (≤ {p['fast'].get('max_risk')})"
    except Exception:
        auto = "-"
    idea = ROOT / "IDEA.md"
    name = re.search(r"^#\s+(.+)$", idea.read_text(encoding="utf-8"), re.M).group(1).strip() if idea.exists() and \
        re.search(r"^#\s+(.+)$", idea.read_text(encoding="utf-8"), re.M) else ROOT.name
    total, done = len(live), sum(1 for t in live.values() if t["status"] in DONE)
    return {"name": name if name.lower() != "idea" else ROOT.name, "generated": now(), "total": total, "done": done, "counts": counts,
            "mvp": mvp, "features": feats, "epics": epics, "blocked": blocked, "questions": _questions(live), "waiting": waiting,
            "recent": recent, "waves": waves, "batches": batches, "health": health_sum, "autonomy": auto}


def markdown(d: dict) -> str:
    pct = round(100 * d["done"] / d["total"]) if d["total"] else 0
    L = [f"# Status: {d['name']}", "", f"_Generated {d['generated']} by `./aidlc report` from the task state. Do not edit; regenerate._", "",
         f"**{d['done']}/{d['total']} tasks done ({pct}%)** · health **{d['health']['overall'].upper()}** · " +
         " · ".join(f"{k} {v}" for k, v in d["counts"].items()), ""]
    if d["health"]["next"]:
        L += ["**Next actions:** " + " · ".join(f"`{x}`" for x in d["health"]["next"]), ""]
    if d["features"]:
        L += ["## MVP scope", "", d["mvp"] or "_(see inception/prd.md)_", "", "| Feature | Priority | Tasks | Done |", "|---|---|---|---|"]
        L += [f"| {f['id']} {f['name']} | {f['priority'].title()} | {', '.join(f['tasks']) or '-'} | {f['done']}/{len(f['tasks'])} |"
              for f in d["features"]]
        L.append("")
    if d["blocked"] or d["questions"]:
        L += ["## Blocked and waiting on a decision", ""]
        L += [f"- ⛔ **{b['id']}** {b['title']}: {b['reason']} (since {b['since'][:10]})" for b in d["blocked"]]
        L += [f"- 🔴 **{tid}** {q}" for tid, q in d["questions"]]
        L.append("")
    if d["waiting"] or d["batches"]:
        L += ["## Waiting for human approval", ""]
        L += [f"- **{b['id']}** ({len(b.get('tasks', []))} tasks, {b.get('status')}): `./aidlc approve {b['id']} --by human:<you>`" for b in d["batches"]
              if b.get("status") == "awaiting_approval"]
        L += [f"- {tid}" for tid in d["waiting"]]
        L.append("")
    L += ["## Plan", ""]
    for epic, rows in d["epics"].items():
        dn = sum(1 for r in rows if r["status"] in DONE)
        L += [f"### {epic} ({dn}/{len(rows)} done)", "", "| Task | Title | Status | Owner | Risk | Milestone | PR |", "|---|---|---|---|---|---|---|"]
        L += [f"| {r['id']} | {r['title']} | {r['status']}{' · ' + r['batch'] if r['batch'] else ''} | {r['owner']} | {r['risk']} | {r['milestone']} | {r['pr']} |"
              for r in rows]
        L.append("")
    if d["waves"]:
        L += ["## Next waves (tasks that can be built side by side)", ""] + [f"{i}. {', '.join(w)}" for i, w in enumerate(d["waves"], 1)] + [""]
    if d["recent"]:
        L += ["## Recent decisions", ""] + [f"- {a.get('ts', '')[:16]} {a.get('kind')} {a.get('target')}: {a.get('status')} by {a.get('by')}"
                                            for a in reversed(d["recent"])] + [""]
    if d["health"]["areas"]:
        L += ["## Health", "", "| Area | Status | Summary |", "|---|---|---|"] + [f"| {a} | {s} | {m} |" for a, s, m in d["health"]["areas"]] + [""]
    L += [f"Autonomy: {d['autonomy']}", ""]
    return "\n".join(L)


def backlog(d: dict) -> str:
    """The generated replacement for the hand-kept backlog.md (feedback H2)."""
    L = ["# Backlog", "", f"> Generated {d['generated']} by `./aidlc report` (do not edit; the task contracts are the source).", ""]
    for title, keep in (("Now", {"claimed", "context_ready", "executing", "implemented", "verifying", "verified", "awaiting_approval", "approved"}),
                        ("Ready", {"ready"}), ("Blocked", {"blocked", "failed"}), ("Draft (needs Gate 1)", {"draft"}), ("Done", DONE)):
        rows = [r for rows in d["epics"].values() for r in rows if r["status"] in keep]
        L += [f"## {title} ({len(rows)})", "", "| Task | Title | Status | Owner | Risk |", "|---|---|---|---|---|"]
        L += [f"| {r['id']} | {r['title']} | {r['status']} | {r['owner']} | {r['risk']} |" for r in rows[-40:]] + [""]
    return "\n".join(L)


def to_html(md: str, title: str) -> str:
    """Small, dependency-free markdown → HTML (headings, tables, lists, bold, code). Text is escaped first."""
    out, table = [], False
    for line in md.splitlines():
        e = html.escape(line)
        e = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", e)
        e = re.sub(r"`([^`]+)`", r"<code>\1</code>", e)
        e = re.sub(r"_(Generated .+?)_", r"<i>\1</i>", e)
        if line.startswith("|"):
            if re.match(r"^\|[-| ]+\|$", line):
                continue
            cells = [c.strip() for c in e.strip("|").split("|")]
            tag = "th" if not table else "td"
            out.append(("<table>" if not table else "") + "<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>")
            table = True
            continue
        if table:
            out.append("</table>")
            table = False
        m = re.match(r"^(#{1,3})\s+(.*)$", e)
        if m:
            out.append(f"<h{len(m.group(1))}>{m.group(2)}</h{len(m.group(1))}>")
        elif re.match(r"^(- |\d+\. )", line):
            out.append(f"<div class='li'>{e}</div>")
        elif e.strip():
            out.append(f"<p>{e}</p>")
    if table:
        out.append("</table>")
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>
:root{{--bg:#f6f7f9;--card:#fff;--ink:#1c2230;--mute:#5f6878;--line:#dde1e7}}
@media (prefers-color-scheme:dark){{:root{{--bg:#121519;--card:#1d2128;--ink:#e6e9ee;--mute:#9aa3b1;--line:#2f353e}}}}
body{{margin:0 auto;max-width:1100px;padding:20px;font:14px/1.5 system-ui,sans-serif;background:var(--bg);color:var(--ink)}}
table{{border-collapse:collapse;width:100%;background:var(--card);margin:6px 0 14px}}td,th{{border:1px solid var(--line);padding:5px 8px;text-align:left;vertical-align:top}}
th{{background:var(--bg)}}code{{font-size:12px}}h2{{margin-top:26px;border-bottom:1px solid var(--line)}}.li{{margin:2px 0 2px 8px}}i{{color:var(--mute)}}
</style></head><body>{''.join(out)}</body></html>"""


def write(quiet: bool = False) -> dict:
    d = collect()
    md = markdown(d)
    (ROOT / "STATUS.md").write_text(md, encoding="utf-8")
    (STATE / "backlog.md").write_text(backlog(d), encoding="utf-8")
    out = LOCAL / "visuals" / "status.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(to_html(md, f"Status: {d['name']}"), encoding="utf-8")
    if not quiet:
        say(f"✅ STATUS.md ({d['done']}/{d['total']} done) · .aidlc/state/backlog.md · {out.relative_to(ROOT).as_posix()}")
    return d


def run(a) -> int:
    if getattr(a, "print", False):
        say(markdown(collect()))
        return 0
    write()
    return 0

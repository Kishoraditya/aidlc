"""board.py: the Kanban board (feature 50.1).

    ./aidlc board [--owner X] [--epic E] [--risk S] [--json] [--no-html]

Columns: ready · in progress · verifying · awaiting approval · blocked · done (dropped tasks are counted, not shown).
Each card: owner (agent or human), epic, risk, age in its current state, why it is blocked and since when, when each
step happened and by whom, the PR it produced with its review and CI state, and the evidence behind it (verification
freshness, acceptance criteria passing, stored evidence items).

Reads only Layer-1 state (task contracts, state.jsonl, pr.json, verification.json, acceptance.json, evidence.json),
with each task's live state taken from its task branch. Writes .aidlc.local/visuals/board.html: one offline file,
filters by owner, epic, risk and age. Untrusted text is put on the page with textContent, never as HTML.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from core import LOCAL, history, load_all_tasks, now, overlay_branches, read_task_file, say

COLUMNS = [
    ("draft", "Draft (Gate 1)", {"draft"}),          # its own column: counts match `aidlc status` (feedback H3)
    ("ready", "Ready", {"ready"}),
    ("in_progress", "In progress", {"claimed", "context_ready", "executing", "implemented"}),
    ("verifying", "Verifying", {"verifying", "verified"}),
    ("awaiting_approval", "Awaiting approval", {"awaiting_approval"}),
    ("blocked", "Blocked", {"blocked", "failed"}),
    ("done", "Done", {"approved", "integrated", "done"}),
]
COL_OF = {s: c for c, _, ss in COLUMNS for s in ss}


def _ts(v: str) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _days(since: str | None) -> float | None:
    d = _ts(since) if since else None
    return round((datetime.now(timezone.utc) - d).total_seconds() / 86400, 1) if d else None


def _hist(t: dict) -> list[dict]:
    if t.get("_branch_state"):
        from core import git
        txt = git("show", f"{t['_branch_state']}:./.aidlc/state/tasks/{t['id']}/state.jsonl")
        out = []
        for line in txt.splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return out
    return history(t["id"])


def card(t: dict) -> dict:
    """Everything one card shows."""
    h = _hist(t)
    last = h[-1] if h else None
    status = t["status"]
    blocked = None
    if status in {"blocked", "failed"}:
        b = next((x for x in reversed(h) if x.get("to") == status), None)
        blocked = {"reason": (b or {}).get("reason") or "no reason recorded", "since": (b or {}).get("ts"),
                   "by": (b or {}).get("by"), "days": _days((b or {}).get("ts"))}
    pr_meta = read_task_file(t, "pr.json", {}) or {}
    pr = None
    if t.get("pr") or pr_meta.get("url"):
        fails = pr_meta.get("failing_checks") or []
        pr = {"url": pr_meta.get("url") or str(t.get("pr")), "state": pr_meta.get("state"), "review": pr_meta.get("review"),
              "ci": ("failing: " + ", ".join(fails)) if fails else ("passing" if pr_meta else "unknown"),
              "checked": pr_meta.get("ts")}
    ver = read_task_file(t, "verification.json", {}) or {}
    acc = (read_task_file(t, "acceptance.json", {}) or {}).get("criteria", [])
    ev = (read_task_file(t, "evidence.json", {}) or {}).get("items", [])
    fresh = None
    if ver and not t.get("_branch_state"):
        try:
            import verify as vf
            fresh = vf.is_fresh(t["id"])[0]
        except Exception:
            fresh = None
    owner = str(t.get("owner") or "") or None
    return {"id": t["id"], "title": str(t.get("title") or ""), "status": status, "column": COL_OF.get(status, "ready"),
            "owner": owner, "owner_kind": None if not owner else ("human" if owner.startswith("human:") else "agent"),
            "epic": str(t.get("epic") or "") or None, "milestone": str(t.get("milestone") or "") or None,
            "risk": str(t.get("risk_class") or "") or None, "size": t.get("size_mandates"),
            "since": last["ts"] if last else None, "age_days": _days(last["ts"]) if last else None,
            "blocked": blocked, "steps": [{"to": x.get("to"), "ts": x.get("ts"), "by": x.get("by"), "forced": bool(x.get("forced"))} for x in h],
            "pr": pr, "branch": t.get("_branch_state") or t.get("branch"),
            "evidence": {"verified": bool(ver.get("verified")), "fresh": fresh, "verified_at": ver.get("ts"),
                         "acceptance": f"{sum(1 for c in acc if c.get('passes'))}/{len(acc)}", "items": len(ev)},
            "deps": t.get("blocked_by") or []}


def collect(owner: str | None = None, epic: str | None = None, risk: str | None = None) -> dict:
    tasks = overlay_branches(load_all_tasks())
    cards = [card(t) for t in tasks.values() if t["status"] != "dropped"]
    if owner:
        cards = [c for c in cards if (c["owner"] or "").lower() == owner.lower() or (owner == "none" and not c["owner"])]
    if epic:
        cards = [c for c in cards if epic.lower() in (c["epic"] or "").lower()]
    if risk:
        cards = [c for c in cards if (c["risk"] or "").upper() == risk.upper()]
    cols = [{"id": cid, "title": title, "cards": [c for c in cards if c["column"] == cid]} for cid, title, _ in COLUMNS]
    return {"generated": now(), "repo": Path.cwd().name, "columns": cols,
            "dropped": sum(1 for t in tasks.values() if t["status"] == "dropped"),
            "owners": sorted({c["owner"] for c in cards if c["owner"]}), "epics": sorted({c["epic"] for c in cards if c["epic"]}),
            "filters": {"owner": owner, "epic": epic, "risk": risk}}


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Board: __REPO__</title><style>
:root{--bg:#f5f6f8;--col:#eceef2;--card:#fff;--ink:#1c2230;--mute:#5f6878;--line:#d9dde4;--red:#c5221f;--amb:#b06000;--grn:#137333;--acc:#2f5bd3}
@media (prefers-color-scheme:dark){:root{--bg:#121519;--col:#1a1e24;--card:#22272e;--ink:#e6e9ee;--mute:#9aa3b1;--line:#2f353e;--red:#f28b82;--amb:#fdd663;--grn:#81c995;--acc:#8ab4f8}}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,sans-serif;background:var(--bg);color:var(--ink)}
header{display:flex;gap:16px;align-items:center;padding:12px 16px;border-bottom:1px solid var(--line);flex-wrap:wrap}
h1{font-size:17px;margin:0}.meta{color:var(--mute);font-size:12px}select,input{font:inherit;padding:4px 6px;background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:6px}
.board{display:grid;grid-template-columns:repeat(7,minmax(200px,1fr));gap:12px;padding:16px;overflow-x:auto}
.col{background:var(--col);border-radius:10px;padding:10px;min-height:120px}.col h2{font-size:13px;margin:0 0 8px;display:flex;justify-content:space-between}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px;margin-bottom:8px;cursor:pointer}
.card .id{font-size:12px;color:var(--mute)}.card .t{font-weight:600;margin:2px 0 6px}.row{font-size:12px;color:var(--mute);margin-top:3px}
.tag{display:inline-block;font-size:11px;border:1px solid var(--line);border-radius:10px;padding:0 6px;margin-right:4px}
.blk{color:var(--red)}.ok{color:var(--grn)}.warn{color:var(--amb)}.det{display:none;margin-top:8px;border-top:1px solid var(--line);padding-top:6px}
.card.open .det{display:block}a{color:var(--acc)}ol{margin:4px 0;padding-left:18px}
</style></head><body>
<header><h1>Board: <span id="repo"></span></h1><span class="meta" id="meta"></span>
<label>Owner <select id="f-owner"><option value="">all</option></select></label>
<label>Epic <select id="f-epic"><option value="">all</option></select></label>
<label>Risk <select id="f-risk"><option value="">all</option><option>XS</option><option>S</option><option>M</option><option>L</option><option>R</option></select></label>
<label>In state ≥ <input id="f-age" type="number" min="0" step="0.5" style="width:60px"> days</label></header>
<div class="board" id="board"></div>
<script>
var D=/*__DATA__*/null;
function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=String(text);return e}
function fmt(ts){return ts?String(ts).replace("T"," ").slice(0,16):"-"}
function fill(id,vals){var s=document.getElementById(id);vals.forEach(function(v){var o=el("option",null,v);o.value=v;s.appendChild(o)})}
function render(){
  var fo=document.getElementById("f-owner").value,fe=document.getElementById("f-epic").value,fr=document.getElementById("f-risk").value,
      fa=parseFloat(document.getElementById("f-age").value||"0");
  var b=document.getElementById("board");b.textContent="";
  D.columns.forEach(function(col){
    var cs=col.cards.filter(function(c){return (!fo||c.owner===fo)&&(!fe||c.epic===fe)&&(!fr||c.risk===fr)&&(!fa||(c.age_days||0)>=fa)});
    var cd=el("div","col"),h=el("h2");h.appendChild(el("span",null,col.title));h.appendChild(el("span",null,cs.length));cd.appendChild(h);
    cs.forEach(function(c){
      var k=el("div","card");k.appendChild(el("div","id",c.id+" · "+c.status));k.appendChild(el("div","t",c.title));
      var tags=el("div");[c.risk&&("risk "+c.risk),c.epic,c.milestone].forEach(function(x){if(x)tags.appendChild(el("span","tag",x))});k.appendChild(tags);
      k.appendChild(el("div","row","Owner: "+(c.owner?c.owner+" ("+c.owner_kind+")":"unassigned")));
      k.appendChild(el("div","row","In this state "+(c.age_days==null?"-":c.age_days+" d")+" (since "+fmt(c.since)+")"));
      if(c.blocked)k.appendChild(el("div","row blk","Blocked "+(c.blocked.days==null?"":c.blocked.days+" d")+": "+c.blocked.reason));
      if(c.pr){var r=el("div","row");r.appendChild(document.createTextNode("PR: "));var a=el("a",null,c.pr.url);
        if(/^https?:\/\//.test(c.pr.url))a.href=c.pr.url;a.target="_blank";r.appendChild(a);
        r.appendChild(el("span",c.pr.ci.indexOf("failing")===0?"blk":"ok"," · CI "+c.pr.ci+(c.pr.review?" · review "+c.pr.review:"")));k.appendChild(r)}
      var ev=c.evidence;k.appendChild(el("div","row "+(ev.verified?(ev.fresh===false?"warn":"ok"):""),
        "Evidence: "+(ev.verified?(ev.fresh===false?"verified (stale)":"verified"):"not verified")+" · AC "+ev.acceptance+" · "+ev.items+" item(s)"));
      var det=el("div","det");det.appendChild(el("div","row","Steps:"));var ol=el("ol");
      c.steps.forEach(function(s){ol.appendChild(el("li",s.forced?"warn":null,fmt(s.ts)+" → "+s.to+" by "+s.by+(s.forced?" (forced)":"")))});
      det.appendChild(ol);if(c.deps.length)det.appendChild(el("div","row","Depends on: "+c.deps.join(", ")));
      if(c.branch)det.appendChild(el("div","row","Branch: "+c.branch));k.appendChild(det);
      k.onclick=function(){k.classList.toggle("open")};cd.appendChild(k)});
    b.appendChild(cd)});
}
document.getElementById("repo").textContent=D.repo;document.getElementById("meta").textContent="generated "+fmt(D.generated)+(D.dropped?" · "+D.dropped+" dropped":"");
fill("f-owner",D.owners);fill("f-epic",D.epics);["f-owner","f-epic","f-risk","f-age"].forEach(function(i){document.getElementById(i).oninput=render});render();
</script></body></html>
"""


def write_html(data: dict) -> Path:
    from html import escape
    out = LOCAL / "visuals" / "board.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PAGE.replace("__REPO__", escape(data["repo"])).replace("/*__DATA__*/null", json.dumps(data, default=str).replace("</", "<\\/")))
    return out


def run(a) -> int:
    data = collect(a.owner, a.epic, a.risk)
    if a.json:
        say(json.dumps(data, indent=2, default=str))
        return 0
    for col in data["columns"]:
        say(f"\n── {col['title']} ({len(col['cards'])}) " + "─" * max(0, 40 - len(col["title"])))
        for c in col["cards"]:
            say(f"  {c['id']} {c['title'][:60]}  [{c['status']}] risk {c['risk'] or '-'} · owner {c['owner'] or 'unassigned'}"
                f" · {c['age_days'] if c['age_days'] is not None else '-'} d in state")
            if c["blocked"]:
                say(f"      ⛔ blocked {c['blocked']['days']} d by {c['blocked']['by']}: {c['blocked']['reason']}")
            if c["pr"]:
                say(f"      🔀 {c['pr']['url']} · CI {c['pr']['ci']}" + (f" · review {c['pr']['review']}" if c["pr"]["review"] else ""))
            ev = c["evidence"]
            if ev["verified"] or ev["items"]:
                say(f"      📎 {'verified' if ev['verified'] else 'not verified'}{' (stale)' if ev['fresh'] is False else ''} · AC {ev['acceptance']} · {ev['items']} evidence item(s)")
            if c["steps"]:
                say("      🕒 " + " → ".join(f"{s['to']} {str(s['ts'])[5:16]}" for s in c["steps"][-6:]))
    if not a.no_html:
        say(f"\n🗂  {write_html(data)}")
    return 0

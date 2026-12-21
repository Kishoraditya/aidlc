"""health.py: project health at a glance (feature 50.2).

    ./aidlc health [--json] [--strict] [--no-html]

One row per area, each red / amber / green (or grey when there is no data yet) with the one next action to take:

    readiness · plan & milestones · blocked & ageing work · approval queue · completion quality (verified vs false)
    CI · budget & cost burn · risks & incidents · sandbox & security

Everything is computed from local state (tasks, history, approvals, events, inception plan, CI/PR records, ops
incidents, sandbox and audit results). Nothing is fetched. --strict exits 1 when any area is red (for CI or a cron).
Writes .aidlc.local/visuals/health.html, one offline file.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

from core import AIDLC, LOCAL, ROOT, STATE, all_events, history, load_all_tasks, load_config, now, overlay_branches, read_json, say

RANK = {"red": 3, "amber": 2, "grey": 1, "green": 0}
ICON = {"red": "🔴", "amber": "🟠", "green": "🟢", "grey": "⚪"}
ACTIVE = {"claimed", "context_ready", "executing", "implemented", "verifying", "verified"}


def _days(ts: str | None) -> float | None:
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - d).total_seconds() / 86400
    except (TypeError, ValueError):
        return None


def _cfg() -> dict:
    return {"ageing_days": 3, "blocked_red_days": 2, "approval_red_days": 2, "false_completion_red": 20, "false_completion_amber": 5,
            **(load_config().get("health") or {})}


def _area(name: str, status: str, summary: str, action: str, details: list[str] | None = None) -> dict:
    return {"area": name, "status": status, "summary": summary, "action": action, "details": details or []}


def readiness(tasks: dict) -> dict:
    import governance as gv
    s = gv.readiness_score(tasks)
    if not [t for t in tasks.values() if t["status"] not in {"dropped", "draft"}]:
        return _area("Readiness", "grey", "no approved work yet", "./aidlc inception (or ./aidlc plan) to build the plan")
    st = "green" if s >= 70 else "amber" if s >= 40 else "red"
    return _area("Readiness", st, f"score {s}/100", "nothing to do" if st == "green" else "./aidlc readiness --tasks (fix the top gaps)")


def plan(tasks: dict) -> dict:
    live = [t for t in tasks.values() if t["status"] != "dropped"]
    if not live:
        return _area("Plan & milestones", "grey", "no tasks", "./aidlc inception to go from idea to plan")
    done = [t for t in live if t["status"] in {"integrated", "done"}]
    pct = round(100 * len(done) / len(live))
    inc = read_json(ROOT / "inception" / "state.json", {}) or {}
    ms = inc.get("milestones") or {}
    details, status = [], "green"
    for mid, m in sorted(ms.items()):
        mine = [t for t in live if str(t.get("milestone")) == mid]
        fin = sum(1 for t in mine if t["status"] in {"integrated", "done"})
        try:
            due = date.fromisoformat(str(m.get("date"))[:10])
        except ValueError:
            due = None
        left = (due - date.today()).days if due else None
        line = f"{mid} {m.get('name', '')}: {fin}/{len(mine)} done" + (f", due {due} ({left} d)" if due else "")
        if mine and fin < len(mine) and left is not None and left < 0:
            status, line = "red", line + " · OVERDUE"
        elif mine and left is not None and left <= 7 and fin / len(mine) < 0.5 and status != "red":
            status, line = "amber", line + " · at risk"
        details.append(line)
    if not ms:
        status = "amber"
        details.append("no milestones: progress cannot be judged against a plan")
    act = {"green": "nothing to do", "amber": "re-plan the at-risk milestone or cut scope (inception/delivery.md)",
           "red": "overdue milestone: re-plan with the owner, then ./aidlc inception run --from delivery"}[status]
    if not ms:
        act = "add milestones: ./aidlc inception (delivery stage)"
    return _area("Plan & milestones", status, f"{pct}% done ({len(done)}/{len(live)} tasks)", act, details)


def blocked(tasks: dict, c: dict) -> dict:
    rows, ageing = [], []
    for tid, t in tasks.items():
        h = history(tid) if not t.get("_branch_state") else []
        last = h[-1] if h else {}
        age = _days(last.get("ts"))
        if t["status"] in {"blocked", "failed"}:
            rows.append((age or 0, tid, last.get("reason") or "no reason"))
        elif t["status"] in ACTIVE and age is not None and age >= c["ageing_days"]:
            ageing.append((age, tid, t["status"]))
    rows.sort(reverse=True)
    ageing.sort(reverse=True)
    det = [f"⛔ {tid} {a:.1f} d: {r}" for a, tid, r in rows] + [f"⏳ {tid} {a:.1f} d in {s}" for a, tid, s in ageing]
    if not rows and not ageing:
        return _area("Blocked & ageing", "green", "nothing blocked or stuck", "nothing to do")
    red = any(a >= c["blocked_red_days"] for a, _, _ in rows) or len(rows) >= 3
    top = rows[0][1] if rows else ageing[0][1]
    return _area("Blocked & ageing", "red" if red else "amber", f"{len(rows)} blocked, {len(ageing)} ageing ≥{c['ageing_days']} d",
                 f"unblock {top} first: ./aidlc task show {top}", det)


def approvals(tasks: dict, c: dict) -> dict:
    q = []
    for tid, t in tasks.items():
        if t["status"] == "awaiting_approval":
            h = history(tid) if not t.get("_branch_state") else []
            q.append((_days(h[-1]["ts"]) if h else 0.0, tid))
    inc_pending = []
    if (ROOT / "inception" / "state.json").exists():
        try:
            import inception
            inc_pending = [r["stage"] for r in inception.evaluate(record=False) if r["status"] == "awaiting_approval"]
        except Exception:
            inc_pending = []
    if not q and not inc_pending:
        return _area("Approval queue", "green", "empty", "nothing to do")
    q.sort(reverse=True)
    oldest = q[0][0] if q else 0
    det = [f"{tid} waiting {a:.1f} d" for a, tid in q] + [f"inception stage '{s}' awaiting a human" for s in inc_pending]
    st = "red" if (oldest or 0) >= c["approval_red_days"] else "amber"
    act = (f"review {q[0][1]}: ./aidlc lead" if q else f"./aidlc inception {'gate' if inc_pending[0] == 'gate' else 'approve ' + inc_pending[0]} --by human:<name>")
    return _area("Approval queue", st, f"{len(q) + len(inc_pending)} waiting" + (f", oldest {oldest:.1f} d" if q else ""), act, det)


def quality(c: dict) -> dict:
    import bench
    m = bench.harness_metrics()
    v, f = m.get("verified_completion_rate"), m.get("false_completion_rate")
    if not m.get("claimed"):
        return _area("Completion quality", "grey", "no claimed work yet", "./aidlc build-and-test next")
    st = "red" if (f or 0) > c["false_completion_red"] else "amber" if (f or 0) > c["false_completion_amber"] else "green"
    return _area("Completion quality", st, f"verified {v if v is not None else '-'}% · false completion {f if f is not None else '-'}%",
                 "nothing to do" if st == "green" else "look at tasks sent back from verification: ./aidlc metrics, then tighten acceptance",
                 [f"{k}: {m[k]}" for k in ("claimed", "task_completion_rate", "failure_recovery_rate", "regression_rate") if m.get(k) is not None])


def ci(tasks: dict) -> dict:
    failing, known = [], 0
    for tid, t in tasks.items():
        p = read_json(t["_dir"] / "pr.json", None)
        if p:
            known += 1
            if p.get("failing_checks"):
                failing.append(f"{tid}: {', '.join(p['failing_checks'])}")
    diag = read_json(STATE / "analysis" / "ci-diagnosis.json", {}) or {}
    model = read_json(AIDLC / "intelligence" / "ci.json", {}) or {}
    if failing:
        return _area("CI", "red", f"{len(failing)} PR(s) failing", f"./aidlc ci diagnose for {failing[0].split(':')[0]}", failing)
    if not known and not model:
        return _area("CI", "grey", "no CI data", "./aidlc ci inspect (then ./aidlc pr status <task>)")
    gaps = ((model.get("alignment") or {}).get("local_gates_not_in_ci") or [])
    if gaps or diag.get("category"):
        return _area("CI", "amber", f"{known} PR(s) passing" + (f"; {len(gaps)} local gate(s) not in CI" if gaps else ""),
                     "add the missing gates to CI (./aidlc ci inspect)" if gaps else "./aidlc ci diagnose",
                     [f"not in CI: {g}" for g in gaps] + ([f"last diagnosis: {diag.get('category')}"] if diag.get("category") else []))
    return _area("CI", "green", f"{known} PR(s), all passing" if known else "CI configured", "nothing to do")


def cost(tasks: dict) -> dict:
    cfg = load_config().get("budgets") or {}
    month = date.today().strftime("%Y-%m")
    spent = total = 0.0
    per = {}
    for e in all_events():
        c = float(e.get("cost_usd") or 0) + float((e.get("attrs") or {}).get("cost_usd") or 0)
        total += c
        if str(e.get("ts", "")).startswith(month):
            spent += c
        if e.get("task"):
            per[e["task"]] = per.get(e["task"], 0.0) + c
    cap = float(cfg.get("task_cost_usd") or 0)
    over = sorted((v, k) for k, v in per.items() if cap and v > cap)
    monthly = cfg.get("monthly_usd")
    det = [f"{k}: ${v:.2f} (task budget ${cap:.2f})" for v, k in reversed(over)]
    if monthly:
        ratio = spent / float(monthly)
        st = "red" if ratio > 1 or over else "amber" if ratio >= float(cfg.get("warn_at", 0.8)) else "green"
        summ = f"${spent:.2f} of ${float(monthly):.2f} this month ({ratio:.0%})"
    else:
        st = "red" if over else "amber"
        summ = f"${spent:.2f} this month, ${total:.2f} in all; no monthly budget set"
    act = (f"over budget: ./aidlc budget show {over[-1][1]}" if over else
           "set budgets.monthly_usd in .aidlc/config.json" if not monthly else
           "nothing to do" if st == "green" else "slow down or raise the budget (human)")
    return _area("Budget & cost", st, summ, act, det)


def risks() -> dict:
    try:
        import ops
        open_ = [i for i in ops.incidents() if i.get("status") == "open"]
    except Exception:
        open_ = []
    inc_risks = []
    dp = ROOT / "inception" / "delivery.md"
    if dp.exists():
        from inception_lib import _read, _section
        body = _section(_read(dp), "risks")
        for line in body.splitlines():
            if line.strip().startswith("-") and "<fill" not in line:
                inc_risks.append(line.strip(" -"))
    reg = [i for i in open_ if i.get("regression")]
    no_owner = [r for r in inc_risks if "owner:" not in r.lower() or "owner: none" in r.lower()]
    det = [f"🔥 {i['id']} {i.get('severity')}: {i.get('title', '')[:70]}" for i in open_] + [f"⚠️ {r}" for r in inc_risks]
    if reg:
        return _area("Risks & incidents", "red", f"{len(open_)} open incident(s), {len(reg)} regression(s)", f"./aidlc ops triage --tasks ({reg[0]['id']})", det)
    if open_ or no_owner:
        return _area("Risks & incidents", "amber", f"{len(open_)} open incident(s), {len(inc_risks)} plan risk(s)",
                     "./aidlc ops triage" if open_ else "give every plan risk an owner (inception/delivery.md)", det)
    return _area("Risks & incidents", "green", f"no open incidents, {len(inc_risks)} plan risk(s) owned", "nothing to do", det)


def security() -> dict:
    adv = read_json(STATE / "sandbox-adversarial.json", {}) or {}
    audit = read_json(STATE / "audit" / "latest.json", {}) or {}
    missed = [r for r in adv.get("rows", []) if r.get("outcome") == "MISSED"]
    failed = [ch for ch in audit.get("checks", []) if not ch.get("ok")]
    det = [f"sandbox missed: {r['backend']}/{r['probe']}" for r in missed] + [f"audit: {ch.get('name') or ch.get('id')}" for ch in failed]
    if missed:
        try:
            import sandbox
            best = sandbox.best_backend()
        except Exception:
            best = None
        bad_best = [r for r in missed if r["backend"] == best] if best else missed
        if bad_best:
            return _area("Sandbox & security", "red", f"active sandbox missed {len(bad_best)} escape probe(s)",
                         "./aidlc sandbox adversarial, then use a stronger backend", det)
    if not adv and not audit:
        return _area("Sandbox & security", "grey", "not checked yet", "./aidlc sandbox adversarial and ./aidlc audit")
    if failed:
        return _area("Sandbox & security", "amber", f"{len(failed)} audit check(s) failing", "./aidlc audit (fix the failing checks)", det)
    if not adv or not audit:
        return _area("Sandbox & security", "amber", "only part checked", "./aidlc sandbox adversarial" if not adv else "./aidlc audit", det)
    return _area("Sandbox & security", "green", "sandbox held, audit passing", "nothing to do", det)


def collect() -> dict:
    tasks = overlay_branches(load_all_tasks())
    c = _cfg()
    areas = [readiness(tasks), plan(tasks), blocked(tasks, c), approvals(tasks, c), quality(c), ci(tasks), cost(tasks), risks(), security()]
    worst = max(areas, key=lambda a: RANK[a["status"]])
    return {"generated": now(), "repo": Path.cwd().name, "overall": worst["status"] if worst["status"] != "grey" else "amber",
            "areas": areas, "next": [a["action"] for a in sorted(areas, key=lambda a: -RANK[a["status"]]) if a["action"] != "nothing to do"][:3]}


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Health: __REPO__</title><style>
:root{--bg:#f5f6f8;--card:#fff;--ink:#1c2230;--mute:#5f6878;--line:#d9dde4;--red:#c5221f;--amber:#e37400;--green:#188038;--grey:#9aa0a6}
@media (prefers-color-scheme:dark){:root{--bg:#121519;--card:#1f242b;--ink:#e6e9ee;--mute:#9aa3b1;--line:#2f353e;--red:#f28b82;--amber:#fbbc04;--green:#81c995;--grey:#80868b}}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:14px 18px;border-bottom:1px solid var(--line)}h1{margin:0;font-size:18px}.meta{color:var(--mute);font-size:12px}
.next{margin:14px 18px;padding:12px 14px;background:var(--card);border:1px solid var(--line);border-radius:10px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px;padding:0 18px 18px}
.a{background:var(--card);border:1px solid var(--line);border-left:6px solid var(--grey);border-radius:10px;padding:12px}
.a.red{border-left-color:var(--red)}.a.amber{border-left-color:var(--amber)}.a.green{border-left-color:var(--green)}
.a h2{font-size:14px;margin:0 0 4px;display:flex;justify-content:space-between}.st{font-size:11px;text-transform:uppercase;letter-spacing:.04em}
.sum{font-size:15px;margin:4px 0}.act{font-size:13px;color:var(--mute)}code{font-size:12px}ul{margin:6px 0 0;padding-left:18px;font-size:12px;color:var(--mute)}
</style></head><body>
<header><h1>Project health: <span id="repo"></span> · <span id="overall"></span></h1><div class="meta" id="meta"></div></header>
<div class="next"><b>Next actions</b><ol id="next"></ol></div><div class="grid" id="grid"></div>
<script>
var D=/*__DATA__*/null;
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=String(x);return e}
document.getElementById("repo").textContent=D.repo;document.getElementById("overall").textContent=D.overall.toUpperCase();
document.getElementById("meta").textContent="generated "+String(D.generated).replace("T"," ").slice(0,16);
D.next.forEach(function(n){var li=el("li");li.appendChild(el("code",null,n));document.getElementById("next").appendChild(li)});
D.areas.forEach(function(a){var c=el("div","a "+a.status),h=el("h2");h.appendChild(el("span",null,a.area));h.appendChild(el("span","st",a.status));c.appendChild(h);
  c.appendChild(el("div","sum",a.summary));var p=el("div","act","Next: ");p.appendChild(el("code",null,a.action));c.appendChild(p);
  if(a.details.length){var u=el("ul");a.details.slice(0,8).forEach(function(d){u.appendChild(el("li",null,d))});c.appendChild(u)}
  document.getElementById("grid").appendChild(c)});
</script></body></html>
"""


def write_html(data: dict) -> Path:
    from html import escape
    out = LOCAL / "visuals" / "health.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PAGE.replace("__REPO__", escape(data["repo"])).replace("/*__DATA__*/null", json.dumps(data, default=str).replace("</", "<\\/")))
    return out


def run(a) -> int:
    data = collect()
    if a.json:
        say(json.dumps(data, indent=2, default=str))
    else:
        say(f"Project health: {ICON[data['overall']]} {data['overall'].upper()}\n")
        for x in data["areas"]:
            say(f"  {ICON[x['status']]} {x['area']:<20} {x['summary']}")
            if x["action"] != "nothing to do":
                say(f"  {'':<23}→ {x['action']}")
        if data["next"]:
            say("\nNext: " + " · ".join(data["next"]))
    if not a.no_html and not a.json:
        say(f"\n🩺 {write_html(data)}")
    return 1 if a.strict and any(x["status"] == "red" for x in data["areas"]) else 0

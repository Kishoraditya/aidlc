"""autonomy.py: see and change how much agents may do on their own, per risk class (feedback: "autonomy levels
manageable"). Human-only for every change; each change is a ledger entry and changes the policy hash.

    ./aidlc autonomy                      the policy: repo cap, level per risk class, fast lane, auto-approval, review
    ./aidlc autonomy explain TASK-0007    why this task gets the level it gets (each cap in the chain)
    ./aidlc autonomy preset careful|balanced|fast --by human:<name>
    ./aidlc autonomy set [--max L3] [--risk S --level L3] [--fast-max-risk S] [--fast on|off]
                         [--auto-approve XS,S|none] [--batch-size 6] --by human:<name>
    ./aidlc autonomy task TASK-0007 --level L1 --by human:<name>     one task, in its contract

Levels (process/14): L0 suggest · L1 supervised · L2 gated (one task, one PR, human review) · L3 batch (groups of
tasks unattended in a sandbox, reviewed together) · L4 autonomous loop (until gates pass or the budget ends).
A task's effective level is the LOWEST of: its contract's ``autonomy:`` (or the level for its risk class), the level
for its risk class, its blast-radius cap (impact.json), and the repository cap. L/R tasks can never be auto-approved.
"""
from __future__ import annotations

import json

from core import AIDLC, load_all_tasks, load_config, read_json, save_team_config, say, set_frontmatter, task_dir

LEVELS = ["L0", "L1", "L2", "L3", "L4"]
RISKS = ["XS", "S", "M", "L", "R"]
MEANING = {"L0": "suggest only", "L1": "supervised, risky commands approved live", "L2": "one task → one PR → human review",
           "L3": "batches unattended in a sandbox, reviewed together", "L4": "autonomous loop within budget"}
PRESETS = {
    "careful": {"max": "L2", "by_risk": {"XS": "L2", "S": "L2", "M": "L1", "L": "L1", "R": "L0"},
                "fast": {"enabled": False, "max_risk": "XS", "max_batch": 3}, "auto_approve": []},
    # default: same levels as before v3.5 (L2 for XS/S/M), plus the fast lane for XS/S. Batching needs no higher level:
    # it shares the branch, gates, PR and review, while each task still runs at its own level and sandbox.
    # v4: batches take M by default (review: only 7 of the pilot's 34 remaining tasks qualified at XS/S; at M all but L/R do).
    # The batch is sized to review capacity (max_mandates), and every task gets the independent evaluation first.
    "balanced": {"max": "L3", "by_risk": {"XS": "L2", "S": "L2", "M": "L2", "L": "L1", "R": "L0"},
                 "fast": {"enabled": True, "max_risk": "M", "max_batch": 6, "max_mandates": 10}, "auto_approve": []},
    # fast preset: L joins a batch too, as its own commit, flagged for line-by-line reading in the PR, after the
    # evaluator passed it. R never batches. XS is auto-approved once the evaluator passes it (still merged by a PR).
    "fast": {"max": "L4", "by_risk": {"XS": "L4", "S": "L3", "M": "L3", "L": "L2", "R": "L1"},
             "fast": {"enabled": True, "max_risk": "L", "max_batch": 10, "max_mandates": 16}, "auto_approve": ["XS"],
             "plan_profile": "fast"},
}
DEFAULT = "balanced"


def policy(cfg: dict | None = None) -> dict:
    """The effective policy (team config over the 'balanced' defaults)."""
    cfg = cfg or load_config()
    a = cfg.get("autonomy") or {}
    base = PRESETS.get(a.get("preset") or DEFAULT, PRESETS[DEFAULT])
    by_risk = {**base["by_risk"], **(a.get("by_risk") or {})}
    fast = {**base["fast"], **(cfg.get("fast") or {})}
    return {"preset": a.get("preset") or ("custom" if a.get("by_risk") else DEFAULT), "max": a.get("max") or base["max"],
            "by_risk": by_risk, "fast": fast, "auto_approve": list((cfg.get("approval") or {}).get("auto_approve_classes") or []),
            "independent_review": list((cfg.get("approval") or {}).get("independent_review_classes") or ["L", "R"])}


def _lo(*levels: str) -> str:
    return min((x for x in levels if x in LEVELS), key=LEVELS.index, default="L2")


def effective(t: dict, cfg: dict | None = None) -> dict:
    """The level for one task and the chain of caps behind it."""
    p = policy(cfg)
    risk = str(t.get("risk_class") or "S")
    by_risk = p["by_risk"].get(risk, "L2")
    declared = str(t.get("autonomy") or by_risk)
    imp = read_json(task_dir(t["id"]) / "impact.json", {}) or {}
    impact_cap = (imp.get("recommendations") or {}).get("autonomy_cap", "L4")
    level = _lo(declared, by_risk, impact_cap, p["max"])
    chain = [("contract", declared), (f"risk {risk}", by_risk), ("blast radius", impact_cap), ("repository cap", p["max"])]
    return {"task": t["id"], "level": level, "chain": chain, "fast_lane": fast_eligible(t, p),
            "auto_approve": risk in p["auto_approve"] and risk not in {"L", "R"}}


def fast_eligible(t: dict, p: dict | None = None) -> tuple[bool, str]:
    """Can this task go through the fast lane (batched with others)?"""
    p = p or policy()
    risk = str(t.get("risk_class") or "S")
    if not p["fast"].get("enabled", True):
        return False, "fast lane is off (./aidlc autonomy set --fast on)"
    limit = p["fast"].get("max_risk", "S")
    if risk not in RISKS or RISKS.index(risk) > RISKS.index(limit if limit in RISKS else "S"):
        return False, f"risk {risk} is above the fast-lane limit {p['fast'].get('max_risk')}"
    if risk == "R":
        return False, "risk R never batches (full pipeline, human line-by-line review)"
    if risk in p["independent_review"] and RISKS.index(limit if limit in RISKS else "S") < RISKS.index(risk):
        return False, f"risk {risk} needs an independent review"
    if str(t.get("autonomy") or "") in {"L0", "L1"}:
        return False, f"the contract asks for {t.get('autonomy')} (supervised)"
    return True, "eligible"


def _human(by: str, yes: bool) -> None:
    import governance as gv
    gv._require_human(by, yes)


def _record(by: str, change: dict) -> None:
    import integrity
    integrity.ledger_append("policy", "autonomy", {"by": by, "change": change})


def show() -> int:
    p = policy()
    cal = (read_json(AIDLC / "config" / "calibration.json", {}) or {}).get("proposal", {}).get("autonomy", {}).get("max")
    say(f"Autonomy policy: {p['preset']} · repository cap {p['max']}" + (f" (calibrate proposes ≤ {cal})" if cal else ""))
    say(f"Fast lane: {'on' if p['fast'].get('enabled', True) else 'off'} · risk ≤ {p['fast'].get('max_risk')} · up to "
        f"{p['fast'].get('max_batch')} tasks per batch\n")
    say(f"  {'risk':<5} {'level':<6} {'meaning':<52} {'fast':<5} {'auto-approve':<13} independent review")
    for r in RISKS:
        lvl = _lo(p["by_risk"].get(r, "L2"), p["max"])
        fast = "yes" if fast_eligible({"risk_class": r}, p)[0] else "no"
        say(f"  {r:<5} {lvl:<6} {MEANING[lvl]:<52} {fast:<5} {'yes' if r in p['auto_approve'] else 'no':<13} "
            f"{'yes' if r in p['independent_review'] else 'no'}")
    over = [(tid, t.get("autonomy")) for tid, t in load_all_tasks().items() if t.get("autonomy") and t["status"] not in {"done", "integrated", "dropped"}]
    if over:
        say("\n  task overrides: " + ", ".join(f"{tid}={lv}" for tid, lv in over))
    say("\nChange (human only): ./aidlc autonomy preset careful|balanced|fast --by human:<you> · "
        "./aidlc autonomy set --risk M --level L3 --by human:<you>")
    return 0


def explain(tid: str) -> int:
    t = load_all_tasks().get(tid)
    if not t:
        raise SystemExit(f"❌ unknown task {tid}")
    e = effective(t)
    say(f"{tid}: effective autonomy {e['level']} ({MEANING[e['level']]})")
    for name, lv in e["chain"]:
        say(f"  {'→' if lv == e['level'] else ' '} {name:<16} {lv}")
    say(f"  fast lane: {'yes' if e['fast_lane'][0] else 'no'} ({e['fast_lane'][1]}) · auto-approval: {'yes' if e['auto_approve'] else 'no'}")
    return 0


def apply_preset(name: str, by: str, yes: bool = False) -> int:
    if name not in PRESETS:
        raise SystemExit(f"❌ preset must be one of {', '.join(PRESETS)}")
    _human(by, yes)
    cfg = json.loads((AIDLC / "config.json").read_text()) if (AIDLC / "config.json").exists() else {}
    pr = PRESETS[name]
    cfg["autonomy"] = {"preset": name, "max": pr["max"], "by_risk": dict(pr["by_risk"])}
    cfg["fast"] = dict(pr["fast"])
    cfg.setdefault("approval", {})["auto_approve_classes"] = list(pr["auto_approve"])
    cfg.setdefault("plan", {})["profile"] = pr.get("plan_profile", "standard")   # v4: the fast preset also relaxes plan depth
    save_team_config(cfg)
    _record(by, {"preset": name})
    say(f"✅ autonomy preset '{name}' set by {by}")
    return show()


def set_policy(a) -> int:
    _human(a.by or "", a.yes)
    cfg = json.loads((AIDLC / "config.json").read_text()) if (AIDLC / "config.json").exists() else {}
    au = cfg.setdefault("autonomy", {})
    cur = policy()
    au.setdefault("by_risk", dict(cur["by_risk"]))
    au["preset"] = "custom"
    change = {}
    if a.max:
        if a.max not in LEVELS:
            raise SystemExit("❌ --max must be L0..L4")
        au["max"] = change["max"] = a.max
    if a.risk or a.level:
        if a.risk not in RISKS or a.level not in LEVELS:
            raise SystemExit("❌ use --risk XS|S|M|L|R with --level L0..L4")
        cap = au.get("max") or cur["max"]
        if LEVELS.index(a.level) > LEVELS.index(cap):
            say(f"⚠️  {a.level} is above the repository cap {cap}: {a.risk} tasks will run at {cap} until the cap is raised")
        if a.risk == "R" and LEVELS.index(a.level) > LEVELS.index("L2"):
            raise SystemExit("❌ R-class work never runs above L2 (unattended); keep a human in the loop")
        au["by_risk"][a.risk] = change[f"by_risk.{a.risk}"] = a.level
    f = cfg.setdefault("fast", dict(cur["fast"]))
    if a.fast_max_risk:
        if a.fast_max_risk not in RISKS[:4]:
            raise SystemExit("❌ --fast-max-risk must be XS, S, M or L")
        f["max_risk"] = change["fast.max_risk"] = a.fast_max_risk
    if a.fast:
        f["enabled"] = change["fast.enabled"] = a.fast == "on"
    if a.batch_size:
        f["max_batch"] = change["fast.max_batch"] = max(1, int(a.batch_size))
    if a.auto_approve is not None:
        cls = [] if a.auto_approve in {"none", ""} else [x.strip().upper() for x in a.auto_approve.split(",") if x.strip()]
        bad = [c for c in cls if c not in RISKS or c in {"L", "R"}]
        if bad:
            raise SystemExit(f"❌ cannot auto-approve {', '.join(bad)} (L and R always need a human)")
        cfg.setdefault("approval", {})["auto_approve_classes"] = change["auto_approve"] = cls
    if not change:
        raise SystemExit("❌ nothing to change (see ./aidlc autonomy --help)")
    save_team_config(cfg)
    _record(a.by, change)
    say(f"✅ autonomy updated by {a.by}: {', '.join(f'{k}={v}' for k, v in change.items())}")
    return show()


def set_task(tid: str, level: str, by: str, yes: bool = False) -> int:
    _human(by, yes)
    if level not in LEVELS:
        raise SystemExit("❌ --level must be L0..L4")
    t = load_all_tasks().get(tid)
    if not t:
        raise SystemExit(f"❌ unknown task {tid}")
    set_frontmatter(t["_dir"] / "contract.md", autonomy=level)
    _record(by, {"task": tid, "autonomy": level})
    say(f"✅ {tid} autonomy → {level} (by {by})")
    return explain(tid)


def run(a) -> int:
    act = a.action or "show"
    if act == "show":
        return show()
    if act == "explain":
        return explain(a.arg or "")
    if act == "preset":
        return apply_preset(a.arg or "", a.by or "", a.yes)
    if act == "set":
        return set_policy(a)
    if act == "task":
        return set_task(a.arg or "", a.level or "", a.by or "", a.yes)
    raise SystemExit("usage: aidlc autonomy [show|explain TASK|preset NAME|set ...|task TASK --level L]")

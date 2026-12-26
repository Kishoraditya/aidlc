"""inception.py: the idea-to-plan phase, run as ordered, checked, resumable stages before Construction.

    ./aidlc inception                      status, scaffold the current stage from its template, say what to do next
    ./aidlc inception start --type saas    write IDEA.md (types: saas | consumer | internal) and begin
    ./aidlc inception status [--json]      every stage: done / incomplete / stale / awaiting approval / waiting
    ./aidlc inception check <stage>        the gaps that keep one stage from being complete
    ./aidlc inception run --from <stage>   reopen a stage and everything after it (approvals there are cleared)
    ./aidlc inception approve <stage> --by human:<name>   human gate (constraints, prd, design)
    ./aidlc inception confirm <stage> --by human:<name>   an earlier stage changed but this one needs no change
    ./aidlc inception clickdummy           build inception/clickdummy/index.html from screens.md
    ./aidlc inception feedback add|import|summary         feedback from users, owners and investors
    ./aidlc inception tasks                turn the delivery plan's stories into draft task contracts
    ./aidlc inception gate --by human:<name>              Gate 1 hand-off: plan --validate, readiness, approval

Stages, in order (49.1–49.10, 49.14):
    intake → constraints* → clickdummy → problem → market → journeys → prd* → tech-research → design* → delivery → gate*
    (* = human gate). A stage starts only when every earlier stage is done.

Files live in the project, not in the kit: IDEA.md at the root and everything else under inception/. Progress is
in inception/state.json. Each completed stage records a hash of its own files and of everything before it; if an
earlier stage changes later, every later stage turns stale until it is redone or a human confirms it (49.12).
Templates come from .aidlc/templates/inception/, with extra required sections per product type (49.13).
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from core import STATE, event, new_task, now, redact, say
from clickdummy import build_clickdummy, feedback_add, feedback_import, feedback_summary, load_feedback, parse_screens  # noqa: F401
from inception_checks import CHECKS, _features, check_gate, parse_delivery
from inception_lib import GATED, INC, NAMES, ROOT, STAGES, TYPES, load_state, product_type, save_state, scaffold, stage_hash

# --------------------------------------------------------------------------------------------------
# runner (49.11) and staleness (49.12)
# --------------------------------------------------------------------------------------------------
def evaluate(record: bool = True) -> list[dict]:
    """Walk the stages in order. Records newly completed stages; never skips ahead."""
    st = load_state()
    pt = product_type(st)
    res, up, open_ = [], "", True
    changed = False
    for name, _, gated, todo in STAGES:
        h = stage_hash(name) if name != "gate" else hashlib.sha256(json.dumps(st["tasks"], sort_keys=True).encode()).hexdigest()[:16]
        rec = st["stages"].get(name)
        ap = st["approvals"].get(name)
        row = {"stage": name, "gated": gated, "todo": todo, "problems": []}
        if rec and rec.get("upstream") != up and rec.get("hash") == h:
            row["status"] = "stale"
            row["problems"] = ["an earlier stage changed after this one was done: revisit it and update it, or "
                               f"`./aidlc inception confirm {name} --by human:<name>` if nothing needs to change"]
        elif not open_:
            row["status"] = "waiting"
        else:
            probs = CHECKS[name](pt) if name != "gate" else check_gate(pt, st)
            row["problems"] = probs
            if probs:
                row["status"] = "incomplete"
            elif gated and name != "gate" and not (ap and ap.get("hash") == h and ap.get("upstream") == up):
                row["status"] = "awaiting_approval"
                row["problems"] = [f"human gate: `./aidlc inception approve {name} --by human:<name>`"]
            elif name == "gate" and not (st.get("gate") or {}).get("approved"):
                row["status"] = "awaiting_approval"
                row["problems"] = ["Gate 1: `./aidlc inception gate --by human:<name>`"]
            else:
                row["status"] = "done"
                if record and (not rec or rec.get("hash") != h or rec.get("upstream") != up):
                    st["stages"][name] = {"hash": h, "upstream": up, "done_at": now()}
                    changed = True
                    event("inception", "ok", "", f"stage:{name}")
        row["hash"], row["upstream"] = h, up
        if row["status"] != "done":
            open_ = False
        res.append(row)
        up = hashlib.sha256((up + h).encode()).hexdigest()[:16]
    if record and changed:
        save_state(st)
    return res


def current(res: list[dict]) -> dict | None:
    return next((r for r in res if r["status"] != "done"), None)


ICON = {"done": "✅", "incomplete": "🟡", "stale": "♻️ ", "awaiting_approval": "🧑‍⚖️", "waiting": "⏳"}


def show(res: list[dict], verbose: bool = True) -> None:
    for i, r in enumerate(res, 1):
        say(f"  {ICON[r['status']]} {i:>2}. {r['stage']:<14} {r['status']}{'  (human gate)' if r['gated'] else ''}")
    cur = current(res)
    if not cur:
        say("\n✅ Inception complete and Gate 1 approved. Next: ./aidlc build-and-test next")
        return
    say(f"\nNow: {cur['stage']}: {cur['todo']}")
    if verbose:
        for p in cur["problems"][:25]:
            say(f"   • {p}")
        if len(cur["problems"]) > 25:
            say(f"   • … {len(cur['problems']) - 25} more (./aidlc inception check {cur['stage']})")


def _approve_rec(stage: str, by: str, reason: str, upstream: str, h: str) -> dict:
    rec = {"id": f"A-inc-{stage}-{h[:6]}", "ts": now(), "kind": "inception", "target": f"inception:{stage}", "status": "approved",
           "by": by, "reason": redact(reason), "hash": h, "upstream": upstream}
    import integrity
    integrity.ledger_append("approval", f"inception:{stage}", rec)
    with (STATE / "approvals.jsonl").open("a") as fh:
        fh.write(json.dumps(rec) + "\n")
    return rec


def approve(stage: str, by: str, reason: str = "", yes: bool = False, confirm: bool = False) -> int:
    """Human gate for constraints / prd / design, or a human confirmation that a stale stage needs no change."""
    import governance as gv
    gv._require_human(by, yes)
    if stage not in NAMES or stage == "gate":
        raise SystemExit(f"❌ stage must be one of {', '.join(n for n in NAMES if n != 'gate')} (Gate 1: ./aidlc inception gate)")
    res = {r["stage"]: r for r in evaluate()}
    r = res[stage]
    st = load_state()
    if confirm:
        if r["status"] != "stale":
            raise SystemExit(f"❌ {stage} is {r['status']}, not stale")
        probs = CHECKS[stage](product_type(st))
        if probs:
            raise SystemExit(f"❌ {stage} no longer passes its checks: {probs[0]}")
        st["stages"][stage] = {"hash": r["hash"], "upstream": r["upstream"], "done_at": now(), "confirmed_by": by}
        if stage in GATED:
            st["approvals"][stage] = _approve_rec(stage, by, reason or "confirmed after upstream change", r["upstream"], r["hash"])
        save_state(st)
        say(f"✅ {stage} confirmed by {by}")
        return 0
    if stage not in GATED:
        raise SystemExit(f"❌ {stage} has no human gate (gated: {', '.join(sorted(GATED - {'gate'}))})")
    if r["status"] in {"waiting"}:
        raise SystemExit(f"❌ {stage} cannot be approved yet: an earlier stage is not done")
    if r["status"] == "incomplete":
        raise SystemExit(f"❌ {stage} is incomplete: {r['problems'][0]}")
    st["approvals"][stage] = _approve_rec(stage, by, reason, r["upstream"], r["hash"])
    save_state(st)
    event("decision", "ok", "", f"approval:inception:{stage}", role="human", by=by)
    say(f"✅ {stage} approved by {by}")
    show(evaluate(), verbose=False)
    return 0


def reopen(stage: str) -> None:
    """--from <stage>: forget completion (and approvals) from this stage on, so each is checked and approved again."""
    if stage not in NAMES:
        raise SystemExit(f"❌ unknown stage {stage} ({', '.join(NAMES)})")
    st = load_state()
    for n in NAMES[NAMES.index(stage):]:
        st["stages"].pop(n, None)
        st["approvals"].pop(n, None)
    st.pop("gate", None)
    save_state(st)
    event("inception", "ok", "", f"reopen:{stage}")


def make_tasks() -> list[str]:
    """Turn each story into a draft task contract (idempotent: a story becomes a task once)."""
    res = {r["stage"]: r for r in evaluate()}
    if res["delivery"]["status"] != "done":
        raise SystemExit(f"❌ delivery plan is {res['delivery']['status']}: {(res['delivery']['problems'] or ['an earlier stage is not done'])[0]}")
    st = load_state()
    dp = parse_delivery()
    feats = _features()
    made = []
    for s in dp["stories"]:
        if s["key"] in st["tasks"]:
            continue
        crit = [{"id": f"AC-{i}", "ears": c["ears"], "kind": c["kind"], "verify": c["verify"]} for i, c in enumerate(s["criteria"], 1)]
        body = dict(s.get("body") or {})               # v4: the story's plan travels into the contract (no template sections)
        if not body.get("scope_in"):
            body["scope_in"] = [f"{c['ears']}" for c in s["criteria"] if c["kind"] == "happy"][:3]
        if not body.get("test_plan"):
            body["test_plan"] = [{"ac": f"AC-{i}", "level": "unit" if c["kind"] == "happy" else "failure path", "test": c["verify"]}
                                 for i, c in enumerate(s["criteria"], 1)]
        eid = "EPIC-" + re.sub(r"[^A-Za-z0-9]+", "-", s["epic"]).strip("-")[:40]
        tid = new_task(s["title"], "feat", int(s["size"]), s["risk"].upper(),
                       goal=f"{s['title']}. Delivers {s['feature']} ({feats.get(s['feature'], {}).get('name', '')}) for milestone "
                            f"{s['milestone']}; see inception/prd.md and inception/journeys.md.",
                       criteria=crit, body=body, front={"status": "draft", "touches": s["touches"], "epic": eid, "milestone": s["milestone"],
                                                        "feature": s["feature"], "source": "inception/delivery.md"})
        st["tasks"][s["key"]] = tid
        made.append(tid)
    st["milestones"] = {k: {"name": v["name"], "date": str(v["date"])} for k, v in dp["milestones"].items()}
    save_state(st)
    event("inception", "ok", "", "tasks", created=len(made))
    return made


def gate(by: str, yes: bool = False) -> int:
    """Gate 1 hand-off: every stage done, plan --validate passes, readiness shown, then human approval of the plan."""
    import governance as gv
    gv._require_human(by, yes)
    res = evaluate()
    before = [r for r in res if r["stage"] != "gate" and r["status"] != "done"]
    if before:
        raise SystemExit(f"❌ stage '{before[0]['stage']}' is {before[0]['status']}: {(before[0]['problems'] or [''])[0]}")
    g = res[-1]
    if g["status"] == "incomplete":
        for p in g["problems"]:
            say(f"   • {p}")
        raise SystemExit("❌ Gate 1 checks failed")
    import readiness as rd
    try:
        rscore = rd.score(rd.collect()).get("score")
    except Exception:                                   # readiness is informative here, never a crash
        rscore = None
    gv.approve("all", by, yes=True, reason="Gate 1 via inception")
    st = load_state()
    st["gate"] = {"approved": True, "by": by, "ts": now(), "readiness": rscore, "tasks": sorted(st["tasks"].values())}
    save_state(st)
    evaluate()
    say(f"✅ Gate 1 approved by {by} · readiness {rscore if rscore is not None else '-'} · {len(st['tasks'])} tasks ready")
    say("Next: ./aidlc build-and-test next")
    return 0


# Which PRD headings feed which IDEA.md section (matched as lower-case substrings of the heading).
PRD_MAP = [("Why now", ("why now", "timing", "opportunity")),
           ("Problem", ("problem", "pain", "background", "context", "motivation")),
           ("Target users", ("user", "persona", "audience", "customer", "stakeholder")),
           ("Success metric", ("metric", "success", "kpi", "okr", "measure")),
           ("Current beliefs", ("assumption", "belief", "hypothes", "risk", "open question")),
           ("Rough scope", ("scope", "requirement", "feature", "goal", "deliverable", "mvp"))]


def import_prd(text: str, idea: str) -> tuple[str, list[str]]:
    """Fill IDEA.md's <fill: …> sections from an existing PRD's sections. Returns the new IDEA text and the sections
    filled. Nothing is invented: a section with no matching PRD heading stays <fill: …> and becomes a question."""
    parts, head, buf = {}, None, []
    for ln in text.splitlines():
        m = re.match(r"^#{1,4}\s+(.+?)\s*#*\s*$", ln)
        if m:
            if head is not None:
                parts.setdefault(head, []).append("\n".join(buf).strip())
            head, buf = m.group(1).strip().lower(), []
        elif head is not None:
            buf.append(ln)
    if head is not None:
        parts.setdefault(head, []).append("\n".join(buf).strip())
    taken, filled = set(), []
    for section, keys in PRD_MAP:
        body = []
        for h, chunks in parts.items():
            if h not in taken and any(k in h for k in keys):
                taken.add(h)
                body += [c for c in chunks if c]
        if not body:
            continue
        lines = "\n\n".join(body).splitlines()
        snippet = "\n".join(lines[:15]) + ("\n…(more in inception/source-prd.md)" if len(lines) > 15 else "")
        new, n = re.subn(rf"(## {re.escape(section)}\n)<fill:[^>]*>", lambda m, t=snippet: m.group(1) + t, idea, count=1)
        if n:
            idea, _ = new, filled.append(section)
    return idea, filled


def start(ptype: str, prd: str | None = None) -> None:
    if ptype not in TYPES:
        raise SystemExit(f"❌ type must be one of {', '.join(TYPES)}")
    idea = ROOT / "IDEA.md"
    if prd:
        src = Path(prd)
        if not src.is_file():
            raise SystemExit(f"❌ no such file: {prd}")
        if idea.exists():
            raise SystemExit("❌ IDEA.md already exists: merge the PRD into it by hand, or move IDEA.md away first")
    st = load_state()
    st["type"] = ptype
    INC.mkdir(exist_ok=True)
    save_state(st)
    made = scaffold("intake", ptype)
    if made:
        idea.write_text(idea.read_text().replace("<fill: saas | consumer | internal>", ptype))
    if prd and made:
        text = Path(prd).read_text(encoding="utf-8", errors="replace")
        (INC / "source-prd.md").write_text(text, encoding="utf-8")
        new, filled = import_prd(text, idea.read_text())
        idea.write_text(new.replace("# Idea\n", f"# Idea\n\n<!-- Imported from {Path(prd).name} (copy in inception/source-prd.md). "
                                    "Check every section: the import copies text, it does not judge it. -->\n", 1))
        left = 6 - len(filled)
        say(f"📥 imported {Path(prd).name}: filled {', '.join(filled) or 'nothing'}"
            + (f"; {left} section(s) still <fill: …> and become questions" if left else ""))
    say(f"✅ inception started ({ptype}). {'Created IDEA.md. ' if made else ''}Fill it in, then run ./aidlc inception")


def run(action: str | None, args) -> int:
    """CLI entry."""
    if action in (None, "next", "run"):
        if getattr(args, "from_stage", None):
            reopen(args.from_stage)
            say(f"♻️  reopened from {args.from_stage}: those stages will be checked (and approved) again")
        res = evaluate()
        cur = current(res)
        if cur and cur["stage"] != "gate" and cur["status"] in {"incomplete"}:
            made = scaffold(cur["stage"], product_type())
            if made:
                say(f"📝 created from template: {', '.join(made)}")
                res = evaluate()
        show(res)
        return 0 if not current(res) else 2
    if action == "start":
        start(args.type or "saas", getattr(args, "file", None))
        return 0
    if action == "status":
        res = evaluate()
        if args.json:
            say(json.dumps([{k: r[k] for k in ("stage", "status", "gated", "problems")} for r in res], indent=2))
        else:
            show(res, verbose=False)
        return 0
    if action == "check":
        name = args.arg or (current(evaluate()) or {}).get("stage")
        if not name:
            say("✅ every stage is done")
            return 0
        if name not in CHECKS:
            raise SystemExit(f"❌ unknown stage {name}")
        probs = CHECKS[name](product_type())
        say("\n".join(f"  • {p}" for p in probs) if probs else f"✅ {name}: complete")
        return 1 if probs else 0
    if action in {"approve", "confirm"}:
        if not args.arg:
            raise SystemExit(f"usage: aidlc inception {action} <stage> --by human:<name>")
        return approve(args.arg, args.by or "", args.reason or "", args.yes, confirm=action == "confirm")
    if action == "clickdummy":
        p = build_clickdummy()
        say(f"✅ {p.relative_to(ROOT).as_posix()}: {len(parse_screens())} screens, one file, works offline. Share it; collect the downloaded "
            "feedback with ./aidlc inception feedback import --file <file>")
        return 0
    if action == "feedback":
        sub = args.arg or "summary"
        if sub == "add":
            r = feedback_add(args.screen or "general", args.role or "", args.text or "", args.direction or "unsure", args.rating, args.name or "",
                             args.expect or "")
            say(f"✅ {r['id']} saved ({r['role']} on {r['screen']})")
        elif sub == "import":
            if not args.file:
                raise SystemExit("usage: aidlc inception feedback import --file <file.json>")
            got = feedback_import(args.file)
            say(f"✅ imported {len(got)} new feedback entries")
        elif sub != "summary":
            raise SystemExit("usage: aidlc inception feedback add|import|summary")
        p = feedback_summary()
        say(f"📝 {p.relative_to(ROOT).as_posix()} ({len(load_feedback())} entries)")
        return 0
    if action == "tasks":
        made = make_tasks()
        say(f"✅ {len(made)} draft task(s): {', '.join(made) or 'none new'}. Next: ./aidlc inception gate --by human:<name>")
        return 0
    if action == "gate":
        return gate(args.by or "", args.yes)
    raise SystemExit(f"❌ unknown inception action {action}")

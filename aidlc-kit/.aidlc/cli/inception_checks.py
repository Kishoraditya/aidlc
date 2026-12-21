"""inception_checks.py: one completeness check per inception stage; each returns the list of problems (empty = done)."""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from core import AIDLC, ROOT
from clickdummy import _fb_refs, feedback_roles, load_feedback, parse_screens
from inception_lib import (CLICK, CLOUDS, COPYLEFT, INC, MOSCOW, RISKS, TEMPLATE_FOR, _check_sections, _date, _filled, _kv, _list, _num, _read,
                           _required, _section, _sections, _table, load_state, template_text)

# --------------------------------------------------------------------------------------------------
# stage checks: each returns the list of problems (empty = complete)
# --------------------------------------------------------------------------------------------------
def _constraints() -> dict:
    t = _read(INC / "constraints.md")
    return {"team": _num(t, "team size"), "capacity": _num(t, "weekly capacity") or 5.0, "budget": _num(t, "monthly budget"),
            "deadline": _date(_kv(t, "deadline")), "forbidden": [x.lower() for x in _list(_kv(t, "forbidden vendors"))],
            "clouds": [x.lower() for x in _list(_kv(t, "allowed cloud"))], "compliance": _list(_kv(t, "compliance"))}


def _features() -> dict[str, dict]:
    out = {}
    for row in _table(_section(_read(INC / "prd.md"), "features")):
        if row and re.match(r"F-\d+$", row[0]):
            out[row[0]] = {"name": row[1] if len(row) > 1 else "", "priority": (row[2] if len(row) > 2 else "").lower()}
    return out


def check_intake(pt: str) -> list[str]:
    p = ROOT / "IDEA.md"
    out = _check_sections(p, "IDEA.md", pt)
    if p.exists() and not re.search(r"\b(saas|consumer|internal)\b", _section(_read(p), "product type").lower()):
        out.append("IDEA.md: 'Product type' must be saas, consumer or internal")
    if p.exists():                                     # every gap becomes a question for the idea owner
        hints = dict(re.findall(r"^##\s+(.+)\n<fill:\s*(.+?)>", template_text("IDEA.md", pt), re.M))
        qs = [f"- [ ] {h}: {hints.get(h, 'please fill in')}?" for h in _required("IDEA.md", pt)
              if not _filled(_sections(_read(p)).get(h.lower(), ""))]
        INC.mkdir(exist_ok=True)
        (INC / "questions.md").write_text("# Open questions from intake\n\n" + ("\n".join(qs) if qs else "None: IDEA.md is complete.") + "\n")
    return out


def check_constraints(pt: str) -> list[str]:
    out = _check_sections(INC / "constraints.md", "constraints.md", pt)
    if out and not (INC / "constraints.md").exists():
        return out
    c = _constraints()
    if not c["team"] or c["team"] < 1:
        out.append("constraints.md: 'Team size' must be a number ≥ 1")
    if c["budget"] is None:
        out.append("constraints.md: 'Monthly budget (USD)' must be a number")
    if not c["deadline"]:
        out.append("constraints.md: 'Deadline' must be a date (YYYY-MM-DD)")
    elif c["deadline"] <= date.today():
        out.append(f"constraints.md: deadline {c['deadline']} is not in the future")
    import governance as gv
    filled, total = gv.onboard_completeness()
    if total and filled < total:
        out.append(f"enterprise onboarding is {filled}/{total} answered (./aidlc onboard --interactive)")
    return list(dict.fromkeys(out))


def check_clickdummy(pt: str) -> list[str]:
    src = INC / "clickdummy" / "screens.md"
    if not src.exists():
        return ["inception/clickdummy/screens.md is missing (run ./aidlc inception)"]
    out = []
    if "<fill" in _read(src):
        out.append("screens.md still has <fill: …> placeholders")
    screens = parse_screens()
    if len(screens) < 2:
        out.append("screens.md needs at least 2 screens ('## Screen: <name>')")
    names = {s["name"].lower() for s in screens}
    for s in screens:
        if not s["elements"]:
            out.append(f"screen '{s['name']}' has no fields, lists, buttons or links")
        for e in s["elements"]:
            if e["kind"] in {"button", "link"} and e["target"].lower() not in names:
                out.append(f"screen '{s['name']}': '{e['label']}' goes to unknown screen '{e['target']}'")
    page = CLICK / "index.html"
    digest = hashlib.sha256(src.read_bytes()).hexdigest()[:16]
    if not page.exists():
        out.append("clickdummy not built (./aidlc inception clickdummy)")
    elif f'content="{digest}"' not in page.read_text():
        out.append("clickdummy is older than screens.md (./aidlc inception clickdummy)")
    fb = load_feedback()
    missing = [r for r in feedback_roles() if not any(f["role"] == r for f in fb)]
    if missing:
        out.append(f"no feedback yet from: {', '.join(missing)} (share index.html, then ./aidlc inception feedback import --file <file>)")
    return out


def _check_feedback_section(path: Path) -> list[str]:
    fb = {f["id"] for f in load_feedback()}
    refs = _fb_refs(_section(_read(path), "feedback"))
    bad = sorted(refs - fb)
    out = [f"{path.relative_to(ROOT).as_posix()}: unknown feedback ids {', '.join(bad)}"] if bad else []
    if fb and not refs & fb:
        out.append(f"{path.relative_to(ROOT).as_posix()}: the Feedback section must reference the clickdummy feedback (FB-…) it acted on")
    return out


def check_problem(pt: str) -> list[str]:
    p = INC / "problem.md"
    out = _check_sections(p, "problem.md", pt)
    if not p.exists():
        return out
    t = _read(p)
    if len(re.findall(r"^\s*\d+\.\s*Why\s*:\s*\S", _section(t, "five whys"), re.M | re.I)) < 5:
        out.append("problem.md: Five Whys needs five answered 'Why:' lines")
    if not _kv(t, "root need"):
        out.append("problem.md: state the 'Root need:'")
    if not re.search(r"\|\s*test\s*:\s*\S", _section(t, "assumptions to test"), re.I):
        out.append("problem.md: each assumption needs '| test: <how we find out>'")
    return out + _check_feedback_section(p)


def check_market(pt: str) -> list[str]:
    p = INC / "market.md"
    out = _check_sections(p, "market.md", pt)
    if not p.exists():
        return out
    t = _read(p)
    sources = {m.group(1): m.group(2) for m in re.finditer(r"^\s*\[(\d+)\]\s*(\S+)", _section(t, "sources"), re.M)}
    for n, url in sources.items():
        if not urlparse(url).scheme.startswith("http") or not urlparse(url).netloc:
            out.append(f"market.md: source [{n}] is not a URL")
    claims = re.findall(r"^\s*-\s*Claim\s*:\s*(.+)$", t, re.M | re.I)
    if not claims:
        out.append("market.md: no '- Claim:' lines")
    for c in claims:
        refs = re.findall(r"\[(\d+)\]", c)
        short = c[:60]
        if not refs:
            out.append(f"market.md: claim without a source: '{short}'")
            continue
        missing = [r for r in refs if r not in sources]
        if missing:
            out.append(f"market.md: claim cites missing source(s) {', '.join(missing)}: '{short}'")
        if re.search(r"\(decision\)", c, re.I):
            domains = {urlparse(sources[r]).netloc.lower().removeprefix("www.") for r in refs if r in sources}
            if len(domains) < 2:
                out.append(f"market.md: decision claim needs two independent sources (different sites): '{short}'")
    for h in _required("market.md", pt):
        if h.lower() != "sources" and h.lower() in _sections(t) and not re.search(r"Claim\s*:", _sections(t)[h.lower()], re.I):
            out.append(f"market.md: section '{h}' has no sourced claim")
    return out


def _journeys() -> list[dict]:
    t = _read(INC / "journeys.md")
    out = []
    for m in re.finditer(r"^###\s+Journey:\s*(.+?)\s*$(.*?)(?=^###\s|^##\s|\Z)", t, re.M | re.S):
        body = m.group(2)
        cur = re.search(r"Current\s*:\s*\n((?:\s*-.*\n?)*)", body, re.I)
        fut = re.search(r"Future\s*:\s*\n((?:\s*-.*\n?)*)", body, re.I)
        steps = [s.strip(" -") for s in (fut.group(1).splitlines() if fut else []) if s.strip()]
        out.append({"name": m.group(1), "current": [s.strip(" -") for s in (cur.group(1).splitlines() if cur else []) if s.strip()],
                    "future": steps})
    return out


def check_journeys(pt: str) -> list[str]:
    p = INC / "journeys.md"
    out = _check_sections(p, "journeys.md", pt)
    if not p.exists():
        return out
    js = _journeys()
    if not js:
        out.append("journeys.md: no '### Journey: <name>' blocks")
    for j in js:
        if "<fill" in j["name"]:
            out.append("journeys.md: name the journey")
        if not j["current"]:
            out.append(f"journey '{j['name']}': no 'Current:' steps")
        if not j["future"]:
            out.append(f"journey '{j['name']}': no 'Future:' steps")
        for s in j["future"]:
            if not re.search(r"→\s*F-\d+|->\s*F-\d+", s):
                out.append(f"journey '{j['name']}': step '{s[:50]}' does not name a feature (→ F-n)")
    return out + _check_feedback_section(p)


def check_prd(pt: str) -> list[str]:
    p = INC / "prd.md"
    out = _check_sections(p, "prd.md", pt)
    if not p.exists():
        return out
    feats = _features()
    if not feats:
        out.append("prd.md: no features in the table (Id | Feature | Priority | Journey)")
    for fid, f in feats.items():
        if f["priority"] not in MOSCOW:
            out.append(f"prd.md: {fid} priority must be Must, Should, Could or Won't")
        if "<fill" in f["name"] or not f["name"]:
            out.append(f"prd.md: {fid} has no name")
    if feats and not any(f["priority"] == "must" for f in feats.values()):
        out.append("prd.md: no Must feature, so there is no MVP")
    used = {r for j in _journeys() for s in j["future"] for r in re.findall(r"F-\d+", s)}
    for r in sorted(used - set(feats)):
        out.append(f"prd.md: {r} is used in journeys.md but not defined")
    for fid in sorted(fid for fid, f in feats.items() if f["priority"] in {"must", "should"} and fid not in used):
        out.append(f"prd.md: {fid} ({feats[fid]['priority']}) is not on any journey; every feature must serve a journey step")
    out += _check_feedback_section(p)
    fb = {f["id"] for f in load_feedback()}
    addressed = set()
    for name in ("problem.md", "journeys.md", "prd.md"):
        addressed |= _fb_refs(_read(INC / name))
    left = sorted(fb - addressed)
    if left:
        out.append(f"feedback not addressed anywhere in problem/journeys/prd: {', '.join(left)}")
    return out


def check_tech(pt: str) -> list[str]:
    p = INC / "tech-research.md"
    if not p.exists():
        return ["inception/tech-research.md is missing (run ./aidlc inception)"]
    rows = _table(_read(p))
    out = [] if rows else ["tech-research.md: no rows"]
    for r in rows:
        r = r + [""] * (6 - len(r))
        need, opt, dec, lic, last, notes = r[:6]
        if "<fill" in " ".join(r):
            out.append(f"tech-research.md: row '{need[:40]}' is not filled in")
            continue
        if dec.lower() not in {"reuse", "fork", "build"}:
            out.append(f"tech-research.md: '{need}' decision must be reuse, fork or build")
        if dec.lower() in {"reuse", "fork"}:
            if not lic or lic.lower() in {"unknown", "?", "none"}:
                out.append(f"tech-research.md: '{opt}' has no known licence")
            elif COPYLEFT.search(lic) and "licence approved" not in notes.lower() and "license approved" not in notes.lower():
                out.append(f"tech-research.md: '{opt}' is {lic}; add 'licence approved' in Notes after legal review, or pick another")
            d = _date(last)
            if not d:
                out.append(f"tech-research.md: '{opt}' needs a last activity date (YYYY-MM-DD)")
            elif (date.today() - d).days > 365:
                out.append(f"tech-research.md: '{opt}' looks unmaintained (last activity {d})")
    if _features() and not any(r[2].lower() in {"reuse", "fork"} for r in rows if len(r) > 2):
        out.append("tech-research.md: nothing is reused; check open-source options before building everything")
    return out


def check_design(pt: str) -> list[str]:
    d = INC / "design"
    out = []
    for rel in TEMPLATE_FOR["design"][:-1]:
        out += _check_sections(INC / rel, rel, pt)
    adrs = sorted(d.glob("adr-*.md")) if d.exists() else []
    if not adrs:
        out.append("inception/design: no ADR (adr-0001.md …)")
    for a in adrs:
        out += _check_sections(a, "design/adr-0001.md", pt)
    if out and not d.exists():
        return out
    c = _constraints()
    cost = _num(_read(d / "cost.md"), "monthly cost")
    if cost is None:
        out.append("cost.md: 'Monthly cost (USD):' must be a number")
    elif c["budget"] is not None and cost > c["budget"]:
        out.append(f"refused: the design costs ${cost:,.0f}/month, the budget is ${c['budget']:,.0f}")
    containers = _section(_read(d / "c4.md"), "containers").lower()
    for v in c["forbidden"]:
        if re.search(rf"\b{re.escape(v)}\b", containers):
            out.append(f"refused: the design uses '{v}', which constraints.md forbids")
    if c["clouds"]:
        for cl in CLOUDS:
            if re.search(rf"\b{re.escape(cl)}\b", containers) and cl not in c["clouds"]:
                out.append(f"refused: the design uses {cl}; allowed clouds are {', '.join(c['clouds'])}")
    out += check_legal()
    tm = _section(_read(d / "threat-model.md"), "compliance controls").lower()
    for item in c["compliance"]:
        if item.lower() not in tm:
            out.append(f"refused: compliance '{item}' from constraints.md has no control in threat-model.md")
    return list(dict.fromkeys(out))


def check_legal() -> list[str]:
    """design/legal.md: every checklist item decided ([x] or [n/a] with text); the packs for every target country present."""
    import inception_lib as il
    p = INC / "design" / "legal.md"
    if not p.exists():
        return ["inception/design/legal.md is missing (legal and policy surface: run ./aidlc inception)"]
    t = _read(p)
    out = []
    items = re.findall(r"^\s*-\s*\[( |x|X|n/a|N/A)\]\s*([A-Z]{2}-\d+)\s*(.*)$", t, re.M)
    have = {i[1] for i in items}
    for mark, iid, text in items:
        if mark == " ":
            out.append(f"legal.md: {iid} is not decided (mark it [x] with the decision, or [n/a] with why)")
        elif "<fill" in text or not text.split(":", 1)[-1].strip():
            out.append(f"legal.md: {iid} has no decision written down")
    need = set(re.findall(r"\b(LG-\d+)\b", (il.TPL / "design" / "legal.md").read_text(encoding="utf-8")))
    for cc in il.target_countries():
        pack = il.TPL / "legal" / f"{cc}.md"
        if pack.exists():
            need |= set(re.findall(rf"\b({cc}-\d+)\b", pack.read_text(encoding="utf-8")))
    out += [f"legal.md: item {i} is missing (from the template or a target-country pack)" for i in sorted(need - have)]
    return out


def parse_delivery() -> dict:
    t = _read(INC / "delivery.md")
    epics, stories = [], []
    for em in re.finditer(r"^##\s+Epic:\s*(.+?)\s*$(.*?)(?=^##\s|\Z)", t, re.M | re.S):
        epics.append(em.group(1))
        for sm in re.finditer(r"^###\s+Story:\s*(.+?)\s*$(.*?)(?=^###\s|\Z)", em.group(2), re.M | re.S):
            body = sm.group(2)
            kv = lambda k: _kv(body, k)  # noqa: E731
            crit = []
            for km in re.finditer(r"^\s*(Happy|Failure)\s*:\s*(.+?)\s*\n\s*Verify\s*:\s*(.+?)\s*$", body, re.M | re.I):
                crit.append({"kind": "happy" if km.group(1).lower() == "happy" else "failure", "ears": km.group(2), "verify": km.group(3)})
            plan_body = {k: [x.strip() for x in re.split(r"\s*;\s*", kv(key)) if x.strip()] for k, key in
                         (("scope_in", "scope"), ("non_goals", "non-goals"), ("approach", "approach"), ("test_plan", "tests"),
                          ("risks", "risks"), ("steps", "steps"), ("dependencies", "depends"))}
            plan_body["rollback"] = kv("rollback")
            stories.append({"epic": em.group(1), "title": sm.group(1), "feature": kv("feature"), "size": kv("size"), "risk": kv("risk"),
                            "milestone": kv("milestone"), "touches": _list(kv("touches")), "criteria": crit,
                            "body": {k: v for k, v in plan_body.items() if v},
                            "raw": body, "key": hashlib.sha256(f"{em.group(1)}/{sm.group(1)}".encode()).hexdigest()[:10]})
    ms = {}
    for m in re.finditer(r"^\s*-\s*(M\d+)\s*:\s*(.+?)\s*\|\s*(\S+)", _section(t, "milestones"), re.M):
        ms[m.group(1)] = {"name": m.group(2), "date": _date(m.group(3))}
    return {"epics": epics, "stories": stories, "milestones": ms, "text": t}


def check_delivery(pt: str) -> list[str]:
    p = INC / "delivery.md"
    if not p.exists():
        return ["inception/delivery.md is missing (run ./aidlc inception)"]
    dp = parse_delivery()
    out = []
    for h in ("Milestones", "Critical path", "Risks"):
        if not _filled(_section(dp["text"], h)):
            out.append(f"delivery.md: section '{h}' is not filled in")
    if not dp["stories"]:
        out.append("delivery.md: no stories ('## Epic:' then '### Story:')")
    feats = _features()
    c = _constraints()
    total = 0
    for s in dp["stories"]:
        tag = f"story '{s['title'][:40]}'"
        if "<fill" in s["raw"] or "<fill" in s["title"] or "<fill" in s["epic"]:
            out.append(f"delivery.md: {tag} is not filled in")
            continue
        if s["feature"] not in feats:
            out.append(f"delivery.md: {tag} names feature '{s['feature']}', not in prd.md")
        if str(s["risk"]).upper() in {"M", "L", "R"}:          # v4: plan depth is written here, not discovered at build time
            for key, label in (("scope_in", "Scope"), ("approach", "Approach")):
                if not s["body"].get(key):
                    out.append(f"delivery.md: {tag} (risk {s['risk']}) needs a '{label}:' line (';'-separated items)")
        try:
            size = int(s["size"])
            total += size
            if not 1 <= size <= 3:
                out.append(f"delivery.md: {tag} size {size}: split it (tasks are 1–3 mandates)")
        except ValueError:
            out.append(f"delivery.md: {tag} size must be 1–3")
        if s["risk"].upper() not in RISKS:
            out.append(f"delivery.md: {tag} risk must be one of {', '.join(sorted(RISKS))}")
        if s["milestone"] not in dp["milestones"]:
            out.append(f"delivery.md: {tag} milestone '{s['milestone']}' is not in Milestones")
        if not s["touches"]:
            out.append(f"delivery.md: {tag} needs 'Touches:'")
        if not any(x["kind"] == "happy" for x in s["criteria"]) or not any(x["kind"] == "failure" for x in s["criteria"]):
            out.append(f"delivery.md: {tag} needs a Happy and a Failure criterion, each followed by 'Verify:'")
    for fid, f in feats.items():
        if f["priority"] == "must" and not any(s["feature"] == fid for s in dp["stories"]):
            out.append(f"delivery.md: Must feature {fid} has no story")
    for mid, m in dp["milestones"].items():
        if not m["date"]:
            out.append(f"delivery.md: milestone {mid} needs a date")
        elif c["deadline"] and m["date"] > c["deadline"]:
            out.append(f"refused: milestone {mid} ({m['date']}) is after the deadline {c['deadline']}")
    if c["team"] and c["deadline"]:
        weeks = max(0.0, (c["deadline"] - date.today()).days / 7)
        cap = c["team"] * c["capacity"] * weeks
        if total > cap:
            out.append(f"refused: the plan needs {total} mandates; the team can do about {cap:.0f} before the deadline "
                       f"({c['team']:.0f} people × {c['capacity']:.0f}/week × {weeks:.1f} weeks)")
    return out


def check_gate(pt: str, st: dict | None = None) -> list[str]:
    st = st or load_state()
    dp = parse_delivery()
    out = [f"story '{s['title'][:40]}' has no task yet (./aidlc inception tasks)" for s in dp["stories"] if s["key"] not in st["tasks"]]
    if out:
        return out
    p = subprocess.run([sys.executable, str(AIDLC / "cli" / "aidlc.py"), "plan", "--validate"], cwd=ROOT, capture_output=True, text=True)
    if p.returncode:
        out += [ln.strip(" ❌") for ln in p.stdout.splitlines() if "❌" in ln] or ["plan --validate failed"]
    return out


CHECKS = {"intake": check_intake, "constraints": check_constraints, "clickdummy": check_clickdummy, "problem": check_problem,
          "market": check_market, "journeys": check_journeys, "prd": check_prd, "tech-research": check_tech,
          "design": check_design, "delivery": check_delivery, "gate": check_gate}



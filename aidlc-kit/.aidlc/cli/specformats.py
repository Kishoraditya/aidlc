"""specformats.py: one detector and parser per spec-driven kit (Spec Kit, Kiro, OpenSpec, BMAD, Taskmaster, GSD,
generic plan JSON). Each parser returns normalised task dicts (see spec_common.PLAN_SCHEMA)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from core import read_json
from spec_common import (FAIL_RX, MAX_STEPS, RISKS, TYPES, _best, _clean, _crit, _dedupe, _item, _lines,
                         _max_risk, _md_sections, _read, _rel, _risk_from_priority, _sec, clean_path,
                         find_command, paths_in)  # noqa: F401

# =================================================================================================== Spec Kit
def detect_speckit(root: Path) -> list[Path]:
    d = Path(root) / "specs"
    return sorted(p for p in d.iterdir() if p.is_dir() and ((p / "spec.md").exists() or (p / "tasks.md").exists())) \
        if d.is_dir() else []


TASK_LINE = re.compile(r"^\s*[-*]\s*\[([ xX])\]\s*(T\d{2,4})\b\s*((?:\[[^\]]+\]\s*)*)(.+)$")


def parse_speckit(path: Path) -> list[dict]:
    """One feature folder of GitHub Spec Kit → one item per tasks.md phase (or per user story without tasks.md)."""
    d = path if path.is_dir() else path.parent
    spec, plan, tasks_md = _read(d / "spec.md"), _read(d / "plan.md"), _read(d / "tasks.md")
    feature = d.name
    ftitle = _clean(re.search(r"^#\s+(?:Feature Specification:\s*)?(.+)$", spec, re.M).group(1)) if re.search(r"^#\s+", spec, re.M) else feature

    # user stories with their scenarios
    stories: dict[str, dict] = {}
    for m in re.finditer(r"^###[ \t]+User Story[ \t]+(\d+)[ \t]*[-–—:][ \t]*([^\n]+?)(?:[ \t]*\(Priority:[ \t]*(P\d)\))?[ \t]*$\n(.*?)(?=^##+[ \t]|\Z)", spec, re.M | re.S):
        num, title, prio, body = m.group(1), _clean(m.group(2)), m.group(3) or "", m.group(4)
        narrative = next((_clean(x) for x in body.split("\n\n") if x.strip() and not x.strip().startswith(("**", "1.", "-"))), "")
        scen_block = body.split("**Acceptance Scenarios**", 1)[-1] if "**Acceptance Scenarios**" in body else ""
        scen = [ln for ln in re.findall(r"^\s*\d+\.\s+(.+)$", scen_block, re.M)]
        indep = re.search(r"\*\*Independent Test\*\*:?\s*(.+)", body)
        stories[num] = {"title": title, "prio": prio, "goal": narrative, "scenarios": scen,
                        "indep": _clean(indep.group(1)) if indep else ""}
    secs = _md_sections(spec, 2)
    sub = _md_sections(_sec(secs, "requirements"), 3)
    frs = [_clean(x) for x in re.findall(r"^\s*[-*]\s*(\*\*FR-\d+\*\*:?.+)$", _sec(sub, "functional") or spec, re.M)]
    edge = _lines(_sec(_md_sections(_sec(secs, "user scenarios"), 3), "edge cases"), 6)
    non_goals = _lines(_sec(secs, "out of scope", "non-goals", "non goals"), 6)
    psecs = _md_sections(plan, 2)
    approach = _lines(_sec(psecs, "summary"), 3)
    tech = _sec(psecs, "technical context")
    nfr = []
    for k, v in re.findall(r"^\s*\*\*([^*]+)\*\*:\s*(.+)$", tech, re.M):
        if re.search(r"NEEDS CLARIFICATION|^N/A$", v, re.I):
            continue
        (nfr if re.search(r"(?i)perf|constraint|scale", k) else approach).append(f"{_clean(k)}: {_clean(v)}")

    items: list[dict] = []
    if not tasks_md.strip():
        for num, st in stories.items():
            crit = [_crit(s) for s in st["scenarios"]]
            items.append(_item(f"speckit:{feature}:US{num}", st["title"], f"speckit:{_rel(d / 'spec.md')}#US{num}",
                               goal=st["goal"], story=f"US{num}", scope_in=frs, non_goals=non_goals, approach=approach,
                               risks=edge, nfr=nfr, criteria=crit, risk=_risk_from_priority(st["prio"])))
        return items

    # phases of tasks.md
    phases = []
    for m in re.finditer(r"^##[ \t]+Phase[ \t]+(\w+)[ \t]*[:.-]?[ \t]*([^\n]*?)[ \t]*$\n(.*?)(?=^##[ \t]|\Z)", tasks_md, re.M | re.S):
        phases.append((m.group(1), _clean(m.group(2)), m.group(3)))
    groups = []
    for num, ptitle, body in phases:
        us = re.search(r"User Story\s+(\d+)", ptitle, re.I)
        lines, tests, all_p, done_all, tids, touches = [], [], True, True, [], []
        in_tests = False
        for ln in body.splitlines():
            if re.match(r"^###\s+", ln):
                in_tests = bool(re.search(r"(?i)\btests?\b", ln))
                continue
            m = TASK_LINE.match(ln)
            if not m:
                continue
            done, tid, tags, desc = m.group(1).lower() == "x", m.group(2), m.group(3), _clean(m.group(4))
            labels = re.findall(r"\[([^\]]+)\]", tags)
            if not us:
                lab = next((x for x in labels if re.fullmatch(r"US\d+", x)), None)
                us = re.match(r"US(\d+)", lab) if lab else None
            done_all &= done
            all_p &= "P" in labels
            tids.append(tid)
            lines.append(f"{tid} {desc}")
            touches += paths_in(desc)
            if in_tests:
                tests.append(f"{tid} {desc}")
        if not tids or done_all:
            continue
        goal = re.search(r"\*\*(?:Goal|Purpose)\*\*:?\s*(.+)", body)
        indep = re.search(r"\*\*Independent Test\*\*:?\s*(.+)", body)
        groups.append({"phase": num, "title": ptitle, "us": us.group(1) if us else None, "steps": lines, "tests": tests,
                       "parallel": all_p, "tids": tids, "touches": touches, "goal": _clean(goal.group(1)) if goal else "",
                       "indep": _clean(indep.group(1)) if indep else ""})

    story_groups = [g for g in groups if g["us"]]
    fr_for: dict[int, list[str]] = {}
    for fr in frs:
        i = _best(fr, [g["title"] + " " + " ".join(g["steps"]) for g in story_groups])
        fr_for.setdefault(i if i >= 0 else 0, []).append(fr)
    edge_for: dict[int, list[str]] = {}
    for e in edge:
        i = _best(e, [g["title"] + " " + " ".join(stories.get(g["us"], {}).get("scenarios", [])) for g in story_groups])
        edge_for.setdefault(i if i >= 0 else 0, []).append(e)

    prev_keys, prev_base = [], []
    for g in groups:
        st = stories.get(g["us"] or "", {})
        label = f"US{g['us']}" if g["us"] else f"phase-{g['phase']}"
        key = f"speckit:{feature}:{label}"
        title = st.get("title") or re.sub(r"\s*\((?:Priority|P\d)[^)]*\)|\s*🎯.*$", "", g["title"]) or f"Phase {g['phase']}"
        if not g["us"]:
            title = f"{ftitle}: {title}"
        crit, scope, risks = [], [], []
        if g["us"]:
            si = story_groups.index(g)
            scope = fr_for.get(si, [])
            risks = edge_for.get(si, [])
            crit = [_crit(s) for s in st.get("scenarios", [])]
            if len(crit) < 2:
                crit += [_crit(fr) for fr in scope]
            cmd = find_command(g["indep"] or st.get("indep", ""))
            if cmd:
                for c in crit:
                    if not c["verify"] and c["kind"] == "happy":
                        c["verify"] = cmd
                        break
        else:
            scope = [re.sub(r"^T\d+\s+", "", s) for s in g["steps"]]
        deps = list(prev_base) if g["us"] else list(prev_keys)
        rng = g["tids"][0] + (f"..{g['tids'][-1]}" if len(g["tids"]) > 1 else "")
        items.append(_item(key, title, f"speckit:{_rel(d / 'tasks.md')}#{rng}", goal=st.get("goal") or g["goal"],
                           story=label if g["us"] else "", scope_in=scope, non_goals=non_goals if g["us"] else [],
                           approach=approach, steps=g["steps"], test_plan=g["tests"], risks=risks, nfr=nfr,
                           touches=g["touches"], parallel_safe=g["parallel"], blocked_by_keys=deps, criteria=crit,
                           risk=_risk_from_priority(st.get("prio", ""))))
        prev_keys.append(key)
        if not g["us"]:
            prev_base.append(key)
    return items


# =================================================================================================== Kiro
def detect_kiro(root: Path) -> list[Path]:
    d = Path(root) / ".kiro" / "specs"
    return sorted(p for p in d.iterdir() if p.is_dir() and ((p / "tasks.md").exists() or (p / "requirements.md").exists())) \
        if d.is_dir() else []


KIRO_TASK = re.compile(r"^(\s*)[-*]\s*\[([ xX~-])\]\*?\s*(\d+(?:\.\d+)*)\.?\s+(.+)$")


def parse_kiro(path: Path) -> list[dict]:
    """One Kiro spec folder → one item per top-level task, criteria from the requirements its sub-tasks name."""
    d = path if path.is_dir() else path.parent
    req, design, tasks_md = _read(d / "requirements.md"), _read(d / "design.md"), _read(d / "tasks.md")
    reqs: dict[str, dict] = {}
    for m in re.finditer(r"^###[ \t]+Requirement[ \t]+(\d+)[ \t]*:?[ \t]*([^\n]*?)[ \t]*$\n(.*?)(?=^###?[ \t]+Requirement|^##[ \t]|\Z)", req, re.M | re.S):
        body = m.group(3)
        story = re.search(r"\*\*User Story:?\*\*:?\s*(.+)", body)
        ac_block = re.split(r"(?im)^####\s+Acceptance Criteria\s*$", body)
        acs = re.findall(r"^\s*\d+\.\s+(.+)$", ac_block[1] if len(ac_block) > 1 else body, re.M)
        reqs[m.group(1)] = {"title": _clean(m.group(2)), "story": _clean(story.group(1)) if story else "", "acs": acs}
    intro = _lines(_sec(_md_sections(req, 2), "introduction"), 2)
    ds = _md_sections(design, 2)
    approach = _lines(_sec(ds, "overview"), 3) + _lines(_sec(ds, "architecture"), 3) + _lines(_sec(ds, "components"), 2)
    risks = _lines(_sec(ds, "error handling"), 5)
    tests = _lines(_sec(ds, "testing strategy", "testing"), 5)
    non_goals = _lines(_sec(_md_sections(req, 2), "out of scope", "non-goals") or _sec(ds, "non-goals", "out of scope"), 5)

    tops: list[dict] = []
    cur = None
    for ln in tasks_md.splitlines():
        m = KIRO_TASK.match(ln)
        if m:
            num, done, text = m.group(3), m.group(2).lower() == "x", _clean(m.group(4))
            if "." not in num:
                cur = {"num": num, "title": text, "done": done, "steps": [], "refs": [], "details": [], "subs": 0, "open": 0}
                tops.append(cur)
            elif cur is not None:
                cur["steps"].append(f"{num} {text}")
                cur["subs"] += 1
                cur["open"] += 0 if done else 1
            continue
        if cur is None:
            continue
        r = re.search(r"_?Requirements?:\s*([\d.,\s]+)_?", ln)
        if r:
            cur["refs"] += [x.strip() for x in r.group(1).split(",") if x.strip().strip(".")]
            continue
        b = re.match(r"^\s+[-*]\s+(?!\[)(.+)$", ln)
        if b:
            text = _clean(b.group(1))
            if cur["subs"]:
                cur["steps"][-1] += f": {text}" if ": " not in cur["steps"][-1] else f"; {text}"
            else:
                cur["details"].append(text)
    items, prev = [], None
    for t in tops:
        if t["done"] or (t["subs"] and not t["open"]):
            continue
        crit, goals = [], []
        for ref in _dedupe(t["refs"]):
            rn, _, cn = ref.strip(".").partition(".")
            r = reqs.get(rn)
            if not r:
                continue
            goals.append(r["story"])
            acs = [r["acs"][int(cn) - 1]] if cn.isdigit() and 0 < int(cn) <= len(r["acs"]) else r["acs"]
            crit += [_crit(a) for a in acs]
        steps = t["steps"] or t["details"]
        scope = [t["title"]] + (t["details"] if t["steps"] else [])
        touches = [p for s in steps + scope for p in paths_in(s)]
        key = f"kiro:{d.name}:{t['num']}"
        items.append(_item(key, t["title"], f"kiro:{_rel(d / 'tasks.md')}#{t['num']}",
                           goal=next((g for g in goals if g), intro[0] if intro else ""), scope_in=scope, non_goals=non_goals,
                           approach=approach, steps=steps, test_plan=tests, risks=risks, touches=touches, criteria=crit,
                           blocked_by_keys=[prev] if prev else []))
        prev = key
    return items


# =================================================================================================== OpenSpec
def detect_openspec(root: Path) -> list[Path]:
    d = Path(root) / "openspec" / "changes"
    return sorted(p for p in d.iterdir() if p.is_dir() and p.name != "archive" and
                  ((p / "proposal.md").exists() or (p / "tasks.md").exists())) if d.is_dir() else []


def parse_openspec(path: Path) -> list[dict]:
    """One OpenSpec change folder → one item (or one per task group when the change has more than 9 items)."""
    d = path if path.is_dir() else path.parent
    prop, design, tasks_md = _read(d / "proposal.md"), _read(d / "design.md"), _read(d / "tasks.md")
    ps, ds = _md_sections(prop, 2), _md_sections(design, 2)
    title = re.search(r"^#\s+(?:Change:\s*)?(.+)$", prop, re.M)
    ctitle = _clean(title.group(1)) if title else d.name.replace("-", " ")
    goal = " ".join(_lines(_sec(ps, "why"), 2))
    changes = _lines(_sec(ps, "what changes"), 10)
    impact = _sec(ps, "impact")
    touches = [p for ln in impact.splitlines() for p in paths_in(ln)]
    approach = _lines(_sec(ds, "decisions"), 5) or _lines(_sec(ds, "context"), 3)
    risks = _lines(_sec(ds, "risks"), 5)
    gng = _md_sections(_sec(ds, "goals"), 3)
    non_goals = _lines(_sec(gng, "non-goals") or _sec(ds, "non-goals") or _sec(ps, "non-goals", "out of scope"), 5)
    mig = " ".join(_lines(_sec(ds, "migration"), 4))
    rollback = mig if re.search(r"(?i)rollback|revert|roll back", mig) else ""

    reqs, crit_all = [], []
    for sf in sorted((d / "specs").rglob("spec.md")) if (d / "specs").is_dir() else []:
        txt = _read(sf)
        op = "ADDED"
        for blk in re.split(r"(?m)^(?=##\s|###\s+Requirement:)", txt):
            h = re.match(r"##\s+(ADDED|MODIFIED|REMOVED|RENAMED)\s+Requirements", blk)
            if h:
                op = h.group(1)
                continue
            m = re.match(r"###\s+Requirement:\s*([^\n]+)\n?(.*)", blk, re.S)
            if not m:
                continue
            name, body = _clean(m.group(1)), m.group(2)
            stmt = _clean(" ".join(ln for ln in body.split("####")[0].splitlines() if ln.strip()))
            prefix = {"ADDED": "", "MODIFIED": "Modify: ", "REMOVED": "Remove: ", "RENAMED": "Rename: "}[op]
            reqs.append(f"{prefix}{name}: {stmt}" if stmt else f"{prefix}{name}")
            for sc in re.finditer(r"^####[ \t]+Scenario:[ \t]*([^\n]+?)[ \t]*$\n(.*?)(?=^####|\Z)", body, re.M | re.S):
                when, then = [], []
                for b in re.findall(r"^\s*[-*]\s+(.+)$", sc.group(2), re.M):
                    b = _clean(b)
                    km = re.match(r"(?i)^(WHEN|GIVEN|THEN|AND)\s+(.+)$", b)
                    if not km:
                        continue
                    kw, rest = km.group(1).upper(), km.group(2)
                    (when if kw in {"WHEN", "GIVEN"} else then if kw == "THEN" else (then or when)).append(rest)
                if when and then:
                    c = _crit(f"WHEN {' and '.join(when)}, THEN {' and '.join(then)}")
                    if FAIL_RX.search(sc.group(1)):
                        c["kind"] = "failure"
                    c["verify"] = c["verify"] or find_command(sc.group(2))
                    crit_all.append((name + " " + sc.group(1), c))
    groups = []
    for m in re.finditer(r"^##[ \t]+(\d+)\.?[ \t]*([^\n]+?)[ \t]*$\n(.*?)(?=^##[ \t]|\Z)", tasks_md, re.M | re.S):
        its = [(n, _clean(t)) for done, n, t in re.findall(r"^\s*[-*]\s*\[([ xX])\]\s*(\d+(?:\.\d+)*)\.?\s+(.+)$", m.group(3), re.M)
               if done == " "]
        if its:
            groups.append({"num": m.group(1), "title": _clean(m.group(2)), "items": [f"{n} {t}" for n, t in its]})
    if not groups and not reqs:
        return []
    total = sum(len(g["items"]) for g in groups)
    src = f"openspec:{_rel(d / 'tasks.md')}"
    if total <= MAX_STEPS:
        steps = [s for g in groups for s in g["items"]]
        tests = [s for g in groups if re.search(r"(?i)test", g["title"]) for s in g["items"]]
        return [_item(f"openspec:{d.name}", ctitle, src, goal=goal, scope_in=changes + reqs, non_goals=non_goals,
                      approach=approach, steps=steps, test_plan=tests, risks=risks, rollback=rollback,
                      touches=touches + [p for s in steps for p in paths_in(s)], criteria=[c for _, c in crit_all])]
    items, prev = [], None
    texts = [g["title"] + " " + " ".join(g["items"]) for g in groups]
    crit_for: dict[int, list[dict]] = {}
    for name, c in crit_all:
        i = _best(name + " " + c["ears"], texts)
        crit_for.setdefault(i if i >= 0 else 0, []).append(c)
    req_for: dict[int, list[str]] = {}
    for r in reqs:
        i = _best(r, texts)
        req_for.setdefault(i if i >= 0 else 0, []).append(r)
    for i, g in enumerate(groups):
        key = f"openspec:{d.name}:{g['num']}"
        own = [p for s in g["items"] for p in paths_in(s)]
        items.append(_item(key, f"{ctitle}: {g['title']}", f"{src}#{g['num']}", goal=goal,
                           scope_in=[g["title"]] + req_for.get(i, []), non_goals=non_goals, approach=approach, steps=g["items"],
                           test_plan=g["items"] if re.search(r"(?i)test", g["title"]) else [], risks=risks, rollback=rollback,
                           touches=own or touches, criteria=crit_for.get(i, []), blocked_by_keys=[prev] if prev else []))
        prev = key
    return items


# =================================================================================================== BMAD
def detect_bmad(root: Path) -> list[Path]:
    r = Path(root)
    found = list((r / "docs" / "stories").glob("*.md")) if (r / "docs" / "stories").is_dir() else []
    if (r / "_bmad-output").is_dir():
        found += [p for p in (r / "_bmad-output").rglob("*.md") if "stories" in p.parts]
    return sorted(set(found))


def _story_num(title: str, name: str) -> str:
    m = re.search(r"(?i)story\s+(\d+(?:\.\d+)?)", title) or re.match(r"(\d+(?:[.-]\d+)?)", name)
    return m.group(1).replace("-", ".") if m else re.sub(r"\W+", "-", Path(name).stem)


def parse_bmad(path: Path) -> list[dict]:
    """One BMAD story file → one item. Done stories are skipped."""
    text = _read(path)
    h = re.search(r"^#\s+(.+)$", text, re.M)
    raw_title = _clean(h.group(1)) if h else path.stem
    num = _story_num(raw_title, path.name)
    title = re.sub(r"(?i)^story\s+[\d.]+\s*[:.-]\s*", "", raw_title) or raw_title
    secs = _md_sections(text, 2)
    status = _clean(_sec(secs, "status")).lower()
    if re.match(r"(?:done|complete|completed)\b", status):
        return []
    story = _clean(_sec(secs, "story"))
    acs = [_clean(x) for x in re.findall(r"^\s*\d+[.)]\s+(.+)$", _sec(secs, "acceptance criteria"), re.M)]
    if not acs:
        acs = _lines(_sec(secs, "acceptance criteria"), 10)
    steps, cur = [], None
    for ln in _sec(secs, "tasks").splitlines():
        m = re.match(r"^(\s*)[-*]\s*\[([ xX])\]\s*(.+)$", ln)
        if not m:
            continue
        txt = _clean(m.group(3))
        if not m.group(1):
            cur = re.sub(r"\s*\(AC:?\s*[#\d,\s]+\)", "", txt)
            if m.group(2) == " ":
                steps.append(txt)
        elif m.group(2) == " ":
            steps.append(f"{cur}: {txt}" if cur else txt)
    dev = _sec(secs, "dev notes")
    dsub = _md_sections(dev, 3)
    testing = _lines(_sec(dsub, "testing"), 6)
    approach = _lines(re.split(r"(?m)^###\s+", dev)[0], 6) + [x for k, v in dsub.items() if not k.startswith("testing") for x in _lines(v, 3)]
    touches = [p for s in steps + approach + testing for p in paths_in(s)]
    crit = [_crit(a) for a in acs]
    deps = []
    if re.fullmatch(r"\d+\.\d+", num):
        ep, st = num.split(".")
        if int(st) > 1:
            deps = [f"bmad:{ep}.{int(st) - 1}"]
    return [_item(f"bmad:{num}", title, f"bmad:{_rel(path)}", goal=story, story=f"Story {num}",
                  scope_in=[title] + [a for a in acs if len(a) < 160][:4], approach=approach[:8], steps=steps,
                  test_plan=testing, touches=touches, criteria=crit, blocked_by_keys=deps)]


# =================================================================================================== Taskmaster
def detect_taskmaster(root: Path) -> list[Path]:
    r = Path(root)
    return [p for p in (r / ".taskmaster" / "tasks" / "tasks.json", r / "tasks" / "tasks.json") if p.is_file()]


def _tm_lists(data) -> list[tuple[str, list]]:
    """(tag, tasks) pairs from the legacy {tasks:[…]} or the tagged {"master": {"tasks": […]}} shapes."""
    if isinstance(data, list):
        return [("master", data)]
    if not isinstance(data, dict):
        return []
    if isinstance(data.get("tasks"), list):
        return [("master", data["tasks"])]
    return [(str(tag), v["tasks"]) for tag, v in data.items() if isinstance(v, dict) and isinstance(v.get("tasks"), list)]


def parse_taskmaster(path: Path) -> list[dict]:
    """A Taskmaster tasks.json (every tag) → one item per open task; subtasks become steps."""
    try:
        data = json.loads(_read(path) or "{}")
    except json.JSONDecodeError as e:
        raise ValueError(f"{_rel(path)}: not valid JSON ({e})")
    cx: dict[str, int] = {}
    rep = path.parent.parent / "reports" / "task-complexity-report.json"
    for r in (read_json(rep, {}) or {}).get("complexityAnalysis", []) if rep.exists() else []:
        if isinstance(r, dict) and "taskId" in r:
            cx[str(r["taskId"])] = int(r.get("complexityScore") or 0)
    items = []
    closed = {"done", "cancelled", "canceled", "deferred"}
    for tag, tasks in _tm_lists(data):
        done_ids = {str(t.get("id")) for t in tasks if isinstance(t, dict) and str(t.get("status", "")).lower() in closed}
        for t in tasks:
            if not isinstance(t, dict) or str(t.get("status", "")).lower() in closed:
                continue
            tid = str(t.get("id"))
            steps = []
            for s in t.get("subtasks") or []:
                if isinstance(s, dict) and str(s.get("status", "")).lower() not in closed:
                    head = _clean(s.get("title"))
                    desc = _clean(s.get("description") or s.get("details"))
                    steps.append(f"{head}: {desc}" if desc and desc != head else head)
            details = str(t.get("details") or "")
            approach = _lines(details, 8, sentences=True)
            ts = str(t.get("testStrategy") or "")
            tlines = _lines(ts, 8, sentences=True)
            # a sentence that only says which command to run is the verify, not a behaviour to accept
            crit = [_crit(x) for x in tlines if not ("`" in x and len(re.sub(r"`[^`]*`", " ", x).split()) < 4)]
            cmd = find_command(ts)
            if cmd and crit and not any(c["verify"] for c in crit):
                crit[0]["verify"] = cmd
            score = cx.get(tid, int(t.get("complexity") or 0) if str(t.get("complexity") or "").isdigit() else 0)
            risk = _max_risk(_risk_from_priority(t.get("priority")), "L" if score >= 8 else "M" if score >= 5 else "S")
            deps = [f"taskmaster:{tag}:{x}" for x in (t.get("dependencies") or []) if str(x) not in done_ids]
            text = " ".join([details, ts] + steps)
            items.append(_item(f"taskmaster:{tag}:{tid}", _clean(t.get("title")), f"taskmaster:{_rel(path)}#{tag}/{tid}",
                               goal=_clean(t.get("description")), scope_in=[_clean(t.get("description"))] if t.get("description") else [],
                               approach=approach, steps=steps, test_plan=tlines, touches=paths_in(text), criteria=crit,
                               blocked_by_keys=deps, risk=risk))
    return items


# =================================================================================================== GSD
def detect_gsd(root: Path) -> list[Path]:
    d = Path(root) / ".planning" / "phases"
    return sorted(d.glob("*/*-PLAN.md")) if d.is_dir() else []


def _gsd_key(phase_dir: str, plan_name: str) -> str:
    stem = re.sub(r"(?i)-PLAN(\.md)?$", "", Path(plan_name).name)
    if re.match(r"\d+-\d+", stem):
        return "gsd:" + re.match(r"(\d+-\d+)", stem).group(1)
    ph = re.match(r"(\d+)", phase_dir)
    return f"gsd:{ph.group(1) if ph else phase_dir}-{stem}"


def _tag(body: str, name: str) -> str:
    m = re.search(rf"<{name}\b[^>]*>(.*?)</{name}>", body, re.S | re.I)
    return m.group(1).strip() if m else ""


def parse_gsd(path: Path) -> list[dict]:
    """One GSD PLAN file → one item; each <task> is a step, its <done> a criterion verified by its <verify>."""
    text = _read(path)
    fm: dict = {}
    m = re.match(r"^---\n(.*?)\n---\n?", text, re.S)
    if m:
        try:
            import tiny_yaml
            fm = tiny_yaml.loads(m.group(1)) or {}
        except Exception:
            fm = {}
        text = text[m.end():]
    fm = fm if isinstance(fm, dict) else {}
    key = _gsd_key(path.parent.name, path.name)
    objective = _lines(_tag(text, "objective"), 3)
    steps, touches, crit, tests, checkpoints = [], [], [], [], 0
    for tm in re.finditer(r"<task\b([^>]*)>(.*?)</task>", text, re.S | re.I):
        attrs, body = tm.group(1), tm.group(2)
        name = _clean(re.sub(r"(?i)^task\s+\d+\s*:\s*", "", _tag(body, "name")))
        action = _clean(_tag(body, "action"), 300)
        files = [clean_path(x) for x in re.split(r"[,\n]", _tag(body, "files")) if x.strip()]
        touches += [f for f in files if f]
        if "checkpoint" in attrs:
            checkpoints += 1
            name = f"{name} (checkpoint: a human verifies)"
        steps.append(f"{name}: {action}" if action else name)
        ver, done = _tag(body, "verify"), _tag(body, "done")
        cmd = find_command(ver)
        if ver:
            tests.append(_clean(ver))
        if done:
            crit.append(_crit(done, cmd))
    fmod = fm.get("files_modified") or []
    touches += [clean_path(x) for x in (fmod if isinstance(fmod, list) else [fmod])]
    deps = fm.get("depends_on") or []
    deps = deps if isinstance(deps, list) else [deps]
    title = (objective[0].split(".")[0] if objective else "") or f"Plan {key[4:]}"
    risks = ["Checkpoint tasks need a human before the plan can finish"] if checkpoints else []
    risks += _lines(_tag(text, "risks"), 3)
    return [_item(key, title, f"gsd:{_rel(path)}", goal=" ".join(objective), story=str(fm.get("phase") or ""),
                  scope_in=_lines(_tag(text, "objective"), 3), steps=steps, test_plan=tests + _lines(_tag(text, "verification"), 4),
                  risks=risks, touches=[t for t in touches if t], criteria=crit,
                  blocked_by_keys=[_gsd_key("", str(x)) if not str(x).startswith("gsd:") else str(x) for x in deps],
                  parallel_safe=str(fm.get("autonomous", True)).lower() != "false")]


# =================================================================================================== generic plan
def _validate_plan(data) -> list[dict]:
    tasks = data.get("tasks") if isinstance(data, dict) else data
    if not isinstance(tasks, list):
        raise ValueError("plan JSON must be {\"tasks\": [...]} or a list of tasks (see `./aidlc spec schema`)")
    errs = []
    for i, t in enumerate(tasks):
        if not isinstance(t, dict):
            errs.append(f"tasks[{i}] is not an object")
            continue
        if not isinstance(t.get("title"), str) or len(t["title"].strip()) < 3:
            errs.append(f"tasks[{i}].title is required (≥3 characters)")
        if "type" in t and t["type"] not in TYPES:
            errs.append(f"tasks[{i}].type must be one of {TYPES}")
        if "risk" in t and str(t["risk"]).upper() not in RISKS:
            errs.append(f"tasks[{i}].risk must be one of {RISKS}")
        if "size" in t and (not isinstance(t["size"], int) or not 1 <= t["size"] <= 3):
            errs.append(f"tasks[{i}].size must be 1, 2 or 3 (split bigger work)")
        for k in ("scope_in", "non_goals", "approach", "steps", "test_plan", "risks", "touches", "blocked_by_keys", "nfr"):
            if k in t and not (isinstance(t[k], list) and all(isinstance(x, str) for x in t[k])):
                errs.append(f"tasks[{i}].{k} must be a list of strings")
        for j, c in enumerate(t.get("criteria") or []):
            if not isinstance(c, dict) or not isinstance(c.get("ears"), str):
                errs.append(f"tasks[{i}].criteria[{j}] needs an 'ears' string")
            elif c.get("kind", "happy") not in {"happy", "failure"}:
                errs.append(f"tasks[{i}].criteria[{j}].kind must be happy or failure")
    if errs:
        raise ValueError("plan JSON does not match the schema:\n  " + "\n  ".join(errs[:20]))
    return tasks


def parse_plan(path: Path) -> list[dict]:
    """A generic aidlc plan JSON file (PLAN_SCHEMA) → items, validated deterministically."""
    try:
        data = json.loads(_read(path) or "null")
    except json.JSONDecodeError as e:
        raise ValueError(f"{_rel(path)}: not valid JSON ({e})")
    return parse_plan_data(data, f"plan:{_rel(path)}")


def parse_plan_data(data, source: str = "plan") -> list[dict]:
    """Plan JSON already loaded (a file, or a planner model's answer) → normalised items."""
    items = []
    for i, t in enumerate(_validate_plan(data)):
        kw = {k: t[k] for k in ("type", "size", "goal", "story", "scope_in", "non_goals", "approach", "steps", "test_plan",
                                "risks", "rollback", "nfr", "touches", "parallel_safe", "blocked_by_keys", "criteria") if k in t}
        kw["risk"] = str(t.get("risk") or "S").upper()
        items.append(_item(t.get("key") or "", t["title"], t.get("source") or f"{source}#{i}", **kw))
    return items



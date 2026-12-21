"""kbase.py: research records, blockers (error signatures), the knowledge base and tech debt (split out of governance.py)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid
from pathlib import Path

import analyze as an
import verify as vmod
from core import (AIDLC, LOCAL, ROOT, STATE, TASKS, VERSION, artifact_store, event, git, human_identity, load_config, now, read_json,
                  redact, say, store_evidence, task_dir, write_json)
from aidlc_lib import SHELL, sh  # noqa: E402  (portable shell: bash on Windows, never cmd.exe)


# =============================================================================== research / blockers / knowledge
TIERS = ["official", "project", "verified", "community", "inference"]


def research_new(question: str, task: str | None) -> Path:
    """Create a research record from the template."""
    question = redact(question)
    d = (TASKS / task) if task else (STATE / "research")
    d.mkdir(parents=True, exist_ok=True)
    rid = "R-" + time.strftime("%Y%m%d-%H%M%S")
    p = d / f"research-{rid}.md"
    p.write_text((AIDLC / "templates" / "research-record.md").read_text().replace("R-000", rid).replace("<question>", question)
                 .replace("YYYY-MM-DD", now()[:10]))
    say(f"✅ {p.relative_to(ROOT).as_posix()}")
    return p


def research_check(path: str) -> int:
    """Validate a research record: tiers, versions, dates, confidence, ≥2 independent sources for 'verified' claims."""
    txt = (ROOT / path).read_text()
    rows = [r for r in re.findall(r"^\|\s*S\d+\s*\|(.+)\|$", txt, re.M)]
    problems = []
    tiers = []
    for r in rows:
        cols = [c.strip() for c in r.split("|")]
        if len(cols) < 6:
            problems.append(f"source row has too few columns: {r[:40]}")
            continue
        tier, url, version, accessed, conf = cols[0], cols[1], cols[2], cols[3], cols[4]
        tiers.append(tier)
        if tier not in TIERS:
            problems.append(f"unknown tier '{tier}'")
        if not re.match(r"\d{4}-\d{2}-\d{2}", accessed):
            problems.append(f"missing access date for {url[:40]}")
        if conf not in {"H", "M", "L"}:
            problems.append(f"confidence must be H/M/L for {url[:40]}")
    if not rows:
        problems.append("no sources listed")
    if tiers and all(t in {"community", "inference"} for t in tiers):
        problems.append("only community/inference sources. Find official docs or project conventions first")
    for claim in re.findall(r"^- \[verified\](.+)$", txt, re.M):
        if len(re.findall(r"\bS\d+\b", claim)) < 2:
            problems.append(f"[verified] claim needs ≥2 sources: {claim.strip()[:60]}")
    for p in problems:
        say(f"  ❌ {p}")
    say("✅ research record valid" if not problems else f"{len(problems)} problems")
    return 1 if problems else 0


def error_signature(log: str) -> str:
    """Normalised error signature (numbers, hex, paths, quotes stripped) for de-duplication."""
    lines = [l for l in log.splitlines() if re.search(r"(?i)error|exception|failed|fatal|panic", l)][:5]
    norm = re.sub(r"0x[0-9a-f]+|\b\d+\b|(/[\w.\-]+)+|'[^']*'|\"[^\"]*\"", "_", "\n".join(lines).lower())
    return hashlib.sha1(norm.encode()).hexdigest()[:10]


def blocker(task: str, logfile: str, title: str = "") -> Path:
    """Create a blocker investigation record with dedupe, involved dependency versions and official links."""
    src = ROOT / logfile if (ROOT / logfile).is_file() else Path(logfile) if len(logfile) < 4096 and Path(logfile).is_file() else None
    log = redact(src.read_text(errors="ignore") if src else logfile)       # a file path, or the error text itself
    title = redact(title)
    sig = error_signature(log)
    d = task_dir(task)
    dupes = [p.relative_to(ROOT).as_posix() for p in TASKS.glob(f"*/blocker-{sig}.md")]
    facts = [l for l in (STATE / "knowledge" / "facts.jsonl").read_text().splitlines() if sig in l] if (STATE / "knowledge" / "facts.jsonl").exists() else []
    deps = read_json(STATE / "analysis" / "dependencies.json", []) or []
    involved = [x for x in deps if re.search(rf"\b{re.escape(x['name'])}\b", log, re.I)][:10]
    first_err = next((l.strip() for l in log.splitlines() if re.search(r"(?i)error|exception", l)), log.strip()[:120])
    q = re.sub(r"[^\w\s.:-]", " ", first_err)[:120]
    fd, name = tempfile.mkstemp(suffix=".log")
    os.close(fd)                                 # Windows cannot delete a file that is still open
    tmp = Path(name)
    tmp.write_text(log)
    ev = store_evidence(task, tmp, "error-log", f"blocker {sig}")
    tmp.unlink(missing_ok=True)
    lines = [f"# Blocker {sig}: {title or first_err[:80]}", "", f"- Task: {task} · Opened: {now()} · By: {os.environ.get('AIDLC_AGENT', human_identity())}",
             f"- Failure class (heuristic): **{vmod.classify_failure(log, 1)}**", f"- Full log (Layer 2): {ev['uri']}",
             f"- Duplicates/known: {', '.join(dupes) or 'none'}{' · knowledge facts: ' + str(len(facts)) if facts else ''}", "",
             "## First error", f"```\n{first_err}\n```", "", "## Dependencies involved (resolved versions → read THESE docs)",
             "| Package | Version | Registry / docs | Advisories |", "|---|---|---|---|"]
    for x in involved:
        L = an.docs_links(x)
        lines.append(f"| {x['name']} | {L['version']} | {L['registry']} | {L['osv']} |")
    lines += ["", "## Investigation (follow the source hierarchy: official → project → verified → community → inference)",
              "1. [ ] Reproduce deterministically (exact command + env fingerprint). Minimal repro written to the task folder",
              "2. [ ] Official docs **for the resolved version** above (not latest)",
              "3. [ ] Changelog / release notes between the last working version and this one",
              f"4. [ ] Issue tracker: https://github.com/search?q={q.replace(' ', '+')}&type=issues",
              "5. [ ] Project history: `git log -S'<symbol>'`, previous blockers, knowledge facts",
              "6. [ ] Community (Stack Overflow, forums) only after 2–5, and mark it as tier 'community'",
              "7. [ ] Record: root cause, fix or workaround, confidence; `aidlc knowledge add` the reusable fact (incl. signature "
              f"`{sig}`)", "", "## Findings", "- ", "", "## Resolution", "- status: open"]
    p = d / f"blocker-{sig}.md"
    if not p.exists():
        p.write_text("\n".join(lines) + "\n")
    event("block", "blocked", task, "blocker", signature=sig, duplicates=len(dupes))
    say(f"✅ {p.relative_to(ROOT).as_posix()} (signature {sig}{', DUPLICATE of ' + dupes[0] if dupes and dupes[0] != p.relative_to(ROOT).as_posix() else ''})")
    return p


def knowledge(action: str, fact: str = "", source: str = "", confidence: str = "M", tags: str = "", expires: str = "") -> None:
    """Reusable project knowledge: add / list / stale."""
    p = STATE / "knowledge" / "facts.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    if action == "add":
        if not source:
            raise SystemExit("❌ --source required (provenance)")
        rec = {"id": "K-" + uuid.uuid4().hex[:6], "fact": redact(fact), "source": source, "confidence": confidence,
               "tags": [t for t in tags.split(",") if t], "verified_on": now()[:10], "expires": expires or None,
               "by": os.environ.get("AIDLC_AGENT", human_identity())}
        with p.open("a") as fh:
            fh.write(json.dumps(rec) + "\n")
        say(f"✅ {rec['id']}")
        return
    facts = [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
    for f in facts:
        stale = f.get("expires") and f["expires"] < now()[:10]
        if action == "list" or (action == "stale" and stale):
            say(f"  {f['id']} [{f['confidence']}{' STALE' if stale else ''}] {f['fact']}  ({f['source']}, {f['verified_on']})")


def debt(action: str, title: str = "", impact: int = 3, effort: int = 3, area: str = "", interest: str = "") -> None:
    """Technical-debt registry with a simple priority score (impact × interest ÷ effort)."""
    title, area = redact(title), redact(area)
    p = STATE / "tech-debt.json"
    data = read_json(p, {"items": []})
    if action == "add":
        data["items"].append({"id": f"TD-{len(data['items']) + 1:03d}", "title": title, "impact": impact, "effort": effort,
                              "area": area, "interest": interest or "medium", "opened": now()[:10], "status": "open"})
        write_json(p, data)
    mult = {"low": 1, "medium": 2, "high": 3}
    items = sorted(data["items"], key=lambda i: -(i["impact"] * mult.get(i["interest"], 2) / max(1, i["effort"])))
    md = ["# Technical debt registry", "", "| ID | Title | Area | Impact | Interest | Effort | Score | Status |", "|---|---|---|---|---|---|---|---|"]
    md += [f"| {i['id']} | {i['title']} | {i['area']} | {i['impact']} | {i['interest']} | {i['effort']} | "
           f"{i['impact'] * mult.get(i['interest'], 2) / max(1, i['effort']):.1f} | {i['status']} |" for i in items]
    (STATE / "tech-debt.md").write_text("\n".join(md) + "\n")
    say("\n".join(md))

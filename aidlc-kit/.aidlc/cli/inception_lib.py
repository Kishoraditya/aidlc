"""inception_lib.py: stage list, project paths, state/hash/template handling and the markdown helpers the inception
stages share (see inception.py for the commands)."""
from __future__ import annotations

import hashlib
import re
from datetime import date
from pathlib import Path

from core import AIDLC, ROOT, read_json, write_json

INC = ROOT / "inception"
STATE_FILE = INC / "state.json"
FEEDBACK = INC / "feedback.jsonl"
CLICK = INC / "clickdummy"
TPL = AIDLC / "templates" / "inception"
TYPES = ("saas", "consumer", "internal")
MOSCOW = {"must", "should", "could", "won't", "wont"}
RISKS = {"XS", "S", "M", "L", "R"}
COPYLEFT = re.compile(r"\b(A?GPL|SSPL|EUPL|OSL|BUSL|Commons Clause)\b", re.I)
CLOUDS = {"aws", "gcp", "azure", "google cloud", "oracle cloud", "alibaba cloud", "digitalocean", "hetzner"}

# name, files (relative to the project root), human gate, what to do
STAGES: list[tuple[str, list[str], bool, str]] = [
    ("intake", ["IDEA.md"], False, "Fill every section of IDEA.md. Gaps are listed in inception/questions.md."),
    ("constraints", ["inception/constraints.md"], True,
     "Team, skills, budget, deadline, vendor limits, compliance, agents and models. Then a human approves it."),
    ("clickdummy", ["inception/clickdummy/screens.md", "inception/feedback.jsonl"], False,
     "Describe the key screens in screens.md, run `./aidlc inception clickdummy`, share index.html, collect feedback "
     "from every role (`./aidlc inception feedback import --file <file>`)."),
    ("problem", ["inception/problem.md"], False, "Five Whys, assumptions to test, kill criteria, what the feedback changed."),
    ("market", ["inception/market.md"], False,
     "Segments, size, competitors, pricing. Every claim sourced; decision claims need two independent sources."),
    ("journeys", ["inception/journeys.md"], False,
     "Personas, jobs to be done, current vs future journeys. Every future step names a feature (F-n)."),
    ("prd", ["inception/prd.md"], True, "Features with MoSCoW priority, MVP scope, success metrics, non-goals. Human approval."),
    ("tech-research", ["inception/tech-research.md"], False, "For each need: reuse, fork or build, with licence and activity."),
    ("design", ["inception/design/"], True,
     "C4, data model, APIs, threat model, cost, ADRs, all within the constraints. Human approval."),
    ("delivery", ["inception/delivery.md"], False,
     "Epics → stories sized to the team, milestones, critical path, risks. Then `./aidlc inception tasks`."),
    ("gate", [], True, "Gate 1: `./aidlc inception gate --by human:<name>`, then `./aidlc build-and-test next`."),
]
NAMES = [s[0] for s in STAGES]
GATED = {s[0] for s in STAGES if s[2]}
TEMPLATE_FOR = {"intake": ["IDEA.md"], "constraints": ["constraints.md"], "clickdummy": ["screens.md"], "problem": ["problem.md"],
                "market": ["market.md"], "journeys": ["journeys.md"], "prd": ["prd.md"], "tech-research": ["tech-research.md"],
                "design": ["design/c4.md", "design/data-model.md", "design/api.md", "design/threat-model.md", "design/cost.md",
                           "design/legal.md", "design/adr-0001.md"],
                "delivery": ["delivery.md"]}


# --------------------------------------------------------------------------------------------------
# state, hashing, templates
# --------------------------------------------------------------------------------------------------
def load_state() -> dict:
    """inception/state.json (created on first use)."""
    st = read_json(STATE_FILE, None) or {}
    st.setdefault("stages", {})
    st.setdefault("approvals", {})
    st.setdefault("tasks", {})
    return st


def save_state(st: dict) -> None:
    write_json(STATE_FILE, st)


def _files(name: str) -> list[Path]:
    out = []
    for rel in dict((s[0], s[1]) for s in STAGES)[name]:
        p = ROOT / rel
        if rel.endswith("/"):
            out += sorted(x for x in p.rglob("*") if x.is_file()) if p.exists() else []
        else:
            out.append(p)
    return out


def stage_hash(name: str) -> str:
    """Hash of a stage's own files (missing files count as empty)."""
    h = hashlib.sha256(name.encode())
    for p in _files(name):
        h.update(p.relative_to(ROOT).as_posix().encode())                      # same on Windows and Linux (KC-3)
        h.update(p.read_bytes().replace(b"\r\n", b"\n") if p.exists() else b"")
    return h.hexdigest()[:16]


def product_type(st: dict | None = None) -> str:
    st = st if st is not None else load_state()
    m = re.search(r"\b(saas|consumer|internal)\b", _section(_read(ROOT / "IDEA.md"), "product type").lower())
    return m.group(1) if m else (st.get("type") or "saas")


def template_text(rel: str, ptype: str) -> str:
    """Common template plus the product-type extras for the same file."""
    base = (TPL / rel).read_text() if (TPL / rel).exists() else ""
    extra = TPL / ptype / rel
    return base + (extra.read_text() if extra.exists() else "")


def scaffold(name: str, ptype: str) -> list[str]:
    """Write the stage's templates where the files do not exist yet. Returns the files written."""
    made = []
    for rel in TEMPLATE_FOR.get(name, []):
        dest = ROOT / rel if name == "intake" else INC / "clickdummy" / rel if name == "clickdummy" else INC / rel
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            text = template_text(rel, ptype)
            if rel == "design/legal.md":                  # append the packs for the target countries in constraints.md
                for cc in target_countries():
                    pack = TPL / "legal" / f"{cc}.md"
                    if pack.exists():
                        text += pack.read_text(encoding="utf-8")
            dest.write_text(text)
            made.append(dest.relative_to(ROOT).as_posix())
    return made


def target_countries() -> list[str]:
    """ISO codes from 'Target countries:' in inception/constraints.md (EU counts as one pack)."""
    t = _read(INC / "constraints.md")
    v = _kv(t, "target countries")
    return [x.strip().upper() for x in re.split(r"[,; ]+", v) if x.strip() and x.strip().lower() not in {"none", "-"}]


# --------------------------------------------------------------------------------------------------
# markdown helpers
# --------------------------------------------------------------------------------------------------
def _read(p: Path) -> str:
    try:
        return re.sub(r"<!--.*?-->", "", p.read_text(), flags=re.S)
    except OSError:
        return ""


def _sections(text: str, level: int = 2) -> dict[str, str]:
    """{heading lower-case: body} for headings of exactly this level."""
    out, cur, buf = {}, None, []
    for line in text.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*?)\s*$", line)
        if m and len(m.group(1)) <= level:
            if cur is not None:
                out[cur] = "\n".join(buf)
            cur, buf = (m.group(2).strip().lower() if len(m.group(1)) == level else None), []
            continue
        buf.append(line)
    if cur is not None:
        out[cur] = "\n".join(buf)
    return out


def _section(text: str, heading: str) -> str:
    return _sections(text).get(heading.lower(), "")


def _filled(body: str) -> bool:
    lines = [x for x in body.splitlines() if x.strip() and not re.match(r"^\s*(```|\|[-| ]+\|\s*$)", x)]
    return bool(lines) and "<fill" not in body


def _kv(text: str, key: str) -> str:
    m = re.search(rf"^\s*{re.escape(key)}[^:\n]*:\s*(.+?)\s*$", text, re.I | re.M)
    return m.group(1).strip() if m and "<fill" not in m.group(1) else ""


def _num(text: str, key: str) -> float | None:
    v = _kv(text, key)
    m = re.search(r"-?\d[\d,]*(\.\d+)?", v)
    return float(m.group(0).replace(",", "")) if m else None


def _date(v: str) -> date | None:
    m = re.search(r"\d{4}-\d{2}-\d{2}", v or "")
    try:
        return date.fromisoformat(m.group(0)) if m else None
    except ValueError:
        return None


def _list(v: str) -> list[str]:
    return [] if not v or v.strip().lower() in {"none", "-", "n/a"} else [x.strip() for x in re.split(r"[,;]", v) if x.strip()]


def _table(text: str) -> list[list[str]]:
    rows = []
    for line in text.splitlines():
        if line.strip().startswith("|") and not re.match(r"^\s*\|[-:| ]+\|\s*$", line):
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
    return rows[1:] if rows else []


def _required(rel: str, ptype: str) -> list[str]:
    return [h.strip() for h in re.findall(r"^##\s+(.+)$", re.sub(r"<!--.*?-->", "", template_text(rel, ptype), flags=re.S), re.M)]


def _check_sections(p: Path, rel: str, ptype: str) -> list[str]:
    if not p.exists():
        return [f"{p.relative_to(ROOT).as_posix()} is missing (run ./aidlc inception to create it from the template)"]
    secs = _sections(_read(p))
    out = []
    for h in _required(rel, ptype):
        if h.lower() not in secs:
            out.append(f"{p.relative_to(ROOT).as_posix()}: missing section '## {h}'")
        elif not _filled(secs[h.lower()]):
            out.append(f"{p.relative_to(ROOT).as_posix()}: section '{h}' is not filled in")
    return out



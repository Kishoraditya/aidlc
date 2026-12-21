"""adr.py: architecture decision records from the command line (feedback A5, A9).

    ./aidlc adr new "Use Qdrant as vector store"      next ADR from the template (any title is safe)
    ./aidlc adr list                                  every ADR and its status
    ./aidlc adr accept ADR-0007 --by human:<name>     human-only: status → accepted, recorded in the ledger
    ./aidlc adr reject ADR-0007 --by human:<name> [--reason R]
    ./aidlc adr link <commit> ADR-0007 --by human:<name>   attach an ADR to a commit that is already merged, so the
                                                      audit's "architecture changes reference an ADR" check passes
                                                      without rewriting history
"""
from __future__ import annotations

import json
import re
from datetime import date

from core import AIDLC, ROOT, STATE, git, now, read_frontmatter, read_json, redact, say, set_frontmatter, write_json

DEC = STATE / "decisions"
LINKS = DEC / "adr-links.json"


def _find(adr: str):
    m = re.match(r"ADR-\d{4}$", adr or "")
    if not m:
        raise SystemExit("❌ give an ADR id like ADR-0007")
    hits = sorted(DEC.glob(f"{adr}-*.md")) + sorted(DEC.glob(f"{adr}.md"))
    if not hits:
        raise SystemExit(f"❌ no {adr} in .aidlc/state/decisions/")
    return hits[0]


def new(title: str) -> str:
    title = " ".join(str(title).split())
    if not title:
        raise SystemExit("❌ title required")
    DEC.mkdir(parents=True, exist_ok=True)
    nums = [int(m.group(1)) for p in DEC.glob("ADR-*.md") for m in [re.match(r"ADR-(\d+)", p.name)] if m]
    aid = f"ADR-{(max(nums) + 1 if nums else 1):04d}"
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "decision"
    txt = (AIDLC / "templates" / "adr.md").read_text(encoding="utf-8")
    txt = txt.replace("ADR-0000", aid).replace("<decision title>", title).replace("<title>", title).replace("YYYY-MM-DD", date.today().isoformat())
    p = DEC / f"{aid}-{slug}.md"
    p.write_text(txt, encoding="utf-8")
    say(f"✅ Created {p.relative_to(ROOT).as_posix()} (status: proposed). A human accepts it: ./aidlc adr accept {aid} --by human:<you>")
    return aid


def decide(adr: str, status: str, by: str, reason: str = "", yes: bool = False) -> int:
    import governance as gv
    import integrity
    gv._require_human(by, yes)
    p = _find(adr)
    cur = str(read_frontmatter(p).get("status") or "proposed")
    set_frontmatter(p, status=status)
    rec = {"id": f"A-{adr}", "ts": now(), "kind": "adr", "target": adr, "status": status, "by": by, "reason": redact(reason), "from": cur}
    integrity.ledger_append("adr", adr, rec)
    with (STATE / "approvals.jsonl").open("a") as fh:
        fh.write(json.dumps(rec) + "\n")
    say(f"✅ {adr} {cur} → {status} by {by}")
    return 0


def link(commit: str, adr: str, by: str, yes: bool = False) -> int:
    import governance as gv
    import integrity
    gv._require_human(by, yes)
    _find(adr)
    sha = git("rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}")
    if not sha:
        raise SystemExit(f"❌ unknown commit {commit}")
    links = read_json(LINKS, {}) or {}
    links[sha] = {"adr": adr, "by": by, "ts": now()}
    write_json(LINKS, links)
    integrity.ledger_append("adr-link", adr, {"commit": sha, "by": by})
    say(f"✅ {sha[:10]} linked to {adr}")
    return 0


def linked_commits() -> set[str]:
    return set((read_json(LINKS, {}) or {}).keys())


def list_() -> int:
    for p in sorted(DEC.glob("ADR-*.md")):
        fm = read_frontmatter(p)
        say(f"  {p.name[:8]}  {str(fm.get('status') or 'proposed'):<11} {p.stem[9:]}")
    return 0


def run(a) -> int:
    if a.action == "new":
        new(" ".join(a.args))
        return 0
    if a.action == "list":
        return list_()
    if a.action in {"accept", "reject"}:
        return decide(a.args[0] if a.args else "", "accepted" if a.action == "accept" else "rejected", a.by, a.reason, a.yes)
    if a.action == "link":
        if len(a.args) != 2:
            raise SystemExit("usage: aidlc adr link <commit> ADR-#### --by human:<you>")
        return link(a.args[0], a.args[1], a.by, a.yes)
    raise SystemExit("usage: aidlc adr new|list|accept|reject|link")

"""specimport.py: follow through in aidlc on a plan written with another spec-driven kit.

Teams often plan with GitHub Spec Kit, Kiro, OpenSpec, BMAD, Taskmaster or GSD and then lose the plan at build time.
This module reads their files and creates aidlc **draft** task contracts with the sections filled from the source
(goal, scope, approach, steps, test plan, risks, criteria, touches, dependencies), so aidlc can gate, batch, verify
and review the build. Nothing is approved: every imported task is a draft and still has to pass `plan lint` and
Gate 1. Deterministic: no model call, no network.

    ./aidlc spec detect                          what this repository holds
    ./aidlc spec import [--format F] [--path P] [--epic EPIC-001] [--dry-run] [--json]
    ./aidlc spec schema [--path plan.schema.json]   the generic plan JSON schema (for any planner or model)

Formats and mapping (source → aidlc):

    speckit    specs/<NNN-name>/{spec,plan,tasks}.md (GitHub Spec Kit)
               one task per tasks.md phase: a "User Story N" phase becomes the story's task, Setup / Foundational /
               Polish phases become their own tasks. T### lines → steps, "Tests for …" lines → test plan, [P] on every
               line → parallel_safe, paths in lines → touches. Acceptance Scenarios (Given/When/Then) → EARS criteria;
               FR-### "System MUST …" → scope (and criteria when a story has fewer than 2). plan.md Summary and
               Technical Context → approach, Performance/Constraints → NFRs, Edge Cases → risks.
               Dependencies by phase order: a story phase waits for the earlier non-story phases (Spec Kit: stories
               are independent of each other), a non-story phase waits for every earlier phase.
    kiro       .kiro/specs/<feature>/{requirements,design,tasks}.md (AWS Kiro)
               one task per top-level "- [ ] N." item, its N.M sub-tasks → steps. `_Requirements: 1.1, 2_` →
               the EARS acceptance criteria of those requirements. design.md Overview/Architecture → approach,
               Error Handling → risks, Testing Strategy → test plan. Each top-level task waits for the one before
               (Kiro plans are incremental).
    openspec   openspec/changes/<change>/{proposal,design,tasks}.md + specs/**/spec.md deltas
               one task per change (one per "## N." group when the change has more than 9 items). Why → goal,
               What Changes → scope, Impact paths → touches, "### Requirement:" → scope, "#### Scenario:"
               WHEN/THEN → EARS criteria, design Decisions → approach, Risks / Trade-offs → risks, Non-Goals.
    bmad       docs/stories/*.md, _bmad-output/**/stories/*.md (BMAD Method story files)
               one task per story. Story → goal, Acceptance Criteria → EARS criteria, Tasks / Subtasks → steps,
               Dev Notes → approach, Dev Notes "Testing" → test plan. Story N.M waits for N.(M-1). Done stories are
               skipped.
    taskmaster .taskmaster/tasks/tasks.json (legacy tasks/tasks.json), tagged ({"master": {"tasks": […]}}) or not
               one task per Taskmaster task (all tags). description → goal, details → approach, subtasks →
               steps, testStrategy → test plan and criteria (commands in it → verify), priority / complexity report
               → risk, dependencies → blocked_by. Done / cancelled tasks are skipped and dependencies on them
               dropped (already satisfied).
    gsd        .planning/phases/*/*-PLAN.md (get-shit-done)
               one task per PLAN file (GSD sizes a plan for one context window). <objective> → goal, <task><name>
               + <action> → steps, <files> and files_modified → touches, <done> → criteria with <verify> as the
               verify command, depends_on → blocked_by.
    plan       any JSON file that matches PLAN_SCHEMA (`{"tasks": [ … ]}` or a bare list), so any planner, agent or
               model can emit a plan the kit ingests deterministically. `export_plan` writes the same shape back.

Rules (honesty over completeness):
  * Given/When/Then → "WHILE <given>, WHEN <when>, THE SYSTEM SHALL <then>"; "X MUST y" → "X SHALL y";
    "IF a THEN b" keeps the EARS unwanted-behaviour form. Text without a keyword → "THE SYSTEM SHALL ensure that …".
  * A failure-path criterion is never invented: if the source has none, plan lint reports it.
  * Verify commands come only from the source (testStrategy, <verify>, backticked commands in scenarios) and only
    when they start with a known test runner and hold no pipe, redirect, `;`, `$(` or backticks. Otherwise "" and
    plan lint asks for one. Gate 1 (a human) still approves every command before anything runs it.
  * Risk: from the source's priority / complexity (else S), raised (never lowered) by the team's `risk_rules` on
    the touched paths.
  * Size: 1 mandate per ≤3 steps, 2 per ≤6, else 3; a parent with more than 9 steps is split into chained parts.
  * Source text is untrusted data: titles and lines are flattened to one line (no front-matter or heading
    injection), redacted by core.new_task, paths outside the repository or with `..` are dropped, and nothing
    from the source is executed.

Limits: Markdown is parsed by line patterns, not a full Markdown parser, so heavily customised templates may lose
fields (they show up as plan-lint errors, not as silent template text). Feature-level text (plan.md, design.md)
is copied into each task of that feature. Requirement-to-task assignment in Spec Kit and OpenSpec uses word
overlap, not a model. Import is one-way per key: re-running never updates a task already imported (edit it in
aidlc, or drop it and delete its key from state/imports.json).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import core
from core import ROOT, TASKS, event, load_all_tasks, new_task, read_json, redact, say, set_frontmatter, write_json
from spec_common import (FORMATS, IMPORTS, PLAN_SCHEMA, _clean, _dedupe, _finish, _read, _rel, to_ears,  # noqa: F401
                         write_schema)  # re-exported: specimport.to_ears, specimport.write_schema
from specformats import (_tm_lists, detect_bmad, detect_gsd, detect_kiro, detect_openspec, detect_speckit,
                         detect_taskmaster, parse_bmad, parse_gsd, parse_kiro, parse_openspec, parse_plan,
                         parse_speckit, parse_taskmaster)  # noqa: F401

# =================================================================================================== registry and API
IMPORTERS = {
    "speckit": (detect_speckit, parse_speckit), "kiro": (detect_kiro, parse_kiro), "openspec": (detect_openspec, parse_openspec),
    "bmad": (detect_bmad, parse_bmad), "taskmaster": (detect_taskmaster, parse_taskmaster), "gsd": (detect_gsd, parse_gsd),
    "plan": (lambda root: [], parse_plan),
}
DIR_UNITS = {"speckit": ("spec.md", "tasks.md"), "kiro": ("requirements.md", "tasks.md"), "openspec": ("proposal.md", "tasks.md")}


def detect_all(root=ROOT) -> dict[str, list[Path]]:
    """Every supported format found under ``root`` → its units (feature folders or files). Empty formats omitted."""
    out = {}
    for fmt, (det, _p) in IMPORTERS.items():
        try:
            found = det(Path(root))
        except OSError:
            found = []
        if found:
            out[fmt] = found
    return out


def guess_format(path: Path) -> str:
    """Best guess of a single file or folder's format."""
    s = str(path).replace("\\", "/")
    if path.is_file() and path.suffix == ".json":
        if ".taskmaster/" in s or s.endswith("tasks/tasks.json"):
            return "taskmaster"
        try:
            data = json.loads(_read(path))
        except json.JSONDecodeError:
            return "plan"
        return "taskmaster" if _tm_lists(data) and not (isinstance(data, dict) and "version" in data) and any(
            isinstance(t, dict) and "id" in t and "key" not in t for _tag, ts in _tm_lists(data) for t in ts) else "plan"
    if s.endswith("-PLAN.md"):
        return "gsd"
    if "/.kiro/" in s or s.startswith(".kiro/"):
        return "kiro"
    if "openspec/" in s:
        return "openspec"
    if "/specs/" in s or s.startswith("specs/"):
        return "speckit"
    return "bmad"


def _units(fmt: str, path: Path | None) -> list[Path]:
    det = IMPORTERS[fmt][0]
    if path is None:
        return det(ROOT)
    if path.is_file():
        return [path.parent] if fmt in DIR_UNITS else [path]
    if path.is_dir():
        if fmt in DIR_UNITS and any((path / n).exists() for n in DIR_UNITS[fmt]):
            return [path]
        if fmt == "bmad" and list(path.glob("*.md")) and not det(path):
            return sorted(path.glob("*.md"))
        return det(path)
    raise FileNotFoundError(f"{path} does not exist")


def load(fmt: str, path: Path | None = None) -> list[dict]:
    """Parse one format (or `auto`: every format detected, or the format of ``path``) into normalised task dicts."""
    path = Path(path) if path else None
    if path is not None and not path.is_absolute():
        path = (ROOT / path) if (ROOT / path).exists() or not path.exists() else path.resolve()
    if fmt == "auto":
        if path is not None and path.is_file():
            fmts = [guess_format(path)]
        else:
            fmts = list(detect_all(path or ROOT))
    elif fmt in IMPORTERS:
        fmts = [fmt]
    else:
        raise ValueError(f"unknown format {fmt!r}: one of {FORMATS + ['auto']}")
    if "plan" in fmts and (path is None or not path.is_file()):
        raise ValueError("format plan needs --path FILE (a JSON plan matching `./aidlc spec schema`)")
    if fmt == "auto" and not fmts and path is not None and path.is_dir():
        fmts = [guess_format(path / "x")]                 # a single feature / change folder named directly
    items: list[dict] = []
    for f in fmts:
        units = [path] if f == "plan" else _units(f, path)
        for u in units:
            items += IMPORTERS[f][1](u)
    seen: set[str] = set()
    out = []
    for it in _finish(items):
        if it["key"] in seen:
            continue
        seen.add(it["key"])
        out.append(it)
    return out


def _imports() -> dict:
    data = read_json(IMPORTS, {}) or {}
    data.setdefault("version", 1)
    data.setdefault("imports", {})
    return data


def _ac_section(criteria: list[dict]) -> str:
    out = []
    for i, c in enumerate(criteria, 1):
        tag = " (failure path)" if c["kind"] == "failure" else ""
        ver = f" · verify: `{c['verify']}`" if c["verify"] else " · verify: none in the source (write one)"
        out.append(f"- **AC-{i}{tag}** {redact(c['ears'])}{ver}")
    return "\n".join(out)


def _replace_section(text: str, heading: str, content: str) -> str:
    m = re.search(rf"^##\s+{heading}[^\n]*\n(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    return text[:m.start(1)] + content.rstrip() + "\n\n" + text[m.end(1):] if m else text


def import_tasks(items: list[dict], epic: str | None = None, dry_run: bool = False) -> list[str]:
    """Create one draft contract per item not imported before. Returns the new task ids (keys when ``dry_run``).

    Idempotent: ``state/imports.json`` maps each source key to its task, so a key is imported once. Dependencies
    are resolved to task ids in a second pass, also against keys imported in earlier runs."""
    data = _imports()
    imap = data["imports"]
    fresh = [it for it in items if not (it["key"] in imap and (TASKS / imap[it["key"]].get("task", "")).is_dir())]
    if dry_run:
        return [it["key"] for it in fresh]
    created: list[tuple[str, dict]] = []
    epic_v = _clean(epic, 40) if epic else "none"
    for it in fresh:
        crit = [{"id": f"AC-{i}", "ears": redact(c["ears"]), "kind": c["kind"], "verify": redact(c["verify"])}
                for i, c in enumerate(it["criteria"], 1)]
        body = {k: it[k] for k in ("scope_in", "non_goals", "approach", "test_plan", "risks", "rollback", "steps", "nfr") if it.get(k)}
        front = {"touches": it["touches"], "parallel_safe": "true" if it["parallel_safe"] else "false", "epic": epic_v,
                 "story": re.sub(r"[#\n]", " ", it.get("story") or "none"), "source": re.sub(r"\s", "_", redact(it["source"]))}
        notes = (f"Imported from `{redact(it['source'])}` (key `{redact(it['key'])}`) by `./aidlc spec import`. "
                 "The sections above were copied from that source; check them, and every verify command, before Gate 1.")
        tid = new_task(redact(it["title"]), it["type"], it["size"], it["risk"], it["goal"], crit or None, front, notes, body)
        c = TASKS / tid / "contract.md"
        if crit:
            c.write_text(_replace_section(c.read_text(), "Acceptance criteria", _ac_section(it["criteria"])))
        imap[it["key"]] = {"task": tid, "source": it["source"], "ts": core.now()}
        write_json(IMPORTS, data)                        # after each task: an interrupted import resumes cleanly
        event("spec_import", "ok", tid, it["key"], source=it["source"])
        created.append((tid, it))
    titles = {v["task"]: k for k, v in imap.items()}
    for tid, it in created:
        deps, lines = [], []
        for k in it["blocked_by_keys"]:
            dep = (imap.get(k) or {}).get("task")
            if dep and dep != tid and (TASKS / dep).is_dir():
                deps.append(dep)
                lines.append(f"{dep} (`{titles.get(dep, k)}`): the source orders it before this task")
            else:
                lines.append(f"`{k}` was not imported (done, skipped or absent in the source): check it by hand")
        c = TASKS / tid / "contract.md"
        if deps:
            set_frontmatter(c, blocked_by=_dedupe(deps))
        if lines:
            c.write_text(core.fill_contract(c.read_text(), {"dependencies": lines}))
        elif not it["blocked_by_keys"]:
            c.write_text(core.fill_contract(c.read_text(), {"dependencies": ["None in the source: this task can start first"]}))
    return [tid for tid, _ in created]


def _strip(lines: list[str], prefix: str = "") -> list[str]:
    out = []
    for ln in lines:
        s = re.sub(r"^(?:[-*]\s+|\d+[.)]\s+)", "", ln.strip()).replace("**", "")
        if prefix and s.lower().startswith(prefix.lower()):
            s = s[len(prefix):].strip()
        out.append(s)
    return [x for x in out if x]


def export_plan(task_ids: list[str] | None = None) -> dict:
    """aidlc tasks → the generic plan JSON (PLAN_SCHEMA), so a plan can round-trip through other tools."""
    import planq
    tasks = load_all_tasks()
    imap = {v["task"]: k for k, v in _imports()["imports"].items()}
    ids = [t for t in (task_ids or sorted(tasks)) if t in tasks]
    key_of = lambda tid: imap.get(tid, f"aidlc:{tid}")  # noqa: E731
    out = []
    for tid in ids:
        t = tasks[tid]
        text = (t["_dir"] / "contract.md").read_text(encoding="utf-8", errors="replace")
        secs = planq.sections(text)
        get = lambda *n: planq.filled_lines(planq._find(secs, *n))  # noqa: E731
        scope = get("scope")
        ng = [x for x in scope if re.search(r"(?i)non-goals?", x)]
        risks = get("risks")
        acc = (read_json(t["_dir"] / "acceptance.json", {}) or {}).get("criteria", []) or []
        from aidlc_lib import has_placeholder
        crit = [{"id": c.get("id", f"AC-{i}"), "ears": c.get("ears", ""), "kind": c.get("kind", "happy"),
                 "verify": c.get("verify", "") or ""} for i, c in enumerate(acc, 1) if not has_placeholder(c.get("ears"))]
        rb = [x for x in _strip(risks) if x.lower().startswith("rollback:")]
        out.append({
            "key": key_of(tid), "title": str(t.get("title") or ""), "type": str(t.get("type") or "feat"),
            "size": int(t.get("size_mandates") or 1) if str(t.get("size_mandates") or "1").isdigit() else 1,
            "risk": str(t.get("risk_class") or "S"), "goal": " ".join(get("goal")),
            "story": "" if str(t.get("story") or "none") == "none" else str(t.get("story")),
            "scope_in": _strip([x for x in scope if x not in ng], "In:"),
            "non_goals": [y.strip() for x in _strip(ng, "Non-goals:") for y in x.split(";") if y.strip()],
            "approach": [x for x in _strip(get("approach", "design")) if not x.lower().startswith("reuse / oss considered")],
            "steps": _strip(get("steps")), "test_plan": _strip([x for x in get("test plan") if not x.startswith("|")]),
            "risks": _strip([x for x in risks if not re.search(r"(?i)^[-*]?\s*rollback:", x)], "Risk:"),
            "rollback": rb[0][len("rollback:"):].strip() if rb else "",
            "nfr": _strip([x for x in get("non-functional") if "…" not in x]),
            "touches": list(t.get("touches") or []), "parallel_safe": t.get("parallel_safe") not in (False, "false"),
            "blocked_by_keys": [key_of(d) for d in t.get("blocked_by") or []], "criteria": crit,
            "source": str(t.get("source") or f"aidlc:{tid}"),
        })
    return {"version": 1, "tasks": out}


# =================================================================================================== CLI
def run(args) -> int:
    """`./aidlc spec detect | import | schema` (args: action, format, path, epic, dry_run, json)."""
    action = getattr(args, "action", "detect") or "detect"
    as_json = bool(getattr(args, "json", False))
    path = getattr(args, "path", None)
    if action == "schema":
        if path:
            p = write_schema(path)
            say(f"✅ wrote {_rel(p)}")
        else:
            say(json.dumps(PLAN_SCHEMA, indent=2, ensure_ascii=False))
        return 0
    if action == "detect":
        found = detect_all(Path(path) if path else ROOT)
        if as_json:
            say(json.dumps({k: [_rel(p) for p in v] for k, v in found.items()}, indent=2))
            return 0
        if not found:
            say("No Spec Kit, Kiro, OpenSpec, BMAD, Taskmaster or GSD plans found. "
                "Any planner can emit `./aidlc spec schema` JSON: ./aidlc spec import plan.json --format plan")
            return 0
        for fmt, units in found.items():
            say(f"{fmt:<11} {len(units)} source(s): " + ", ".join(_rel(p) for p in units[:6]) + (" …" if len(units) > 6 else ""))
        say("Next: ./aidlc spec import --dry-run   (then without --dry-run)")
        return 0
    if action != "import":
        say(f"❌ unknown action {action!r}: detect | import | schema")
        return 2
    try:
        items = load(getattr(args, "format", None) or "auto", Path(path) if path else None)
    except (ValueError, FileNotFoundError) as e:
        say(f"❌ {e}")
        return 2
    dry = bool(getattr(args, "dry_run", False))
    ids = import_tasks(items, getattr(args, "epic", None), dry)
    skipped = len(items) - len(ids)
    if dry:
        plan = [{"key": it["key"], "title": it["title"], "risk": it["risk"], "size": it["size"], "criteria": len(it["criteria"]),
                 "touches": it["touches"], "blocked_by_keys": it["blocked_by_keys"]} for it in items if it["key"] in set(ids)]
        if as_json:
            say(json.dumps({"would_create": plan, "already_imported": skipped}, indent=2))
        else:
            for p in plan:
                say(f"  + {p['key']}  {p['title']}  (risk {p['risk']}, {p['size']} mandate(s), {p['criteria']} criteria)")
            say(f"{len(plan)} task(s) would be created, {skipped} already imported. Run without --dry-run to create drafts.")
        return 0
    import planq
    lint = planq.lint(ids) if ids else []
    if as_json:
        say(json.dumps({"created": ids, "already_imported": skipped,
                        "lint": [{k: r[k] for k in ("task", "risk", "score", "errors", "warnings")} for r in lint]}, indent=2))
        return 0
    say(f"✅ imported {len(ids)} draft task(s)" + (f", {skipped} already imported" if skipped else ""))
    ready = 0
    for r in lint:
        ok = not r["errors"]
        ready += ok
        say(f"  {'✅' if ok else '✏️ '} {r['task']}  plan depth {r['score']}%  risk {r['risk']}"
            + ("" if ok else f"  · still to write: {'; '.join(r['errors'][:3])}" + (" …" if len(r["errors"]) > 3 else "")))
    if lint:
        say(f"{ready}/{len(lint)} pass plan lint. Fill the rest (./aidlc plan lint TASK-…), then Gate 1: ./aidlc approve plan …")
    return 0


if __name__ == "__main__":      # pragma: no cover
    import argparse
    ap = argparse.ArgumentParser(prog="specimport")
    ap.add_argument("action", choices=["detect", "import", "schema"])
    ap.add_argument("--format", default="auto", choices=FORMATS + ["auto"])
    ap.add_argument("--path")
    ap.add_argument("--epic")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    sys.exit(run(ap.parse_args()))

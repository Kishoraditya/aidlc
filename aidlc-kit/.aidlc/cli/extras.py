"""extras.py: research-driven capabilities (all deterministic, stdlib only).

* readiness  : agent-readiness score of the repository (9 pillars × checks → level 1–5), remediation
               tasks, and a CI ratchet that blocks merges which lower the score. Deterministic by design:
               LLM-scored readiness can vary run-to-run, which undermines trust in a gate.
* garden     : entropy control / doc gardening ("garbage collection"): stale docs, broken links,
               oversized files, orphan modules, TODO debt, expired knowledge, stale task branches.
               It can open small chore tasks so drift is paid down continuously.
* retro      : data-driven retrospective (Start/Stop/Continue scaffold from events, halts, failures, cost).
* playbook   : evolving, incrementally curated playbook (ACE-style: generation → reflection → curation),
               with delta updates, de-duplication and helpful/harmful counters instead of rewrites
               (avoids "context collapse"). Top entries flow into context packages.
* llms_txt   : an llms.txt index of the repo's agent-relevant docs (progressive disclosure).
* route_tier : session-level model routing (pick once per task, pin it) to keep prompt caches warm.
* guide      : `./aidlc` with no arguments tells you the single next best action.
"""
from __future__ import annotations

import json
import re
import subprocess
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath

from core import (AIDLC, LOCAL, ROOT, STATE, TASKS, all_events, git, load_all_tasks, load_config, match_any, now,
                  read_frontmatter, read_json, say, tracked_files, write_json)

PLAYBOOK = STATE / "knowledge" / "playbook.jsonl"


# ============================================================================ agent readiness
def _exists_any(files: set[str], globs: list[str]) -> bool:
    return any(match_any(f, globs) for f in files)


def readiness(write_tasks: bool = False, ratchet: bool = False, check_name: str | None = None) -> dict:
    """Nine-pillar AI-readiness (Understand → Improve), see readiness.py. The legacy scorer below is kept as
    ``readiness_v1`` for comparison only."""
    import readiness as rd
    return rd.readiness(write_tasks, ratchet, check_name)


def readiness_v1(write_tasks: bool = False, ratchet: bool = False) -> dict:
    """(v3.1) Score how well this repository supports autonomous, verifiable agent work."""
    import governance as gv
    files = set(tracked_files())
    cfg = load_config()
    agents_md = (ROOT / "AGENTS.md").read_text() if (ROOT / "AGENTS.md").exists() else ""
    pc = (STATE / "project-context.md").read_text() if (STATE / "project-context.md").exists() else ""
    arch = (STATE / "architecture.md").read_text() if (STATE / "architecture.md").exists() else ""
    filled, total = gv.onboard_completeness()
    code = [f for f in files if PurePosixPath(f).suffix in {".py", ".ts", ".tsx", ".js", ".go", ".rs", ".java"}]
    tests = [f for f in code if re.search(r"(^|/)(tests?|__tests__|spec)/|_test\.|\.test\.|\.spec\.|test_", f)]
    fit = read_json(STATE / "analysis" / "fitness.json", {}) or {}
    req_gates = [g for g in cfg["gates"] if g.get("required")]
    deps = read_json(STATE / "analysis" / "dependencies.json", []) or []
    adrs = list((STATE / "decisions").glob("ADR-*.md")) if (STATE / "decisions").exists() else []
    co = (ROOT / ".github" / "CODEOWNERS").read_text() if (ROOT / ".github" / "CODEOWNERS").exists() else ""
    tasks = load_all_tasks()
    P = {
        "1 Instructions & context": [
            ("AGENTS.md exists and is a short map (≤150 lines)", bool(agents_md) and agents_md.count("\n") <= 150, "Keep AGENTS.md as a table of contents; move detail into .aidlc/process/ and docs/"),
            ("project-context.md filled (no <placeholders>)", bool(pc) and pc.count("<") < 5, "Fill .aidlc/state/project-context.md (product, stack, commands)"),
            ("enterprise context ≥ 50% answered", total and filled / total >= 0.5, "Run ./aidlc onboard --print and ask the owners"),
            ("llms.txt / docs index for agents", "llms.txt" in files, "Run ./aidlc llms-txt")],
        "2 Build & environment": [
            ("dependencies pinned (lockfile)", _exists_any(files, ["poetry.lock", "uv.lock", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "go.sum", "Cargo.lock", "requirements*.txt"]), "Commit a lockfile for reproducible builds"),
            ("≥ 80% of dependencies resolved to a version", not deps or sum(bool(d["resolved"]) for d in deps) / len(deps) >= 0.8, "Lock versions so docs can be version-pinned"),
            (".env.example documents env vars", ".env.example" in files, "Add .env.example with every variable name (no values)"),
            ("reproducible dev env (devcontainer/Docker/Nix)", _exists_any(files, [".devcontainer/*", "**/Dockerfile*", "flake.nix", "devbox.json"]), "Add a devcontainer or Dockerfile: one sandbox per task"),
            ("one-command setup/test (Makefile/scripts/package.json)", _exists_any(files, ["Makefile", "package.json", "justfile", "Taskfile.yml", "pyproject.toml"]), "Provide `make setup` / `make test`")],
        "3 Testing": [
            ("tests exist", bool(tests), "Add a test suite"),
            ("test files ≥ 25% of code files", bool(code) and len(tests) / max(1, len(code)) >= 0.25, "Raise test coverage of modules"),
            ("required unit gate configured", any(g["name"] == "unit" for g in req_gates), "Configure the unit gate in .aidlc/config.json"),
            ("≥ 3 required gates", len(req_gates) >= 3, "Make lint/typecheck/security gates required"),
            ("no open flaky tests", not (read_json(STATE / "flaky.json", {}) or {}), "Fix or quarantine flaky tests (see flaky.json)")],
        "4 Verification & CI": [
            ("CI workflow present", _exists_any(files, [".github/workflows/*", ".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml"]), "Add CI"),
            ("AI-DLC CI gates present", ".github/workflows/aidlc.yml" in files, "Keep .github/workflows/aidlc.yml"),
            ("pre-commit configured", ".pre-commit-config.yaml" in files, "Add pre-commit (gitleaks, conventional commits)"),
            ("union merge for AI-DLC logs", ".gitattributes" in files and "merge=union" in (ROOT / ".gitattributes").read_text(), "Merge the kit's .gitattributes")],
        "5 Code health": [
            ("architecture fitness passes", fit.get("ok", True), "Run ./aidlc arch check and fix violations (each has a 'fix' hint)"),
            ("fitness rules declared (forbidden layers)", bool(cfg["fitness"].get("forbidden")), "Encode layering rules in config fitness.forbidden"),
            ("architecture baseline recorded", (STATE / "analysis" / "architecture-baseline.json").exists(), "Run ./aidlc arch baseline (+ ADR)"),
            ("tech-debt registry in use", (STATE / "tech-debt.json").exists(), "Record debt with ./aidlc debt add")],
        "6 Documentation & decisions": [
            ("README present", "README.md" in files, "Add README.md"),
            ("architecture.md filled", bool(arch) and arch.count("<") < 6, "Fill .aidlc/state/architecture.md (aidlc-architecture skill)"),
            ("≥ 1 accepted ADR", any("accepted" in a.read_text() for a in adrs), "Accept ADR-0001 (human)"),
            ("CONTRIBUTING + CODE_OF_CONDUCT", {"CONTRIBUTING.md", "CODE_OF_CONDUCT.md"} <= files, "Add community files")],
        "7 Security & governance": [
            ("guardrails installed (guard.py + hooks)", ".aidlc/policy/guard.py" in files and ".claude/settings.json" in files, "Install the kit's policy + hooks"),
            ("CODEOWNERS has real owners", bool(co) and "@OWNER" not in co, "Replace @OWNER placeholders"),
            ("SECURITY.md present", "SECURITY.md" in files, "Add SECURITY.md"),
            ("no secrets in tracked files", not gv.scan("secrets", [f for f in files if not f.startswith(".aidlc/policy/")][:3000]), "Remove and rotate exposed secrets"),
            ("MCP allowlist maintained", ".aidlc/policy/mcp-allowlist.yaml" in files, "Keep policy/mcp-allowlist.yaml")],
        "8 Observability & evidence": [
            ("events recorded for tasks", bool(list(TASKS.glob("*/events.jsonl"))) if TASKS.exists() else False, "Run work through ./aidlc build-and-test next"),
            ("audit run recently", (STATE / "audit" / "latest.json").exists(), "Run ./aidlc audit"),
            ("structured logging convention documented", "logging" in (pc + agents_md).lower(), "Document the logging helper/fields in project-context Conventions")],
        "9 Work readiness": [
            ("tasks have runnable acceptance criteria", all(gv._plan_ready(t) for t in tasks.values() if t["status"] not in {"dropped", "done"}) if tasks else False, "Fill acceptance.json (EARS + verify)"),
            ("tasks declare touches (conflict-safe parallelism)", all(t["touches"] for t in tasks.values() if t["status"] not in {"dropped"}) if tasks else False, "Set touches on every task"),
            ("task graph valid", not __import__("ready").check(__import__("ready").load_tasks()), "Fix cycles/unknown deps (ready.py --check)")],
    }
    pillars, failed, passed_all, total_all = {}, [], 0, 0
    for name, checks in P.items():
        ok = sum(1 for _, c, _ in checks if c)
        pillars[name] = {"passed": ok, "total": len(checks), "checks": [{"check": n, "ok": bool(c), "fix": fx} for n, c, fx in checks]}
        failed += [(name, n, fx) for n, c, fx in checks if not c]
        passed_all += ok
        total_all += len(checks)
    pct = round(100 * passed_all / total_all)
    level = 1 + sum(pct >= t for t in (20, 40, 60, 80))
    names = {1: "Ad-hoc", 2: "Assisted", 3: "Structured", 4: "Governed autonomy", 5: "Autonomous-ready"}
    rec = {"ts": now(), "score": pct, "level": level, "level_name": names[level], "pillars": pillars,
           "recommended_max_autonomy": {1: "L0", 2: "L1", 3: "L2", 4: "L3", 5: "L4"}[level]}
    prev = read_json(STATE / "readiness.json", {}) or {}
    write_json(STATE / "readiness.json", rec)
    say(f"Agent readiness: {pct}% → level {level} ({names[level]}). Recommended max autonomy: {rec['recommended_max_autonomy']}")
    for name, p in pillars.items():
        say(f"  {'█' * p['passed']}{'░' * (p['total'] - p['passed'])}  {name}  {p['passed']}/{p['total']}")
    for name, n, fx in failed[:12]:
        say(f"   ✗ {n} → {fx}")
    if write_tasks:
        made = 0
        for name, n, fx in failed[:10]:
            from aidlc_lib import scaffold_task
            try:
                scaffold_task(f"Readiness: {n}"[:70], "chore", 1, "S", root=ROOT)
                made += 1
            except (ValueError, OSError):
                pass
        say(f"✅ {made} draft remediation tasks created (fill acceptance, then Gate 1)")
    if ratchet and prev and pct < prev.get("score", 0):
        say(f"❌ readiness dropped {prev['score']}% → {pct}% (ratchet)")
        raise SystemExit(1)
    return rec


# ============================================================================ doc gardening / entropy
LINK = re.compile(r"\]\(\s*(?:<([^>\n]+)>|([^)\s]+))")      # [text](target) and [text](<target with spaces or (parens)>)
URL_SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)


def local_links(txt: str) -> list[str]:
    """Relative link targets in a markdown text, decoded, without anchors or queries; code spans and fences skipped.
    v4 fix B8: `<…>` destinations, URLs with parentheses and %20 paths were reported as broken links."""
    from urllib.parse import unquote
    txt = re.sub(r"```.*?```|~~~.*?~~~", "", txt, flags=re.S)
    txt = re.sub(r"`[^`\n]*`", "", txt)
    out = []
    for m in LINK.finditer(txt):
        tgt = (m.group(1) or m.group(2) or "").strip()
        if not tgt or tgt.startswith("#") or URL_SCHEME.match(tgt) or tgt.startswith("//"):
            continue
        tgt = unquote(tgt.split("#", 1)[0].split("?", 1)[0])
        if tgt:
            out.append(tgt)
    return out


def garden(make_tasks: bool = False, quiet: bool = False) -> dict:
    """Find entropy: stale docs, broken links, big files, orphan modules, TODOs, expired knowledge, stale branches."""
    files = tracked_files()
    fs = set(files)
    cfg = load_config()
    findings: list[tuple[str, str, str]] = []
    for f in [x for x in files if x.endswith(".md") and not x.startswith(".aidlc/templates/")]:
        txt = (ROOT / f).read_text(errors="ignore")
        for link in local_links(txt):
            tgt = (PurePosixPath(f).parent / link).as_posix() if not link.startswith("/") else link.lstrip("/")
            parts: list[str] = []
            for seg in tgt.split("/"):
                parts = parts[:-1] if seg == ".." else parts + ([seg] if seg not in ("", ".") else [])
            norm = "/".join(parts)
            if norm and norm not in fs and not any(x.startswith(norm.rstrip("/") + "/") for x in fs):
                findings.append(("broken-link", f, f"→ {link}"))
    graph = read_json(STATE / "analysis" / "module-graph.json", {}) or {}
    imported = {b for bs in graph.values() for b in bs}
    for f in graph.keys() | imported:
        pass
    for f in [x for x in files if x.endswith(".py") and not re.search(r"(^|/)(tests?|scripts|migrations|\.aidlc)/|__init__|conftest|setup\.py|main\.py|__main__|cli", x)]:
        if f not in imported and f not in graph:
            findings.append(("orphan-module?", f, "nothing imports it and it imports nothing internal: dead code or an entry point?"))
    todo = Counter()
    for f in [x for x in files if PurePosixPath(x).suffix in {".py", ".ts", ".tsx", ".js", ".go", ".rs", ".java"}]:
        try:
            n = len(re.findall(r"\b(TODO|FIXME|HACK|XXX)\b", (ROOT / f).read_text(errors="ignore")))
        except OSError:
            continue
        if n:
            todo[f] = n
    for f, n in todo.most_common(10):
        findings.append(("todo-debt", f, f"{n} TODO/FIXME markers: register as debt or fix"))
    arch_mod = git("log", "-1", "--format=%cI", "--", ".aidlc/state/architecture.md")
    code_mod = git("log", "-1", "--format=%cI", "--", "src", "app", "lib", "packages")
    if arch_mod and code_mod and code_mod > arch_mod:
        d = (datetime.fromisoformat(code_mod.replace("Z", "+00:00")) - datetime.fromisoformat(arch_mod.replace("Z", "+00:00"))).days   # 3.9/3.10 refuse "Z"
        if d > 30:
            findings.append(("stale-doc", ".aidlc/state/architecture.md", f"code changed {d} days after the last architecture update"))
    for f in sorted((ROOT / cfg["enterprise"]["path"]).glob("*.md")) if (ROOT / cfg["enterprise"]["path"]).exists() else []:
        if str(read_frontmatter(f).get("review_by") or "9999") < now()[:10]:
            findings.append(("stale-enterprise", f.relative_to(ROOT).as_posix(), "review_by passed"))
    kp = STATE / "knowledge" / "facts.jsonl"
    for line in kp.read_text().splitlines() if kp.exists() else []:
        k = json.loads(line)
        if k.get("expires") and k["expires"] < now()[:10]:
            findings.append(("expired-fact", k["id"], k["fact"][:60]))
    for tid, t in load_all_tasks().items():
        br = str(t.get("branch") or "")
        if t["status"] in {"done", "dropped"} and br and git("rev-parse", "--verify", "--quiet", br):
            findings.append(("stale-branch", br, f"{tid} is {t['status']}: delete the branch (human)"))
    fit = read_json(STATE / "analysis" / "fitness.json", {}) or {}
    for v in fit.get("violations", [])[:10]:
        findings.append(("fitness", v.get("from", v.get("path", "")), v.get("fix", v["rule"])))
    md = [f"# Garden report ({now()})", "", "Continuous, small clean-ups beat periodic clean-up sprints.", "",
          "| Kind | Where | Detail |", "|---|---|---|"] + [f"| {k} | `{w}` | {d} |" for k, w, d in findings]
    (STATE / "garden.md").write_text("\n".join(md) + "\n")
    by = Counter(k for k, _, _ in findings)
    if quiet:
        return {"findings": len(findings), "by_kind": dict(by), "items": findings}
    say(f"Garden: {len(findings)} findings ({', '.join(f'{k} {v}' for k, v in by.items()) or 'clean'}) → .aidlc/state/garden.md")
    if make_tasks:
        made = 0
        for kind in by:
            if kind in {"broken-link", "stale-doc", "todo-debt", "fitness", "stale-enterprise"}:
                from aidlc_lib import scaffold_task
                try:
                    scaffold_task(f"Garden: fix {kind} ({by[kind]})", "chore", 1, "XS", root=ROOT)
                    made += 1
                except (ValueError, OSError):
                    pass
        say(f"✅ {made} small chore tasks drafted")
    return {"findings": len(findings), "by_kind": dict(by), "items": findings}


# ============================================================================ retro
def retro(days: int = 7) -> Path:
    """Data-driven retrospective scaffold for the last N days."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ev = [e for e in all_events() if e.get("ts", "") >= since]
    tasks = load_all_tasks()
    done = [t for t, x in tasks.items() if any(h["to"] == "done" and h["ts"] >= since for h in _hist(t))]
    halts = Counter(e.get("name") for e in ev if e.get("event") == "block")
    gate_fail = Counter(n for e in ev if e.get("event") == "gate" and e.get("status") == "fail" for n in e.get("attrs", {}).get("failed", []) or [e.get("name")])
    classes = Counter(e.get("attrs", {}).get("failure_class") for e in ev if e.get("attrs", {}).get("failure_class"))
    rejected = sum(1 for l in ((STATE / "approvals.jsonl").read_text().splitlines() if (STATE / "approvals.jsonl").exists() else [])
                   if '"rejected"' in l and l[8:28] >= since[:20])
    cost = sum(float(e.get("cost_usd") or 0) for e in ev)
    ctx = [e.get("attrs", {}).get("used_tokens", 0) for e in ev if e.get("name") == "context-package"]
    lines = [f"# Retro: last {days} days (to {now()[:10]})", "",
             f"- Tasks done: **{len(done)}** {', '.join(done)}", f"- Pipeline halts by step: {dict(halts) or 'none'}",
             f"- Gate failures: {dict(gate_fail) or 'none'} · failure classes: {dict(classes) or 'none'}",
             f"- PR rejections at Gate 2: {rejected}", f"- Recorded agent cost: ${cost:.2f} · median context package: {sorted(ctx)[len(ctx) // 2] if ctx else 0} tokens", "",
             "## Start", "- ", "## Stop", "- ", "## Continue", "- ", "",
             "## Playbook updates (turn each lesson into a delta)",
             "- `./aidlc learn add \"<strategy or pitfall>\" --section pitfalls --source retro`", "",
             "## Suggested focus (from data)"]
    if halts:
        lines.append(f"- Most common halt: **{halts.most_common(1)[0][0]}**. Fix the cause in the environment, not the prompt.")
    if gate_fail:
        lines.append(f"- Most failing gate: **{gate_fail.most_common(1)[0][0]}**. Strengthen context/standards for it.")
    if classes.get("tool_failure") or classes.get("environment"):
        lines.append("- Tool/environment failures present → improve devcontainer/tool registry (readiness pillar 2).")
    out = STATE / "retros" / f"retro-{now()[:10]}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    say("\n".join(lines[:8]) + f"\n→ {out.relative_to(ROOT).as_posix()}")
    return out


def _hist(tid: str) -> list[dict]:
    p = TASKS / tid / "state.jsonl"
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


# ============================================================================ evolving playbook (ACE-style)
SECTIONS = ["strategies", "pitfalls", "commands", "domain", "review"]


def _tok(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]{3,}", s.lower()))


def _load_playbook() -> list[dict]:
    return [json.loads(l) for l in PLAYBOOK.read_text().splitlines() if l.strip()] if PLAYBOOK.exists() else []


def _save_playbook(items: list[dict]) -> None:
    PLAYBOOK.parent.mkdir(parents=True, exist_ok=True)
    PLAYBOOK.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items))


def learn(action: str, text: str = "", section: str = "strategies", source: str = "", item: str = "", helpful: bool = True) -> None:
    """Incremental delta curation: add (dedupe → reinforce), vote, list. Never rewrites existing entries."""
    from core import redact
    text, source = redact(text), redact(source)
    items = _load_playbook()
    if action == "add":
        if section not in SECTIONS:
            raise SystemExit(f"section must be one of {SECTIONS}")
        t = _tok(text)
        for i in items:
            if i["section"] == section and len(t & _tok(i["text"])) / max(1, len(t | _tok(i["text"]))) >= 0.7:
                i["helpful"] += 1
                i["last_seen"] = now()[:10]
                _save_playbook(items)
                say(f"↺ reinforced existing {i['id']} (duplicate insight): {i['text'][:70]}")
                return
        items.append({"id": "P-" + uuid.uuid4().hex[:6], "section": section, "text": text, "helpful": 1, "harmful": 0,
                      "source": source or "agent", "created": now()[:10], "last_seen": now()[:10]})
        _save_playbook(items)
        say(f"✅ {items[-1]['id']} added to playbook/{section}")
    elif action == "vote":
        for i in items:
            if i["id"] == item:
                i["helpful" if helpful else "harmful"] += 1
                _save_playbook(items)
                say(f"✅ {item}: helpful={i['helpful']} harmful={i['harmful']}")
                return
        raise SystemExit(f"no playbook item {item}")
    else:
        for s in SECTIONS:
            sec = sorted([i for i in items if i["section"] == s], key=lambda i: -(i["helpful"] - i["harmful"]))
            if sec:
                say(f"## {s}")
                for i in sec:
                    flag = " ⚠️ net-harmful, review/retire" if i["harmful"] > i["helpful"] else ""
                    say(f"  {i['id']} (+{i['helpful']}/−{i['harmful']}) {i['text']}{flag}")


PROCESS_RX = re.compile(r"(?i)\baidlc\b|\./aidlc|\bgh (?:api|pr|auth)\b|\bPR bod|commit message|\bledger\b|\bshallow clone|"
                        r"\bgit (?:fetch|push|rebase)\b|\btraceability\b|\bgraphql\b|\bproxy\b|\bCI\b|\bworkflow\b|\bADR-\d")


def is_process_item(text: str) -> bool:
    """A playbook item about the kit's own plumbing (PRs, ledger, sync, CI), not about the product (v4 fix B10)."""
    return len(PROCESS_RX.findall(text)) >= 1


def playbook_for(keywords: set[str], limit: int = 8, kind: str = "product") -> list[dict]:
    """Relevant, net-helpful playbook entries for a task.

    v4 (B10): product items need a keyword overlap with the task (pitfalls used to be added to every package,
    so five items about PR plumbing outweighed product knowledge in the pilot's TASK-0007). Process items (kit
    plumbing) are returned only with kind="process", at most 2, and go into the short "how to work here" part."""
    out = []
    for i in _load_playbook():
        net = i["helpful"] - i["harmful"]
        if net <= 0:
            continue
        proc = is_process_item(i["text"])
        if (kind == "process") != proc:
            continue
        overlap = len(keywords & _tok(i["text"]))
        if overlap or i["section"] in {"pitfalls", "commands"}:
            out.append((overlap * 2 + net + (1 if i["section"] == "pitfalls" else 0), overlap, i))
    ranked = sorted(out, key=lambda x: -x[0])
    if kind == "process":
        return [i for _, _, i in ranked[:min(limit, 2)]]
    keep, loose = [], 0
    for _, ov, i in ranked:                  # at most 2 general pitfalls/commands without a keyword match
        if not ov:
            if loose >= 2:
                continue
            loose += 1
        keep.append(i)
    return keep[:limit]


# ============================================================================ llms.txt
def llms_txt() -> Path:
    """Generate /llms.txt: a curated index of agent-relevant docs with one-line descriptions."""
    files = tracked_files()
    picks = ["AGENTS.md", ".aidlc/CONSTITUTION.md", ".aidlc/00-start-here.md", ".aidlc/state/project-context.md",
             ".aidlc/state/architecture.md", ".aidlc/state/analysis/repo-map.md", ".aidlc/state/analysis/docs-index.md"]
    picks += sorted(f for f in files if f.startswith(".aidlc/process/") and f.endswith(".md"))
    picks += sorted(f for f in files if re.match(r"docs/.*\.md$", f))[:60]
    picks += sorted(f for f in files if match_any(f, load_config()["contracts_globs"]))[:40]

    def desc(f: str) -> str:
        try:
            for line in (ROOT / f).read_text(errors="ignore").splitlines():
                line = line.strip("# ").strip()
                if line and not line.startswith(("---", ">", "<!--")) and ":" not in line[:4]:
                    return line[:110]
        except OSError:
            pass
        return ""

    lines = [f"# {ROOT.name}", "", "> Agent-facing index (llms.txt). Start with AGENTS.md; load other files only when the task needs them.", "",
             "## Core"] + [f"- [{f}]({f}): {desc(f)}" for f in picks if (ROOT / f).exists() and not f.startswith(".aidlc/process/")]
    lines += ["", "## Process (load on demand)"] + [f"- [{f}]({f}): {desc(f)}" for f in picks if f.startswith(".aidlc/process/")]
    out = ROOT / "llms.txt"
    out.write_text("\n".join(lines) + "\n")
    say(f"✅ llms.txt ({len(picks)} entries)")
    return out


# ============================================================================ model routing
def route_tier(task: dict) -> str:
    """Session-level model tier for a task (first matching rule). Pin it for the whole task to keep caches warm."""
    r = load_config()["model_routing"]
    role, risk = str(task.get("role") or "builder"), str(task.get("risk_class") or "S")
    for rule in r.get("rules", []):
        if (not rule.get("role") or role in rule["role"]) and (not rule.get("risk") or risk in rule["risk"]):
            return rule["tier"]
    return r.get("default_tier", "standard")


# ============================================================================ guide
def _effort(t: dict) -> str:
    if t.get("estimate_h"):
        return f"~{t['estimate_h']} h"
    return {1: "≤ 4 hours", 2: "6–10 hours", 3: "~2 days"}.get(int(t.get("size_mandates") or 1), "≤ 4 hours")


def guide() -> None:
    """Print the readiness summary, critical blockers and the single next best action for this repository."""
    import governance as gv
    if not (AIDLC / "config.json").exists():
        say("AI-DLC: not initialised here.\n  ▶ ./aidlc init            (detect the repo, configure gates and policies, score readiness)"
            "\n  ▶ ./aidlc try             (new here? one governed change on a sample repo, about a minute)")
        return
    rec = read_json(STATE / "readiness.json", None)
    if not rec or "blockers" not in rec or rec.get("ts", "")[:10] < now()[:10]:
        import readiness as rd
        rec = rd.readiness(quiet=True)
    say(f"Repository AI-readiness: {rec['score']}/100 · level {rec['level']} ({rec['level_name']}) · max autonomy {rec['recommended_max_autonomy']}")
    if rec.get("blockers"):
        say("\nCritical blockers:")
        for b in rec["blockers"]:
            fix = next((c["fix"] for p in rec["pillars"].values() for c in p["checks"] if c["check"] == b), "")
            say(f"  - {b}" + (f"  → {fix}" if fix else ""))
    from core import overlay_branches
    tasks = overlay_branches(load_all_tasks())
    st = Counter(t["status"] for t in tasks.values())
    import ready as rmod
    nxt = None
    inflight = [t for t in tasks.values() if t["status"] in {"claimed", "context_ready", "executing", "implemented", "verifying"}]
    if inflight:
        nxt = (inflight[0], "finish the in-flight task")
    else:
        rdy = rmod.ready(tasks)
        if rdy:
            nxt = (rdy[0], "next eligible task")
        else:
            rem = [t for t in tasks.values() if t["status"] == "draft" and t.get("readiness_check") in set(rec.get("blockers", []))]
            if rem:
                nxt = (rem[0], "remediation for a critical blocker (needs Gate 1 approval)")
    if nxt:
        t, why = nxt
        say(f"\nRecommended next action ({why}):\n  {t['id']} — {t.get('title')}\n  Estimated effort: {_effort(t)} · Risk: "
            f"{ {'XS': 'Low', 'S': 'Low', 'M': 'Medium', 'L': 'High', 'R': 'High (regulated/critical)'}.get(str(t.get('risk_class')), 'Low') }")
        say("\nYou can:\n  ./aidlc next" if t["status"] != "draft" else f"\nYou can:\n  ./aidlc plan --validate  →  human: ./aidlc approve plan all --by human:<you>")
    if not nxt:
        say("\nYou can:\n  ./aidlc next   (picks up the next eligible task as soon as one is ready)")
    if not tasks:
        say("\nNew here? ./aidlc try (a guided demo in a sample repo) · ./aidlc commands (the five commands per role)")
    steps = []
    if not (AIDLC / "kit" / "installed.json").exists() and (AIDLC / "framework.lock").exists() and (ROOT / ".aidlc" / "cli" / "fast.py").exists():
        steps.append("finish the upgrade to v3.5: run `./aidlc upgrade --from <the same kit folder>` once more (the first pass ran "
                     "the old upgrader; the second updates workflows, .gitattributes, the ledger merge driver and the pre-push guard)")
    steps_extra = ["./aidlc board · ./aidlc health   (who owns what, what is blocked, project health at a glance)"] if tasks else []
    if (STATE / "STOP").exists():
        steps.append("⛔ paused: a human runs ./aidlc unpause --by human:<you>")
    if rec.get("blockers") and not any(t.get("readiness_check") for t in tasks.values()):
        steps.append("./aidlc readiness --tasks   (draft remediation tasks for the blockers, critical first)")
    filled, total = gv.onboard_completeness()
    if not total or filled / total < 0.25:
        steps.append(f"./aidlc onboard --print   (enterprise context {filled}/{total}; ask the owners)")
    inc = ROOT / "inception" / "state.json"
    if (ROOT / "IDEA.md").exists() or inc.exists():
        try:
            import inception
            cur = inception.current(inception.evaluate(record=False))
            if cur:
                steps.append(f"./aidlc inception   (idea → plan: stage '{cur['stage']}' is {cur['status']})")
        except Exception:
            pass
    elif not tasks:
        steps.append('./aidlc inception start --type saas   (new product: idea → clickdummy → research → design → plan), '
                     'or ./aidlc plan "<what you want built>" for a single change')
    if st.get("draft") and not (nxt and nxt[0]["status"] == "draft"):
        steps.append(f"./aidlc plan --validate  →  human: ./aidlc approve plan all --by human:<you>   ({st['draft']} drafts)")
    if st.get("awaiting_approval"):
        steps.append(f"human: review PR(s), then ./aidlc approve TASK-#### --by human:<you>   ({st['awaiting_approval']} waiting)")
    if st.get("approved"):
        steps.append("human: merge approved PRs, then ./aidlc sync")
    if st.get("blocked"):
        steps.append(f"resolve blockers: ./aidlc status / explain TASK  ({st['blocked']} blocked)")
    steps += steps_extra
    if steps:
        say("\nAlso:")
        for i, s in enumerate(steps, 1):
            say(f"  {i}. {s}")
    say("\n  All commands: ./aidlc --help")

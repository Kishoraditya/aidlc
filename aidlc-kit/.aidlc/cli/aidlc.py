#!/usr/bin/env python3
"""aidlc: one command line for an enterprise AI-DLC (AI-first SDLC). Stdlib only.

  aidlc init                         initialise (config + auto-detected gates, local layer, analysis)
  aidlc doctor                       environment & repository readiness
  aidlc onboard [--print|--interactive|--link PATH]   enterprise/organisational context
  aidlc analyze                      discover the codebase (deps+versioned docs, env vars, module graph, ER, SBOM)
  aidlc plan "<request>" | --validate   Inception: create epic + planning brief / validate tasks for Gate 1
  aidlc build-and-test next [--run] [--loop N] [--task T] [--agent A] [--worktree-verify]
  aidlc task new|show|list|block|unblock|drop|reassign|reject|implemented ...
  aidlc context TASK [--budget N]    build/refresh the task context package
  aidlc compact TASK                 compact the task log (archive to Layer 2)
  aidlc verify TASK [--worktree]     independent verification (implemented → verified)
  aidlc review TASK [--agent A]      deterministic review package (+ optional reviewer agent)
  aidlc approve TARGET --by human:x [--reject] [--reason R]   Gate 1 (plan/EPIC/all) · Gate 2 (TASK) · Gate 3 (vX.Y.Z)
  aidlc gate-override TASK --gate G --by human:x --reason R
  aidlc status | explain T | handoff T [--to A] | resume [T] [--abort] [--readback "..."]
  aidlc sync                         mark merged tasks integrated/done
  aidlc audit                        compliance & evidence audit
  aidlc visualize                    diagrams + visual control centre (HTML dashboard)
  aidlc arch check|baseline|drift|impact PATH
  aidlc scan secrets|pii [--changed|--all|PATHS]
  aidlc research new "<q>" [--task T] | check FILE ;  aidlc blocker TASK --log FILE [--title]
  aidlc knowledge add|list|stale ... ; aidlc debt add|list ... ; aidlc evidence add TASK FILE --kind K
  aidlc release prepare|tag vX.Y.Z ; aidlc snapshot ; aidlc restore FILE
  aidlc pause | unpause --by human:x ; aidlc eval run --agent CMD ; aidlc upgrade --from KIT ; aidlc lock ; aidlc self-test
  aidlc                              (no args) the single next best action for this repo
  aidlc next                         alias of `build-and-test next`
  aidlc readiness [--tasks] [--ratchet]   agent-readiness score (9 pillars, levels 1–5) + remediation tasks + CI ratchet
  aidlc garden [--tasks]             entropy/doc-gardening: stale docs, broken links, orphans, TODO debt, expired facts
  aidlc retro [--days N]             data-driven retrospective scaffold
  aidlc learn add|vote|list          evolving playbook (delta curation, helpful/harmful counters)
  aidlc llms-txt                     generate llms.txt index for agents
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys

if sys.version_info < (3, 9):   # tested on 3.9 and 3.13 (self-test suite); older interpreters fail in obscure places
    sys.exit(f"❌ AI-DLC needs Python 3.9+ (found {sys.version.split()[0]}). Install a newer python3 or use the devcontainer.")
if os.name == "nt" and not sys.flags.utf8_mode and os.environ.get("AIDLC_NO_UTF8_REEXEC") != "1" and __name__ == "__main__":
    os.environ["PYTHONUTF8"] = "1"     # Windows: UTF-8 everywhere, children included (KC-2); opt out: AIDLC_NO_UTF8_REEXEC=1
    sys.exit(subprocess.run([sys.executable, "-X", "utf8", *sys.argv]).returncode)
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze as an  # noqa: E402
import context as cx  # noqa: E402
import governance as gv  # noqa: E402
import pipeline as pl  # noqa: E402
import verify as vf  # noqa: E402
from core import (AIDLC, ROOT, STATE, TASKS, TransitionError, event, git, history, is_agent_session, load_all_tasks,  # noqa: E402
                  load_config, match_any, now, read_frontmatter, read_json, say, set_frontmatter, store_evidence,
                  task_dir, task_status, transition, write_json)
from aidlc_lib import SHELL, sh  # noqa: E402  (portable shell: bash on Windows, never cmd.exe)

SCRIPTS = AIDLC / "scripts"


def load_plugins() -> list:
    """Plugins: .aidlc/plugins/*.py may define on_step(step, ctx) and/or COMMANDS = {name: fn(args)}."""
    mods = []
    for p in sorted((AIDLC / "plugins").glob("*.py")) if (AIDLC / "plugins").exists() else []:
        spec = importlib.util.spec_from_file_location(f"aidlc_plugin_{p.stem}", p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        mods.append(m)
    return mods


# ------------------------------------------------------------------ task commands
def _risk_from_rules(touches: list[str]) -> str | None:
    order = {"XS": 0, "S": 1, "M": 2, "L": 3, "R": 4}
    best = None
    for r in load_config()["risk_rules"]:
        if any(match_any(t.replace("*", "x"), [r["pattern"]]) or r["pattern"].strip("*/") in t for t in touches):
            if best is None or order[r["class"]] > order[best]:
                best = r["class"]
    return best


def _similar(a: str, b: str) -> float:
    wa, wb = set(re.findall(r"\w{3,}", a.lower())), set(re.findall(r"\w{3,}", b.lower()))
    return len(wa & wb) / max(1, len(wa | wb))


def task_new(a) -> None:
    """Create a task with duplicate detection and rule-based risk classification."""
    touches = [t for t in (a.touches or "").split(",") if t]
    dupes = [(tid, t.get("title")) for tid, t in load_all_tasks().items()
             if t["status"] != "dropped" and (_similar(str(t.get("title")), a.title) >= 0.6)]
    if dupes and not a.allow_duplicate:
        raise SystemExit(f"❌ possible duplicate of {dupes[0][0]} '{dupes[0][1]}' (use --allow-duplicate)")
    rule_risk = _risk_from_rules(touches)
    risk = a.risk
    order = ["XS", "S", "M", "L", "R"]
    if rule_risk and order.index(rule_risk) > order.index(risk):
        say(f"⚠️ risk raised {risk} → {rule_risk} by risk_rules (touches {touches})")
        risk = rule_risk
    from aidlc_lib import scaffold_task
    try:
        tid = scaffold_task(a.title, a.type, a.size, risk, root=ROOT)
    except (ValueError, OSError) as e:
        raise SystemExit(f"❌ {e}")
    upd = {"status": "draft"}
    if touches:
        upd["touches"] = touches
    if a.blocked_by:
        upd["blocked_by"] = a.blocked_by.split(",")
    if a.epic:
        upd["epic"] = a.epic
    if a.discovered_from:
        upd["discovered_from"] = a.discovered_from
    set_frontmatter(TASKS / tid / "contract.md", **upd)
    event("plan", "ok", tid, "task-new", risk=risk, touches=touches)
    say(f"✅ {tid} created (draft, risk {risk}). Fill contract.md + acceptance.json; Gate 1 via `aidlc approve plan`")


def task_cmd(a) -> None:
    if a.action == "new":
        return task_new(a)
    if a.action == "list":
        for tid, t in load_all_tasks().items():
            say(f"  {tid} [{t['status']:<17}] {t.get('risk_class')}/{t.get('size_mandates')}m  {t.get('title')}  owner={t.get('owner')}")
        return
    tid = a.id
    if a.action == "show":
        d = task_dir(tid)
        say((d / "contract.md").read_text())
        for f in ("acceptance.json", "verification.json", "handoff.yaml"):
            if (d / f).exists():
                say(f"\n--- {f}\n" + (d / f).read_text()[:3000])
        say("\n--- history")
        for h in history(tid):
            say(f"  {h['ts']} {h['from']} → {h['to']} by {h['by']}: {h.get('reason', '')}")
        return
    moves = {"block": "blocked", "unblock": "ready", "drop": "dropped", "implemented": "implemented", "reject": "executing"}
    if a.action == "reassign":
        set_frontmatter(task_dir(tid) / "contract.md", owner=a.to)
        event("plan", "ok", tid, "reassign", to=a.to)
        say(f"✅ {tid} reassigned to {a.to}")
        return
    if a.action == "reject":
        gv._require_human(a.by or "", a.yes)
        with (STATE / "approvals.jsonl").open("a") as fh:
            fh.write(json.dumps({"ts": now(), "kind": "task", "target": tid, "status": "rejected", "by": a.by, "reason": a.reason}) + "\n")
    transition(tid, moves[a.action], a.by or "", a.reason or a.action, force=bool(a.force))
    say(f"✅ {tid} → {moves[a.action]}")


# ------------------------------------------------------------------ plan / review
def plan(a) -> None:
    """Inception helper: epic scaffold + planning brief, or Gate-1 validation."""
    if a.request == "lint":                     # ./aidlc plan lint [TASK …]: plan depth, no empty templates (v4)
        import planq
        sys.exit(planq.run(type("A", (), {"ids": list(a.ids or []), "json": bool(a.json)})()))
    if a.validate:
        import planq
        import ready as rmod
        tasks = load_all_tasks()
        errs = rmod.check(rmod.load_tasks())
        drafts = [t for t in tasks.values() if t["status"] == "draft"]
        errs += planq.gate_errors([t["id"] for t in drafts]) if drafts else []
        for t in drafts:
            if not gv._plan_ready(t):
                errs.append(f"{t['id']}: acceptance.json needs runnable verify commands and ≥1 failure-path criterion")
            if not t["touches"]:
                errs.append(f"{t['id']}: set `touches`")
            if isinstance(t.get("size_mandates"), int) and t["size_mandates"] > 3:
                errs.append(f"{t['id']}: > 3 mandates")
            import reuse
            errs += reuse.check(t)
        for i, x in enumerate(drafts):
            for y in drafts[i + 1:]:
                if _similar(str(x.get("title")), str(y.get("title"))) >= 0.6:
                    errs.append(f"possible duplicate: {x['id']} ~ {y['id']}")
        for t in drafts:
            cx.build_package(t["id"])
        say("\n".join(f"  ❌ {e}" for e in errs) if errs else f"✅ {len(drafts)} draft tasks valid; context packages built")
        if not errs:
            say("Gate 1 → human: `./aidlc approve plan all --by human:<name>` (moves drafts to ready)")
        sys.exit(1 if errs else 0)
    n = len(list(TASKS.glob("EPIC-*"))) + 1 if TASKS.exists() else 1
    eid = f"EPIC-{n:03d}"
    d = TASKS / eid
    d.mkdir(parents=True, exist_ok=True)
    (d / "intent.md").write_text(f"# {eid}: intent\n\n**Request (verbatim):** {a.request}\n\n## Restated goal + success metric\n\n"
                                 "## Five Whys → root need\n\n## Assumptions\n- ASSUMPTION: \n\n## Risk class (rule-based + judgement)\n\n")
    (d / "questions.md").write_text((AIDLC / "templates" / "questions.md").read_text().replace("TASK-0000 / EPIC-000", eid))
    brief = d / "planning-brief.md"
    filled, total = gv.onboard_completeness()
    brief.write_text(
        f"# Planning brief: {eid}\n\nRequest: {a.request}\n\nFollow `.aidlc/skills/aidlc-decompose/SKILL.md`. Inputs to load:\n"
        "- `.aidlc/state/project-context.md`, `.aidlc/state/architecture.md`, `.aidlc/state/analysis/repo-map.md`\n"
        "- `.aidlc/state/analysis/docs-index.md` (version-pinned docs) · `.aidlc/state/analysis/module-graph.mmd`\n"
        f"- enterprise context ({filled}/{total} answered) in `{load_config()['enterprise']['path']}`, standards/brand/security relevant to the request only\n"
        "- latest 20 lines of `.aidlc/state/learning-log.md`, `knowledge/facts.jsonl` (keyword-relevant)\n\n"
        f"Create tasks with `./aidlc task new \"<title>\" --epic {eid} --touches 'src/x/**' --size 1 --risk S [--blocked-by TASK-…]`,\n"
        "fill each contract + acceptance.json (EARS, runnable verify, ≥1 failure criterion), then `./aidlc plan --validate`.\n")
    event("plan", "ok", "", "plan", epic=eid)
    say(f"✅ {eid} scaffolded → {brief.relative_to(ROOT).as_posix()}")
    cfg = load_config()
    planner = next((x for x, v in cfg["agents"].items() if "planner" in v.get("roles", [])), None)
    if a.run and planner:
        say(f"▶ running planner agent {planner} …")
        subprocess.run(sh(cfg["agents"][planner]["command"]), shell=SHELL, input=brief.read_text(), cwd=ROOT,
                       env={**os.environ, "AIDLC_AGENT": planner, "AIDLC_ROLE": "planner"})
    else:
        say("Your agent now runs the planning brief (interactive), or use `--run` with a planner agent in .aidlc.local/config.json")


def review(a) -> None:
    """Deterministic review package: scope, tests, contracts/backward-compat, migrations, risk re-classification."""
    tid = a.id
    t = load_all_tasks()[tid]
    cfg = load_config()
    base = cfg["base_branch"]
    files = vf.changed_files(base)
    findings = []

    def f(sev, msg):
        findings.append((sev, msg))

    outside = [x for x in files if t["touches"] and not match_any(x, t["touches"]) and not x.startswith(".aidlc/")]
    if outside:
        f("major", f"files outside `touches`: {', '.join(outside)}")
    src = [x for x in files if re.search(r"\.(py|ts|tsx|js|jsx|go|java|rs)$", x) and not re.search(r"test|spec", x)]
    tests = [x for x in files if re.search(r"test|spec", x)]
    if src and not tests:
        f("major", "source changed without any test changes")
    mb = git("merge-base", base, "HEAD") or base
    for x in files:
        if re.search(r"migrations?/|\.sql$", x) and (ROOT / x).exists():
            sql = (ROOT / x).read_text(errors="ignore")
            if re.search(r"(?i)\bdrop\s+(table|column)|\balter\s+table\s+\w+\s+drop\b|\btruncate\b|\brename\s+column\b", sql):
                f("blocker", f"destructive migration in {x}: needs expand/contract plan + rollback + human approval (process/29)")
        if x.endswith(".json") and ("schema" in x or "openapi" in x):
            old = git("show", f"{mb}:./{x}")
            if old:
                try:
                    keys = lambda o, p="": {p + k for k in o} | {kk for k, v in o.items() if isinstance(v, dict) for kk in keys(v, p + k + ".")} if isinstance(o, dict) else set()
                    removed = keys(json.loads(old)) - keys(json.loads((ROOT / x).read_text()))
                    if removed:
                        f("blocker", f"backward-incompatible contract change in {x}: removed {sorted(removed)[:8]}")
                except (json.JSONDecodeError, OSError):
                    pass
    rr = _risk_from_rules(files)
    order = ["XS", "S", "M", "L", "R"]
    if rr and order.index(rr) > order.index(str(t.get("risk_class") or "S")):
        f("major", f"changed files imply risk {rr} > declared {t.get('risk_class')}: re-classify, independent review required")
    fresh, why = vf.is_fresh(tid)
    if not fresh:
        f("blocker", f"verification not fresh: {why}")
    arch_changed = any(x.startswith(".aidlc/state/architecture.md") for x in files) or any(match_any(x, cfg["contracts_globs"]) for x in files)
    if arch_changed and not re.search(r"ADR-\d{4}", (task_dir(tid) / "contract.md").read_text() + (task_dir(tid) / "log.md").read_text()):
        f("major", "architecture/contract changed but no ADR referenced (principle 3)")
    fit = an.fitness(an.module_graph(gv.tracked_files()))
    for v in fit["violations"][:10]:
        f("major", f"fitness: {v}")
    lines = [f"# Review package: {tid} ({now()})", "", f"Files changed: {len(files)} · tests changed: {len(tests)} · verification: {why}", "",
             "| Severity | Finding |", "|---|---|"] + [f"| {s} | {m} |" for s, m in findings] + \
            ["", f"Independent review required: {str(t.get('risk_class')) in cfg['approval']['independent_review_classes']}",
             "Reviewer agent (different model family) adds judgement below; humans approve via `aidlc approve`.", "", "## Reviewer notes", ""]
    (task_dir(tid) / "review.md").write_text("\n".join(lines) + "\n")
    event("review", "fail" if any(s == "blocker" for s, _ in findings) else "ok", tid, "review-package",
          role="reviewer", findings=len(findings), verdict="changes-suggested" if findings else "ready-for-human")
    say("\n".join(lines[:6 + len(findings)]))
    if a.agent:
        ag = cfg["agents"].get(a.agent)
        builder_family = cfg["agents"].get(str(t.get("owner")), {}).get("family")
        if ag and builder_family and ag.get("family") == builder_family:
            say(f"⚠️ reviewer {a.agent} is the same model family as the builder (self-preference bias)")
        if ag:
            prompt = (f"Act as the AI-DLC reviewer for {tid} using .aidlc/skills/aidlc-review/SKILL.md. "
                      f"Read .aidlc/state/tasks/{tid}/review.md, contract.md, acceptance.json, test-report.md and the diff vs {base}. "
                      "Append findings under '## Reviewer notes' in review.md. Never approve or merge.")
            subprocess.run(sh(ag["command"]), shell=SHELL, input=prompt, cwd=ROOT,
                           env={**os.environ, "AIDLC_AGENT": a.agent, "AIDLC_ROLE": "reviewer", "AIDLC_TASK": tid})


# ------------------------------------------------------------------ resume / handoff
def resume(a) -> None:
    """Continue interrupted work: local run journal → own in-flight task → handoff addressed to me (read-back)."""
    runs = pl.open_runs()
    if a.abort:
        for r in runs:
            r["state"] = "aborted"
            pl.save_journal(r)
        say(f"aborted {len(runs)} run(s)")
        return
    if a.id:
        tid = a.id
        ho = read_json(task_dir(tid) / "handoff.json")
        if ho and not ho.get("read_back"):
            if not a.readback:
                say((task_dir(tid) / "handoff.yaml").read_text() if (task_dir(tid) / "handoff.yaml").exists() else json.dumps(ho, indent=2))
                raise SystemExit("\n▶ Read-back required: `aidlc resume " + tid + " --readback \"goal; state; next step; risks\"`")
            sha_ok = git("rev-parse", "HEAD") == ho.get("git_sha")
            ho["read_back"] = {"by": pl.me(), "ts": now(), "summary": a.readback, "sha_match": sha_ok}
            write_json(task_dir(tid) / "handoff.json", ho)
            event("handoff", "ok" if sha_ok else "fail", tid, "accept", sha_match=sha_ok)
            if not sha_ok and ho.get("branch"):
                say(f"⚠️ HEAD ≠ handoff commit. Switch to branch {ho['branch']} (`git switch {ho['branch']}`) and re-run")
                return
        set_frontmatter(task_dir(tid) / "contract.md", owner=pl.me())
        pl.run(task=tid)
        return
    if runs:
        r = runs[-1]
        say(f"▶ resuming {r['run_id']} ({r.get('task')}) at step after {[k for k, v in r['steps'].items() if v.get('status') == 'done'][-1:] or ['start']}")
        pl.run(resume_run=r)
        return
    pl.run()


# ------------------------------------------------------------------ main
def _utf8_console() -> None:
    """Windows consoles default to cp1252, which cannot print the ✅/❌ marks (found on Windows CI). Ask for UTF-8,
    and never crash on a character the console cannot show. Child processes inherit PYTHONUTF8."""
    os.environ.setdefault("PYTHONUTF8", "1")
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def main(argv=None) -> None:
    _utf8_console()
    from core import apply_session_defaults
    apply_session_defaults()
    ap = argparse.ArgumentParser(prog="aidlc", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("init"); s.add_argument("--force", action="store_true"); s.add_argument("--quick", action="store_true")
    s.add_argument("--remediate", action="store_true")
    s = sub.add_parser("doctor"); s.add_argument("--repair", action="store_true"); s.add_argument("--yes", action="store_true")
    sub.add_parser("analyze"); sub.add_parser("status"); sub.add_parser("audit")
    sub.add_parser("sync"); sub.add_parser("visualize"); sub.add_parser("snapshot"); sub.add_parser("lock")
    sub.add_parser("self-test"); sub.add_parser("pause"); sub.add_parser("llms-txt"); sub.add_parser("guide")
    s = sub.add_parser("readiness"); s.add_argument("--tasks", action="store_true"); s.add_argument("--ratchet", action="store_true")
    s.add_argument("--check", dest="check_name")
    s = sub.add_parser("garden"); s.add_argument("--tasks", action="store_true")
    s = sub.add_parser("retro"); s.add_argument("--days", type=int, default=7)
    s = sub.add_parser("learn"); s.add_argument("action", choices=["add", "vote", "list"]); s.add_argument("text", nargs="?", default="")
    s.add_argument("--section", default="strategies"); s.add_argument("--source", default=""); s.add_argument("--item", default="")
    s.add_argument("--harmful", action="store_true")
    s = sub.add_parser("next"); s.add_argument("--run", action="store_true"); s.add_argument("--loop", type=int, default=1)
    s.add_argument("--task"); s.add_argument("--agent"); s.add_argument("--worktree-verify", action="store_true"); s.add_argument("--allow-duplicate", action="store_true")
    s = sub.add_parser("unpause"); s.add_argument("--by", required=True); s.add_argument("--yes", action="store_true")
    s = sub.add_parser("restore"); s.add_argument("file")
    s = sub.add_parser("onboard"); s.add_argument("--print", action="store_true"); s.add_argument("--interactive", action="store_true"); s.add_argument("--link")
    s = sub.add_parser("plan"); s.add_argument("request", nargs="?", default=""); s.add_argument("--validate", action="store_true"); s.add_argument("--run", action="store_true")
    s.add_argument("ids", nargs="*"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("build-and-test"); s.add_argument("which", choices=["next"]); s.add_argument("--run", action="store_true")
    s.add_argument("--loop", type=int, default=1); s.add_argument("--task"); s.add_argument("--agent")
    s.add_argument("--worktree-verify", action="store_true"); s.add_argument("--allow-duplicate", action="store_true")
    s = sub.add_parser("task"); s.add_argument("action", choices=["new", "show", "list", "block", "unblock", "drop", "reassign", "reject", "implemented"])
    s.add_argument("id", nargs="?"); s.add_argument("--title"); s.add_argument("--type", default="feat"); s.add_argument("--size", type=int, default=1)
    s.add_argument("--risk", default="S"); s.add_argument("--touches"); s.add_argument("--blocked-by"); s.add_argument("--epic")
    s.add_argument("--discovered-from"); s.add_argument("--allow-duplicate", action="store_true"); s.add_argument("--to"); s.add_argument("--by")
    s.add_argument("--reason"); s.add_argument("--force", action="store_true"); s.add_argument("--yes", action="store_true")
    s = sub.add_parser("context"); s.add_argument("id"); s.add_argument("--budget", type=int)
    s = sub.add_parser("export", help="one task's full context as files (or --stdout) to use in another folder")
    s.add_argument("id"); s.add_argument("--out"); s.add_argument("--stdout", action="store_true")
    s = sub.add_parser("compact"); s.add_argument("id"); s.add_argument("--keep", type=int, default=10)
    s = sub.add_parser("verify"); s.add_argument("id"); s.add_argument("--worktree", action="store_true")
    s = sub.add_parser("review"); s.add_argument("id"); s.add_argument("--agent")
    s = sub.add_parser("approve"); s.add_argument("target"); s.add_argument("scope", nargs="?"); s.add_argument("--by", default=""); s.add_argument("--reject", action="store_true")
    s.add_argument("--explain", default="", help="your own summary of the change (required for risk L/R or oversized PRs)")
    s.add_argument("--commit", action="store_true", help="commit the approval record (new branch if you are on the base branch)")
    s.add_argument("--from-pr", dest="from_pr", nargs="?", const="", default=None, help="take the approval from a CODEOWNER review on the PR")
    s.add_argument("--reason", default=""); s.add_argument("--yes", action="store_true")
    s = sub.add_parser("gate-override"); s.add_argument("id"); s.add_argument("--gate", required=True); s.add_argument("--by", required=True)
    s.add_argument("--reason", required=True); s.add_argument("--yes", action="store_true")
    s = sub.add_parser("explain"); s.add_argument("target")
    s = sub.add_parser("handoff"); s.add_argument("id"); s.add_argument("--to", default="any")
    s = sub.add_parser("resume"); s.add_argument("id", nargs="?"); s.add_argument("--abort", action="store_true"); s.add_argument("--readback")
    s = sub.add_parser("arch"); s.add_argument("action", choices=["check", "baseline", "drift", "impact"]); s.add_argument("path", nargs="?")
    s = sub.add_parser("scan"); s.add_argument("kind", choices=["secrets", "pii", "leaks"]); s.add_argument("paths", nargs="*")
    s.add_argument("--changed", action="store_true"); s.add_argument("--all", action="store_true")
    s = sub.add_parser("research"); s.add_argument("action", choices=["new", "check"]); s.add_argument("arg"); s.add_argument("--task")
    s = sub.add_parser("blocker"); s.add_argument("id"); s.add_argument("--log", required=True); s.add_argument("--title", default="")
    s = sub.add_parser("knowledge"); s.add_argument("action", choices=["add", "list", "stale"]); s.add_argument("fact", nargs="?", default="")
    s.add_argument("--source", default=""); s.add_argument("--confidence", default="M"); s.add_argument("--tags", default=""); s.add_argument("--expires", default="")
    s = sub.add_parser("debt"); s.add_argument("action", choices=["add", "list"]); s.add_argument("title", nargs="?", default="")
    s.add_argument("--impact", type=int, default=3); s.add_argument("--effort", type=int, default=3); s.add_argument("--area", default=""); s.add_argument("--interest", default="medium")
    s = sub.add_parser("evidence"); s.add_argument("action", choices=["add", "bundle", "verify"]); s.add_argument("id"); s.add_argument("file", nargs="?"); s.add_argument("--kind", default="artifact")
    s = sub.add_parser("release"); s.add_argument("action", choices=["prepare", "tag"]); s.add_argument("version")
    s = sub.add_parser("eval"); s.add_argument("action", choices=["run"]); s.add_argument("--agent", required=True)
    s = sub.add_parser("upgrade"); s.add_argument("--from", dest="src"); s.add_argument("--dry-run", action="store_true")
    s.add_argument("--rollback", nargs="?", const="", default=None, help="restore the latest (or given) pre-upgrade snapshot")
    s = sub.add_parser("eject", help="remove the harness, keep tasks/ADRs/docs as plain files (dry run unless --yes)"); s.add_argument("--yes", action="store_true")
    s = sub.add_parser("migrate", help="state-schema migrations"); s.add_argument("--dry-run", action="store_true")
    sub.add_parser("compat", help="kit ↔ state schema ↔ Python compatibility matrix")
    import commands as cmds
    cmds.register(sub)
    plugins = load_plugins()
    for p in plugins:
        for name in getattr(p, "COMMANDS", {}):
            sub.add_parser(name)
    a = ap.parse_args(argv)
    os.environ.setdefault("AIDLC_TRACE_ID", f"t-cli-{os.getpid()}")
    try:
        dispatch(a, plugins)
    except TransitionError as e:
        raise SystemExit(f"❌ {e}")


def dispatch(a, plugins) -> None:
    import commands as cmds
    import extras as ex
    if cmds.handle(a):
        return
    c = a.cmd
    if c is None or c == "guide":
        ex.guide()
        return
    if c == "next":
        c = a.cmd = "build-and-test"
    if c == "readiness":
        ex.readiness(a.tasks, a.ratchet, a.check_name)
    elif c == "garden":
        ex.garden(a.tasks)
    elif c == "retro":
        ex.retro(a.days)
    elif c == "learn":
        ex.learn(a.action, a.text, a.section, a.source, a.item, not a.harmful)
    elif c == "llms-txt":
        ex.llms_txt()
    elif c == "init":
        gv.init(a.force, a.quick, a.remediate)
    elif c == "doctor":
        if a.repair:
            import lifecycle
            fixes = lifecycle.repair(a.yes)
            for f in fixes:
                say(f"  {'🔧' if a.yes else '•'} {f}")
            say("✅ installation healthy" if not fixes else ("✅ repaired" if a.yes else f"{len(fixes)} fix(es). Re-run with --yes"))
            sys.exit(0)
        sys.exit(gv.doctor())
    elif c == "analyze":
        s = an.run_analysis()
        say(json.dumps(s, indent=2))
    elif c == "onboard":
        gv.onboard("print" if a.print else "interactive" if a.interactive else "status", a.link)
    elif c == "plan":
        if not a.validate and not a.request:
            raise SystemExit("usage: aidlc plan \"<request>\" | --validate")
        plan(a)
    elif c == "build-and-test":
        for i in range(max(1, a.loop)):
            say(f"━━ build-and-test next ({i + 1}/{a.loop}) ━━")
            ctx = pl.run(task=a.task, headless=a.run, agent_override=a.agent, allow_duplicate=a.allow_duplicate or None,
                         verify_mode="worktree" if a.worktree_verify else None)
            for p in plugins:
                if hasattr(p, "on_run"):
                    p.on_run(ctx)
            if ctx.get("state") == "halted" and ctx.get("task"):
                sys.exit(3)                      # a task halted or was blocked: fail CI and scripts instead of passing quietly
            if ctx.get("state") != "complete" or not a.run:
                break
            a.task = None
    elif c == "task":
        if a.action == "new":
            if not a.title:
                a.title = a.id
            if not a.title:
                raise SystemExit("usage: aidlc task new --title '...' (or positional)")
        elif a.action != "list" and not a.id:
            raise SystemExit("task id required")
        task_cmd(a)
    elif c == "export":
        import export as exm
        sys.exit(exm.run(a))
    elif c == "context":
        pkg = cx.build_package(a.id, a.budget)
        say(f"✅ {a.id}: ≈{pkg['used_tokens']}/{pkg['budget_tokens']} tokens, {len(pkg['items'])} items, "
            f"{len(pkg['on_demand'])} on demand, {len(pkg['warnings'])} warnings → context-package.md")
        for w in pkg["warnings"]:
            say(f"   ⚠️ {w}")
    elif c == "compact":
        say(json.dumps(cx.compact(a.id, a.keep)))
    elif c == "verify":
        st = task_status(a.id)
        if st in {"executing", "implemented"}:
            transition(a.id, "implemented" if st == "executing" else "implemented", "", "manual verify")
            transition(a.id, "verifying", "", "manual verify")
        rec = vf.verify(a.id, "worktree" if a.worktree else "in-place")
        if task_status(a.id) == "verifying":
            transition(a.id, "verified" if rec["verified"] else "executing", "", "; ".join(rec["reasons"]) or "verified")
        say(f"{'✅ VERIFIED' if rec['verified'] else '❌ NOT VERIFIED'} {a.id}: " + "; ".join(rec["reasons"]) + "  (test-report.md)")
        sys.exit(0 if rec["verified"] else 1)
    elif c == "review":
        review(a)
    elif c == "approve":
        if a.from_pr is not None:
            import collab
            r = collab.approve_from_pr(a.target, a.from_pr or None)
            say(f"✅ {a.target} approved from PR #{r['pr']} by {', '.join(r['approvers'])}" if r["ok"] else f"❌ not approved: {r['why']}")
            sys.exit(0 if r["ok"] else 1)
        if not a.by:
            raise SystemExit("❌ --by human:<name> is required")
        gv.approve(a.scope or "all" if a.target == "plan" else a.target, a.by, a.reject, a.reason, a.yes, explain=a.explain, commit=a.commit)
    elif c == "gate-override":
        gv.gate_override(a.id, a.gate, a.by, a.reason, a.yes)
    elif c == "status":
        gv.status()
    elif c == "explain":
        gv.explain(a.target)
    elif c == "handoff":
        d = pl.write_handoff(a.id, a.to)
        say((task_dir(a.id) / "handoff.yaml").read_text())
    elif c == "resume":
        resume(a)
    elif c == "sync":
        gv.sync()
    elif c == "audit":
        r = gv.audit()
        sys.exit(0 if all(ch["ok"] or ch["severity"] in {"info", "medium"} for ch in r["checks"]) else 1)
    elif c == "visualize":
        import dashboard
        out = dashboard.build()
        import board
        import health
        b = board.write_html(board.collect())
        h = health.write_html(health.collect())
        import report
        report.write(quiet=True)
        say(f"🗂  board → {b}\n🩺 health → {h}")
        say(f"✅ diagrams → .aidlc/state/visuals/ · control centre → {out}")
    elif c == "arch":
        g = an.module_graph(gv.tracked_files())
        if a.action == "check":
            r = an.fitness(g)
            write_json(STATE / "analysis" / "fitness.json", r)
            for v in r["violations"]:
                say(f"  ❌ {v}")
            say("✅ architecture fitness OK" if r["ok"] else f"{len(r['violations'])} violations")
            sys.exit(0 if r["ok"] else 1)
        if a.action == "baseline":
            write_json(STATE / "analysis" / "architecture-baseline.json",
                       {"ts": now(), "edges": sorted(f"{x} -> {y}" for x, ys in an.collapse(g).items() for y in ys)})
            say("✅ architecture baseline saved (accept via ADR)")
        if a.action == "drift":
            d = an.drift(g)
            say(json.dumps(d, indent=2))
            sys.exit(0 if not d["added"] and not d["removed"] else 1)
        if a.action == "impact":
            say(json.dumps(an.impact(a.path or "."), indent=2))
    elif c == "scan" and a.kind == "leaks":
        import integrity
        sys.exit(1 if integrity.scan_leaks(a.paths) else 0)
    elif c == "scan":
        files = a.paths or (vf.changed_files(load_config()["base_branch"]) if a.changed else gv.tracked_files())
        files = [f for f in files if not f.startswith(".aidlc/policy/")]
        res = gv.scan(a.kind, files)
        for r in res:
            say(f"  ❌ {r['file']}:{r['line']} {r['type']} {r['match']}")
        say(f"{'✅ no ' + a.kind + ' found' if not res else str(len(res)) + ' findings'} in {len(files)} files")
        sys.exit(1 if res else 0)
    elif c == "research":
        gv.research_new(a.arg, a.task) if a.action == "new" else sys.exit(gv.research_check(a.arg))
    elif c == "blocker":
        gv.blocker(a.id, a.log, a.title)
    elif c == "knowledge":
        gv.knowledge(a.action, a.fact, a.source, a.confidence, a.tags, a.expires)
    elif c == "debt":
        gv.debt(a.action, a.title, a.impact, a.effort, a.area, a.interest)
    elif c == "evidence" and a.action == "bundle":
        import integrity
        b = integrity.bundle(a.id)
        say(f"✅ evidence bundle sealed for {a.id}: ledger #{b['ledger_seq']} {b['ledger_chk'][:12]} · {len(b['artifacts'])} artifacts · signed={b['signed']}")
    elif c == "evidence" and a.action == "verify":
        import integrity
        ok, probs = integrity.verify_bundle(a.id)
        for pr in probs:
            say(f"  ❌ {pr}")
        say("✅ evidence bundle intact" if ok else "❌ evidence bundle does not verify")
        sys.exit(0 if ok else 1)
    elif c == "evidence":
        say(json.dumps(store_evidence(a.id, Path(a.file).resolve(), a.kind), indent=2))
    elif c == "release":
        gv.release(a.action, a.version)
    elif c == "snapshot":
        gv.snapshot()
    elif c == "restore":
        gv.restore(a.file)
    elif c == "eval":
        gv.eval_run(a.agent)
    elif c == "upgrade":
        import lifecycle
        if a.rollback is not None:
            r = lifecycle.rollback(a.rollback or None)
            say(f"✅ rolled back to {r['version']} (schema {r['schema']}) from {Path(r['restored']).name}")
            return
        if not a.src:
            raise SystemExit("❌ --from <kit dir> required")
        new_cli = Path(a.src).resolve() / ".aidlc" / "cli" / "aidlc.py"
        if (not os.environ.get("AIDLC_UPGRADE_DELEGATED") and new_cli.exists()
                and new_cli.resolve() != Path(__file__).resolve()
                and (new_cli.parent / "lifecycle.py").read_bytes() != (Path(__file__).parent / "lifecycle.py").read_bytes()):
            # v4 fix B7: run the NEW kit's upgrader against this project, so one `upgrade` is enough (it used to need two:
            # the first pass ran the old upgrader, which did not know the new kit's files).
            env = {**os.environ, "AIDLC_ROOT": str(ROOT), "AIDLC_UPGRADE_DELEGATED": "1"}
            sys.exit(subprocess.run([sys.executable, str(new_cli), "upgrade", "--from", a.src] + (["--dry-run"] if a.dry_run else []),
                                    cwd=ROOT, env=env).returncode)
        r = lifecycle.upgrade(a.src, a.dry_run)
        if not r["ok"]:
            for p in r["problems"][:20]:
                say(f"  ❌ {p}")
            say(f"❌ upgrade stopped at '{r['stage']}'" + (f"; rolled back from {r['rolled_back']}" if r.get("rolled_back") else ""))
            sys.exit(1)
        for p in r["plan"][:40]:
            say(f"  {p['action']:<28} {p['file']}")
        for m in r["migrations"]:
            say(f"  migrate schema {m['from']} → {m['to']}: {m['doc'][:90]}")
        say(f"{'🔎 dry run: ' if r.get('dry_run') else '✅ '}{r['from']} → {r['to']}, {len(r['plan'])} file(s)" +
            (f". Snapshot: {Path(r['snapshot']).name} (undo: ./aidlc upgrade --rollback)" if r.get("snapshot") else ""))
    elif c == "eject":
        import lifecycle
        r = lifecycle.eject(dry_run=not a.yes)
        for x in r["removed"]:
            say(f"  {'removed' if a.yes else 'would remove'} {x}")
        for x in r["unwired"]:
            say(f"  {'unwired' if a.yes else 'would unwire'} {x}")
        say(f"kept: {', '.join(r['kept'])}")
        say("✅ ejected (see .aidlc/EJECTED.md)" if a.yes else "dry run. Re-run with --yes to eject")
    elif c == "migrate":
        import lifecycle
        r = lifecycle.migrate(a.dry_run)
        for m in r["steps"]:
            say(f"  {m['from']} → {m['to']}: {m['doc'][:90]}" + "".join(f"\n     - {d}" for d in m["done"]))
        say(f"✅ state schema {r['from']} → {r['to']}" if r["steps"] else f"✅ state schema already {r['to']}")
    elif c == "compat":
        import lifecycle
        say(lifecycle.compat_matrix())
    elif c == "lock":
        if is_agent_session():
            raise SystemExit("❌ re-locking the framework is human-only")
        gv.write_lock()
        say("✅ framework.lock updated (record an ADR for framework changes)")
    elif c == "pause":
        (STATE / "STOP").write_text(f"paused by {os.environ.get('AIDLC_AGENT') or gv.human_identity()} at {now()}\n")
        event("block", "blocked", "", "pause")
        say("⛔ paused: agents halt at the next step; guard.py blocks mutating tools")
    elif c == "unpause":
        gv._require_human(a.by, a.yes)
        (STATE / "STOP").unlink(missing_ok=True)
        event("block", "ok", "", "unpause", by=a.by)
        say("▶ unpaused")
    elif c == "self-test":
        import features
        sys.exit(features.run_selftests())
    else:
        for p in plugins:
            if c in getattr(p, "COMMANDS", {}):
                p.COMMANDS[c](a)


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.stderr.close()

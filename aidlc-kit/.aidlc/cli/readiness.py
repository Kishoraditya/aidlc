"""readiness.py: AI-readiness of a repository, deterministic, on nine pillars.

An **AI-ready repository** lets an agent safely and efficiently do engineering work without the developer
reconstructing context, workflows, constraints, environment or verification by hand.

    Understand · Specify · Plan · Execute · Verify · Secure · Deliver · Operate · Improve

Every check is a deterministic predicate with a fix hint and an effort estimate. Some checks are
**critical blockers** (they cap the level at 2 and appear first): no tests, secrets in the repo, runtimes
missing, unsafe database reset, no sandbox strong enough for the autonomy in use, environment not
reproducible. ``--tasks`` drafts remediation tasks whose acceptance test is ``aidlc readiness --check
"<check>"``; ``--ratchet`` fails CI when the score drops. LLM scoring is avoided on purpose: it can differ
run to run, and a gate must not.
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path, PurePosixPath

from core import AIDLC, LOCAL, ROOT, STATE, TASKS, git, load_all_tasks, load_config, match_any, new_task, now, project_files, read_json, say, write_json

PILLARS = ["Understand", "Specify", "Plan", "Execute", "Verify", "Secure", "Deliver", "Operate", "Improve"]
LEVELS = {1: "Ad-hoc", 2: "Assisted", 3: "Structured", 4: "Governed autonomy", 5: "Autonomous-ready"}
TEST_RX = re.compile(r"(^|/)(tests?|__tests__|spec)/|_test\.|\.test\.|\.spec\.|(^|/)test_")


def _any(files: set[str], globs: list[str]) -> bool:
    return any(match_any(f, globs) for f in files)


def _safe(fn, default=False):
    try:
        return fn()
    except Exception:
        return default


def collect() -> list[dict]:
    """All checks: {pillar, check, ok, fix, critical, effort_h, risk}."""
    import governance as gv
    files = set(project_files())
    allf = set(project_files()) | set(__import__("core").tracked_files())
    cfg = load_config()
    agents_md = (ROOT / "AGENTS.md").read_text() if (ROOT / "AGENTS.md").exists() else ""
    pc = (STATE / "project-context.md").read_text() if (STATE / "project-context.md").exists() else ""
    arch = (STATE / "architecture.md").read_text() if (STATE / "architecture.md").exists() else ""
    filled, total = gv.onboard_completeness()
    code = [f for f in files if PurePosixPath(f).suffix in {".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".kt", ".cs", ".rb", ".php"}]
    tests = [f for f in code if TEST_RX.search(f)]
    req = [g for g in cfg["gates"] if g.get("required")]
    tasks = load_all_tasks()
    live = [t for t in tasks.values() if t["status"] not in {"dropped", "done"}]
    co = (ROOT / ".github" / "CODEOWNERS").read_text() if (ROOT / ".github" / "CODEOWNERS").exists() else ""
    adrs = list((STATE / "decisions").glob("ADR-*.md")) if (STATE / "decisions").exists() else []
    env_cfg = read_json(AIDLC / "config" / "environment.json", None)
    diag = read_json(LOCAL / "env" / "diagnose.json", None) or (_safe(lambda: __import__("envlife").diagnose(quiet=True), None))
    repro = read_json(STATE / "analysis" / "reproducibility.json", None)
    import sandbox
    strength = sandbox.STRENGTH.get(_safe(sandbox.best_backend, "rlimit"), 1)
    order = ["L0", "L1", "L2", "L3", "L4"]
    max_auto = max([order.index(str(t.get("autonomy") or "L2")) for t in live if str(t.get("autonomy") or "L2") in order] or [2])
    max_auto = min(max_auto, order.index(str((cfg.get("autonomy") or {}).get("max", "L4"))))
    st = read_json(LOCAL / "sandbox" / "selftest.json", {}) or {}
    ci = read_json(AIDLC / "intelligence" / "ci.json", None) or _safe(lambda: __import__("ci").inspect(quiet=True), {}) or {}
    reset_cmds = " ".join(str(c) for c in ((env_cfg or {}).get("lifecycle") or {}).get("reset", []))
    unsafe_reset = bool(reset_cmds) and not re.search(r"AIDLC_DB|COMPOSE_PROJECT_NAME|AIDLC_SQLITE|test", reset_cmds)
    drift = read_json(STATE / "drift.json", {}) or {}
    bench = read_json(STATE / "bench.json", {}) or {}
    instr = _safe(lambda: __import__("instructions").check(), {"findings": []})
    bad_instr = [f for f in instr["findings"] if f["type"] in {"conflict", "command-conflict", "relaxes-non-overridable", "package-manager-conflict"}]
    envs = (cfg.get("deploy") or {}).get("environments") or {}
    envs = {e.get("name"): e for e in envs if isinstance(e, dict)} if isinstance(envs, list) else envs
    deploy_prod = envs.get("production", {})
    playbook = STATE / "knowledge" / "playbook.jsonl"
    retros = sorted((STATE / "retros").glob("retro-*.md")) if (STATE / "retros").exists() else []
    intel_ok = _safe(lambda: read_json(AIDLC / "intelligence" / "repository.json", {}).get("structural_hash")
                     == __import__("intel").structural_hash(project_files()))
    secrets = _safe(lambda: gv.scan("secrets", [f for f in files][:3000]), [])
    C = []

    def c(pillar, check, ok, fix, critical=False, effort_h=2, risk="low"):
        C.append({"pillar": pillar, "check": check, "ok": bool(ok), "fix": fix, "critical": critical and not ok, "effort_h": effort_h, "risk": risk})

    # 1 Understand
    c("Understand", "AGENTS.md is a short map (≤150 lines)", agents_md and agents_md.count("\n") <= 150, "Keep AGENTS.md a table of contents; move detail to .aidlc/process/", effort_h=1)
    c("Understand", "project-context.md filled", pc and pc.count("<") < 5, "Fill .aidlc/state/project-context.md (product, stack, commands)", effort_h=1)
    c("Understand", "repository intelligence current", intel_ok, "Run ./aidlc intel build", effort_h=0.1)
    c("Understand", "architecture.md filled", arch and arch.count("<") < 6, "Fill .aidlc/state/architecture.md (aidlc-architecture skill)", effort_h=3)
    c("Understand", "enterprise context ≥ 50% answered", total and filled / total >= 0.5, "Run ./aidlc onboard --print and ask the owners", effort_h=4)
    c("Understand", "llms.txt index for agents", "llms.txt" in allf or (ROOT / "llms.txt").exists(), "Run ./aidlc llms-txt", effort_h=0.1)
    # 2 Specify
    c("Specify", "tasks have runnable acceptance criteria", all(gv._plan_ready(t) for t in live) if live else True, "Fill acceptance.json (EARS + verify)", effort_h=1)
    c("Specify", "env vars documented in .env.example", diag and not (diag.get("env_vars") or {}).get("undocumented"), "Add every variable name to .env.example", effort_h=0.5)
    c("Specify", "contract baseline recorded", (AIDLC / "intelligence" / "interfaces.json").exists() or not _safe(lambda: __import__("contracts").scan(), {}),
      "Run ./aidlc contracts baseline (and accept it in a PR)", effort_h=0.5)
    c("Specify", "≥ 1 accepted ADR", any(re.search(r"(?im)^status:\s*accepted", a.read_text()) for a in adrs), "Accept ADR-0001 (human)", effort_h=0.5)
    # 3 Plan
    c("Plan", "task graph valid", not _safe(lambda: __import__("ready").check(__import__("ready").load_tasks()), ["error"]), "Fix cycles/unknown deps (ready.py --check)", effort_h=0.5)
    c("Plan", "tasks declare touches", all(t["touches"] for t in live) if live else True, "Set touches on every task", effort_h=0.5)
    c("Plan", "tasks sized ≤ 3 mandates", all(int(t.get("size_mandates") or 1) <= 3 for t in live), "Split large tasks (SPIDR)", effort_h=1)
    # 4 Execute
    c("Execute", "runtimes and package managers available", diag and not diag.get("blockers"), "Install what `./aidlc env diagnose` lists", critical=True, effort_h=1, risk="medium")
    c("Execute", "environment lifecycle configured", bool(env_cfg and (env_cfg.get("lifecycle") or {}).get("bootstrap")), "Run ./aidlc env diagnose --write and review it", effort_h=1)
    c("Execute", "environment reproducible from a clean checkout", (repro or {}).get("ok", None) is not False,
      "Fix what `./aidlc env verify` reports", critical=True, effort_h=3, risk="medium")
    c("Execute", "dev environment declared (lockfile + container/devcontainer/Nix)",
      _any(files, ["**/poetry.lock", "**/uv.lock", "**/package-lock.json", "**/pnpm-lock.yaml", "**/yarn.lock", "**/go.sum", "**/Cargo.lock", "**/requirements*.txt"])
      and _any(files, [".devcontainer/*", "**/Dockerfile*", "flake.nix", "devbox.json", "**/compose*.y*ml"]), "Commit a lockfile and a devcontainer/Dockerfile", effort_h=3)
    c("Execute", f"sandbox strong enough for autonomy {order[max_auto]}", strength >= sandbox.settings()["profiles"][sandbox.profile_for(order[max_auto])]["min_strength"],
      "Install bubblewrap or Docker (or lower autonomy)", critical=max_auto >= 3, effort_h=1, risk="medium")
    c("Execute", "database reset is isolated per task (safe)", not unsafe_reset, "Make lifecycle.reset use $AIDLC_DB / $COMPOSE_PROJECT_NAME (never a shared or prod database)",
      critical=True, effort_h=1, risk="high")
    # 5 Verify
    c("Verify", "tests exist", bool(tests), "Add a test suite (start with the critical workflows)", critical=True, effort_h=6, risk="medium")
    c("Verify", "test files ≥ 25% of code files", code and len(tests) / max(1, len(code) - len(tests)) >= 0.25, "Raise test coverage of modules", effort_h=8)
    c("Verify", "required unit gate configured", any(g["name"].startswith("unit") for g in req), "Configure the unit gate in .aidlc/config.json", effort_h=0.5)
    c("Verify", "≥ 3 required gates", len(req) >= 3, "Make lint/typecheck/security gates required", effort_h=1)
    c("Verify", "no open flaky tests", not (read_json(STATE / "flaky.json", {}) or {}), "Fix or quarantine flaky tests (flaky.json)", effort_h=2)
    c("Verify", "CI present", bool(ci.get("provider")), "Add CI: it stays the authority", effort_h=2)
    c("Verify", "CI checks reproduced by local gates", not (ci.get("alignment") or {}).get("ci_checks_not_run_locally"), "Add CI-only checks as local gates (./aidlc ci inspect)", effort_h=1)
    # 6 Secure
    c("Secure", "no secrets in tracked files", not secrets, "Remove and rotate exposed secrets", critical=True, effort_h=1, risk="high")
    c("Secure", "guardrails installed (guard + hooks + capabilities)", (AIDLC / "policy" / "guard.py").exists() and (ROOT / ".claude" / "settings.json").exists()
      and (AIDLC / "policy" / "capabilities.json").exists(), "Install the kit's policy + hooks", effort_h=0.5)
    c("Secure", "sandbox self-test passed (network + credentials)", st.get("results", {}).get("network blocked") and st.get("results", {}).get("credentials scrubbed"),
      "Run ./aidlc sandbox test", effort_h=0.2)
    c("Secure", "no instruction conflicts", not bad_instr, "Resolve ./aidlc instructions --check findings", effort_h=1)
    c("Secure", "CODEOWNERS has real owners", co and "@OWNER" not in co, "Replace @OWNER placeholders", effort_h=0.3)
    c("Secure", "SECURITY.md present", (ROOT / "SECURITY.md").exists(), "Add SECURITY.md", effort_h=0.3)
    # 7 Deliver
    c("Deliver", "PR template + union merge for AI-DLC logs", (ROOT / ".github" / "PULL_REQUEST_TEMPLATE.md").exists() and (ROOT / ".gitattributes").exists()
      and "merge=union" in (ROOT / ".gitattributes").read_text(), "Install the kit's .github and .gitattributes", effort_h=0.3)
    c("Deliver", "production deploy plan configured (health + smoke)", deploy_prod.get("health") and deploy_prod.get("smoke"),
      "Add deploy.environments.production.health/smoke to config (./aidlc deploy plan)", effort_h=2)
    c("Deliver", "releases tagged", bool(git("describe", "--tags", "--abbrev=0")), "Tag releases so rollback has a target", effort_h=0.2)
    # 8 Operate
    c("Operate", "logging convention documented", "logging" in (pc + agents_md).lower(), "Document the logging helper/fields in project-context Conventions", effort_h=0.5)
    c("Operate", "operational feedback connected (alerts/incidents ingested or dashboards linked)",
      (STATE / "ops" / "incidents.jsonl").exists() or bool(deploy_prod.get("dashboards") or deploy_prod.get("alerts")), "Run ./aidlc ops ingest <export> or link dashboards", effort_h=2)
    c("Operate", "work recorded as events", bool(list(TASKS.glob("*/events.jsonl"))) if TASKS.exists() else False, "Run work through ./aidlc build-and-test next", effort_h=0.1)
    c("Operate", "audit run", (STATE / "audit" / "latest.json").exists(), "Run ./aidlc audit", effort_h=0.1)
    # 9 Improve
    c("Improve", "no high-severity drift", not any(f["severity"] == "high" for f in drift.get("findings", [])) and bool(drift), "Run ./aidlc drift scan and propose fixes", effort_h=2)
    c("Improve", "harness bench ≥ 80% on this machine", bench.get("pass_rate", 0) >= 80, "Run ./aidlc bench and fix failures", effort_h=1)
    c("Improve", "playbook in use", playbook.exists() and playbook.read_text().strip() != "", "Add lessons with ./aidlc learn add", effort_h=0.2)
    from datetime import date, timedelta
    cutoff = (date.today() - timedelta(days=30)).isoformat()
    c("Improve", "retrospective in the last 30 days", any(p.stem.replace("retro-", "")[:10] >= cutoff for p in retros), "Run ./aidlc retro", effort_h=0.5)
    c("Improve", "repository calibrated", (AIDLC / "config" / "calibration.json").exists(), "Run ./aidlc calibrate", effort_h=0.2)
    return C


def score(checks: list[dict]) -> dict:
    passed = sum(c["ok"] for c in checks)
    pct = round(100 * passed / max(1, len(checks)))
    level = 1 + sum(pct >= t for t in (20, 40, 60, 80))
    crit = [c for c in checks if c["critical"]]
    if crit:
        level = min(level, 2)
    return {"score": pct, "level": level, "level_name": LEVELS[level], "critical_blockers": [c["check"] for c in crit],
            "recommended_max_autonomy": {1: "L0", 2: "L1", 3: "L2", 4: "L3", 5: "L4"}[level]}


def readiness(write_tasks: bool = False, ratchet: bool = False, check_name: str | None = None, quiet: bool = False) -> dict:
    checks = collect()
    if check_name:
        hit = [c for c in checks if c["check"].lower() == check_name.lower() or check_name.lower() in c["check"].lower()]
        ok = bool(hit) and all(c["ok"] for c in hit)
        say(f"{'✅' if ok else '❌'} {check_name}: {'passes' if ok else 'fails' if hit else 'unknown check'}")
        raise SystemExit(0 if ok else 1)
    s = score(checks)
    pillars = {p: {"passed": sum(c["ok"] for c in checks if c["pillar"] == p), "total": sum(1 for c in checks if c["pillar"] == p),
                   "checks": [{k: c[k] for k in ("check", "ok", "fix", "critical", "effort_h")} for c in checks if c["pillar"] == p]} for p in PILLARS}
    rec = {"ts": now(), **s, "pillars": pillars, "blockers": s["critical_blockers"]}
    prev = read_json(STATE / "readiness.json", {}) or {}
    write_json(STATE / "readiness.json", rec)
    if not quiet:
        say(f"Agent readiness: {s['score']}% → level {s['level']} ({s['level_name']}). Recommended max autonomy: {s['recommended_max_autonomy']}")
        for p in PILLARS:
            x = pillars[p]
            say(f"  {'█' * x['passed']}{'░' * (x['total'] - x['passed'])}  {p:<10} {x['passed']}/{x['total']}")
        if s["critical_blockers"]:
            say("  Critical blockers:")
            for c in [c for c in checks if c["critical"]]:
                say(f"   ⛔ {c['check']} → {c['fix']}")
        for c in [c for c in checks if not c["ok"] and not c["critical"]][:10]:
            say(f"   ✗ {c['check']} → {c['fix']}")
    if write_tasks:
        made = []
        existing = {str(t.get("title")) for t in load_all_tasks().values()}
        for c in sorted([c for c in checks if not c["ok"]], key=lambda c: (not c["critical"], c["effort_h"]))[:10]:
            title = f"Readiness: {c['check']}"[:70]
            if title in existing:
                continue
            made.append(new_task(title, "chore", 1 if c["effort_h"] <= 4 else 2, {"low": "S", "medium": "M", "high": "L"}[c["risk"]],
                                 goal=f"Make the repository AI-ready: {c['check']} ({c['pillar']}). Fix: {c['fix']}",
                                 criteria=[{"ears": f"WHEN readiness is evaluated THE check '{c['check']}' SHALL pass",
                                            "verify": f"./aidlc readiness --check \"{c['check']}\""},
                                           {"ears": "IF the change touches code THEN THE required gates SHALL still pass", "kind": "failure",
                                            "verify": "./aidlc scan secrets --changed"}],
                                 front={"estimate_h": c["effort_h"], "readiness_check": c["check"]}))
        say(f"✅ {len(made)} draft remediation task(s): {', '.join(made) or '-'} (critical first). Gate 1 applies.")
    if ratchet and prev and s["score"] < prev.get("score", 0):
        say(f"❌ readiness dropped {prev['score']}% → {s['score']}% (ratchet)")
        raise SystemExit(1)
    return rec

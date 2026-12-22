"""harness.py: aidlc as a harness. Deterministic loops around the few model calls that rules cannot replace (v4).

    ./aidlc harness agents                       which agent CLIs are installed, and the adapter for each
    ./aidlc harness setup --builder claude [--reviewer codex] [--planner …]
                                                 register adapters as agents in .aidlc.local/config.json (your machine)
    ./aidlc harness run [--task T | --batch] [--rounds 2] [--parallel 3]
                                                 build → verify → evaluate → fix loop (≤ rounds) → one human review
    ./aidlc harness decisions                    every decision point: the rule that decides it, and the model fallback

Architecture (Stripe's "blueprints": fixed steps plus agent steps; Shopify Roast: replace AI steps by code once
they are understood):

    select ─ deps ─ context+boundary ─ isolate ─ [BUILD: agent] ─ verify ─ evaluate(rules ⊕ [REVIEW: model]) ─┐
       ▲                                                                                                      │
       └────────── fix loop: findings → feedback.md → [BUILD] again, at most `rounds` times ◄─ changes/block ─┘
                                                                         pass → approval request (human)

Only the bracketed steps call a model. Everything else is the existing deterministic pipeline (build-and-test),
the fast lane for batches, the evaluator's rules, budgets and sandbox profiles. State lives in the task folders
and the run journal, so a crash resumes (`./aidlc resume`); see process/42 for why this is not Temporal.

Which open-source harness: the outer loop is aidlc's own pipeline (governance is the point, and no existing harness
binds approvals to evidence). For the inner build step it drives an existing coding agent through an adapter:
Claude Code, Codex, Gemini CLI, Aider, OpenCode, Goose, Cursor agent, Amp, OpenHands, mini-SWE-agent. With none
installed it falls back to `microagent.py`, a stdlib port of mini-SWE-agent's loop. We build on those projects
instead of writing another agent: they improve weekly, and aidlc stays the layer that governs them.
"""
from __future__ import annotations

import json
import shutil

from core import LOCAL, load_config, say, task_dir, task_status

# Adapter command lines read the prompt (task card + rules) on stdin. Flags come from each tool's docs (2026-12).
# v4.1: `harness flags` checks them against the installed CLI's --help. Checked on 2026-12-19 (flags only, no model
# call, no key): claude 2.1.353, codex-cli 0.179.0 (dropped --full-auto, now --sandbox workspace-write), gemini 0.74.1,
# opencode 1.19.6, amp 0.0.1797681644, mini-swe-agent 3.1.0. Not checked: aider (failed to install on Python 3.13),
# goose, cursor-agent, openhands. A live build through each adapter still needs your own account and key.
ADAPTERS = {
    "claude": {"bin": "claude", "family": "anthropic", "cmd": "claude -p --permission-mode acceptEdits --output-format text",
               "note": "Claude Code headless (-p); reads the prompt on stdin"},
    "codex": {"bin": "codex", "family": "openai", "cmd": "codex exec --sandbox workspace-write -",
              "note": "OpenAI Codex CLI exec mode; '-' reads stdin (--full-auto was removed by 0.179)"},
    "gemini": {"bin": "gemini", "family": "google", "cmd": "gemini --yolo -p \"$(cat)\"", "note": "Gemini CLI non-interactive"},
    "aider": {"bin": "aider", "family": "any", "cmd": "aider --yes-always --no-auto-commits --message \"$(cat)\"",
              "note": "Aider; model from its own config or AIDER_MODEL"},
    "opencode": {"bin": "opencode", "family": "any", "cmd": "opencode run \"$(cat)\"", "note": "OpenCode non-interactive run"},
    "goose": {"bin": "goose", "family": "any", "cmd": "goose run -i -", "note": "Block's Goose; '-i -' reads instructions on stdin"},
    "cursor": {"bin": "cursor-agent", "family": "any", "cmd": "cursor-agent -p --force \"$(cat)\"", "note": "Cursor CLI agent"},
    "amp": {"bin": "amp", "family": "any", "cmd": "amp -x \"$(cat)\"", "note": "Sourcegraph Amp execute mode"},
    "openhands": {"bin": "openhands", "family": "any", "cmd": "openhands --headless -t \"$(cat)\"", "note": "OpenHands CLI headless"},
    "mini": {"bin": "mini", "family": "any", "cmd": "mini -y -t \"$(cat)\"", "note": "mini-SWE-agent (the loop microagent ports)"},
    "micro": {"bin": None, "family": "model", "cmd": "python3 .aidlc/cli/microagent.py",
              "note": "built in: mini-SWE-agent-style loop over providers.py (needs models.roles.builder)"},
}

DECISIONS = [
    ("which task next", "rules: ready + dependencies integrated + no file overlap + autonomy level (ready.py, fast.select)", "none"),
    ("is the plan detailed enough", "rules: planq (sections by risk, criteria, targeted verify, touches)", "none"),
    ("write the plan text", "a human or agent writes it; checked by planq", "planner model (fast plan), ≤2 lint feedback rounds"),
    ("which files are context", "rules: touches, imports, BM25, code graph (retrieval.py)", "embeddings when configured (ranking only)"),
    ("may this file be written", "rules: touches + test plan (taskbound.check_path)", "none: a plan change by a human"),
    ("implement", "-", "builder agent / model (the only open-ended step)"),
    ("did it work", "rules: gates + each criterion's verify command (verify.py)", "none"),
    ("were tests weakened / scope crept", "rules: quality.test_integrity, evaluator scope veto", "none"),
    ("is the change good", "rules first (evaluator.deterministic)", "reviewer model panel (correctness, security, scope)"),
    ("why did it fail", "rules: classify_failure (env, flaky, rate limit, code defect…)", "triage model only when 'unknown'"),
    ("retry or stop", "rules: failure class + rounds left + budgets (execution.py)", "none"),
    ("merge it", "-", "human only (Gate 2), or the human-chosen auto-approval policy for XS"),
]


def installed() -> list[dict]:
    rows = []
    for name, a in ADAPTERS.items():
        path = shutil.which(a["bin"]) if a["bin"] else None
        ok = bool(path) if a["bin"] else _micro_ready()
        rows.append({"adapter": name, "installed": ok, "path": path or ("built in" if not a["bin"] else ""), **a})
    return rows


def _micro_ready() -> bool:
    try:
        import providers
        r = providers.resolve("builder")
        return bool(r and r.get("configured"))
    except Exception:
        return False


def setup(builder: str, reviewer: str = "", planner: str = "", timeout: int = 1800) -> int:
    """Register adapters as agents in the developer layer (.aidlc.local/config.json); never the team config."""
    p = LOCAL / "config.json"
    cfg = json.loads(p.read_text()) if p.exists() else {}
    agents = cfg.setdefault("agents", {})
    for role, name in (("builder", builder), ("reviewer", reviewer), ("planner", planner)):
        if not name:
            continue
        if name not in ADAPTERS:
            raise SystemExit(f"❌ unknown adapter {name}: one of {', '.join(ADAPTERS)}")
        a = ADAPTERS[name]
        ent = agents.setdefault(name, {"command": a["cmd"], "family": a["family"], "roles": [], "timeout_s": timeout,
                                       "registry_id": "claude-code" if name == "claude" else name})
        if role not in ent["roles"]:
            ent["roles"].append(role)
        if role == "builder":
            cfg["default_agent"] = name
    if builder and reviewer and ADAPTERS[builder]["family"] == ADAPTERS[reviewer]["family"] and ADAPTERS[builder]["family"] not in {"any", "model"}:
        say(f"⚠️ builder and reviewer are the same model family ({ADAPTERS[builder]['family']}): self-preference bias")
    LOCAL.mkdir(exist_ok=True)
    p.write_text(json.dumps(cfg, indent=2) + "\n")
    say(f"✅ agents registered in .aidlc.local/config.json: {', '.join(k for k in agents)} (default builder: {cfg.get('default_agent')})")
    return 0


def _feedback(tid: str) -> str:
    """The findings a builder needs for the next round: failing checks and the evaluator's findings."""
    d = task_dir(tid)
    lines = []
    ver = json.loads((d / "verification.json").read_text()) if (d / "verification.json").exists() else {}
    for g in ver.get("gates", []):
        if g.get("required") and g.get("result") not in {"pass", "skipped", None}:
            lines.append(f"- gate {g.get('name')}: {g.get('result')} ({g.get('failure_class', '')}) {str(g.get('tail', ''))[-600:]}")
    for a in ver.get("acceptance", []):
        if a.get("result") != "pass":
            lines.append(f"- criterion {a.get('id')}: {a.get('result')} `{a.get('verify', '')}` {str(a.get('tail', ''))[-400:]}")
    ev = json.loads((d / "evaluation.json").read_text()) if (d / "evaluation.json").exists() else {}
    for f in ev.get("deterministic", []) + (ev.get("model") or {}).get("findings", []):
        if f.get("severity") in {"blocker", "major"}:
            lines.append(f"- review [{f['severity']}] {f['rule']}: {f['detail']}")
    return "\n".join(lines)


def run_task(tid: str | None, rounds: int, agent: str = "") -> int:
    """The single-task loop: build-and-test --run, then up to `rounds` fix rounds driven by the findings."""
    import pipeline as pl
    for rnd in range(rounds + 1):
        ctx: dict = {}
        try:
            ctx = pl.run(task=tid, headless=True, agent_override=agent or None) or {}
        except SystemExit as e:                   # halts surface as SystemExit in places; keep looping on our side
            if e.code not in (0, None):
                say(f"   (pipeline stopped: {e.code})")
        tid = tid or ctx.get("task")
        if not tid:
            say("Nothing to build (./aidlc status).")
            return 0
        st = task_status(tid)
        if st in {"awaiting_approval", "approved"}:
            say(f"✅ {tid}: verified and evaluated in {rnd + 1} round(s): waits for one human review")
            return 0
        if st in {"blocked", "failed", "dropped"} or rnd == rounds:
            fbf = task_dir(tid) / "feedback.md"
            say(f"⛔ {tid}: {st} after {rnd + 1} round(s). "
                + (f"Findings: {fbf}" if fbf.exists() else f"See its log: {task_dir(tid) / 'log.md'}"))
            return 2
        fb = _feedback(tid)
        if not fb:
            say(f"⛔ {tid}: {st}, and no finding to feed back (see its log)")
            return 2
        (task_dir(tid) / "feedback.md").write_text(f"# Round {rnd + 1} findings for {tid}\n\n{fb}\n", encoding="utf-8")
        say(f"↻ {tid}: round {rnd + 1} found {fb.count(chr(10)) + 1} problem(s); sending them back to the builder")
    return 2


def check_flags(timeout: int = 20) -> list[dict]:
    """v4.1: for each installed adapter, does `<bin> --help` still mention every flag (and enum value) our command uses?
    Agent CLIs change often; a renamed flag silently breaks headless builds. Run weekly (root CI) or before a release."""
    import re
    import subprocess
    rows = []
    for name, ad in ADAPTERS.items():
        exe = shutil.which(ad["bin"]) if ad["bin"] else None
        if not exe:                                  # full path: on Windows an npm-installed CLI is a .cmd file
            continue
        flags = re.findall(r"(?<!\S)(--?[A-Za-z][\w-]*)", ad["cmd"])
        values = re.findall(r"--[\w-]+\s+([A-Za-z][\w-]+)", ad["cmd"])      # enum values such as acceptEdits
        try:
            p = subprocess.run([exe, "--help"], capture_output=True, text=True, timeout=timeout)
            help_ = p.stdout + p.stderr
            sub = ad["cmd"].split()[1] if len(ad["cmd"].split()) > 1 and not ad["cmd"].split()[1].startswith("-") else ""
            if sub:                                  # flags of a subcommand live in `<bin> <sub> --help`
                q = subprocess.run([exe, sub, "--help"], capture_output=True, text=True, timeout=timeout)
                help_ += q.stdout + q.stderr
        except (OSError, subprocess.TimeoutExpired) as e:
            rows.append({"adapter": name, "ok": False, "missing": [], "error": type(e).__name__})
            continue
        missing = [f for f in flags if not re.search(r"(?<![\w-])" + re.escape(f) + r"(?![\w-])", help_)]
        missing += [v for v in values if v not in help_]
        rows.append({"adapter": name, "ok": not missing, "missing": missing, "checked": flags + values})
    return rows


def run(a) -> int:
    act = a.action
    if act == "flags":
        rows = check_flags()
        if getattr(a, "json", False):
            print(json.dumps(rows, indent=1))
        for r in rows if not getattr(a, "json", False) else []:
            say(f"  {'✅' if r['ok'] else '❌'} {r['adapter']:<10} " + (f"missing in --help: {', '.join(r['missing'])}" if r["missing"]
                else r.get("error") or f"{len(r['checked'])} flag(s) found in --help"))
        if not rows and not getattr(a, "json", False):     # --json prints only JSON
            say("  no adapter CLI is installed here: nothing to check (./aidlc harness agents)")
        return 1 if any(not r["ok"] for r in rows) else 0
    if act == "agents":
        for r in installed():
            say(f"  {'✅' if r['installed'] else '  '} {r['adapter']:<10} {r['family']:<10} {r['path'] or 'not installed':<28} {r['note']}")
        say("Register: ./aidlc harness setup --builder <adapter> [--reviewer <adapter>]   (commands: see harness.py ADAPTERS)")
        return 0
    if act == "decisions":
        say(f"  {'decision':<34} {'decided by (deterministic)':<74} model fallback")
        for d, rule, model in DECISIONS:
            say(f"  {d:<34} {rule:<74} {model}")
        return 0
    if act == "setup":
        return setup(a.builder or "", a.reviewer or "", a.planner or "")
    if act == "run":
        if a.batch:
            import fastmode
            return fastmode.go(max(1, a.parallel or 3), 1)
        return run_task(a.task, int(a.rounds if a.rounds is not None else 2), a.agent or "")
    say(f"unknown harness action {act}")
    return 2


_ = load_config

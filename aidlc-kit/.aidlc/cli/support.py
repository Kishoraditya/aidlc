"""support.py: help for first users and for the people who maintain aidlc (v4.1).

    ./aidlc commands [--all] [--for lead|builder|reviewer|ci|maintainer]
                                      the few commands you need, by role (the lite view); --all lists everything
    ./aidlc feedback [--out FILE]     an anonymous summary of how the kit is doing in this repo, to paste into a
                                      GitHub issue or discussion. Nothing is sent anywhere; you read it first.
    ./aidlc issue-report [--out FILE] [--cmd "<failing command>"]
                                      a bug-report bundle: versions, platform, config shape, recent errors and the
                                      failing command's output, with secrets, emails and paths outside the repo removed

Why: the kit runs offline and has no telemetry, by design. That leaves two gaps: maintainers cannot see whether the
kit helps (so the "opt-in feedback summary" in the roadmap), and bug reports arrive without the details needed to
reproduce them (AWS AI-DLC added the same kind of bundle in 2.11.4). Both commands write a local Markdown file and
print where it is. The redaction is conservative and you should still read the file before you post it.
"""
from __future__ import annotations

import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

from core import LOCAL, ROOT, VERSION, load_all_tasks, load_config, now, read_json, redact, say

ROLES = {
    "lead": [("./aidlc", "where the repo stands and the one next action"),
             ("./aidlc plan \"<request>\"", "turn a request into task contracts (or ./aidlc fast plan with a planner model)"),
             ("./aidlc approve plan all --by human:<you>", "Gate 1: approve the plans (agents cannot)"),
             ("./aidlc approve TASK|BATCH --by human:<you>", "Gate 2: approve a verified, evaluated change"),
             ("./aidlc outcomes", "lead time, review wait, fix rounds, cost and where agents drifted")],
    "builder": [("./aidlc card TASK", "the one page you need: goal, scope, criteria, boundary"),
                ("./aidlc export TASK --out DIR", "the task's whole context as files, to work in another folder"),
                ("./aidlc build-and-test next", "claim the next task, then run it again when you are done"),
                ("./aidlc retrieval task TASK", "the files that matter for this task, with reasons"),
                ("./aidlc retrieval expand TASK PATH --reason \"…\"", "read one more file, with a logged reason"),
                ("./aidlc mcp serve", "the same tools over MCP (no approve tool)")],
    "reviewer": [("./aidlc evaluate TASK", "the rule checks and model panel the human review starts from"),
                 ("./aidlc explain TASK", "why the task is in the state it is in"),
                 ("./aidlc audit", "ledger, approvals and evidence integrity"),
                 ("./aidlc holdout add TASK --ears … --verify …", "acceptance tests the builder never sees"),
                 ("./aidlc report", "STATUS.md and status.html for the team")],
    "ci": [("./aidlc doctor", "health of the install"), ("./aidlc self-test", "the kit's own tests"),
           ("./aidlc verify TASK", "gates and criteria for one task"), ("./aidlc audit", "integrity checks for the PR gate")],
    "maintainer": [("./aidlc self-test", "all kit tests (about 10 minutes)"), ("./aidlc bench", "harness scenarios"),
                   ("./aidlc try --json", "the guided first run as a smoke test"),
                   ("./aidlc kit manifest", "regenerate KIT_MANIFEST.json after any kit change"),
                   ("./aidlc features --update-tracker", "refresh the Tested/Built status of FEATURES.md")],
}


def commands(role: str | None, show_all: bool) -> int:
    if show_all:
        subprocess.run([sys.executable, str(ROOT / ".aidlc" / "cli" / "aidlc.py"), "--help"])
        return 0
    roles = [role] if role else ["lead", "builder"]
    for r in roles:
        if r not in ROLES:
            raise SystemExit(f"❌ unknown role {r}: {', '.join(ROLES)}")
        say(f"\n{r.capitalize()}: the commands to know")
        for c, why in ROLES[r]:
            say(f"  {c:<46} {why}")
    say("\nFirst time? ./aidlc try runs one governed change on a sample repo in about a minute.")
    say("Other roles: ./aidlc commands --for reviewer|ci|maintainer · everything: ./aidlc commands --all")
    return 0


# ----------------------------------------------------------------------------------------------- redaction
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(\.[\w-]+)+\b")
_HOME = re.compile(r"(/home/|/Users/|C:\\\\Users\\\\|C:/Users/)[^/\\\s]+", re.I)


def _repo_paths() -> list[str]:
    """Every spelling of the repo path: as given, resolved, and without macOS's /private prefix (/var is /private/var)."""
    paths = {str(ROOT), os.path.realpath(str(ROOT))}
    if os.name == "nt":                           # Git Bash spells C:\x\y as /c/x/y, and Python may print either slash
        for p in list(paths):
            paths.add(p.replace("\\", "/"))
            if len(p) > 2 and p[1] == ":":
                paths.add("/" + p[0].lower() + p[2:].replace("\\", "/"))
    for p in list(paths):                         # after the slash forms, so a POSIX-style path on Windows counts too
        if p.startswith("/private/"):
            paths.add(p[len("/private"):])
    return sorted(paths, key=len, reverse=True)


def scrub(text: str) -> str:
    """Redact secrets (core.redact), e-mail addresses, home folder names and the absolute repo path."""
    text = redact(text)
    for path in _repo_paths():                    # longest first, so a resolved path is not half-replaced
        text = text.replace(path, "<repo>")
    text = _EMAIL.sub("<email>", text)
    return _HOME.sub(r"\1<user>", text)


def _run(cmd: list[str], timeout: int = 120) -> str:
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        return (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"(could not run: {type(e).__name__})"


def _env_block() -> list[str]:
    git_v = _run(["git", "--version"])
    agents = []
    import shutil as sh_
    for name in ("claude", "codex", "gemini", "aider", "opencode", "goose", "cursor-agent", "amp", "openhands"):
        if sh_.which(name):
            agents.append(name)
    return [f"- aidlc: {VERSION}", f"- Python: {platform.python_version()} ({platform.python_implementation()})",
            f"- OS: {platform.system()} {platform.release()} ({platform.machine()})", f"- git: {git_v.replace('git version ', '')}",
            f"- agent CLIs on PATH: {', '.join(agents) or 'none'}",
            f"- model roles configured: {', '.join(sorted(_roles())) or 'none'}"]


def _roles() -> set[str]:
    roles = set(((read_json(LOCAL / "config.json", {}) or {}).get("models") or {}).get("roles") or {})
    roles |= {k[len("AIDLC_MODEL_"):].lower() for k in os.environ if k.startswith("AIDLC_MODEL_")}
    return roles


def feedback(out: Path | None) -> Path:
    """Anonymous, local summary of outcomes: counts and medians only (no titles, paths, code or names)."""
    import outcomes
    rows = outcomes.per_task()
    tasks = load_all_tasks()
    med = outcomes._med
    risks: dict[str, int] = {}
    for t in tasks.values():
        risks[str(t.get("risk_class") or "?")] = risks.get(str(t.get("risk_class") or "?"), 0) + 1
    try:
        dr = outcomes.drift()
    except Exception:
        dr = {}
    cfg = load_config()
    lines = [f"# aidlc feedback summary ({now()[:10]})", "",
             "Generated by `./aidlc feedback`. Counts and medians only: no task titles, file paths, code, names or keys.",
             "Read it, delete anything you do not want to share, then paste it into a GitHub issue or discussion.", "",
             "## Setup", *_env_block(), f"- autonomy preset: {((cfg.get('autonomy') or {}).get('preset')) or 'balanced'}",
             f"- fast add-on: {'on' if ((cfg.get('autonomy') or {}).get('preset')) == 'fast' else 'off'}", "",
             "## Work", f"- tasks: {len(tasks)}" + (f" ({', '.join(f'{k}: {v}' for k, v in sorted(risks.items()))})" if risks else ""),
             f"- tasks with outcomes: {len(rows)}",
             f"- median lead time (h): {med([r.get('lead_h') for r in rows])}",
             f"- median human review wait (h): {med([r.get('review_wait_h') for r in rows])}",
             f"- median fix rounds: {med([r.get('fix_rounds') for r in rows])}",
             f"- evaluation verdicts: {_count([r.get('eval') for r in rows])}", "",
             "## Where agents drifted (counts)", *[f"- {k}: {v}" for k, v in dr.items()], "",
             "## Your words (optional)", "- What worked:", "- What got in the way:", "- What you expected that it did not do:", ""]
    out = out or LOCAL / f"feedback-{now()[:10]}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(scrub("\n".join(lines)), encoding="utf-8")
    return out


def _count(xs) -> str:
    c: dict[str, int] = {}
    for x in xs:
        if x:
            c[str(x)] = c.get(str(x), 0) + 1
    return ", ".join(f"{k} {v}" for k, v in sorted(c.items())) or "none yet"


def _recent_errors(n: int = 25) -> list[str]:
    import core
    bad = [e for e in core.all_events() if e.get("status") in {"fail", "blocked", "error"}][-n:]
    return [f"- {e.get('ts', '')} {e.get('event', '')}/{e.get('name', '')} {e.get('status', '')}"
            f" {json.dumps(e.get('attrs') or {}, ensure_ascii=False)[:160]}" for e in bad]


def issue_report(out: Path | None, cmd: str = "") -> Path:
    cfg = load_config()
    shape = {k: (type(v).__name__ if not isinstance(v, (dict, list)) else f"{type(v).__name__}[{len(v)}]") for k, v in cfg.items()}
    gates = [f"{g.get('name')}: required={g.get('required')}" for g in cfg.get("gates", [])]
    doctor = _run([sys.executable, str(ROOT / ".aidlc" / "cli" / "aidlc.py"), "doctor"], timeout=300)
    lines = [f"# aidlc issue report ({now()})", "",
             "Generated by `./aidlc issue-report`. Secrets, e-mail addresses, your user name and the repo path were removed.",
             "Read it before posting. Attach it to a bug report: https://github.com/Kishoraditya/aidlc/issues/new/choose", "",
             "## What happened", "<!-- one or two sentences: what you ran, what you expected, what you saw -->", "",
             "## Environment", *_env_block(), "", "## Config shape (keys and types, no values)", "```json",
             json.dumps(shape, indent=1), "```", "", "## Gates", *[f"- {g}" for g in gates], ""]
    if cmd:
        from aidlc_lib import SHELL, sh as portable
        try:
            p = subprocess.run(portable(cmd), shell=SHELL, cwd=ROOT, capture_output=True, text=True, timeout=600)
            res = f"exit {p.returncode}\n" + (p.stdout + p.stderr).strip()
        except subprocess.TimeoutExpired:
            res = "timed out after 600s"
        lines += ["## Failing command", f"`{cmd}`", "", "```", res[-6000:], "```", ""]
    lines += ["## doctor", "```", doctor[-5000:], "```", "", "## Recent failures and blocks (events)", *(_recent_errors() or ["- none"]), ""]
    out = out or LOCAL / f"issue-report-{now()[:19].replace(':', '')}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(scrub("\n".join(lines)), encoding="utf-8")
    return out


def run(a) -> int:
    if a.cmd == "commands":
        return commands(getattr(a, "role", None), bool(getattr(a, "all", False)))
    out = Path(a.out) if getattr(a, "out", None) else None
    if a.cmd == "feedback":
        p = feedback(out)
        say(f"✅ wrote {p.relative_to(ROOT) if p.is_relative_to(ROOT) else p} (nothing was sent anywhere).\n"
            "   Read it, then paste it into https://github.com/Kishoraditya/aidlc/discussions or a Feedback issue.")
        return 0
    if a.cmd == "issue-report":
        p = issue_report(out, getattr(a, "failing_cmd", "") or "")
        say(f"✅ wrote {p.relative_to(ROOT) if p.is_relative_to(ROOT) else p}: read it, then attach it to a bug report.")
        return 0
    return 2

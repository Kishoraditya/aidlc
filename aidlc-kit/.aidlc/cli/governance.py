"""governance.py: init, onboarding, scanning, audit, approvals, sync, release, explain and overrides. Research, blockers,
knowledge and tech debt live in kbase.py; snapshots, evals and upgrades in dr.py (re-exported here). Deterministic, stdlib only."""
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
from core import (AIDLC, LOCAL, ROOT, STATE, TASKS, VERSION, TransitionError, artifact_store, event, git, history,
                  human_identity, is_agent_session, load_all_tasks, load_config, match_any, now, policy_hash, read_frontmatter,
                  read_json, redact, save_team_config, say, set_frontmatter, store_evidence, task_dir, task_status,
                  tracked_files, transition, write_json)
from aidlc_lib import SHELL, has_placeholder, sh  # noqa: E402  (portable shell: bash on Windows, never cmd.exe)

FRAMEWORK_PATHS = ["AGENTS.md", ".aidlc/CONSTITUTION.md", ".aidlc/00-start-here.md", ".aidlc/process", ".aidlc/scripts",
                   ".aidlc/cli", ".aidlc/skills", ".aidlc/schemas", ".aidlc/templates", ".aidlc/tests",
                   ".aidlc/policy/guard.py", ".aidlc/enterprise/_templates", "aidlc"]


# =============================================================================== init / doctor
def detect_gates() -> list[dict]:
    """Auto-detect quality gates from the repo's tooling. Unknown → optional templates (not_configured until set)."""
    from core import project_files
    files = set(project_files())
    deps = {d["name"] for d in an.parse_dependencies(sorted(files))}
    gates: list[dict] = []
    mk = (ROOT / "Makefile").read_text() if (ROOT / "Makefile").exists() else ""
    pkg = json.loads((ROOT / "package.json").read_text()) if (ROOT / "package.json").exists() else {}
    scripts = pkg.get("scripts", {})

    def g(name, cmd, when, required=True, risk=None, timeout=1800):
        gates.append({"name": name, "cmd": cmd, "when": when, "required": required, "timeout_s": timeout, **({"risk": risk} if risk else {})})

    if re.search(r"^test:", mk, re.M):
        g("unit", "make test", ["**"])
    elif "test" in scripts:
        g("unit", "npm test --silent", ["**/*.js", "**/*.ts", "**/*.tsx", "**/*.jsx", "package.json"])
    elif any(f.endswith(".py") for f in files):
        g("unit", "python3 -m pytest -q", ["**/*.py", "pyproject.toml", "requirements*.txt"])
    if re.search(r"^lint:", mk, re.M):
        g("lint", "make lint", ["**"])
    elif "lint" in scripts:
        g("lint", "npm run lint --silent", ["**/*.js", "**/*.ts", "**/*.tsx"])
    elif "ruff" in deps:
        g("lint", "ruff check .", ["**/*.py"])
    if "typecheck" in scripts:
        g("typecheck", "npm run typecheck --silent", ["**/*.ts", "**/*.tsx"])
    elif "mypy" in deps:
        g("typecheck", "mypy .", ["**/*.py"])
    g("secrets", "./aidlc scan secrets --changed", ["**"])
    # v3.3 reward-hacking + supply-chain + conventions gates (cheap, deterministic, run before any review)
    g("test-integrity", "./aidlc quality tests", ["**"])
    g("dependencies", "./aidlc deps check --changed", ["pyproject.toml", "requirements*.txt", "package.json", "setup.cfg", "Pipfile"])
    g("conventions", "./aidlc lint", ["**"])
    g("mutation", "./aidlc mutate", ["**/*.py"], required=False, risk=["M", "L", "R"], timeout=1800)
    g("architecture", "./aidlc arch check", ["**/*.py", "**/*.ts", "**/*.tsx", "**/*.js"])
    g("contracts", "./aidlc contracts check", load_config()["contracts_globs"] + ["**/*.graphql", "**/*.avsc", ".env.example"])
    g("instructions", "./aidlc instructions --check", ["**/AGENTS.md", "**/CLAUDE.md", "**/GEMINI.md", ".cursor/**", ".cursorrules",
                                                       ".github/copilot-instructions.md", ".github/instructions/**", ".kiro/**", ".windsurfrules", ".clinerules"])
    g("test-data", "./aidlc data verify", ["**/fixtures/**", "**/seeds/**", "**/testdata/**", "**/test_data/**", ".aidlc/data/**"])
    import ecosystems
    have = {x["cmd"] for x in gates}
    for ag in ecosystems.gate_candidates(sorted(files)):          # Go, Rust, Java, .NET, C/C++, Terraform, K8s, Docker …
        if ag["adapter"] in {"python", "node"} or ag["cmd"] in have:
            continue
        gates.append({k: v for k, v in ag.items() if k != "adapter"} | {"adapter": ag["adapter"]})
        have.add(ag["cmd"])
    if not any(x["name"] == "unit" for x in gates):        # one code ecosystem → its test gate is *the* unit gate
        cand = [x for x in gates if x["name"].startswith("unit-")]
        if len(cand) == 1:
            cand[0]["name"] = "unit"
    g("dependency-audit", "pip-audit" if any(f.endswith((".py", "pyproject.toml")) for f in files) else "npm audit --audit-level=high",
      ["pyproject.toml", "requirements*.txt", "package.json", "package-lock.json", "poetry.lock", "uv.lock"], required=False)
    # Testing-matrix templates (optional until configured; see process/23)
    g("e2e", "npx playwright test", ["**/*.tsx", "**/*.jsx", "**/pages/**", "**/app/**"], required=False, risk=["M", "L", "R"])
    g("cross-browser", "npx playwright test --project=chromium --project=firefox --project=webkit", ["**/*.tsx", "**/*.css"], required=False, risk=["L", "R"])
    g("visual-regression", "npx playwright test --grep @visual", ["**/*.tsx", "**/*.css", "**/*.scss"], required=False)
    g("accessibility", "npx playwright test --grep @a11y", ["**/*.tsx", "**/*.jsx", "**/*.html", "**/*.css"], required=False)
    g("contract", "schemathesis run openapi.yaml --checks all", ["**/openapi*", "**/api/**"], required=False)
    g("migration", "./scripts/test-migrations.sh", ["**/migrations/**", "**/*.sql"], required=False, risk=["M", "L", "R"])
    g("performance", "k6 run perf/smoke.js", ["**/api/**"], required=False, risk=["L", "R"])
    g("container-scan", "trivy fs --scanners vuln,misconfig --exit-code 1 .", ["**/Dockerfile*", "**/compose*.y*ml"], required=False)
    g("iac-scan", "trivy config --exit-code 1 .", ["**/*.tf", "**/k8s/**", "**/helm/**"], required=False)
    g("sast", "semgrep scan --error --config auto", ["**/*.py", "**/*.ts", "**/*.js", "**/*.go", "**/*.java"], required=False)
    g("dast", "zap-baseline.py -t $AIDLC_STAGING_URL", ["**/api/**"], required=False, risk=["R"])
    return gates


def init(force: bool = False, quick: bool = False, remediate: bool = False) -> None:
    """Initialise AI-DLC in the current repo: config with detected gates, local layer, lockfile, analysis."""
    for d in ("tasks", "logs", "decisions", "mailbox", "knowledge", "analysis", "audit", "releases", "visuals"):
        (STATE / d).mkdir(parents=True, exist_ok=True)
    import lifecycle
    if not lifecycle.SCHEMA_FILE.exists():
        write_json(lifecycle.SCHEMA_FILE, {"schema_version": lifecycle.SCHEMA_VERSION, "kit": VERSION, "ts": now(), "history": []})
    cfgp = AIDLC / "config.json"
    cfg = read_json(cfgp, {}) or {}
    if force or not cfg.get("gates"):
        cfg["gates"] = detect_gates()
        cfg.setdefault("base_branch", git("symbolic-ref", "--short", "refs/remotes/origin/HEAD").split("/")[-1] or
                       git("rev-parse", "--abbrev-ref", "HEAD") or "main")
        save_team_config(cfg)
        say(f"✅ .aidlc/config.json: {sum(1 for g in cfg['gates'] if g['required'])} required gates, "
            f"{sum(1 for g in cfg['gates'] if not g['required'])} optional templates (see process/23)")
    LOCAL.mkdir(exist_ok=True)
    (LOCAL / "README.md").write_text(
        "# .aidlc.local (Layer 3: developer-local, never committed)\n\n"
        "- `config.json`: personal overrides (agents/commands, models, budgets). Merged over .aidlc/config.json\n"
        "- `runs/`: execution journals for `aidlc resume`\n- `cache/`: temporary context caches\n- `scratch/`: experiments\n")
    if not (LOCAL / "config.json").exists():
        write_json(LOCAL / "config.json", {"_example": {"agents": {"claude": {"command": "claude -p --permission-mode acceptEdits",
                                                                           "roles": ["builder", "planner", "tester"], "family": "anthropic", "timeout_s": 1800},
                                                                "codex": {"command": "codex exec", "roles": ["builder", "reviewer"], "family": "openai"}},
                                                     "default_agent": "claude"}})
    gi = ROOT / ".gitignore"
    txt = gi.read_text() if gi.exists() else ""
    if ".aidlc.local/" not in txt:
        gi.write_text(txt + ("\n" if txt and not txt.endswith("\n") else "") + ".aidlc.local/\n")
    write_lock()
    s = an.run_analysis()
    say(f"✅ analysis: {s['files']} files, {s['dependencies']} deps, {s['env_vars']} env vars, {s['modules']} modules → .aidlc/state/analysis/")
    import firstrun
    firstrun.run(quick=quick, remediate=remediate)


def framework_files() -> list[Path]:
    """All files managed by the framework (for lock/integrity/upgrade)."""
    out = []
    for p in FRAMEWORK_PATHS:
        q = ROOT / p
        if q.is_file():
            out.append(q)
        elif q.is_dir():
            out += [f for f in sorted(q.rglob("*")) if f.is_file() and "__pycache__" not in f.parts]
    return out


def _lf_hash(f: Path) -> str:
    """File hash that is the same on Windows and Linux: CRLF counts as LF (KC-5)."""
    return hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:16]


def write_lock() -> None:
    """Record framework version + file hashes (integrity baseline). Keys are POSIX paths on every OS."""
    files = {f.relative_to(ROOT).as_posix(): _lf_hash(f) for f in framework_files()}
    write_json(AIDLC / "framework.lock", {"version": VERSION, "ts": now(), "files": files})


def doctor() -> int:
    """Environment and repository readiness report."""
    cfg = load_config()
    checks = []

    def c(name, ok, detail=""):
        checks.append((name, ok, detail))

    c("git repository", bool(git("rev-parse", "--git-dir")))
    c("python ≥ 3.9", sys.version_info >= (3, 9), sys.version.split()[0])
    c("gates configured", bool(cfg["gates"]), f"{len(cfg['gates'])} gates")
    for g in cfg["gates"]:
        if g["required"]:
            tool = g["cmd"].split()[0]
            c(f"gate tool: {g['name']} ({tool})", bool(shutil.which(tool)) or (ROOT / tool).exists())
    c("agents configured (optional; interactive mode otherwise)", bool(cfg["agents"]), ", ".join(cfg["agents"]) or "none")
    ent = ROOT / cfg["enterprise"]["path"]
    filled, total = onboard_completeness()
    c("enterprise context", filled > 0, f"{filled}/{total} answers")
    c("kill switch off", not (STATE / "STOP").exists())
    c("branch protection (verify on GitHub)", True, "cannot be checked locally: confirm main is protected")
    c("pre-commit hooks", (ROOT / ".git" / "hooks" / "pre-commit").exists(), "pre-commit install")
    c("framework integrity", not integrity_diff(), f"{len(integrity_diff())} framework files changed since lock")
    for name, ok, detail in checks:
        say(f"  {'✅' if ok else '❌'} {name}{(': ' + detail) if detail else ''}")
    return 0 if all(ok for name, ok, _d in checks if "optional" not in name and "enterprise" not in name and "pre-commit" not in name) else 1


def integrity_diff() -> list[str]:
    """Framework files whose hash differs from framework.lock."""
    lock = read_json(AIDLC / "framework.lock", {}) or {}
    cur = {f.relative_to(ROOT).as_posix(): _lf_hash(f) for f in framework_files()}
    old = {k.replace("\\", "/"): v for k, v in lock.get("files", {}).items()}   # locks written on Windows before v3.5
    return sorted(k for k in set(cur) | set(old) if cur.get(k) != old.get(k))


# =============================================================================== onboarding
def _ent_dir() -> Path:
    return ROOT / load_config()["enterprise"]["path"]


def onboard_completeness() -> tuple[int, int]:
    """Answered vs total questionnaire items across enterprise docs."""
    d = _ent_dir()
    filled = total = 0
    for f in d.glob("*.md") if d.exists() else []:
        txt = f.read_text()
        total += len(re.findall(r"^\s*A:", txt, re.M))
        filled += len(re.findall(r"^\s*A:\s*(?!<fill>)\S", txt, re.M))
    return filled, total


def onboard(mode: str = "status", link: str | None = None) -> None:
    """Enterprise onboarding: install templates, show status, print the questionnaire, or ask interactively."""
    d = _ent_dir()
    tmpl = AIDLC / "enterprise" / "_templates"
    if link:
        cfg = read_json(AIDLC / "config.json", {}) or {}
        cfg.setdefault("enterprise", {})["path"] = link
        save_team_config(cfg)
        say(f"✅ enterprise context linked to {link} (use a controlled shared repo, e.g. a git submodule)")
        return
    d.mkdir(parents=True, exist_ok=True)
    if tmpl.exists():
        for t in sorted(tmpl.glob("*.md")):
            if not (d / t.name).exists():
                shutil.copy(t, d / t.name)
    files = sorted(f for f in d.glob("*.md"))
    if mode == "print":
        for f in files:
            say(f"\n## {f.stem}")
            for q, a in re.findall(r"^- Q:\s*(.+?)\n\s*A:\s*(.*)$", f.read_text(), re.M):
                if a.strip() == "<fill>":
                    say(f"- {q}")
        return
    if mode == "interactive":
        if not sys.stdin.isatty():
            say("interactive onboarding needs a terminal; use `aidlc onboard --print` and fill the files")
            return
        for f in files:
            txt = f.read_text()
            say(f"\n=== {f.stem} ({f.name}). Enter to skip, '.' to stop")
            def ask(m):
                ans = input(f"{m.group(1)}\n> ").strip()
                if ans == ".":
                    raise KeyboardInterrupt
                return f"- Q: {m.group(1)}\n  A: {ans or '<fill>'}"
            try:
                txt = re.sub(r"^- Q:\s*(.+?)\n\s*A:\s*<fill>$", ask, txt, flags=re.M)
            except KeyboardInterrupt:
                f.write_text(txt)
                break
            f.write_text(txt)
    filled, total = onboard_completeness()
    say(f"Enterprise context: {filled}/{total} answered ({(100 * filled // total) if total else 0}%) in {d.relative_to(ROOT).as_posix()}")
    for f in files:
        t = f.read_text()
        tot = len(re.findall(r"^\s*A:", t, re.M))
        ok = len(re.findall(r"^\s*A:\s*(?!<fill>)\S", t, re.M))
        fm = read_frontmatter(f)
        stale = " ⚠️ review_by passed" if str(fm.get("review_by") or "9999") < now()[:10] else ""
        say(f"  {'✅' if tot and ok == tot else '◐' if ok else '○'} {f.stem:<28} {ok}/{tot}  owner: {fm.get('owner', '?')}{stale}")


# =============================================================================== scanning
SECRET_RX = [re.compile(p) for p in (
    r"AKIA[0-9A-Z]{16}", r"gh[pousr]_[A-Za-z0-9]{30,}", r"sk-[A-Za-z0-9_\-]{20,}", r"xox[abpr]-[A-Za-z0-9-]{10,}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
    r"(?i)\b(api[_-]?key|secret|token|passw(or)?d)\b\s*[:=]\s*['\"][^'\"\s]{8,}['\"]",
    r"(?i)(postgres|mysql|mongodb(\+srv)?|redis|amqp)://[^:\s/]+:[^@\s]{4,}@")]
PII_RX = {"email": r"\b[\w.+-]+@[\w-]+\.[a-z]{2,}\b", "phone": r"(?<![\w.:/-])(?:\+\d{1,3}(?:[ -]?\d{2,5}){2,4}|\(?\d{3}\)?[ -]\d{3}[ -]\d{4}|[6-9]\d{4}[ -]\d{5})(?![\w.:/-])",
          "card": r"\b(?:\d[ -]?){13,19}\b", "aadhaar": r"(?<![\w.:-])\d{4} \d{4} \d{4}(?![\w.:-])", "pan": r"\b[A-Z]{5}\d{4}[A-Z]\b",
          "ssn": r"\b\d{3}-\d{2}-\d{4}\b"}


def _luhn(num: str) -> bool:
    ds = [int(c) for c in re.sub(r"\D", "", num)][::-1]
    return len(ds) >= 13 and sum(d if i % 2 == 0 else (d * 2 - 9 if d * 2 > 9 else d * 2) for i, d in enumerate(ds)) % 10 == 0


KIT_CODE = (".aidlc/cli/", ".aidlc/tests/", ".aidlc/scripts/", ".aidlc/policy/", ".aidlc/templates/", ".aidlc/adapters/")


def scan(kind: str, paths: list[str]) -> list[dict]:
    """Scan files for secrets or PII. Returns findings (values masked). PII scans skip the kit's own code and test
    fixtures (verified against KIT_MANIFEST/framework.lock instead): a fresh install scans clean."""
    out = []
    import integrity
    for f in paths:
        if kind != "secrets" and (f.startswith(KIT_CODE) or integrity.kit_owned(f)):
            continue
        p = ROOT / f
        if not p.is_file() or p.stat().st_size > 2_000_000 or f.endswith((".png", ".jpg", ".pdf", ".zip", ".lock")):
            continue
        try:
            txt = p.read_text(errors="ignore")
        except OSError:
            continue
        if kind == "secrets":
            for rx in SECRET_RX:
                for m in rx.finditer(txt):
                    s = m.group(0)
                    line = txt[txt.rfind("\n", 0, m.start()) + 1: txt.find("\n", m.end()) if txt.find("\n", m.end()) != -1 else len(txt)]
                    if "aidlc:allow-secret" in line or re.search(r"(?i)(example|placeholder|changeme|<|xxx|\*\*\*|REDACTED|\$\{)", s):
                        continue
                    out.append({"file": f, "line": txt[:m.start()].count("\n") + 1, "type": "secret", "match": s[:6] + "…"})
        else:
            for name, rx in PII_RX.items():
                for m in re.finditer(rx, txt):
                    s = m.group(0)
                    if name == "card" and not _luhn(s):
                        continue
                    if name == "card" and (re.fullmatch(r"\d{8}[- ]\d{6}\s*", s) or re.search(r"[A-Za-z]-$", txt[max(0, m.start() - 2):m.start()])):
                        continue      # aidlc's own ids (RUN-20261226-140501, A-…, TASK-…) are timestamps or ids, not cards
                    if name == "email" and re.search(r"(example\.|noreply|anthropic\.com|@users\.noreply)", s):
                        continue
                    if f.endswith(".jsonl") and re.search(r'"(by|stored_by|approver)"\s*:\s*"$', txt[max(0, m.start() - 20):m.start()]):
                        continue      # the signer field of ledger/state records (by schema, not by content): KC-8
                    out.append({"file": f, "line": txt[:m.start()].count("\n") + 1, "type": name, "match": s[:3] + "…"})
    return out


# =============================================================================== approvals / overrides / sync
def _require_human(by: str, yes: bool) -> None:
    if is_agent_session():
        from core import agent_marker
        raise SystemExit(f"❌ approvals/overrides are human-only ({agent_marker()} is set: this looks like an agent session).\n"
                         "   Run it yourself in your own terminal, outside the agent.")
    if not by.startswith("human:"):
        raise SystemExit("❌ --by must be human:<name>")
    if not yes and sys.stdin.isatty():
        if input(f"Confirm as {by}? [y/N] ").strip().lower() != "y":
            raise SystemExit("aborted")


def behind_hint() -> str:
    """' (your branch is N commits behind <upstream>: git pull)' when the local copy is stale, else ''."""
    up = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}") or (f"origin/{load_config()['base_branch']}"
                                                                                     if git("rev-parse", "--verify", "--quiet", f"origin/{load_config()['base_branch']}") else "")
    if not up:
        return ""
    n = git("rev-list", "--count", f"HEAD..{up}")
    return f" (your branch is {n} commit(s) behind {up}: run `git pull` first)" if n.isdigit() and int(n) > 0 else ""


def commit_approval(target: str, by: str) -> str:
    """Commit the approval record so it is not stranded on the approver's machine (feedback A6/A11).
    On a task branch: commit there. On the base branch: a new branch aidlc/approvals-<date>, for a plan-only PR."""
    paths = [p for p in (".aidlc/state/approvals.jsonl", ".aidlc/state/ledger.jsonl", ".aidlc/state/tasks", ".aidlc/state/batches")
             if (ROOT / p).exists()]
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    note = ""
    if branch in {load_config()["base_branch"], "master", "HEAD"}:
        nb = f"aidlc/approvals-{time.strftime('%Y%m%d-%H%M%S')}"
        git("switch", "-c", nb, check=True)
        note = f" on new branch {nb}: push it and open a PR (plan/state-only PRs need no TASK id)"
    git("add", "--", *paths)
    if not git("diff", "--cached", "--name-only"):
        return "nothing to commit"
    subprocess.run(["git", "commit", "-q", "-m", f"chore(aidlc): approval of {target} by {by}\n\nApproved-by: {by}"], cwd=ROOT, capture_output=True)
    return "committed" + note


def approve(target: str, by: str, reject: bool = False, reason: str = "", yes: bool = False, explain: str = "", commit: bool = False) -> None:
    """Human approval for a task (Gate 2), a batch of tasks (BATCH-…), a plan (Gate 1: drafts → ready) or a release (Gate 3)."""
    _require_human(by, yes)
    if (not reject and (target.startswith("TASK-") or target.startswith("BATCH-")) and not str(reason).startswith("PR #")
            and (load_config().get("approval") or {}).get("source") == "pr"):
        raise SystemExit(f"❌ approval.source is 'pr': Gate 2 comes from a CODEOWNER's review on GitHub, not this terminal.\n"
                         f"   Approve the PR on GitHub, then: ./aidlc approve {target} --from-pr")
    if target.startswith("BATCH-"):
        import fast
        b = fast.load_batch(target)
        if not b:
            raise SystemExit(f"❌ unknown batch {target}{behind_hint()}")
        waiting = [t for t in b["tasks"] if task_status(t) == "awaiting_approval"]
        if not waiting:
            raise SystemExit(f"❌ no task of {target} is awaiting approval{behind_hint()}")
        for tid in waiting:
            approve(tid, by, reject, reason or f"Gate 2 via {target}", yes=True, explain=explain)
        fast.set_status(target, "rejected" if reject else "approved")
        if commit:
            say(f"   {commit_approval(target, by)}")
        return
    kind = "task" if target.startswith("TASK-") else "release" if target.startswith("v") else "plan"
    rec = {"id": "A-" + uuid.uuid4().hex[:8], "ts": now(), "kind": kind, "target": target,
           "status": "rejected" if reject else "approved", "by": by, "reason": redact(reason),
           "head": git("rev-parse", "HEAD"), "policy": policy_hash()}
    if kind == "task":
        if not (TASKS / target / "contract.md").exists():
            raise SystemExit(f"❌ unknown task {target}{behind_hint()}")
        st = task_status(target)
        if st != "awaiting_approval":
            raise SystemExit(f"❌ {target} is '{st}', not awaiting_approval{behind_hint()}")
        fresh, why = vmod.is_fresh(target)
        if not reject and not fresh:
            raise SystemExit(f"❌ cannot approve: verification is not fresh ({why}). Run `aidlc verify {target}` (principle 2)")
        import collab
        need, why_c = collab.comprehension_required(target)
        if need and not reject and not str(reason).startswith("PR #"):
            bad = collab.check_explanation(target, explain)
            if bad:
                raise SystemExit(f"❌ comprehension check ({why_c}): {bad}.\n   Template: {collab.EXPLAIN_TEMPLATE}")
            rec["explanation"] = redact(explain)
        transition(target, "executing" if reject else "approved", by, reason or ("rejected" if reject else "approved at Gate 2"))
    elif kind == "plan":
        tasks = [t for t in load_all_tasks().values() if t["status"] == "draft" and (target == "all" or target in str(t.get("epic")))]
        import collab
        bad = [t["id"] for t in tasks if not _plan_ready(t)]
        import planq                                   # v4: templates never pass Gate 1 (scope, approach, test plan, steps)
        shallow = planq.gate_errors([t["id"] for t in tasks]) if tasks else []
        low = [f"{t['id']} (DoR {collab.dor(t['id'])['score']}%: {', '.join(collab.dor(t['id'])['missing'][:2])})" for t in tasks
               if t["id"] not in bad and not collab.dor(t["id"])["ready"]]
        if (shallow or low) and not reject:            # one refusal lists every reason (plan depth and DoR)
            msg = []
            if shallow:
                msg.append("❌ plan not deep enough for Gate 1 (no empty templates):\n   " + "\n   ".join(shallow[:15]) +
                           ("\n   …" if len(shallow) > 15 else "") + "\n   Fill them, then ./aidlc plan lint")
            if low:
                msg.append(f"❌ Definition of Ready not met: {'; '.join(low)}. Run `aidlc dor <id>`")
            raise SystemExit("\n".join(msg))
        if bad and not reject:
            raise SystemExit(f"❌ tasks not ready for Gate 1 (need runnable acceptance + failure-path AC): {bad}")
        if not tasks:                    # nothing to approve: never record an empty approval (feedback H4)
            raise SystemExit(f"❌ no draft tasks match '{target}', so nothing was approved and nothing was recorded{behind_hint()}")
        for t in tasks:
            transition(t["id"], "ready" if not reject else "draft", by, f"Gate 1 plan {target}")
        rec["tasks"] = [t["id"] for t in tasks]
    import integrity
    if kind == "task" and not reject:
        b = integrity.bind_approval(target, rec["id"], by)          # approval = exact diff, files, evidence, policy
        rec["binding"] = {k: b[k] for k in ("commit", "base_commit", "diff_sha", "verification_sha", "policy", "expires")}
    else:
        integrity.ledger_append("approval", target, rec)
    with (STATE / "approvals.jsonl").open("a") as fh:
        fh.write(json.dumps(rec) + "\n")
    event("decision", "ok", target if kind == "task" else "", f"approval:{kind}", role="human", status_=rec["status"], by=by)
    say(f"✅ {rec['status']} {kind} {target} by {by}")
    if commit:
        say(f"   {commit_approval(target, by)}")


def _plan_ready(t: dict) -> bool:
    acc = read_json(t["_dir"] / "acceptance.json", {}) or {}
    crit = acc.get("criteria", [])
    return (bool(crit) and all(not has_placeholder(c.get("verify")) and not has_placeholder(c.get("ears")) for c in crit)
            and any(c.get("kind") == "failure" for c in crit))


def gate_override(tid: str, gate: str, by: str, reason: str, yes: bool = False) -> None:
    """Human override of a failed gate, bound to the exact file content verified (never silent)."""
    _require_human(by, yes)
    if not reason:
        raise SystemExit("❌ --reason required")
    ver = read_json(task_dir(tid) / "verification.json", {}) or {}
    rec = {"ts": now(), "gate": gate, "by": by, "reason": redact(reason), "fingerprint": ver.get("fingerprint_key"), "policy": policy_hash()}
    with (task_dir(tid) / "overrides.jsonl").open("a") as fh:
        fh.write(json.dumps(rec) + "\n")
    import integrity
    integrity.ledger_append("gate-override", tid, rec)
    event("security", "info", tid, "gate-override", role="human", gate=gate, by=by, reason=reason)
    say(f"⚠️ override recorded for {tid}/{gate}. It appears in audit and in the release provenance")


def sync() -> None:
    """Mark tasks integrated/done when their branch is merged into the base; flag merges without approval."""
    base = load_config()["base_branch"]
    ref = f"origin/{base}" if git("rev-parse", "--verify", "--quiet", f"origin/{base}") else base
    approvals = [json.loads(x) for x in (STATE / "approvals.jsonl").read_text().splitlines() if x.strip()] \
        if (STATE / "approvals.jsonl").exists() else []
    approved = {a.get("target") for a in approvals if a.get("status") == "approved" and a.get("kind") == "task"}
    for tid, t in load_all_tasks().items():
        if t["status"] == "integrated":
            # one terminal state for merged + approved (feedback A8): an integrated task with a recorded Gate-2
            # approval is done; one merged without approval stays integrated (its violation is already recorded once)
            if tid in approved:
                transition(tid, "done", "aidlc-sync", "integrated and approved")
                say(f"✅ {tid} done")
            continue
        br = str(t.get("branch") or "")
        if t["status"] in {"done", "dropped", "draft", "ready"} or not br or not git("rev-parse", "--verify", "--quiet", br):
            continue
        merged = subprocess.run(["git", "merge-base", "--is-ancestor", br, ref], cwd=ROOT).returncode == 0
        if not merged:
            continue
        if t["status"] == "approved":
            import integrity
            ok, why = integrity.check_approval(tid, br)
            if not ok:
                transition(tid, "integrated", "aidlc-sync", f"MERGED WITH STALE/INVALID APPROVAL: {why}", force=True)
                integrity.ledger_append("violation", tid, {"reason": why, "ref": ref})
                say(f"⚠️ {tid} merged but its approval no longer matches the evidence ({why}). Recorded as a violation")
                continue
            transition(tid, "integrated", "aidlc-sync", f"branch merged into {ref}")
            transition(tid, "done", "aidlc-sync", "integrated and approved")
            say(f"✅ {tid} done")
        else:
            transition(tid, "integrated", "aidlc-sync", f"MERGED WITHOUT RECORDED APPROVAL from state {t['status']}", force=True)
            import integrity
            integrity.ledger_append("violation", tid, {"reason": f"merged while {t['status']}", "ref": ref})
            say(f"⚠️ {tid} merged while '{t['status']}'. Recorded once as a violation for audit")
    try:                                            # keep the human page current (feedback H1)
        import report
        report.write(quiet=True)
    except Exception:
        pass


# =============================================================================== status / explain
def readiness_score(tasks: dict, audit: dict | None = None) -> int:
    """0–100: verified share, audit pass, blockers, approvals, release artifacts."""
    active = [t for t in tasks.values() if t["status"] not in {"dropped", "draft"}]
    if not active:
        return 0
    good = sum(1 for t in active if t["status"] in {"verified", "awaiting_approval", "approved", "integrated", "done"})
    blocked = sum(1 for t in active if t["status"] in {"blocked", "failed"})
    approved = sum(1 for t in active if t["status"] in {"approved", "integrated", "done"})
    audit = audit or read_json(STATE / "audit" / "latest.json", {}) or {}
    a_ok = audit.get("passed", 0) / max(1, audit.get("total", 1)) if audit else 0
    rel = (ROOT / "CHANGELOG.md").exists() + (STATE / "analysis" / "sbom.cdx.json").exists()
    return round(40 * good / len(active) + 20 * a_ok + 15 * (1 - blocked / len(active)) + 15 * approved / len(active) + 5 * rel)


def readiness_actions(tasks: dict) -> list[tuple[int, str]]:
    """The few actions that would raise the delivery-readiness score most: (points, action), best first (feedback H7)."""
    active = [t for t in tasks.values() if t["status"] not in {"dropped", "draft"}]
    if not active:
        drafts = sum(1 for t in tasks.values() if t["status"] == "draft")
        return [(100, f"approve the plan ({drafts} draft task(s)): ./aidlc plan --validate, then a human runs ./aidlc approve plan all"
                 if drafts else "create a plan: ./aidlc inception (new product) or ./aidlc plan \"<request>\"")]
    n = len(active)
    good = sum(1 for t in active if t["status"] in {"verified", "awaiting_approval", "approved", "integrated", "done"})
    blocked = sum(1 for t in active if t["status"] in {"blocked", "failed"})
    approved = sum(1 for t in active if t["status"] in {"approved", "integrated", "done"})
    audit = read_json(STATE / "audit" / "latest.json", {}) or {}
    a_ok = audit.get("passed", 0) / max(1, audit.get("total", 1)) if audit else 0
    rel = (ROOT / "CHANGELOG.md").exists() + (STATE / "analysis" / "sbom.cdx.json").exists()
    acts = [(round(40 * (n - good) / n), f"finish and verify {n - good} task(s): ./aidlc fast (small ones together) or ./aidlc build-and-test next"),
            (round(20 * (1 - a_ok)), "./aidlc audit, then fix the failing checks" if audit else "run ./aidlc audit (never run yet)"),
            (round(15 * blocked / n), f"unblock {blocked} task(s): ./aidlc board shows why each one is stuck"),
            (round(15 * (n - approved) / n), "review and approve what is waiting: ./aidlc lead"),
            (round(5 * (2 - rel) / 2), "./aidlc analyze (SBOM) and keep CHANGELOG.md")]
    return sorted((a for a in acts if a[0] > 0), reverse=True)[:3]


def status() -> None:
    """Project progress at a glance."""
    import ready as rmod
    from core import overlay_branches
    tasks = overlay_branches(load_all_tasks())
    by = {}
    for t in tasks.values():
        by.setdefault(t["status"], []).append(t["id"])
    score = readiness_score(tasks)
    say(f"AI-DLC {VERSION} · policy {policy_hash()} · {len(tasks)} tasks · delivery readiness {score}/100")
    if score < 95:
        for pts, act in readiness_actions(tasks):
            say(f"  ↑ +{pts:<3} {act}")
    for s in ["ready", "claimed", "context_ready", "executing", "implemented", "verifying", "verified", "awaiting_approval",
              "approved", "integrated", "done", "blocked", "failed", "draft"]:
        if by.get(s):
            say(f"  {s:<18} {len(by[s]):>3}  {', '.join(by[s][:8])}{' …' if len(by[s]) > 8 else ''}")
    stale = [tid for tid, t in tasks.items() if t["status"] in {"verified", "awaiting_approval", "approved"} and not t.get("_branch_state") and not vmod.is_fresh(tid)[0]]
    remote = [f"{tid}@{t['_branch_state']}" for tid, t in tasks.items() if t.get("_branch_state")]
    if remote:
        say(f"  (live state read from task branches: {', '.join(remote)})")
    if stale:
        say(f"  ⚠️ stale verification (code changed after verify): {', '.join(stale)}")
    pend = [json.loads(l) for l in (STATE / "approvals.jsonl").read_text().splitlines()] if (STATE / "approvals.jsonl").exists() else []
    done_ids = {a["target"] for a in pend if a["status"] != "pending"}
    queue = [a["target"] for a in pend if a["status"] == "pending" and a["target"] not in done_ids]
    say(f"  approval queue: {', '.join(queue) or 'empty'}")
    pend_branch = [tid for tid, t in tasks.items() if t["status"] == "awaiting_approval" and tid not in queue]
    if pend_branch:
        say(f"  awaiting approval on branches: {', '.join(pend_branch)}")
    say(f"  next eligible: {', '.join(t['id'] for t in rmod.ready(tasks)[:5]) or 'none'}")
    if (STATE / "STOP").exists():
        say("  ⛔ STOP active")


def explain(target: str) -> None:
    """Why/what/how for a task or ADR, from durable records only."""
    if target.startswith("ADR-"):
        f = next((STATE / "decisions").glob(f"{target}*.md"), None)
        say(f.read_text() if f else f"no {target}")
        return
    d = task_dir(target)
    fm = read_frontmatter(d / "contract.md")
    say(f"# {target}: {fm.get('title')}  [{task_status(target)}] risk {fm.get('risk_class')} size {fm.get('size_mandates')}")
    say("\n## Timeline")
    for h in history(target):
        say(f"  {h['ts']} {h['from']} → {h['to']} by {h['by']}{' (FORCED)' if h.get('forced') else ''}: {h.get('reason', '')}")
    log = (d / "log.md").read_text() if (d / "log.md").exists() else ""
    say("\n## Decisions & assumptions")
    for l in log.splitlines():
        if re.search(r"DECISION|ASSUMPTION|HALT", l):
            say("  " + l.strip("- "))
    adrs = sorted(set(re.findall(r"ADR-\d{4}", (d / "contract.md").read_text() + log)))
    say(f"  ADRs: {', '.join(adrs) or 'none'}")
    ver = read_json(d / "verification.json")
    if ver:
        say(f"\n## Verification ({ver['ts']}): verified={ver['verified']} fresh={vmod.is_fresh(target)[1]}")
        for g in ver["gates"]:
            say(f"  {g['name']}: {g['result']}")
        say(f"  files changed: {', '.join(ver['changed_files'][:15])}")
    ap = [json.loads(l) for l in (STATE / "approvals.jsonl").read_text().splitlines()] if (STATE / "approvals.jsonl").exists() else []
    say("\n## Approvals")
    for a in ap:
        if a["target"] == target:
            say(f"  {a['ts']} {a['status']} by {a.get('by', a.get('requested_by'))} {a.get('reason', '')}")


# =============================================================================== audit
def audit() -> dict:
    """Compliance & evidence audit. Writes .aidlc/state/audit/latest.json."""
    cfg = load_config()
    pol = read_json(AIDLC / "policy" / "storage-policy.json", {}) or {}
    files = tracked_files()
    tasks = load_all_tasks()
    checks = []

    def c(name, ok, detail="", severity="high"):
        checks.append({"check": name, "ok": bool(ok), "detail": detail, "severity": severity})

    never = [f for f in files if match_any(f, pol.get("never_commit", [])) and not match_any(f, pol.get("allow_commit", []))]
    c("storage: nothing from never-commit list is tracked", not never, ", ".join(never[:10]))
    local = [f for f in files if match_any(f, pol.get("local_only", []))]
    c("storage: developer-local files not tracked", not local, ", ".join(local[:10]))
    big = [f for f in files if f.startswith(".aidlc/state/") and (ROOT / f).is_file() and (ROOT / f).stat().st_size > pol.get("max_state_file_bytes", 1_000_000)]
    c("storage: no oversized state files (externalise to Layer 2)", not big, ", ".join(big), "medium")
    sec = scan("secrets", [f for f in files if not f.startswith(".aidlc/policy/")])
    c("no secrets in tracked files", not sec, "; ".join(f"{s['file']}:{s['line']}" for s in sec[:10]), "critical")
    pii = scan("pii", [f for f in files if f.startswith(".aidlc/state/")])
    c("no PII in AI-DLC state/logs", not pii, "; ".join(f"{s['file']}:{s['line']} {s['type']}" for s in pii[:10]))
    unver = [tid for tid, t in tasks.items() if t["status"] in {"approved", "integrated", "done"} and not (read_json(t["_dir"] / "verification.json", {}) or {}).get("verified")]
    c("every approved/done task has a passing verification", not unver, ", ".join(unver))
    ap = [json.loads(l) for l in (STATE / "approvals.jsonl").read_text().splitlines()] if (STATE / "approvals.jsonl").exists() else []
    approved_targets = {a["target"] for a in ap if a["status"] == "approved" and str(a.get("by", "")).startswith(("human:", "policy:"))}
    noapp = [tid for tid, t in tasks.items() if t["status"] in {"approved", "integrated", "done"} and tid not in approved_targets]
    c("every approved/done task has a recorded human approval", not noapp, ", ".join(noapp), "critical")
    import integrity as ig                       # an approved task whose code, criteria or evidence changed since approval
    stale = []
    for tid, t in tasks.items():
        if t["status"] == "approved" and (t["_dir"] / "approval-binding.json").exists():
            ok, why = ig.check_approval(tid)
            if not ok and why.startswith("changed after approval"):
                stale.append(f"{tid}: {why}")
    c("approved tasks are unchanged since approval", not stale, "; ".join(stale[:10]), "critical")
    forced = [f"{tid}: {h['from']}→{h['to']} ({h.get('reason')})" for tid in tasks for h in history(tid) if h.get("forced")]
    c("forced transitions are justified (listed for review)", all("(" in f and "()" not in f for f in forced), "; ".join(forced[:10]), "medium")
    ovr = [f"{tid}/{o['gate']} by {o['by']}" for tid in tasks for o in vmod.overrides(tid)]
    c("gate overrides recorded with human + reason (listed)", True, "; ".join(ovr) or "none", "info")
    arch_commits = git("log", "--format=%H %s", "--", ".aidlc/state/architecture.md").splitlines()
    import adr as adrmod                            # a later `aidlc adr link <sha> ADR-…` counts too (feedback A9)
    linked = adrmod.linked_commits()
    unjust = [l[:60] for l in arch_commits if l.split()[0] not in linked and not re.search(r"ADR-\d{4}", git("show", "--stat", "--format=%B", l.split()[0]))]
    c("architecture changes reference an ADR", not unjust, "; ".join(unjust[:5]), "medium")
    ent_stale = [f.name for f in _ent_dir().glob("*.md") if str(read_frontmatter(f).get("review_by") or "9999") < now()[:10]] if _ent_dir().exists() else []
    c("enterprise context is fresh (review_by)", not ent_stale, ", ".join(ent_stale), "medium")
    drift = integrity_diff()
    c("framework integrity (changes since lock need an ADR + `aidlc lock`)", not drift, ", ".join(drift[:10]), "medium")
    import ready as rmod
    gerr = rmod.check(rmod.load_tasks())
    c("task graph valid", not gerr, "; ".join(gerr[:5]))
    evfiles = [p.relative_to(ROOT).as_posix() for p in TASKS.glob("*/events.jsonl")] if TASKS.exists() else []
    evsec = scan("secrets", evfiles)
    c("events log contains no secrets", not evsec, f"{len(evsec)} findings", "critical")
    fit = read_json(STATE / "analysis" / "fitness.json", {}) or {}
    c("architecture fitness functions pass", fit.get("ok", True), f"{len(fit.get('violations', []))} violations", "medium")
    res = {"ts": now(), "policy": policy_hash(), "framework": VERSION, "checks": checks,
           "passed": sum(ch["ok"] for ch in checks), "total": len(checks)}
    write_json(STATE / "audit" / "latest.json", res)
    for ch in checks:
        say(f"  {'✅' if ch['ok'] else '❌'} [{ch['severity']}] {ch['check']}{(': ' + ch['detail']) if ch['detail'] else ''}")
    say(f"audit: {res['passed']}/{res['total']} passed")
    event("security", "ok" if res["passed"] == res["total"] else "fail", "", "audit", passed=res["passed"], total=res["total"])
    return res


# =============================================================================== release
def release(action: str, version: str, by: str = "", yes: bool = False) -> None:
    """prepare → (human) approve → tag. Never deploys or pushes."""
    rdir = STATE / "releases" / version
    if action == "prepare":
        tasks = load_all_tasks()
        last_tag = git("describe", "--tags", "--abbrev=0")
        rng = f"{last_tag}..HEAD" if last_tag else "HEAD"
        commits = git("log", "--format=%H|%s", rng).splitlines()
        tids = sorted({m for c in commits for m in re.findall(r"TASK-\d{4}", c)})
        problems = [f"{t} not done" for t in tids if tasks.get(t, {}).get("status") not in {"done", "integrated"}]
        problems += [f"{t} not verified" for t in tids if not (read_json(TASKS / t / "verification.json", {}) or {}).get("verified")]
        cl = (ROOT / "CHANGELOG.md").read_text() if (ROOT / "CHANGELOG.md").exists() else ""
        if "## [Unreleased]" in cl and not re.search(r"## \[Unreleased\]\s*\n(?:.*\n)*?- ", cl):
            problems.append("CHANGELOG Unreleased section is empty")
        s = an.run_analysis()
        aud = audit()
        score = readiness_score(tasks, aud)
        prov = {"version": version, "ts": now(), "commit": git("rev-parse", "HEAD"), "since": last_tag or "(first)",
                "commits": [c.split("|", 1) for c in commits], "tasks": {t: {"status": tasks.get(t, {}).get("status"),
                "verification_head": (read_json(TASKS / t / "verification.json", {}) or {}).get("head"),
                "overrides": vmod.overrides(t) if t in tasks else []} for t in tids},
                "policy": policy_hash(), "framework": VERSION, "sbom": "sbom.cdx.json", "dependencies": s["dependencies"],
                "audit": {"passed": aud["passed"], "total": aud["total"]}, "readiness": score, "problems": problems}
        rdir.mkdir(parents=True, exist_ok=True)
        shutil.copy(STATE / "analysis" / "sbom.cdx.json", rdir / "sbom.cdx.json")
        write_json(rdir / "provenance.json", prov)
        ok = not problems and score >= load_config()["release"]["min_readiness"]
        say(f"{'✅' if ok else '❌'} release {version}: readiness {score}/100, {len(tids)} tasks, problems: {problems or 'none'}")
        say(f"   provenance + SBOM → {rdir.relative_to(ROOT).as_posix()}. Next (human): `aidlc approve {version} --by human:<name>`")
    elif action == "tag":
        ap = [json.loads(l) for l in (STATE / "approvals.jsonl").read_text().splitlines()] if (STATE / "approvals.jsonl").exists() else []
        if not any(a["target"] == version and a["status"] == "approved" for a in ap):
            raise SystemExit(f"❌ release {version} has no human approval (Gate 3)")
        prov = read_json(rdir / "provenance.json")
        if not prov:
            raise SystemExit("❌ run `aidlc release prepare` first")
        git("tag", "-a", version, "-m", f"Release {version}\n\nProvenance: .aidlc/state/releases/{version}/provenance.json", check=True)
        say(f"✅ tagged {version} locally. A human pushes the tag and runs the deployment pipeline")


# moved in v3.5 to keep this file under the kit's 800-line rule; names stay importable from here
from kbase import TIERS, blocker, debt, error_signature, knowledge, research_check, research_new  # noqa: E402,F401
from dr import eval_run, restore, snapshot, upgrade  # noqa: E402,F401

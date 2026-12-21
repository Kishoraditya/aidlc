"""ci.py: CI/CD as a first-class harness interface. The repository's real CI stays the authority.

    aidlc ci inspect            detect provider, workflows, jobs, triggers and the commands each job runs;
                                compare with local gates (CI checks not reproduced locally, and vice versa)
    aidlc ci status [--branch]  latest pipeline runs for the branch (gh / glab / az, when installed)
    aidlc ci diagnose [RUN]     fetch failed logs → classify (code vs infrastructure vs flaky) → map to the task
                                (branch name) → blocker record with error signature and next step
    aidlc ci run [--local]      --local: run the CI jobs' shell steps here (sandbox S2), to reproduce failures;
                                otherwise trigger the remote pipeline, but only if none is queued/running for HEAD

Providers are adapters in ``.aidlc/adapters/ci/*.json`` (GitHub Actions, GitLab CI, Azure, Jenkins, CircleCI,
Bitbucket). Without the provider CLI, ``inspect`` and ``run --local`` still work; status/diagnose say so.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from core import AIDLC, ROOT, STATE, event, git, load_config, match_any, now, project_files, read_json, redact, say, tracked_files, write_json
from aidlc_lib import SHELL, sh  # noqa: E402  (portable shell: bash on Windows, never cmd.exe)

CI_JSON = AIDLC / "intelligence" / "ci.json"


def _adapters() -> list[dict]:
    d = AIDLC / "adapters" / "ci"
    return [json.loads(p.read_text()) for p in sorted(d.glob("*.json"))] if d.exists() else []


def provider(files: list[str] | None = None) -> dict | None:
    """First CI adapter whose files exist."""
    files = files if files is not None else project_files()
    for a in _adapters():
        hits = [f for f in files if match_any(f, a["files"])]
        if hits:
            return {**a, "found": hits}
    return None


def _gha_jobs(data: dict) -> dict:
    jobs = {}
    for name, job in ((data or {}).get("jobs") or {}).items():
        job = job if isinstance(job, dict) else {}
        steps = job.get("steps") or []
        jobs[name] = {"runs_on": job.get("runs-on"), "needs": job.get("needs") or [],
                      "commands": [s["run"].strip() for s in steps if isinstance(s, dict) and s.get("run")],
                      "uses": [s["uses"] for s in steps if isinstance(s, dict) and s.get("uses")],
                      "services": list((job.get("services") or {}).keys()) if isinstance(job.get("services"), dict) else []}
    return jobs


def _gitlab_jobs(data: dict) -> dict:
    reserved = {"stages", "variables", "default", "include", "workflow", "image", "services", "before_script", "after_script", "cache"}
    jobs = {}
    for name, job in (data or {}).items():
        if name in reserved or name.startswith(".") or not isinstance(job, dict):
            continue
        script = job.get("script") or []
        script = script if isinstance(script, list) else [script]
        jobs[name] = {"stage": job.get("stage"), "commands": [str(s) for s in script], "needs": job.get("needs") or [],
                      "image": job.get("image"), "uses": []}
    return jobs


def inspect(quiet: bool = False) -> dict:
    """Model the CI: provider, workflows, jobs, triggers, commands; and compare with local gates."""
    import tiny_yaml
    files = project_files()
    p = provider(files)
    model = {"provider": p["name"] if p else None, "workflows": [], "ts": now()}
    if p:
        for f in p["found"]:
            data = tiny_yaml.load_file(ROOT / f) or {}
            if p["name"] == "github-actions":
                trig = data.get("on", data.get(True)) if isinstance(data, dict) else None
                model["workflows"].append({"file": f, "name": data.get("name") if isinstance(data, dict) else f,
                                           "triggers": sorted(trig.keys()) if isinstance(trig, dict) else ([trig] if isinstance(trig, str) else trig or []),
                                           "jobs": _gha_jobs(data if isinstance(data, dict) else {})})
            elif p["name"] == "gitlab-ci":
                model["workflows"].append({"file": f, "name": "gitlab", "triggers": [], "jobs": _gitlab_jobs(data if isinstance(data, dict) else {})})
            else:
                model["workflows"].append({"file": f, "name": p["name"], "triggers": [], "jobs": {},
                                           "note": "job parsing not supported for this provider; status/trigger via its CLI"})
    own = [w for w in model["workflows"] if w["file"] != ".github/workflows/aidlc.yml"]   # the kit's workflow is not the project's CI
    ci_cmds = [c for w in own for j in w["jobs"].values() for c in j["commands"]]
    gates = load_config()["gates"]
    gate_cmds = [g["cmd"] for g in gates if g.get("required")]

    def norm(c: str) -> str:
        c = re.sub(r"\s+", " ", c.strip().split("\n")[0])
        return re.sub(r"^(python3?\s+-m\s+|npx\s+|poetry\s+run\s+|uv\s+run\s+|pipenv\s+run\s+|bundle\s+exec\s+)", "", c)

    def key(c: str) -> str:
        w = norm(c).split()
        if not w:
            return ""
        sub = w[1] if len(w) > 1 and w[0] in {"go", "cargo", "npm", "yarn", "pnpm", "make", "mvn", "dotnet", "terraform", "./gradlew"} else ""
        if w[0] in {"npm", "yarn", "pnpm"} and sub == "run" and len(w) > 2:
            sub = w[2]
        return f"{w[0]} {sub}".strip()

    def covered(cmd: str, pool: list[str]) -> bool:
        k = key(cmd)
        return any(k and k == key(x) for x in pool)
    lines = [ln.strip() for c in ci_cmds for ln in c.splitlines() if ln.strip()]
    interesting = [c for c in lines if re.search(r"\b(test|pytest|lint|ruff|eslint|mypy|pyright|tsc|vet|clippy|check|audit|flake8)\b", c)
                   and not re.search(r"\b(install|ci|sync)\b", c)]
    model["alignment"] = {"ci_checks_not_run_locally": sorted({norm(c) for c in interesting if not covered(c, gate_cmds) and not c.startswith(("./aidlc", "python3 .aidlc"))})[:20],
                          "local_gates_not_in_ci": sorted({g["name"] for g in gates if g.get("required") and not covered(g["cmd"], ci_cmds)
                                                           and not g["cmd"].startswith("./aidlc")})}
    write_json(CI_JSON, model)
    if not quiet:
        if not p:
            say("No CI detected (GitHub Actions, GitLab, Azure, Jenkins, CircleCI, Bitbucket). Add one: CI stays the authority.")
        else:
            say(f"CI provider: {p['name']} ({len(model['workflows'])} workflow file(s))")
            for w in model["workflows"]:
                say(f"  • {w['file']}  triggers: {', '.join(map(str, w['triggers'])) or '-'}")
                for jn, j in w["jobs"].items():
                    say(f"      job {jn}: {len(j['commands'])} command(s)" + (f", uses {len(j['uses'])} action(s)" if j.get("uses") else ""))
            for c in model["alignment"]["ci_checks_not_run_locally"]:
                say(f"  ⚠️  CI runs `{c}` but no required local gate does (add it to config gates so agents verify what CI checks)")
            for g in model["alignment"]["local_gates_not_in_ci"]:
                say(f"  ⚠️  local gate `{g}` is not enforced in CI")
    return model


def _branch() -> str:
    return git("rev-parse", "--abbrev-ref", "HEAD")


def _cli(p: dict, key: str, **kw) -> tuple[int, str]:
    tmpl = p.get(key)
    if not tmpl or not p.get("cli") or not shutil.which(p["cli"]):
        return 127, f"{p['name']}: `{p.get('cli') or 'CLI'}` not available for {key}"
    cmd = tmpl.format(**kw)
    r = subprocess.run(sh(cmd), shell=SHELL, cwd=ROOT, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def status(branch: str | None = None) -> int:
    p = provider()
    if not p:
        say("No CI detected")
        return 1
    rc, out = _cli(p, "status", branch=branch or _branch())
    if rc:
        say(f"⚠️  {out.strip()[:300]}")
        return rc
    try:
        runs = json.loads(out)
    except json.JSONDecodeError:
        say(out[:3000])
        return 0
    for r in runs[:10]:
        icon = {"success": "✅", "failure": "❌", "cancelled": "⏹", None: "⏳", "": "⏳"}.get(r.get("conclusion"), "•")
        say(f"  {icon} {r.get('name')}  {r.get('status')}/{r.get('conclusion')}  {str(r.get('headSha'))[:8]}  id={r.get('databaseId') or r.get('id')}")
    return 0


def diagnose(run_id: str | None = None, log_file: str | None = None) -> dict:
    """Classify a CI failure and map it to the task on this branch."""
    import governance as gv
    import verify as vmod
    p = provider()
    branch = _branch()
    if log_file:
        out, rc = Path(log_file).read_text(errors="replace"), 1
    else:
        if not p:
            raise SystemExit("❌ no CI detected")
        if not run_id:
            rc0, runs = _cli(p, "status", branch=branch)
            try:
                failed = [r for r in json.loads(runs) if r.get("conclusion") == "failure"]
            except json.JSONDecodeError:
                failed = []
            if not failed:
                say("✅ no failed runs for this branch")
                return {"failed": False}
            run_id = str(failed[0].get("databaseId") or failed[0].get("id"))
        rc, out = _cli(p, "failed_logs", run_id=run_id, job_id=run_id)
    cls = vmod.classify_failure(out, rc or 1)
    infra = cls in {"environment", "tool_failure", "rate_limit", "timeout"}
    sig = gv.error_signature(out)
    m = re.search(r"TASK-\d{4,}", branch)
    tid = m.group(0) if m else None
    rec = {"ts": now(), "run": run_id, "branch": branch, "task": tid, "failure_class": cls,
           "kind": "infrastructure" if infra else ("flaky" if cls == "flaky" else "code"), "signature": sig,
           "tail": redact("\n".join(out.splitlines()[-25:])),
           "next": "re-run the pipeline (infrastructure)" if infra else "reproduce locally: ./aidlc ci run --local, fix, re-verify"}
    write_json(STATE / "analysis" / "ci-diagnosis.json", rec)
    if tid and (STATE / "tasks" / tid).exists():
        tmp = ROOT / ".aidlc.local" / "ci-failure.log"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(redact(out))
        gv.blocker(tid, str(tmp), f"CI {rec['kind']} failure ({cls})")
    event("ci", "fail", tid or "", "diagnose", failure_class=cls, kind=rec["kind"], signature=sig)
    say(f"CI failure: {rec['kind']} ({cls}) · signature {sig} · task {tid or '-'}\n  next: {rec['next']}")
    return rec


def run(local: bool = False, job: str | None = None, workflow: str | None = None) -> int:
    """Reproduce CI locally (shell steps only, sandboxed) or trigger the remote pipeline without duplicates."""
    model = inspect(quiet=True)
    if local:
        import sandbox
        cmds = [(w["file"], jn, c) for w in model["workflows"] for jn, j in w["jobs"].items() if not job or jn == job for c in j["commands"]]
        if not cmds:
            say("no shell steps to run locally (actions/`uses:` steps cannot be reproduced here)")
            return 1
        failed = 0
        for f, jn, c in cmds:
            r = sandbox.run(c, "S2", task="", network="host" if re.search(r"\b(install|ci|sync|fetch|download|restore)\b", c) else "none", timeout=1800)
            ok = r["rc"] == 0
            failed += not ok
            say(f"  {'✅' if ok else '❌'} [{jn}] {c.splitlines()[0][:90]}")
            if not ok:
                say("     " + "\n     ".join(r["output"].splitlines()[-8:]))
        say(f"{'✅ CI shell steps pass locally' if not failed else f'❌ {failed} CI step(s) fail locally'}")
        return 1 if failed else 0
    p = provider()
    if not p:
        say("No CI detected")
        return 1
    head, branch = git("rev-parse", "HEAD"), _branch()
    for key in ("in_progress", "queued"):
        rc, out = _cli(p, key, branch=branch)
        if rc == 0:
            try:
                if any(str(r.get("headSha", "")).startswith(head[:7]) for r in json.loads(out)):
                    say(f"⏳ a pipeline for {head[:8]} is already {key.replace('_', ' ')}: not triggering a duplicate")
                    return 0
            except json.JSONDecodeError:
                pass
    wf = workflow or (Path(model["workflows"][0]["file"]).name if model["workflows"] else "")
    rc, out = _cli(p, "trigger", branch=branch, workflow=wf)
    say(out.strip()[:500] or ("✅ triggered" if rc == 0 else "❌ trigger failed"))
    return rc

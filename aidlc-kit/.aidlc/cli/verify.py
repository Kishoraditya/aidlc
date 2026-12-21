"""verify.py: independent, deterministic verification of a task ("verified" ≠ "implemented").

* Gates are selected by **change type** (config ``gates[].when`` globs and optional ``risk`` classes).
* Each gate runs with a timeout; failures are re-run up to ``retries.flaky_reruns`` times. A pass after a fail is
  recorded as **flaky** (``.aidlc/state/flaky.json``) and flagged, never silently accepted.
* Acceptance criteria run via their ``verify`` commands (the only writer of ``passes``).
* The result is bound to the **content of the changed files** (git blob ids). Any later change to those files
  makes the verification stale → status falls back to *implemented* (mandatory retesting).
* Required gates that fail can only be passed by a recorded **human override** (gate, reason, file hash).
* Full gate output goes to the Layer-2 evidence store; the summary (tail, redacted) is in verification.json.
* An integration check (``git merge-tree``) detects merge conflicts with the base branch before approval.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from core import (ROOT, STATE, VERSION, event, git, human_identity, load_all_tasks, load_config, match_any, now,
                  policy_hash, read_json, redact, store_evidence, task_dir, write_json)
from aidlc_lib import SHELL, has_placeholder, sh  # noqa: E402  (portable shell: bash on Windows, never cmd.exe)

FAILURE_CLASSES = [
    ("tool_failure", r"command not found|(sh|bash|zsh|dash): (\d+: )?\S+: not found|No such file or directory: '|ENOENT|not recognized as an internal|Permission denied"),
    ("environment", r"ModuleNotFoundError|Cannot find module|could not resolve host|ECONNREFUSED|ECONNRESET|connection (refused|reset)|timed? ?out|DNS|no space left on device|pull(ing)? (access|image)|runner (lost|shutdown)|503 Service Unavailable"),
    ("rate_limit", r"\b429\b|rate.?limit|quota exceeded|overloaded"),
    ("bad_requirement", r"questions\.md|BLOCKED:|ambiguous requirement|acceptance criteria (are )?unclear"),
    ("flaky", r"flaky|intermittent"),
    ("code_defect", r"AssertionError|assert .* failed|FAILED|Error:|Traceback|TypeError|ReferenceError|expected .* (to|but)"),
]


def classify_failure(output: str, rc: int) -> str:
    """Deterministic failure classification: code defect vs tool vs environment vs requirement vs rate limit."""
    if rc == 124:
        return "timeout"
    for name, rx in FAILURE_CLASSES:
        if re.search(rx, output, re.I):
            return name
    return "unknown"


def changed_files(base: str) -> list[str]:
    """Files changed on this branch vs the merge-base with ``base`` (plus uncommitted), excluding AI-DLC state."""
    from core import base_ref
    base = base_ref(base)
    mb = git("merge-base", base, "HEAD") or base
    files = set(git("diff", "--name-only", "--relative", f"{mb}...HEAD").splitlines()) if mb else set()
    files |= set(git("diff", "--name-only", "--relative").splitlines()) | set(git("diff", "--name-only", "--relative", "--cached").splitlines())
    return sorted(f for f in files if f and not f.startswith((".aidlc/state/", ".aidlc.local/")) and not ARTIFACT_RX.search(f))


ARTIFACT_RX = re.compile(r"(^|/)(__pycache__|\.pytest_cache|\.mypy_cache|\.ruff_cache|node_modules|\.tox|\.coverage)(/|$)|\.py[co]$")


def files_fingerprint(files: list[str]) -> dict[str, str]:
    """Content hashes of files as they are on disk now (blob-equivalent)."""
    out = {}
    for f in files:
        p = ROOT / f
        out[f] = hashlib.sha1(p.read_bytes()).hexdigest() if p.is_file() else "deleted"
    return out


def env_fingerprint() -> dict:
    """Reproducibility fingerprint: runtime + lockfile hashes."""
    locks = {}
    for name in ("poetry.lock", "uv.lock", "requirements.txt", "package-lock.json", "pnpm-lock.yaml", "yarn.lock",
                 "go.sum", "Cargo.lock"):
        p = ROOT / name
        if p.exists():
            locks[name] = hashlib.sha256(p.read_bytes()).hexdigest()[:12]
    return {"os": platform.platform(), "python": platform.python_version(), "lockfiles": locks,
            "node": (shutil.which("node") and subprocess.run(["node", "-v"], capture_output=True, text=True).stdout.strip()) or None}


def select_gates(cfg: dict, files: list[str], risk: str) -> list[dict]:
    """Rule-based gate selection by changed-file type and risk class."""
    out = []
    for g in cfg["gates"]:
        when = g.get("when", ["**"])
        if ("**" in when or any(match_any(f, when) for f in files)) and (not g.get("risk") or risk in g["risk"]):
            out.append(g)
    return out


def _run(cmd: str, timeout: int, cwd: Path) -> tuple[int, str, int]:
    t0 = time.time()
    try:
        p = subprocess.run(sh(cmd), shell=SHELL, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr), int((time.time() - t0) * 1000)
    except subprocess.TimeoutExpired as e:
        return 124, f"TIMEOUT after {timeout}s\n{e.stdout or ''}", int((time.time() - t0) * 1000)


NETWORK_RX = re.compile(r"(Could not resolve host|Name or service not known|Temporary failure in name resolution|"
                        r"Failed to establish a new connection|Network is unreachable|Connection (refused|timed out)|"
                        r"getaddrinfo|ECONNREFUSED|ENOTFOUND|EAI_AGAIN|unable to access 'https?://|SSL: CERTIFICATE_VERIFY_FAILED|"
                        r"semgrep\.dev.*(error|fail)|403 Forbidden.*proxy)", re.I)


def run_gate(tid: str, g: dict, cwd: Path, reruns: int) -> dict:
    """Run one gate with flaky re-runs; store full output as evidence.

    A gate may set ``cwd`` (relative to the repo root) to run inside a sub-project (feedback A3). pytest's exit 5
    ("no tests collected") is a pass with a note (C3). A failure caused by no network (registry, rules download) is
    ``unavailable``, not a code defect (A4): required gates still block, but the report says what really happened."""
    if g.get("cwd"):
        cwd = (cwd / str(g["cwd"])).resolve()
    first = cmd_tool = shlex.split(g["cmd"])[0] if g.get("cmd") else ""
    if not g.get("cmd") or (shutil.which(first) is None and not (cwd / first).exists() and first not in {"true", "false", "cd"}):
        return {"name": g["name"], "cmd": g.get("cmd"), "result": "not_configured", "required": g.get("required", True),
                "detail": f"'{cmd_tool or '(none)'}' not available. Configure this gate or install the tool"}
    attempts, results, out = 0, [], ""
    for _ in range(1 + max(0, reruns)):
        attempts += 1
        rc, out, ms = _run(g["cmd"], int(g.get("timeout_s", 1800)), cwd)
        results.append(rc)
        if rc == 0:
            break
    result = "pass" if results[-1] == 0 and len(results) == 1 else ("flaky_pass" if results[-1] == 0 else "fail")
    note = None
    if result == "fail" and results[-1] == 5 and "pytest" in g["cmd"]:
        result, note = "pass", "no tests collected (pytest exit 5): nothing to run for this change"
    elif result == "fail" and NETWORK_RX.search(out or ""):
        result, note = "unavailable", "could not reach the network (registry, rules or API download): not a code defect"
    fd, name = tempfile.mkstemp(prefix=f"{tid}-{g['name']}-", suffix=".log")
    os.close(fd)                                 # an open handle stops Windows from deleting the file (found on CI)
    tmp = Path(name)
    tmp.write_text(redact(out))
    ev = store_evidence(tid, tmp, "gate-log", g["name"])
    tmp.unlink(missing_ok=True)
    rec = {"name": g["name"], "cmd": g["cmd"], "result": result, "required": g.get("required", True), "attempts": attempts,
           "duration_ms": ms, "log": ev["uri"], "tail": redact("\n".join(out.strip().splitlines()[-15:]))}
    if note:
        rec["detail"] = note
    if result == "fail":
        rec["failure_class"] = classify_failure(out, results[-1])
    if result == "flaky_pass":
        fl = read_json(STATE / "flaky.json", {}) or {}
        fl.setdefault(f"{g['name']}:{g['cmd']}", []).append({"ts": now(), "task": tid, "attempts": attempts})
        write_json(STATE / "flaky.json", fl)
    return rec


def run_acceptance(tid: str, cwd: Path) -> list[dict]:
    """Execute acceptance verify commands; write passes back (gate is the only writer)."""
    p = task_dir(tid) / "acceptance.json"
    data = read_json(p, {"criteria": []})
    out = []
    for c in data.get("criteria", []):
        cmd = c.get("verify", "")
        if not cmd or has_placeholder(cmd):
            c["passes"] = False
            out.append({"id": c["id"], "result": "no_verify_command"})
            continue
        rc, txt, ms = _run(cmd, int(c.get("timeout_s", 900)), cwd)
        c["passes"] = rc == 0
        out.append({"id": c["id"], "result": "pass" if rc == 0 else "fail", "duration_ms": ms,
                    **({} if rc == 0 else {"failure_class": classify_failure(txt, rc), "tail": redact("\n".join(txt.splitlines()[-10:]))})})
    data["verified_at"] = now()
    write_json(p, data)
    return out


def integration_check(base: str) -> dict:
    """Detect merge conflicts with the base branch without touching the working tree (git ≥ 2.38)."""
    target = f"origin/{base}" if git("rev-parse", "--verify", "--quiet", f"origin/{base}") else base
    if not git("rev-parse", "--verify", "--quiet", target):
        return {"checked": False, "reason": f"base {target} not found"}
    p = subprocess.run(["git", "merge-tree", "--write-tree", "--name-only", target, "HEAD"], cwd=ROOT,
                       capture_output=True, text=True)
    if p.returncode not in (0, 1):
        return {"checked": False, "reason": p.stderr.strip()[:200]}
    lines = p.stdout.strip().splitlines()
    conflicts = [l for l in lines[1:] if l and not l.startswith(("Auto-merging", "CONFLICT"))] if p.returncode == 1 else []
    return {"checked": True, "base": target, "clean": p.returncode == 0, "conflicts": conflicts[:50]}


def overrides(tid: str) -> list[dict]:
    """Human gate overrides recorded for this task."""
    p = task_dir(tid) / "overrides.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def verify(tid: str, mode: str = "in-place", gate_cache: dict | None = None, scope_touches: list[str] | None = None,
           batch: str | None = None) -> dict:
    """Verify a task. mode 'in-place' (committed tree only) or 'worktree' (fresh checkout at HEAD; fully independent).

    Batch verification (``aidlc fast``): ``gate_cache`` shares repository-wide gate results between the tasks of
    one batch (same commit, same files), so lint/types/tests run once per batch, not once per task. Acceptance
    criteria still run per task. ``scope_touches`` is the union of the batch's ``touches``: a file another task
    of the same batch owns is in scope."""
    cfg = load_config()
    t = load_all_tasks()[tid]
    base = cfg["base_branch"]
    files = changed_files(base)
    raw = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    dirty = [l for l in raw.splitlines() if l[3:] and not l[3:].startswith((".aidlc/state/", ".aidlc.local/"))]
    cwd, tmpdir = ROOT, None
    if mode == "worktree":
        tmpdir = Path(tempfile.mkdtemp(prefix=f"aidlc-verify-{tid}-"))
        git("worktree", "add", "--detach", str(tmpdir), "HEAD", check=True)
        cwd = tmpdir
    try:
        gates = select_gates(cfg, files or t["touches"], str(t.get("risk_class")))
        results = []
        for g in gates:
            key = (g.get("name"), g.get("cmd"))
            if gate_cache is not None and key in gate_cache:
                results.append({**gate_cache[key], "shared_from": gate_cache[key].get("shared_from") or gate_cache.get("_first")})
                continue
            r = run_gate(tid, g, cwd, int(cfg["retries"]["flaky_reruns"]))
            results.append(r)
            if gate_cache is not None:
                gate_cache.setdefault("_first", tid)
                gate_cache[key] = r
        acc = run_acceptance(tid, cwd)
    finally:
        if tmpdir:
            git("worktree", "remove", "--force", str(tmpdir))
    fp = files_fingerprint(files)
    ov = {(o["gate"], o.get("fingerprint")) for o in overrides(tid)}
    fp_key = hashlib.sha1(json.dumps(fp, sort_keys=True).encode()).hexdigest()[:12]
    for r in results:
        if r["result"] in {"fail", "not_configured"} and (r["name"], fp_key) in ov:
            r["result"] = "overridden"
    required_ok = all(r["result"] in {"pass", "flaky_pass", "overridden"} for r in results if r["required"])
    acc_ok = bool(acc) and all(a["result"] == "pass" for a in acc)
    scope = list(t["touches"]) + list(scope_touches or [])
    outside = [f for f in files if t["touches"] and not match_any(f, scope) and not f.startswith(".aidlc/")]
    integ = integration_check(base)
    verified = required_ok and acc_ok and not dirty and integ.get("clean", True)
    rec = {"task": tid, "ts": now(), "mode": mode, "verified": verified, "head": git("rev-parse", "HEAD"),
           "tree": git("rev-parse", "HEAD^{tree}"), "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
           "changed_files": files, "fingerprint": fp, "fingerprint_key": fp_key, "outside_touches": outside,
           "uncommitted": dirty[:20], "gates": results, "acceptance": acc, "integration": integ,
           "env": env_fingerprint(), "policy": policy_hash(), "framework": VERSION, "batch": batch,
           "by": os.environ.get("AIDLC_AGENT") or human_identity(),
           "reasons": [r for r in [
               None if required_ok else "required gate failed or not configured",
               None if acc_ok else "acceptance criteria not all passing",
               None if not dirty else "uncommitted changes. Commit first (verification binds to committed content)",
               None if integ.get("clean", True) else "merge conflicts with base"] if r]}
    write_json(task_dir(tid) / "verification.json", rec)
    try:                                   # tamper-evident record of what was verified, against which content
        import integrity
        integrity.ledger_append("verification", tid, {"verified": rec.get("verified"), "fingerprint_key": rec.get("fingerprint_key"),
                                                      "gates": [(g["name"], g["result"]) for g in rec.get("gates", [])],
                                                      "verification_sha": integrity.sha(integrity.canonical(rec))})
    except Exception:
        pass
    write_test_report(tid, rec)
    event("gate", "ok" if verified else "fail", tid, "verify", verified=verified, gates=len(results),
          failed=[r["name"] for r in results if r["result"] == "fail"], outside_touches=len(outside))
    return rec


def is_fresh(tid: str) -> tuple[bool, str]:
    """Is the last verification still valid for the current content of the changed files?"""
    ver = read_json(task_dir(tid) / "verification.json")
    if not ver or not ver.get("verified"):
        return False, "never verified"
    now_fp = files_fingerprint(list(ver["fingerprint"]))
    if now_fp != ver["fingerprint"]:
        changed = [f for f in now_fp if now_fp[f] != ver["fingerprint"].get(f)]
        return False, f"files changed since verification: {', '.join(changed[:5])}"
    extra = set(changed_files(load_config()["base_branch"])) - set(ver["fingerprint"])
    if extra:
        return False, f"new files changed since verification: {', '.join(sorted(extra)[:5])}"
    return True, "fresh"


def write_test_report(tid: str, rec: dict) -> None:
    """Generate test-report.md from the verification record (preserving any '## Notes' written by humans/agents)."""
    p = task_dir(tid) / "test-report.md"
    notes = ""
    if p.exists():
        m = re.search(r"(?ms)^## Notes.*", p.read_text())
        notes = m.group(0) if m else ""
    acc = read_json(task_dir(tid) / "acceptance.json", {"criteria": []})
    crit = {c["id"]: c for c in acc.get("criteria", [])}
    lines = [f"# Test Report: {tid}", "",
             f"**Commit:** `{rec['head'][:12]}` · **Tree:** `{rec['tree'][:12]}` · **Date:** {rec['ts']} · **By:** {rec['by']} · "
             f"**Result:** {'✅ PASS' if rec['verified'] else '❌ FAIL'} · mode: {rec['mode']}", "",
             "> Generated by `aidlc verify`. Verified = all required gates + all acceptance criteria pass on committed content.", "",
             "## 1. Scenarios → acceptance criteria", "| AC | Kind | Criterion (EARS) | Verify | Result |", "|---|---|---|---|---|"]
    for a in rec["acceptance"]:
        c = crit.get(a["id"], {})
        lines.append(f"| {a['id']} | {c.get('kind', '')} | {c.get('ears', '')} | `{c.get('verify', '')}` | {a['result']} |")
    lines += ["", "## 2. Gates (selected by change type and risk)", "| Gate | Command | Result | Attempts | Evidence |", "|---|---|---|---|---|"]
    for g in rec["gates"]:
        lines.append(f"| {g['name']}{'' if g['required'] else ' (optional)'} | `{g.get('cmd')}` | {g['result']}"
                     f"{' (' + g['failure_class'] + ')' if g.get('failure_class') else ''} | {g.get('attempts', 0)} | {g.get('log', g.get('detail', ''))} |")
    lines += ["", "## 3. Integration", f"{rec['integration']}", "", "## 4. Scope check",
              f"Files changed: {len(rec['changed_files'])}. Outside `touches`: {', '.join(rec['outside_touches']) or 'none'}", "",
              "## 5. Environment (reproducibility)", f"`{json.dumps(rec['env'])}`", "",
              "## 6. Not verified / gaps", *([f"- {r}" for r in rec["reasons"]] or ["- none recorded"]),
              *[f"- gate `{g['name']}` not configured" for g in rec["gates"] if g["result"] == "not_configured"], "",
              notes or "## Notes\n<!-- human/agent notes are preserved across re-verification -->\n"]
    p.write_text("\n".join(lines) + "\n")

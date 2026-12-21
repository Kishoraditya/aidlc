"""execution.py: universal agent execution contracts, multidimensional budgets, cancellation and recovery.

Every agent invocation is bounded. Nothing "runs until it decides it is finished".

* ``contract_for(T)`` writes ``execution-contract.json``: inputs, expected outputs/artifacts, allowed actions
  (capabilities), must / must-not, timeout, budgets, success / failure / exit / retry / escalation conditions,
  cancellation behaviour and side-effect policy. The agent prompt points at it.
* Budgets have 11 dimensions: wall-clock, model calls, tokens, cost, tool calls, shell commands, retries,
  files changed, lines changed, network requests, concurrent agents. Warn at ``warn_at`` (80 %), hard stop at
  100 %, human-approved extension (``aidlc budget extend``), evidence preserved on exhaustion.
  Tool-level dimensions are enforced live by guard.py; the rest by the supervisor and pipeline.
* ``cancel(T)``: flag + SIGTERM→SIGKILL to the process group (children included), partial diff saved as
  evidence, task back to ``ready`` with the reason.
* ``recover()``: zombie processes, dead runs, abandoned claims, stale locks, corrupt state files
  (bad JSON lines are quarantined, invalid statuses restored from history).
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from core import (AIDLC, LOCAL, ROOT, STATE, STATES, TASKS, all_events, event, git, history, is_agent_session, load_all_tasks,
                  load_config, now, policy_hash, read_frontmatter, read_json, redact, say, set_frontmatter, store_evidence,
                  task_dir, task_status, transition, write_json)

DIMENSIONS = ["wall_clock_min", "model_calls", "tokens", "cost_usd", "tool_calls", "shell_commands", "retries",
              "files_changed", "lines_changed", "network_requests", "concurrent_agents"]
DEFAULT_LIMITS = {"wall_clock_min": 180, "model_calls": 300, "tokens": 400000, "cost_usd": 10.0, "tool_calls": 600,
                  "shell_commands": 400, "retries": 3, "files_changed": 40, "lines_changed": 2500, "network_requests": 60,
                  "concurrent_agents": 4}
RISK_SCALE = {"XS": 0.25, "S": 0.5, "M": 1.0, "L": 1.5, "R": 1.0}
CANCEL_DIR = LOCAL / "cancel"
PIDS = LOCAL / "runs" / "pids"


# ============================================================================ budgets
def limits_for(t: dict) -> dict:
    """Configured limits for a task, scaled by its risk class (R keeps M-level limits but tighter autonomy)."""
    b = load_config()["budgets"]
    base = {**DEFAULT_LIMITS, **(b.get("limits") or {})}
    base["tokens"] = b.get("task_tokens", base["tokens"])
    base["cost_usd"] = b.get("task_cost_usd", base["cost_usd"])
    scale = (b.get("scale_by_risk") or RISK_SCALE).get(str(t.get("risk_class") or "S"), 1.0)
    out = {}
    for k, v in base.items():
        if k in {"concurrent_agents", "retries"}:
            out[k] = v
        else:
            out[k] = round(v * scale, 2) if isinstance(v, float) else max(1, int(v * scale))
    return out


def budget_file(tid: str) -> Path:
    return TASKS / tid / "budget.json"


def ensure_budget(tid: str) -> dict:
    """Create/refresh budget.json (limits + human extensions → effective)."""
    t = load_all_tasks()[tid]
    cur = read_json(budget_file(tid), {}) or {}
    lim = limits_for(t)
    eff = dict(lim)
    for e in cur.get("extensions", []):
        eff[e["dim"]] = e["value"]
    rec = {"task": tid, "limits": lim, "extensions": cur.get("extensions", []), "effective": eff,
           "warn_at": load_config()["budgets"].get("warn_at", 0.8), "updated": now()}
    write_json(budget_file(tid), rec)
    return rec


WORKING = {"claimed", "context_ready", "executing", "implemented", "verifying"}


def active_minutes(tid: str) -> float:
    """Wall-clock minutes the task spent in working states (time waiting for humans does not count)."""
    total, since = 0.0, None
    for h in history(tid):
        ts = datetime.strptime(h["ts"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
        if since is not None:
            total += ts - since
            since = None
        if h.get("to") in WORKING:
            since = ts
    if since is not None:
        total += time.time() - since
    return round(total / 60, 1)


def usage(tid: str) -> dict:
    """Measured consumption on every dimension."""
    t = load_all_tasks()[tid]
    ev = [e for e in all_events() if e.get("task") == tid]
    m = read_json(LOCAL / "meter" / f"{tid}.json", {}) or {}
    tokens = sum(int(e.get("tokens_in") or 0) + int(e.get("tokens_out") or 0) + int((e.get("attrs") or {}).get("tokens", 0) or 0) for e in ev)
    cost = sum(float(e.get("cost_usd") or 0) + float((e.get("attrs") or {}).get("cost_usd", 0) or 0) for e in ev)
    calls = sum(int((e.get("attrs") or {}).get("calls", 0) or 0) for e in ev if e.get("event") == "llm")
    retries = sum(1 for e in ev if str(e.get("name", "")).startswith("agent-attempt-") and e.get("status") == "fail") \
        + sum(1 for h in history(tid) if h.get("from") == "verifying" and h.get("to") == "executing")
    base = load_config()["base_branch"]
    files, lines = 0, 0
    branch = str(t.get("branch") or "")
    if branch and git("rev-parse", "--verify", "--quiet", branch):
        num = git("diff", "--numstat", f"{base}...{branch}") if git("rev-parse", "--verify", "--quiet", base) else ""
        for row in num.splitlines():
            a, d, f = (row.split("\t") + ["", "", ""])[:3]
            if f.startswith(".aidlc/state/"):
                continue
            files += 1
            lines += (int(a) if a.isdigit() else 0) + (int(d) if d.isdigit() else 0)
    active_owners = {str(x.get("owner")) for x in load_all_tasks().values() if x["status"] in {"claimed", "context_ready", "executing", "verifying"} and x.get("owner")}
    return {"wall_clock_min": active_minutes(tid), "model_calls": calls, "tokens": tokens,
            "cost_usd": round(cost, 4), "tool_calls": int(m.get("tool_calls", 0)), "shell_commands": int(m.get("shell_commands", 0)),
            "retries": retries, "files_changed": files, "lines_changed": lines, "network_requests": int(m.get("network_requests", 0)),
            "concurrent_agents": len(active_owners)}


def evaluate(tid: str) -> dict:
    """Usage vs effective limits → per-dimension state ok | warn | exhausted."""
    b = ensure_budget(tid)
    u = usage(tid)
    rows, warn, hard = [], [], []
    for d in DIMENSIONS:
        lim = b["effective"].get(d)
        used = u.get(d, 0)
        pct = (used / lim) if lim else 0
        st = "exhausted" if lim and used > lim else ("warn" if lim and pct >= b["warn_at"] else "ok")
        rows.append({"dim": d, "used": used, "limit": lim, "pct": round(100 * pct), "state": st})
        (hard if st == "exhausted" else warn if st == "warn" else []).append(d)
    return {"task": tid, "rows": rows, "warn": warn, "exhausted": hard}


def budget_cmd(action: str, tid: str, dims: list[str], by: str, reason: str) -> int:
    """`aidlc budget show|extend`."""
    if action == "show":
        r = evaluate(tid)
        say(f"Budget for {tid}")
        for row in r["rows"]:
            icon = {"ok": "  ", "warn": "⚠️", "exhausted": "⛔"}[row["state"]]
            say(f"  {icon} {row['dim']:<18} {row['used']:>10} / {row['limit']:<10} {row['pct']:>4}%")
        return 1 if r["exhausted"] else 0
    if is_agent_session():
        raise SystemExit("❌ budget extensions are human-only")
    if not by.startswith("human:") or not reason:
        raise SystemExit("❌ --by human:<name> and --reason are required")
    cur = read_json(budget_file(tid), {}) or ensure_budget(tid)
    for d in dims:
        k, _, v = d.partition("=")
        if k not in DIMENSIONS:
            raise SystemExit(f"❌ unknown dimension {k} (one of: {', '.join(DIMENSIONS)})")
        cur.setdefault("extensions", []).append({"dim": k, "value": float(v) if "." in v else int(v), "by": by, "reason": reason, "ts": now()})
    write_json(budget_file(tid), cur)
    ensure_budget(tid)
    event("budget", "ok", tid, "extend", dims=dims, by=by, reason=reason)
    say(f"✅ budget extended for {tid}: {', '.join(dims)}")
    return 0


def report_usage(tid: str, tokens: int, cost: float, calls: int, model: str) -> None:
    """Agents (or wrappers) report model usage; it feeds the token/cost/model-call budgets."""
    event("llm", "ok", tid, "usage", tokens=tokens, cost_usd=cost, calls=calls, model_name=model)
    r = evaluate(tid)
    if r["exhausted"]:
        say(f"⛔ budget exhausted for {tid}: {', '.join(r['exhausted'])}. Stop and hand off (./aidlc handoff {tid}).")
        raise SystemExit(3)
    if r["warn"]:
        say(f"⚠️  {tid} is near its budget on: {', '.join(r['warn'])}")


# ============================================================================ execution contract
def contract_for(tid: str, agent: str | None = None, timeout_s: int | None = None) -> dict:
    """Write the universal execution contract for a task invocation."""
    import capabilities as caps
    t = load_all_tasks()[tid]
    d = task_dir(tid)
    cap = caps.read(tid) or caps.generate(tid, t)
    eff = caps.effective(cap)
    b = ensure_budget(tid)
    role = str(t.get("role") or "builder")
    pkg = d / "context-package.md"
    import sandbox
    autonomy = str(t.get("autonomy") or "L2")
    contract = {
        "task": tid, "agent": agent or os.environ.get("AIDLC_AGENT") or "any", "role": role, "autonomy": autonomy,
        "sandbox_profile": sandbox.profile_for(autonomy), "generated": now(), "policy": policy_hash(),
        "input": {"context_package": pkg.relative_to(ROOT).as_posix(), "context_sha": __import__("hashlib").sha256(pkg.read_bytes()).hexdigest()[:16] if pkg.exists() else None,
                  "acceptance": f".aidlc/state/tasks/{tid}/acceptance.json", "capabilities": f".aidlc/state/tasks/{tid}/capabilities.json"},
        "output": {"expected_artifacts": ["code changes inside capabilities.repository.write",
                                          "tests for every acceptance criterion (failing first)",
                                          "commits with trailers Task/Agent/Model/Role",
                                          "log.md entries (decisions, assumptions)",
                                          "questions.md when blocked"],
                   "generated_by_harness": ["verification.json", "test-report.md", "handoff.yaml"]},
        "allowed_actions": {"tools": eff["tools"], "write": eff["repository"]["write"], "delete": eff["repository"]["delete"],
                            "network": eff["external"]["network"], "credentials": eff["credentials"]["allowed"],
                            "production": eff["external"]["production"]},
        "must": ["implement only the accepted scope (acceptance.json)", "run the applicable verification",
                 "produce evidence through ./aidlc (never hand-written reports)", "report modified files and decisions in log.md",
                 "stop and ask (questions.md) when a requirement is ambiguous"],
        "must_not": ["expand scope silently (discovered work → new task)", "modify protected files or files outside the write scope",
                     "change architecture without an accepted ADR", "claim success without verification evidence",
                     "edit acceptance criteria, delete or skip tests", "push to protected branches, merge, approve or deploy",
                     "use credentials not listed in allowed_actions.credentials"],
        "timeout_s": int(timeout_s or sandbox.settings()["profiles"][sandbox.profile_for(autonomy)]["timeout_s"]),
        "budgets": b["effective"], "warn_at": b["warn_at"],
        "success_conditions": ["all required gates pass", "every acceptance criterion passes", "verification is fresh (bound to file contents)"],
        "failure_conditions": ["retries exhausted", "boundary violation (sandbox or capabilities)", "budget exhausted", "agent exits non-zero"],
        "exit_states": {"verified": "success: ready for human approval", "blocked": "needs a human answer (questions.md)",
                        "approval_required": "capability or budget escalation requested", "failed": "retries exhausted or unrecoverable",
                        "timeout": "wall-clock limit reached (partial result saved)", "cancelled": "operator cancelled (partial result saved)",
                        "budget_exhausted": "hard budget limit reached (partial result saved)"},
        "retry": {"max_attempts": 1 + int(load_config()["retries"]["agent"]),
                  "retry_on": ["rate_limit", "environment", "tool_failure", "timeout", "code_defect"],
                  "never_retry_on": ["bad_requirement", "boundary_violation", "budget_exhausted", "cancelled"], "backoff": "exponential, 5s·2^n, max 60s"},
        "escalate_when": ["retries exhausted", "budget warning on cost/tokens/wall-clock", "≥ 3 capability denials", "CONFLICT in context",
                          "bad_requirement", "security finding"],
        "cancellation": {"signal": "SIGTERM to the process group, SIGKILL after 5 s", "partial_result": "diff saved as Layer-2 evidence",
                         "state_after": "ready (claim released) with the reason in log.md"},
        "side_effects": {"network": "only allowlisted hosts (guard) or none (sandbox)", "production": "never", "external_writes": "none",
                         "idempotent": "re-running the pipeline is safe; steps are journaled"},
    }
    write_json(d / "execution-contract.json", contract)
    return contract


# ============================================================================ supervision helpers
def tick_checker(tid: str):
    """Callable for sandbox.run(on_tick=...): returns a reason when a live budget dimension is exhausted."""
    last = {"t": 0.0}

    def check():
        if time.time() - last["t"] < 15:
            return None
        last["t"] = time.time()
        try:                                                    # heartbeat the lease while the agent works
            import statelock
            lr = statelock.lease(tid)
            if lr and lr.get("owner") == os.environ.get("AIDLC_AGENT"):
                statelock.renew(tid, lr["owner"])
        except Exception:
            pass
        r = evaluate(tid)
        live = [d for d in r["exhausted"] if d in {"wall_clock_min", "files_changed", "lines_changed", "tool_calls", "shell_commands",
                                                  "network_requests", "tokens", "cost_usd", "model_calls"}]
        return f"budget exhausted: {', '.join(live)}" if live else None
    return check


def save_partial(tid: str, reason: str, workdir: Path | None = None) -> dict | None:
    """Preserve uncommitted work as a patch in the Layer-2 store before stopping."""
    wd = workdir or ROOT
    diff = subprocess.run(["git", "diff", "HEAD"], cwd=wd, capture_output=True, text=True).stdout
    untracked = subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=wd, capture_output=True, text=True).stdout
    if not diff.strip() and not untracked.strip():
        return None
    p = LOCAL / "partial" / f"{tid}-{int(time.time())}.patch"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(redact(diff) + ("\n# untracked files:\n" + untracked if untracked else ""))
    entry = store_evidence(tid, p, "partial-result", reason) if (TASKS / tid).exists() else None
    event("partial", "info", tid, "saved", reason=reason, bytes=len(diff))
    return entry


def cancel(tid: str, reason: str) -> None:
    """Cancel: flag file (picked up by the supervisor) + kill any registered process group for the task."""
    CANCEL_DIR.mkdir(parents=True, exist_ok=True)
    (CANCEL_DIR / tid).write_text(f"{reason} (by {os.environ.get('AIDLC_AGENT') or 'operator'} at {now()})\n")
    import sandbox
    killed = 0
    for pf in PIDS.glob(f"{tid}-*.json") if PIDS.exists() else []:
        rec = read_json(pf, {}) or {}
        if _alive(rec.get("pid")):
            sandbox.kill_group(rec["pid"])
            killed += 1
        pf.unlink(missing_ok=True)
    if (TASKS / tid).exists():
        save_partial(tid, f"cancelled: {reason}")
        st = task_status(tid)
        if st in {"claimed", "context_ready", "executing", "implemented", "verifying"}:
            transition(tid, "ready" if st in {"claimed", "context_ready", "executing"} else "blocked", reason=f"cancelled: {reason}",
                       force=st not in {"claimed", "context_ready", "executing"})
        _log(tid, f"CANCELLED: {reason}")
    (STATE / "LOCK").unlink(missing_ok=True) if _lock_task() == tid else None
    event("cancel", "ok", tid, "cancel", reason=reason, killed=killed)
    say(f"⏹ {tid} cancelled ({killed} process group(s) stopped). Partial work saved as evidence.")


def _log(tid: str, line: str) -> None:
    with (task_dir(tid) / "log.md").open("a") as fh:
        fh.write(f"\n### {now()} · recovery\n- did: {redact(line)}\n")


def _alive(pid) -> bool:
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
        return True
    except (ProcessLookupError, PermissionError, ValueError):
        return False


def _lock_task() -> str:
    lock = STATE / "LOCK"
    m = re.search(r"^task:\s*(\S+)", lock.read_text(), re.M) if lock.exists() else None
    return m.group(1) if m else ""


def _validate_jsonl(p: Path, fix: bool) -> int:
    """Quarantine unparseable lines of a JSONL file. Returns the number of bad lines."""
    if not p.exists():
        return 0
    good, bad = [], []
    for line in p.read_text(errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            json.loads(line)
            good.append(line)
        except json.JSONDecodeError:
            bad.append(line)
    if bad and fix:
        q = LOCAL / "quarantine" / f"{p.parent.name}-{p.name}.{int(time.time())}.bad"
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_text("\n".join(bad) + "\n")
        p.write_text("\n".join(good) + ("\n" if good else ""))
    return len(bad)


def recover(yes: bool = False, abandon_hours: float | None = None) -> int:
    """Detect (and with --yes fix) zombies, dead runs, abandoned claims, stale locks and corrupt state."""
    import sandbox
    findings = []
    hours = abandon_hours if abandon_hours is not None else float(load_config().get("abandon_after_hours", 24))
    # 0. corrupt state first (everything else reads it): JSONL files, invalid status, unparseable JSON
    for tdir in sorted(TASKS.glob("TASK-*")) if TASKS.exists() else []:
        tid = tdir.name
        for name in ("events.jsonl", "state.jsonl"):
            n = _validate_jsonl(tdir / name, yes)
            if n:
                findings.append(("corrupt-jsonl", tid, f"{name}: {n} bad line(s) {'quarantined' if yes else ''}"))
        for name in ("verification.json", "capabilities.json", "budget.json", "acceptance.json", "handoff.json"):
            p = tdir / name
            if p.exists() and read_json(p, None) is None:
                findings.append(("corrupt-json", tid, name))
                if yes:
                    p.rename(p.with_suffix(".json.corrupt"))
        try:
            st = str(read_frontmatter(tdir / "contract.md").get("status"))
        except Exception:
            st = "?"
        if st not in STATES and st not in {"in-progress", "in-review"}:
            hist = [h for h in history(tid) if h.get("to") in STATES]
            restore = hist[-1]["to"] if hist else "draft"
            findings.append(("invalid-status", tid, f"status '{st}' is not a workflow state → restore '{restore}'"))
            if yes:
                set_frontmatter(tdir / "contract.md", status=restore)
                _log(tid, f"status '{st}' was invalid; restored '{restore}' from state history")
        # 0b. state journal integrity (v3.3): roll forward partial transitions, flag broken chains
        if st in STATES:
            import statelock
            j = statelock.verify_journal(tdir / "state.jsonl", st)
            if j["state"] == "partial":
                findings.append(("partial-txn", tid, f"{j['problems'][0]} → roll forward to '{j['last']}'"))
                if yes:
                    set_frontmatter(tdir / "contract.md", status=j["last"])
                    _log(tid, f"rolled forward interrupted transition: status set to '{j['last']}' from the journal")
            elif j["state"] == "broken":
                findings.append(("journal-tamper", tid, "; ".join(j["problems"][:3]) + " → AMBIGUOUS: a human must review (not auto-fixed)"))
    for p in (LOCAL / "events.jsonl", STATE / "approvals.jsonl"):
        n = _validate_jsonl(p, yes)
        if n:
            findings.append(("corrupt-jsonl", "", f"{p.name}: {n} bad line(s)"))
    # 1. process registry: zombies (alive past 2× timeout) and dead runs
    for pf in sorted(PIDS.glob("*.json")) if PIDS.exists() else []:
        rec = read_json(pf, {}) or {}
        age = time.time() - float(rec.get("started", time.time()))
        if _alive(rec.get("pid")):
            if age > 2 * int(rec.get("timeout_s", 3600)):
                findings.append(("zombie", rec.get("task"), f"pid {rec['pid']} alive for {int(age)}s (timeout {rec.get('timeout_s')}s)"))
                if yes:
                    sandbox.kill_group(int(rec["pid"]))
                    pf.unlink(missing_ok=True)
        else:
            findings.append(("dead-run", rec.get("task"), f"pid {rec.get('pid')} is gone; run did not unregister"))
            if yes:
                pf.unlink(missing_ok=True)
    # 2. run journals stuck in 'running' with no live process
    for j in sorted((LOCAL / "runs").glob("RUN-*.json")) if (LOCAL / "runs").exists() else []:
        r = read_json(j, None)
        if r is None:
            findings.append(("corrupt-journal", "", str(j.name)))
            if yes:
                j.rename(j.with_suffix(".corrupt"))
            continue
        if r.get("state") == "running" and not any((read_json(p, {}) or {}).get("task") == r.get("task") for p in PIDS.glob("*.json")) \
                and time.time() - os.path.getmtime(j) > 3600:
            findings.append(("stale-journal", r.get("task"), f"{j.name} 'running' but untouched for >1h"))
            if yes:
                r["state"] = "halted"
                r.setdefault("steps", {})["recovered"] = {"status": "halted", "ts": now(), "msg": "recovered by aidlc recover"}
                write_json(j, r)
    # 3. abandoned claims (active state, no events/transitions for N hours)
    tasks = load_all_tasks()
    for tid, t in tasks.items():
        if t["status"] not in {"claimed", "context_ready", "executing"}:
            continue
        last = max([h.get("ts", "") for h in history(tid)] + [e.get("ts", "") for e in all_events() if e.get("task") == tid] or [""])
        if last:
            age_h = (time.time() - datetime.strptime(last, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()) / 3600
            if age_h > hours:
                findings.append(("abandoned", tid, f"{t['status']} by {t.get('owner')} with no activity for {age_h:.1f}h"))
                if yes:
                    save_partial(tid, "abandoned claim released")
                    transition(tid, "ready", "aidlc-recover", f"abandoned: no activity for {age_h:.1f}h (claim released)")
                    set_frontmatter(t["_dir"] / "contract.md", owner="unassigned")
                    _log(tid, f"claim released after {age_h:.1f}h of inactivity (owner was {t.get('owner')})")
    # 4. stale LOCK
    lock = STATE / "LOCK"
    if lock.exists():
        txt = lock.read_text()
        since = re.search(r"since:\s*(\S+)", txt)
        holder_task = _lock_task()
        alive = any((read_json(p, {}) or {}).get("task") == holder_task and _alive((read_json(p, {}) or {}).get("pid")) for p in PIDS.glob("*.json")) if PIDS.exists() else False
        age_h = ((time.time() - datetime.strptime(since.group(1), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()) / 3600) if since else 999
        if not alive and age_h > float(load_config().get("lock_ttl_hours", 6)):
            findings.append(("stale-lock", holder_task, f"LOCK held {age_h:.1f}h with no live process"))
            if yes:
                lock.unlink()
    for kind, tid, msg in findings:
        say(f"  {'🔧' if yes else '⚠️ '} {kind:<16} {tid or '-':<11} {msg}")
    if not findings:
        say("✅ nothing to recover: no zombies, dead runs, abandoned claims, stale locks or corrupt state")
    elif not yes:
        say(f"{len(findings)} issue(s). Re-run with --yes to fix (partial work is saved first).")
    event("recover", "ok", "", "recover", findings=len(findings), fixed=yes)
    if any(k == "journal-tamper" for k, _, _ in findings):
        say("❌ state history was edited or lost for at least one task. Review it, then run `aidlc ledger verify`.")
        return 2
    return 0 if not findings or yes else 1

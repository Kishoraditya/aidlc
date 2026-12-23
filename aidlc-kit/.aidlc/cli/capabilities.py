"""capabilities.py: capability-based tool authorization, checked at execution time (not by prompt).

Self-contained (no ``core`` import) because ``guard.py`` calls it on every tool call and must stay fast.

Per task, ``.aidlc/state/tasks/T/capabilities.json`` says exactly what the agent may touch::

    repository: {read: true, write: ["src/billing/**", "tests/billing/**"], delete: []}
    tools:      ["git.read", "git.diff", "test.run", ...]          # tool classes (policy/capabilities.json)
    external:   {network: none|restricted|host, database: none|sandbox|read, production: false|read}
    credentials:{allowed: ["STRIPE_TEST_KEY"]}
    grants:     [{cap: "tool:pkg.install", by: "human:ana", expires: "...", reason: "..."}]   # expiring
    revoked:    ["tool:fs.delete"]

It is generated from role → minus risk denials → minus always-deny → plus human grants. Every decision is
written to ``.aidlc.local/tool-calls.jsonl`` (tool-call audit) and counted in ``.aidlc.local/meter/T.json``
(feeds the multidimensional budgets). Agents may *request* an escalation; only humans grant it.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
POLICY = json.loads((ROOT / ".aidlc" / "policy" / "capabilities.json").read_text())
TASKS = ROOT / ".aidlc" / "state" / "tasks"
LOCAL = ROOT / ".aidlc.local"
METER = LOCAL / "meter"
AUDIT = LOCAL / "tool-calls.jsonl"
CLASS_RX = [(re.compile(rx, re.I), cls) for rx, cls in POLICY["tool_classes"]]
CRED_RX = re.compile(POLICY["credential_pattern"])
PROD_RX = [re.compile(x, re.I) for x in POLICY["production_markers"]]
PROTECTED = [".aidlc/policy/**", ".aidlc/agents/registry.yaml", ".aidlc/framework.lock", ".aidlc/CONSTITUTION.md",
             ".aidlc/cli/**", ".aidlc/scripts/**", ".aidlc/state/approvals.jsonl", ".aidlc/state/ledger.jsonl",
             ".aidlc/policy/extensions.lock", ".claude/settings.json", ".github/workflows/aidlc.yml", ".github/CODEOWNERS",
             ".aidlc/config.json", ".aidlc.local/config.json"]
FILE_WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit", "str_replace_based_edit_tool", "create_file", "apply_patch"}
READ_TOOLS = {"Read", "Grep", "Glob", "LS", "NotebookRead", "view"}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _match(path: str, globs: list[str]) -> bool:
    for g in globs or []:
        if fnmatch.fnmatch(path, g) or (g.startswith("**/") and fnmatch.fnmatch(path, g[3:])) or path == g.rstrip("/"):
            return True
        if g.endswith("/**") and (path == g[:-3] or path.startswith(g[:-2])):
            return True
    return False


def _rel(path: str) -> str:
    p = Path(path)
    try:
        return (p if p.is_absolute() else (Path.cwd() / p)).resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return p.as_posix()    # outside the repo → never matches write globs
    except OSError:            # Windows: resolve() can fail on some links; realpath still follows them
        real = Path(os.path.realpath(p if p.is_absolute() else Path.cwd() / p))
        try:
            return real.relative_to(Path(os.path.realpath(ROOT))).as_posix()
        except ValueError:
            return p.as_posix()


# ------------------------------------------------------------------------------------- generation
def generate(tid: str, fm: dict, test_globs: list[str] | None = None) -> dict:
    """Build the task's capability set from its contract front-matter (role, risk, touches, credentials)."""
    role = str(fm.get("role") or "builder")
    risk = str(fm.get("risk_class") or "S")
    rp = POLICY["roles"].get(role, POLICY["roles"]["builder"])
    rk = POLICY["risk"].get(risk, {})
    touches = fm.get("touches") or []
    touches = touches if isinstance(touches, list) else [str(touches)]
    write = rp.get("write")
    if write is None:                                 # code-writing roles: what the task touches + its tests
        write = list(touches) + list(test_globs or ["tests/**", "test/**", "**/test_*", "**/*_test.*", "**/*.test.*", "**/*.spec.*", "**/__tests__/**"])
    write = sorted(set(write) | {f".aidlc/state/tasks/{tid}/**"})
    tools = [t for t in rp["tools"] if t not in set(rk.get("deny_tools", [])) | set(POLICY["always_deny"])]
    order = ["none", "restricted", "host"]
    net = min(rp.get("network", "restricted"), rk.get("network", "host"), key=order.index)
    creds = fm.get("credentials") or []
    creds = creds if isinstance(creds, list) else [str(creds)]
    delete = fm.get("may_delete") or (list(touches) if rp.get("write") is None else [])
    old = read(tid) or {}
    cap = {"task": tid, "generated": _now(), "role": role, "risk_class": risk,
           "repository": {"read": True, "write": write, "delete": delete if isinstance(delete, list) else [str(delete)]},
           "tools": tools,
           "external": {"network": net, "database": rp.get("database", "none"), "production": rp.get("production", False)},
           "credentials": {"allowed": creds},
           "grants": old.get("grants", []), "revoked": old.get("revoked", []), "requests": old.get("requests", [])}
    write_caps(tid, cap)
    return cap


def read(tid: str) -> dict | None:
    p = TASKS / tid / "capabilities.json"
    try:
        return json.loads(p.read_text()) if p.exists() else None
    except (OSError, json.JSONDecodeError):
        return None


def write_caps(tid: str, cap: dict) -> None:
    p = TASKS / tid / "capabilities.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cap, indent=2) + "\n")


def effective(cap: dict) -> dict:
    """Capabilities after unexpired grants and revocations are applied."""
    eff = json.loads(json.dumps(cap))
    now = _now()
    for g in cap.get("grants", []):
        if g.get("expires") and g["expires"] < now:
            continue
        kind, _, val = g["cap"].partition(":")
        if kind == "tool" and val not in eff["tools"] and val not in POLICY["always_deny"]:
            eff["tools"].append(val)
        elif kind == "write":
            eff["repository"]["write"].append(val)
        elif kind == "delete":
            eff["repository"]["delete"].append(val)
        elif kind == "network":
            eff["external"]["network"] = val
        elif kind == "credential":
            eff["credentials"]["allowed"].append(val)
        elif kind == "production":
            eff["external"]["production"] = val
        elif kind == "database":
            eff["external"]["database"] = val
    for r in cap.get("revoked", []):
        kind, _, val = r.partition(":")
        if kind == "tool" and val in eff["tools"]:
            eff["tools"].remove(val)
        elif kind == "write" and val in eff["repository"]["write"]:
            eff["repository"]["write"].remove(val)
    return eff


# ------------------------------------------------------------------------------------- classification
def segments(cmd: str) -> list[str]:
    """Split a shell line into simple commands (on ; && || | and newlines), stripping env assignments."""
    parts = re.split(r"\s*(?:&&|\|\||;|\||\n)\s*", cmd.strip())
    out = []
    for p in parts:
        p = re.sub(r"^\s*(\w+=\S*\s+)+", "", p).strip()
        p = re.sub(r"^(time|nohup|exec|command)\s+", "", p)
        if p:
            out.append(p)
    return out


def classify(cmd: str) -> list[tuple[str, str]]:
    """Tool class for each simple command in a shell line."""
    res = []
    for seg in segments(cmd):
        cls = next((c for rx, c in CLASS_RX if rx.search(seg)), POLICY["default_class"])
        res.append((seg, cls))
    return res


def _rm_targets(seg: str) -> list[str]:
    try:
        toks = shlex.split(seg)
    except ValueError:
        toks = seg.split()
    return [t for t in toks[1:] if not t.startswith("-")]


REDIRECT_RX = re.compile(r"(?<![<>&\d])\d?>{1,2}\s*([^\s&|;<>]+)")


def shell_write_targets(cmd: str) -> list[str]:
    """Files a shell line writes to: redirections, tee, cp/mv destinations, touch/mkdir, sed -i."""
    out = [m.group(1) for m in REDIRECT_RX.finditer(cmd)]
    for seg in segments(cmd):
        try:
            toks = shlex.split(seg)
        except ValueError:
            toks = seg.split()
        if not toks:
            continue
        args = [x for x in toks[1:] if not x.startswith("-")]
        if toks[0] == "tee":
            out += args
        elif toks[0] in {"cp", "mv", "install", "ln"} and len(args) >= 2:
            out.append(args[-1])
        elif toks[0] in {"touch", "mkdir", "truncate"}:
            out += args
        elif toks[0] == "sed" and any(x.startswith("-i") for x in toks[1:]) and args:
            out.append(args[-1])
    return [o for o in out if o not in {"/dev/null", "/dev/stdout", "/dev/stderr"} and not o.startswith(("&", "/tmp/", "/dev/"))]


def check(tool: str, tool_input: dict, tid: str) -> str | None:
    """Return a denial reason if the call exceeds the task's capabilities (None = allowed)."""
    cap = read(tid)
    # v3.3: harness-protected paths are enforced with or without a capability file (and with or without a task)
    grants = {g["cap"] for g in (cap or {}).get("grants", [])}
    if tool == "Bash" or tool == "shell":
        for target in shell_write_targets(str(tool_input.get("command", ""))):
            rel = _rel(target)
            if _match(rel, PROTECTED) and f"write:{rel}" not in grants:
                return f"shell write to harness-protected {rel} is not allowed for agents."
    elif tool in FILE_WRITE_TOOLS:
        path = str(tool_input.get("file_path") or tool_input.get("path") or tool_input.get("notebook_path") or "")
        rel = _rel(path) if path else ""
        if rel and _match(rel, PROTECTED) and f"write:{rel}" not in grants:
            return f"{rel} is harness-protected (policy, identity, ledger, approvals, CI): agents never edit it; a human changes it in a reviewed PR."
    if not cap:
        return None                              # no capability file yet → role-agnostic guard rules only
    eff = effective(cap)
    tools = set(eff["tools"])
    hint = f" Request it: ./aidlc caps request {tid} <cap> --reason \"...\" (a human grants, with expiry)."
    if tool == "Bash" or tool == "shell":
        cmd = str(tool_input.get("command", ""))
        if any(rx.search(cmd) for rx in PROD_RX):
            prod = eff["external"].get("production")
            mutating = any(c in {"infra.mutate", "db.write", "container.run", "shell.exec", "fs.delete"} for _, c in classify(cmd))
            if not prod or (mutating and prod != "write"):
                return "production target detected: this task has no production capability (production changes are human-only)." + hint
        for name in (m.group(1) or m.group(2) for m in CRED_RX.finditer(cmd)):
            if name and name not in eff["credentials"]["allowed"]:
                return f"credential ${name} is not allowed for {tid} (capabilities.credentials.allowed)." + hint
        for target in shell_write_targets(cmd):
            rel = _rel(target)
            if _match(rel, PROTECTED):
                return f"shell write to harness-protected {rel} is not allowed for agents."
            if not _match(rel, eff["repository"]["write"]) and not rel.startswith(".aidlc.local/"):
                return f"shell write to {rel} is outside capabilities.repository.write for {tid}." + hint
        for seg, cls in classify(cmd):
            if cls not in tools:
                return f"tool class '{cls}' (\"{seg[:60]}\") is not authorised for {tid} (role {cap['role']}, risk {cap['risk_class']})." + hint
            if cls == "network.request" and eff["external"]["network"] == "none":
                return f"network access is not authorised for {tid} (external.network=none)." + hint
            if cls in {"db.read", "db.write"} and eff["external"]["database"] == "none":
                return f"database access is not authorised for {tid}." + hint
            if cls == "fs.delete":
                tests_rx = re.compile(r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]*$|_test\.\w+$|\.(test|spec)\.\w+$")
                granted = [g["cap"][7:] for g in cap.get("grants", []) if g["cap"].startswith("delete:")]
                for tgt in _rm_targets(seg):
                    if tests_rx.search(_rel(tgt)) and not _match(_rel(tgt), granted):
                        return f"deleting test file {_rel(tgt)} is not allowed (never delete tests; a human may grant delete:<glob>)." + hint
                bad = [t for t in _rm_targets(seg) if not _match(_rel(t), eff["repository"]["delete"])
                       and not _rel(t).startswith((".aidlc.local/", "/tmp/")) and not t.startswith("/tmp/")]
                if bad:
                    return f"deleting {bad[0]} is outside capabilities.repository.delete for {tid}." + hint
        return None
    if tool in FILE_WRITE_TOOLS:
        path = str(tool_input.get("file_path") or tool_input.get("path") or tool_input.get("notebook_path") or "")
        rel = _rel(path)
        if path and _match(rel, PROTECTED) and not any(g["cap"] == f"write:{rel}" for g in cap.get("grants", [])):
            return f"{rel} is harness-protected (policy, identity, ledger, approvals, CI): agents never edit it; a human changes it in a reviewed PR."
        if path and not _match(rel, eff["repository"]["write"]) and not rel.startswith(".aidlc.local/"):
            return f"writing {rel} is outside capabilities.repository.write for {tid} (scope: {', '.join(eff['repository']['write'][:6])})." + hint
        return None
    if tool in {"WebFetch", "WebSearch"}:
        if "network.request" not in tools and eff["external"]["network"] != "host":
            return f"web access is not authorised for {tid}." + hint
        return None
    if tool.startswith("mcp__"):
        server = tool.split("__")[1] if tool.count("__") >= 2 else tool[5:]
        allowed = any(fnmatch.fnmatch(f"mcp.{server}.{tool.split('__')[-1]}", t) or t == f"mcp.{server}" or t == f"mcp.{server}.*" for t in tools)
        if not allowed:
            return f"MCP tool {tool} is not authorised for {tid} (add 'mcp.{server}' via a human grant)." + hint
        return None
    if tool in {"Task", "Agent"}:
        return None if "agent.spawn" in tools or cap["role"] in {"orchestrator", "builder"} else f"spawning sub-agents is not authorised for {tid}." + hint
    return None


# ------------------------------------------------------------------------------------- audit + meters
def meter(tid: str, tool: str, tool_input: dict, decision: str, reason: str = "") -> dict:
    """Count the call for budgets and append it to the tool-call audit (Layer 3)."""
    METER.mkdir(parents=True, exist_ok=True)
    p = METER / f"{tid or 'none'}.json"
    try:
        m = json.loads(p.read_text()) if p.exists() else {}
    except (OSError, json.JSONDecodeError):
        m = {}
    m.setdefault("started", time.time())
    m["tool_calls"] = m.get("tool_calls", 0) + 1
    classes = []
    if tool in {"Bash", "shell"}:
        m["shell_commands"] = m.get("shell_commands", 0) + 1
        classes = [c for _, c in classify(str(tool_input.get("command", "")))]
        if "network.request" in classes:
            m["network_requests"] = m.get("network_requests", 0) + 1
    elif tool in {"WebFetch", "WebSearch"}:
        m["network_requests"] = m.get("network_requests", 0) + 1
    if decision == "deny":
        m["denials"] = m.get("denials", 0) + 1
    m["last"] = time.time()
    p.write_text(json.dumps(m))
    try:
        with AUDIT.open("a") as fh:
            subj = str(tool_input.get("command") or tool_input.get("file_path") or tool_input.get("path") or tool_input.get("url") or "")
            fh.write(json.dumps({"ts": _now(), "task": tid, "agent": os.environ.get("AIDLC_AGENT", "unknown"),
                                 "tool": tool, "classes": classes, "decision": decision, "reason": reason[:240],
                                 "subject": re.sub(r"(?i)(token|secret|key|password)=\S+", r"\1=[REDACTED]", subj)[:200]}) + "\n")
    except OSError:
        pass
    return m


def budget_check(tid: str, m: dict) -> str | None:
    """Hard-limit check for the tool-level budget dimensions (limits written by execution.py)."""
    b = TASKS / tid / "budget.json"
    try:
        limits = json.loads(b.read_text()).get("effective", {}) if b.exists() else {}
    except (OSError, json.JSONDecodeError):
        return None
    for dim in ("tool_calls", "shell_commands", "network_requests"):
        if dim in limits and m.get(dim, 0) > int(limits[dim]):
            return (f"budget exhausted for {tid}: {dim} {m.get(dim)} > {limits[dim]}. Stop, save evidence, and ask a human: "
                    f"./aidlc budget extend {tid} --dim {dim}=<n> --by human:<name>")
    return None


def active_task() -> str:
    """Task the current agent works on: AIDLC_TASK, else the repository LOCK's task."""
    if os.environ.get("AIDLC_TASK"):
        return os.environ["AIDLC_TASK"]
    lock = ROOT / ".aidlc" / "state" / "LOCK"
    if lock.exists() and os.environ.get("AIDLC_AGENT"):
        m = re.search(r"^task:\s*(\S+)", lock.read_text(), re.M)
        return m.group(1) if m else ""
    return ""


# ------------------------------------------------------------------------------------- grants (human)
def _ttl(s: str) -> timedelta:
    m = re.fullmatch(r"(\d+)\s*([mhd])", s.strip())
    if not m:
        raise SystemExit("❌ --ttl like 30m, 2h, 1d")
    return timedelta(**{{"m": "minutes", "h": "hours", "d": "days"}[m.group(2)]: int(m.group(1))})


def grant(tid: str, cap_str: str, by: str, ttl: str = "4h", reason: str = "") -> dict:
    """Human grants an expiring capability (refused inside agent sessions)."""
    if os.environ.get("AIDLC_AGENT"):
        raise SystemExit("❌ capability grants are human-only (you are in an agent session)")
    if not by.startswith("human:"):
        raise SystemExit("❌ --by must be human:<name>")
    kind, _, val = cap_str.partition(":")
    if kind not in {"tool", "write", "delete", "network", "credential", "production", "database"} or not val:
        raise SystemExit("❌ cap like tool:pkg.install · write:src/legacy/** · delete:tmp/** · network:host · credential:NAME · production:read · database:sandbox")
    if kind == "tool" and val in POLICY["always_deny"]:
        raise SystemExit(f"❌ {val} is always denied to agents (policy/capabilities.json always_deny). A human does it directly.")
    if kind == "production" and val == "write":
        raise SystemExit("❌ production:write is never granted to agents; production changes go through the release process")
    cap = read(tid)
    if not cap:
        raise SystemExit(f"❌ {tid} has no capabilities.json yet (generated at the context step)")
    g = {"cap": cap_str, "by": by, "ts": _now(), "expires": (datetime.now(timezone.utc) + _ttl(ttl)).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "reason": reason}
    cap.setdefault("grants", []).append(g)
    cap["revoked"] = [r for r in cap.get("revoked", []) if r != cap_str]
    for r in cap.get("requests", []):
        if r.get("cap") == cap_str and r.get("status") == "pending":
            r["status"] = "granted"
    write_caps(tid, cap)
    return g


def revoke(tid: str, cap_str: str, by: str) -> None:
    """Revoke a capability immediately (humans and orchestrators may revoke; revocation only narrows)."""
    cap = read(tid)
    if not cap:
        raise SystemExit(f"❌ {tid} has no capabilities.json")
    cap.setdefault("revoked", []).append(cap_str)
    cap["grants"] = [g for g in cap.get("grants", []) if g["cap"] != cap_str]
    cap.setdefault("history", []).append({"ts": _now(), "revoked": cap_str, "by": by})
    write_caps(tid, cap)


def request(tid: str, cap_str: str, reason: str) -> dict:
    """An agent asks for an escalation; it becomes a pending human approval."""
    cap = read(tid) or {}
    r = {"cap": cap_str, "reason": reason, "by": os.environ.get("AIDLC_AGENT", "unknown"), "ts": _now(), "status": "pending"}
    cap.setdefault("requests", []).append(r)
    write_caps(tid, cap)
    with (ROOT / ".aidlc" / "state" / "approvals.jsonl").open("a") as fh:
        fh.write(json.dumps({"id": f"A-cap-{int(time.time())}", "ts": _now(), "kind": "capability", "target": tid,
                             "status": "pending", "requested_by": r["by"], "cap": cap_str, "reason": reason}) + "\n")
    return r

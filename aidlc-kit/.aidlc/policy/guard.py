#!/usr/bin/env python3
"""guard.py: deterministic pre-tool guardrail for AI agents (stdlib only).

Two modes:

1. **Claude Code PreToolUse hook** (wired in ``.claude/settings.json``): reads the hook JSON from stdin
   (``{"tool_name": ..., "tool_input": {...}}``). On a violation it writes the reason to stderr and exits **2**,
   which blocks the call and shows the reason to the agent. Exit 0 = allow.
2. **CLI for any other harness / wrapper / git hook**::

       guard.py cmd  "git push origin main"      # check a shell command
       guard.py path ".env"                      # check a file access
   Exit 0 = allowed, 2 = blocked (reason on stderr).

Rules come from ``guard-rules.json`` next to this file (see process/17). Every block is appended to
``.aidlc/state/logs/events.jsonl`` as a ``security`` event, so denials are auditable.

Kill switch: if ``.aidlc/state/STOP`` exists, every mutating tool call is blocked.

Known limits (by design, it's a safety net, not a sandbox): regex matching can be evaded by obfuscated
commands, so pair it with an OS sandbox/container for L3/L4 autonomy.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RULES = json.loads((HERE / "guard-rules.json").read_text())
STOP_FILE = ROOT / ".aidlc" / "state" / "STOP"
EVENTS = ROOT / ".aidlc.local" / "events.jsonl"  # guard denials are machine-local; audit via `aidlc audit`/dashboard
URL_RE = re.compile(r"https?://[^\s'\"|;)]+")


def _log_block(kind: str, subject: str, reason: str) -> None:
    """Append a security event for an enforced denial (best effort, never raises)."""
    try:
        EVENTS.parent.mkdir(parents=True, exist_ok=True)
        evt = {
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "agent": os.environ.get("AIDLC_AGENT", "unknown"),
            "role": os.environ.get("AIDLC_ROLE", "builder"),
            "task": os.environ.get("AIDLC_TASK", ""),
            "event": "security", "name": f"guard:{kind}", "status": "blocked",
            "attrs": {"subject": subject[:300], "reason": reason},
        }
        with EVENTS.open("a") as fh:
            fh.write(json.dumps(evt) + "\n")
    except OSError:
        pass


def check_path(path: str) -> str | None:
    """Return a denial reason if ``path`` is a protected secret/credential path, else None."""
    p = path.replace("\\", "/")
    name = p.rsplit("/", 1)[-1]
    for allow in RULES["allow_paths"]:
        if fnmatch.fnmatch(name, allow) or fnmatch.fnmatch(p, allow):
            return None
    for pat in RULES["deny_paths"]:
        if fnmatch.fnmatch(name, pat) or fnmatch.fnmatch(p, pat) or fnmatch.fnmatch(p, f"*/{pat}"):
            return f"access to protected path '{path}' is blocked (secrets/credentials). Use .env.example placeholders."
    return None


def _current_branch() -> str:
    """Best-effort current git branch name."""
    try:
        return subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


AGENT_ENV = ("AIDLC_AGENT", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "AI_AGENT", "GEMINI_CLI",
             "CODEX_SANDBOX", "CODEX_SANDBOX_NETWORK_DISABLED", "CURSOR_AGENT")   # same list as core.AGENT_ENV_MARKERS


def _in_agent() -> bool:
    """True when the call comes from an agent harness (AIDLC_AGENT, or the harness's own marker)."""
    return any(os.environ.get(k) for k in AGENT_ENV)


def _flat(cmd: str) -> str:
    """The command with quotes, backslash escapes and repeated spaces taken out, so `./aidlc "approve"` and
    `./aidlc ap\\prove` are read as `./aidlc approve`."""
    return re.sub(r"\s+", " ", re.sub(r"[\"'`\\]", "", cmd))


def check_command(cmd: str) -> str | None:
    """Return a denial reason if the shell command violates policy, else None."""
    flat = _flat(cmd)
    for rx in RULES["blocked_regex"]:
        if re.search(rx, cmd) or re.search(rx, flat):
            return f"command matches blocked pattern /{rx}/. Destructive or human-only action (see .aidlc/policy/permissions.yaml)."

    # Pushing to a protected branch (explicitly, or implicitly while on it).
    protected = set(RULES["protected_branches"])
    if re.search(r"\bgit\s+push\b", cmd):
        try:
            tokens = shlex.split(cmd)
        except ValueError:
            tokens = cmd.split()
        targets = {t.split(":")[-1] for t in tokens if not t.startswith("-")}
        if targets & protected or (len(targets) <= 3 and _current_branch() in protected):
            return "pushing to a protected branch is blocked. Push your task branch and open a PR."

    # Reading secrets through the shell.
    for tok in re.split(r"[\s'\"=<>|;&]+", cmd):
        if tok and ("/" in tok or tok.startswith(".") or "." in tok) and check_path(tok):
            return check_path(tok)

    # Network egress to non-allowlisted hosts.
    allow = RULES["network_allowlist"]
    for url in URL_RE.findall(cmd):
        host = (urlparse(url).hostname or "").lower()
        if host and not any(host == a or host.endswith("." + a) for a in allow):
            return f"network access to '{host}' is not allowlisted (.aidlc/policy/guard-rules.json)."
    return None


def _base_rules(tool: str, tool_input: dict) -> str | None:
    """Repository-wide rules (kill switch, destructive commands, secrets, protected branches, egress)."""
    if STOP_FILE.exists() and tool in RULES["mutating_tools"]:
        return "kill switch active (.aidlc/state/STOP exists). No mutating actions until a human removes it."
    if tool == "Bash":
        return check_command(str(tool_input.get("command", "")))
    for key in ("file_path", "path", "notebook_path"):
        if key in tool_input:
            return check_path(str(tool_input[key]))
    return None


def evaluate(tool: str, tool_input: dict) -> str | None:
    """Evaluate a tool call: base rules → task capabilities (execution-time authorization) → tool budgets.

    Every call is metered and audited (.aidlc.local/tool-calls.jsonl) when a task is active.
    """
    reason = _base_rules(tool, tool_input)
    try:
        sys.path.insert(0, str(ROOT / ".aidlc" / "cli"))
        import capabilities as caps
    except Exception:  # never let a broken optional module disable the base rules
        return reason
    tid = caps.active_task()
    if not tid:
        if not reason and _in_agent():
            try:
                reason = caps.check(tool, tool_input, "")      # harness-protected paths hold even with no task
            except Exception as e:
                reason = f"protected-path check error: {e}"
        return reason
    if not reason:
        try:
            import identity
            reason = identity.check(tool, tool_input, tid)
        except Exception as e:  # identity failures must fail closed for mutating calls
            reason = f"identity check error: {e}" if _in_agent() else None
    if not reason:
        reason = caps.check(tool, tool_input, tid)
    if not reason and tool in {"Read", "NotebookRead", "Grep", "Glob"}:
        reason = _read_boundary(tid, tool_input)
    if not reason and tool == "Bash":
        reason = _shell_read_boundary(tid, str(tool_input.get("command", "")))
    m = caps.meter(tid, tool, tool_input, "deny" if reason else "allow", reason or "")
    if not reason:
        reason = caps.budget_check(tid, m)
    return reason


def _read_boundary(tid: str, tool_input: dict) -> str | None:
    """v4: reads stay inside the task's boundary (context package + retrieved files + expansions).
    context.enforce_reads: block (default) | warn (log only) | off. Shell reads go through _shell_read_boundary (v4.1)."""
    path = str(tool_input.get("file_path") or tool_input.get("notebook_path") or tool_input.get("path") or "")
    if not path:
        return None
    try:                         # v4.1: hold-out tests are refused whatever the boundary mode
        import holdout
        import taskbound
        rel = taskbound._rel(path)
        if rel and holdout.is_holdout(rel):
            _log_block("holdout-read", path, "hold-out acceptance material")
            return f"{path}: hold-out acceptance material (written by a human, run only by the evaluator)"
    except Exception:
        pass
    if tool_input.get("path") and not (tool_input.get("file_path") or tool_input.get("notebook_path")):
        return None              # Grep/Glob over a folder: only the hold-out check applies
    try:
        import core
        mode = str((core.load_config().get("context") or {}).get("enforce_reads", "block"))
        if mode == "off" or not (core.task_dir(tid) / "boundary.json").exists():
            return None
        import taskbound
        ok, why = taskbound.check_path(tid, path, "read")
    except Exception:            # an optional layer failing never blocks reads (the base rules above still hold)
        return None
    if ok:
        return None
    _log_block("read-outside-boundary", path, why)
    return None if mode == "warn" else f"{path}: {why}"


def _shell_read_boundary(tid: str, cmd: str) -> str | None:
    """v4.1: the read boundary also covers the obvious shell reads (cat, head, grep, sed, `< file`, …).
    Hold-out paths are refused in every mode; other paths follow context.enforce_reads (block | warn | off).
    Parsing is best effort (taskbound.shell_reads): variables, globs and code that opens files are not seen."""
    try:
        import core
        import taskbound
        mode = str((core.load_config().get("context") or {}).get("enforce_reads", "block"))
        has_boundary = (core.task_dir(tid) / "boundary.json").exists()
        bad = taskbound.check_shell(tid, cmd) if (has_boundary or (ROOT / ".aidlc" / "holdout").is_dir()) else []
    except Exception:
        return None
    hold = [(p, w) for p, w in bad if "hold-out" in w]
    rest = [(p, w) for p, w in bad if "hold-out" not in w] if has_boundary and mode != "off" else []
    for p, w in hold:
        _log_block("holdout-read", p, w)
    for p, w in rest:
        _log_block("shell-read-outside-boundary", p, w)
    if hold:
        return f"{hold[0][0]}: {hold[0][1]}"
    if rest and mode != "warn":
        return f"{rest[0][0]}: {rest[0][1]} (shell read)"
    return None


def _deny(kind: str, subject: str, reason: str) -> None:
    """Log and exit with the blocking code understood by Claude Code hooks (2)."""
    _log_block(kind, subject, reason)
    print(f"AI-DLC guard: {reason}", file=sys.stderr)
    sys.exit(2)


def main() -> None:
    """Entry point: CLI mode if args are given, otherwise hook mode (JSON on stdin)."""
    if len(sys.argv) >= 3 and sys.argv[1] in {"cmd", "path"}:
        subject = " ".join(sys.argv[2:])
        reason = check_command(subject) if sys.argv[1] == "cmd" else check_path(subject)
        if STOP_FILE.exists() and sys.argv[1] == "cmd":
            reason = reason or "kill switch active (.aidlc/state/STOP exists)."
        if reason:
            _deny(sys.argv[1], subject, reason)
        print("allowed")
        return
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        sys.exit(0)  # not a hook payload, so fail open (CI and the sandbox remain as backstops)
    tool = data.get("tool_name", "")
    tool_input = data.get("tool_input", {}) or {}
    reason = evaluate(tool, tool_input)
    if reason:
        _deny(tool, json.dumps(tool_input)[:300], reason)
    sys.exit(0)


if __name__ == "__main__":
    main()

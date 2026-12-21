"""identity.py: agent identity verified at tool execution, not only in configuration or prompts.

Checked by ``guard.py`` on every *mutating* tool call while a task is active:

1. **Registered**: ``AIDLC_AGENT`` must be an ``id`` in ``.aidlc/agents/registry.yaml`` (an agent cannot register
   itself: the registry is CODEOWNERS-protected and writes to it are outside every task's write scope).
2. **Role**: ``AIDLC_ROLE`` (if set) must be one of that agent's ``roles``.
3. **Ownership**: the task's ``owner`` must be this agent (another agent cannot write into a claimed task).
4. **Autonomy**: the task's autonomy must not exceed the agent's ``max_autonomy``.
5. **Session token** (headless runs, or always when ``identity.require_token`` is true): ``AIDLC_SESSION_TOKEN`` is an
   HMAC of agent|task|role|expiry with a machine-local key (``.aidlc.local/identity.key``, unreadable to agents via the
   guard's path rules). The pipeline issues one per run; ``aidlc session issue`` issues one for an interactive session.

Identity env vars come from the process that launched the agent (the harness), which the agent's own shell cannot
change for the hook process. Human sessions (no ``AIDLC_AGENT``) are not restricted here.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REGISTRY = ROOT / ".aidlc" / "agents" / "registry.yaml"
KEY = ROOT / ".aidlc.local" / "identity.key"
ORDER = ["L0", "L1", "L2", "L3", "L4"]
READ_ONLY_CLASSES = {"shell.read", "git.read", "git.diff", "test.run", "lint.run", "aidlc.cli", "infra.read", "db.read"}


def registry() -> dict[str, dict]:
    import sys
    sys.path.insert(0, str(HERE))
    import tiny_yaml
    data = tiny_yaml.load_file(REGISTRY) or {}
    out = {}
    for a in (data.get("agents") or []) if isinstance(data, dict) else []:
        if isinstance(a, dict) and a.get("id"):
            out[str(a["id"])] = a
            for al in a.get("aliases") or []:          # AIDLC_AGENT=claude → claude-code
                out.setdefault(str(al), a)
    return out


def _key() -> bytes:
    if not KEY.exists():
        KEY.parent.mkdir(parents=True, exist_ok=True)
        KEY.write_bytes(secrets.token_bytes(32))
        try:
            os.chmod(KEY, 0o600)
        except OSError:
            pass
    return KEY.read_bytes()


def issue(agent: str, task: str, role: str = "", ttl: int = 8 * 3600) -> str:
    exp = int(time.time()) + ttl
    msg = f"{agent}|{task}|{role}|{exp}".encode()
    sig = hmac.new(_key(), msg, hashlib.sha256).hexdigest()[:32]
    return f"v1.{agent}.{task}.{role or '-'}.{exp}.{sig}"


def verify_token(token: str, agent: str, task: str) -> str | None:
    """None if valid, else the reason."""
    try:
        v, rest = token.split(".", 1)
        a, t, role, exp, sig = rest.rsplit(".", 4)
    except ValueError:
        return "malformed session token"
    if v != "v1" or a != agent or t != task:
        return f"session token is for {a}/{t}, not {agent}/{task}"
    if int(exp) < time.time():
        return "session token expired"
    good = hmac.new(_key(), f"{a}|{t}|{'' if role == '-' else role}|{exp}".encode(), hashlib.sha256).hexdigest()[:32]
    return None if hmac.compare_digest(good, sig) else "session token signature invalid (forged or from another machine)"


def _config() -> dict:
    cfg = {}
    for p in (ROOT / ".aidlc" / "config.json", ROOT / ".aidlc.local" / "config.json"):
        try:
            cfg.update(json.loads(p.read_text()).get("identity", {}) if p.exists() else {})
        except (OSError, json.JSONDecodeError):
            pass
    return {"require_registered": cfg.get("require_registered", True), "require_token": cfg.get("require_token", False),
            "enforce_ownership": cfg.get("enforce_ownership", True)}


def _frontmatter(tid: str) -> dict:
    p = ROOT / ".aidlc" / "state" / "tasks" / tid / "contract.md"
    out = {}
    if p.exists():
        m = re.match(r"^---\n(.*?)\n---", p.read_text(), re.S)
        for line in (m.group(1).splitlines() if m else []):
            if ":" in line and not line.startswith("#"):
                k, v = line.split(":", 1)
                out[k.strip()] = v.split("#")[0].strip()
    return out


def mutating(tool: str, tool_input: dict) -> bool:
    if tool in {"Read", "Grep", "Glob", "LS", "NotebookRead", "WebSearch", "WebFetch", "view"}:
        return False
    if tool in {"Bash", "shell"}:
        import capabilities as caps
        return any(c not in READ_ONLY_CLASSES for _, c in caps.classify(str(tool_input.get("command", ""))))
    return True


def check(tool: str, tool_input: dict, tid: str) -> str | None:
    """Deny reason or None."""
    agent = os.environ.get("AIDLC_AGENT")
    if not agent or not tid or not mutating(tool, tool_input):
        return None
    cfg = _config()
    reg = registry()
    a = reg.get(agent)
    if cfg["require_registered"] and a is None:
        return (f"agent identity '{agent}' is not registered in .aidlc/agents/registry.yaml. A human registers agents "
                f"(CODEOWNERS); registered: {', '.join(sorted(reg)) or 'none'}")
    role = os.environ.get("AIDLC_ROLE")
    if a and role and a.get("roles") and role not in a["roles"]:
        return f"agent {agent} is not allowed the role '{role}' (registry roles: {', '.join(a['roles'])})"
    fm = _frontmatter(tid)
    owner = fm.get("owner", "")
    canon = lambda x: str((reg.get(x) or {}).get("id") or x)  # noqa: E731 - aliases (claude → claude-code) are one identity
    if cfg["enforce_ownership"] and owner and owner not in {"unassigned", "", agent} and canon(owner) != canon(agent):
        return f"{tid} is owned by {owner}; {agent} may not modify it (hand off or reassign first)"
    if a and fm.get("autonomy") in ORDER and str(a.get("max_autonomy", "L4")) in ORDER and \
            ORDER.index(fm["autonomy"]) > ORDER.index(str(a["max_autonomy"])):
        return f"{tid} needs autonomy {fm['autonomy']} but {agent} is registered up to {a['max_autonomy']}"
    tok = os.environ.get("AIDLC_SESSION_TOKEN")
    if tok:
        why = verify_token(tok, agent, tid)
        if why:
            return f"identity check failed: {why}"
    elif cfg["require_token"]:
        return "identity.require_token is on: this session has no AIDLC_SESSION_TOKEN (issued by the pipeline or `aidlc session issue`)"
    return None

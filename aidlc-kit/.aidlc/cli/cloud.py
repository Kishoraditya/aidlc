"""Cloud / remote agent runtimes (v3.3): devcontainers, Codespaces, GitHub Copilot coding agent, Claude Code on the
web / in CI, Cursor background agents, and ephemeral GitHub-hosted runners.

``detect()`` tells the harness where it is running, so evidence records it and boundaries are chosen honestly:
an ephemeral runner VM is discarded after the run (a strong *host* boundary), but it still holds the job's
secrets and network, so the in-job sandbox (ns/bwrap) still applies.

``check()`` validates that the cloud environment definitions agree with each other and with the repo: the same
Python/Node versions, the sandbox tooling installed, `./aidlc doctor` run on create, least-privilege workflow
permissions, secrets only via environments, and concurrency per task.
"""
from __future__ import annotations

import json
import os
import re

from core import ROOT, now, say


def detect() -> dict:
    e = os.environ
    kind = ("github-runner" if e.get("GITHUB_ACTIONS") == "true" else
            "codespaces" if e.get("CODESPACES") == "true" else
            "claude-code-remote" if e.get("CLAUDE_CODE_REMOTE") or e.get("CLAUDE_CODE_ENTRYPOINT") == "remote" else
            "cursor-background" if e.get("CURSOR_AGENT") or e.get("CURSOR_BACKGROUND_AGENT") else
            "gitpod" if e.get("GITPOD_WORKSPACE_ID") else
            "devcontainer" if e.get("REMOTE_CONTAINERS") or e.get("DEVCONTAINER") or e.get("AIDLC_RUNTIME") == "devcontainer" else
            e.get("AIDLC_RUNTIME") or "local")
    ephemeral = kind == "github-runner" and e.get("RUNNER_ENVIRONMENT", "github-hosted") == "github-hosted"
    return {"runtime": kind, "ephemeral_vm": ephemeral, "ci": bool(e.get("CI")), "ts": now()}


def _strip_jsonc(t: str) -> str:
    t = re.sub(r"(?m)^\s*//.*$", "", t)
    return re.sub(r",(\s*[}\]])", r"\1", t)


def _versions(text: str) -> dict:
    out = {}
    m = re.search(r"python[-:]?(?:version)?[\"':\s]*\"?(3\.\d+)", text, re.I)
    if m:
        out["python"] = m.group(1)
    m = re.search(r"node[^\n]*?version\"?\s*[:=]\s*\"?(lts(?:/\*)?|\d+)", text, re.I)
    if m:
        out["node"] = m.group(1).replace("/*", "")
    return out


def check() -> dict:
    import tiny_yaml
    findings = []
    dc_p = ROOT / ".devcontainer" / "devcontainer.json"
    ss_p = ROOT / ".github" / "workflows" / "copilot-setup-steps.yml"
    ag_p = ROOT / ".github" / "workflows" / "aidlc-agent.yml"
    dc = ss = ag = None
    if dc_p.exists():
        try:
            dc = json.loads(_strip_jsonc(dc_p.read_text()))
        except json.JSONDecodeError as e:
            findings.append(("block", "devcontainer.json", f"not valid JSON(C): {e}"))
    else:
        findings.append(("warn", "devcontainer.json", "missing: humans, Codespaces and cloud agents get different environments"))
    if dc:
        cmds = " ".join(str(dc.get(k, "")) for k in ("onCreateCommand", "postCreateCommand", "postStartCommand"))
        if "aidlc doctor" not in cmds:
            findings.append(("warn", "devcontainer.json", "postCreateCommand should run ./aidlc doctor"))
        if "bubblewrap" not in cmds and "bwrap" not in cmds:
            findings.append(("warn", "devcontainer.json", "install bubblewrap so headless agents get a strength-4 sandbox"))
    if ss_p.exists():
        ss = tiny_yaml.loads(ss_p.read_text())
        jobs = (ss or {}).get("jobs") or {}
        if "copilot-setup-steps" not in jobs:
            findings.append(("block", "copilot-setup-steps.yml", "the job must be named `copilot-setup-steps` or Copilot ignores it"))
        perms = json.dumps((ss or {}).get("permissions", {})) + json.dumps((jobs.get("copilot-setup-steps") or {}).get("permissions", {}))
        if "write" in perms:
            findings.append(("block", "copilot-setup-steps.yml", "setup steps need read-only permissions"))
    else:
        findings.append(("warn", "copilot-setup-steps.yml", "missing: Copilot coding agent starts without your toolchain"))
    if ag_p.exists():
        ag = tiny_yaml.loads(ag_p.read_text())
        txt = ag_p.read_text()
        if "pull_request_target" in txt:
            findings.append(("block", "aidlc-agent.yml", "never run agents on pull_request_target (untrusted code with secrets)"))
        if re.search(r"permissions:\s*write-all", txt):
            findings.append(("block", "aidlc-agent.yml", "write-all permissions: grant contents/pull-requests write only"))
        if "concurrency" not in (ag or {}):
            findings.append(("warn", "aidlc-agent.yml", "no concurrency group: two runs could claim the same task"))
        if "secrets." in txt and "environment:" not in txt:
            findings.append(("warn", "aidlc-agent.yml", "put model API keys in a GitHub environment (reviewers, branch rules), not repo secrets"))
    # versions agree across devcontainer, setup steps and the project's own CI
    seen = {}
    for name, p in (("devcontainer", dc_p), ("copilot-setup-steps", ss_p), ("aidlc-agent", ag_p)):
        if p.exists():
            seen[name] = _versions(p.read_text())
    for lang in ("python", "node"):
        vals = {n: v[lang] for n, v in seen.items() if lang in v}
        if len(set(vals.values())) > 1:
            findings.append(("warn", "versions", f"{lang} differs: {vals}"))
    rows = [{"severity": s, "file": f, "detail": d} for s, f, d in findings]
    return {"runtime": detect(), "findings": rows, "ok": not any(r["severity"] == "block" for r in rows)}


def cli_check() -> int:
    r = check()
    say(f"runtime: {r['runtime']['runtime']}{' (ephemeral VM)' if r['runtime']['ephemeral_vm'] else ''}")
    for f in r["findings"]:
        say(f"  {'❌' if f['severity'] == 'block' else '⚠️ '} {f['file']}: {f['detail']}")
    say("✅ cloud agent environments consistent" if r["ok"] else "❌ fix the blocking findings")
    return 0 if r["ok"] else 1

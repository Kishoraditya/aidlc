"""gitsetup.py: per-clone git settings the kit needs (run by `aidlc init`, `aidlc git-setup`, `aidlc doctor --fix`).

    * ledger merge driver: hash-chained ledger re-chains instead of forking on merge (feedback S2 / KC-9)
    * executable bits recorded in git for the launcher and scripts, so a commit from Windows cannot drop them (P4)
    * pre-push guard: an agent session (AIDLC_AGENT set) cannot push to the base or protected branches, which matters
      most where the plan has no branch protection (free private GitHub repos, feedback R1). Humans are not blocked.

Idempotent; never overwrites a hook it did not write.
"""
from __future__ import annotations

import subprocess

from core import AIDLC, ROOT, git, load_config, say

EXEC = ["aidlc", ".aidlc/cli/aidlc.py", ".aidlc/policy/guard.py", ".aidlc/cli/sandbox_ns.sh"]
MARK = "# aidlc-pre-push v1"
HOOK = """#!/usr/bin/env bash
{mark} (written by ./aidlc git-setup; delete this file to remove it)
# Agents may never push to the base or protected branches, even where the host has no branch protection.
[ -z "${{AIDLC_AGENT:-}}" ] && exit 0
protected=" {branches} "
while read -r _local _lsha remote_ref _rsha; do
  b="${{remote_ref#refs/heads/}}"
  case "$protected" in *" $b "*)
    echo "❌ AI-DLC: agent '$AIDLC_AGENT' may not push to '$b'. Push a task branch and open a PR." >&2
    exit 1;;
  esac
done
exit 0
"""


def _protected() -> list[str]:
    cfg = load_config()
    out = {cfg.get("base_branch") or "main", "main", "master"}
    try:
        import json
        rules = json.loads((AIDLC / "policy" / "guard-rules.json").read_text(encoding="utf-8"))
        out |= set(rules.get("protected_branches") or [])
    except (OSError, ValueError):
        pass
    return sorted(b for b in out if b)


def exec_bits(fix: bool = True) -> list[str]:
    """Kit files that should be executable but are not, in git's index. Fixed with update-index when fix=True."""
    bad = []
    for rel in EXEC + [p.relative_to(ROOT).as_posix() for p in sorted((AIDLC / "scripts").glob("*.sh"))]:
        st = git("ls-files", "-s", "--", rel)
        if st and not st.startswith("100755"):
            bad.append(rel)
            if fix:
                subprocess.run(["git", "update-index", "--chmod=+x", "--", rel], cwd=ROOT, capture_output=True)
    return bad


def pre_push(install: bool = True) -> str:
    """Install the pre-push guard. Returns 'installed' | 'present' | 'skipped: <why>'."""
    gd = git("rev-parse", "--git-path", "hooks")
    if not gd:
        return "skipped: not a git repository"
    hook = (ROOT / gd) if not gd.startswith("/") else __import__("pathlib").Path(gd)
    f = hook / "pre-push"
    if f.exists():
        if MARK not in f.read_text(encoding="utf-8", errors="ignore"):
            return "skipped: a pre-push hook already exists (add the AI-DLC check to it by hand: see process/17)"
        if not install:
            return "present"
    if not install:
        return "missing"
    hook.mkdir(parents=True, exist_ok=True)
    with f.open("w", encoding="utf-8", newline="\n") as fh:            # Path.write_text(newline=) needs Python 3.10
        fh.write(HOOK.format(mark=MARK, branches=" ".join(_protected())))
    f.chmod(0o755)
    return "installed"


def configure(quiet: bool = False) -> dict:
    import ledgerops
    res = {"merge_driver": ledgerops.setup_merge_driver(), "exec_bits_fixed": exec_bits(fix=True), "pre_push": pre_push()}
    if not quiet:
        say(f"  {'✅' if res['merge_driver'] else '❌'} ledger merge driver (re-chains instead of forking)")
        say(f"  ✅ executable bits in git: {', '.join(res['exec_bits_fixed']) + ' fixed' if res['exec_bits_fixed'] else 'ok'}")
        say(f"  {'✅' if res['pre_push'] in {'installed', 'present'} else '⚠️ '} pre-push guard for agents: {res['pre_push']}")
    return res

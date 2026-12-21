"""dr.py: snapshots and restore, agent evals, and framework upgrades (split out of governance.py)."""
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

from core import (AIDLC, LOCAL, ROOT, STATE, TASKS, VERSION, artifact_store, event, git, human_identity, load_config, now, policy_hash, read_json,
                  redact, say, store_evidence, task_dir, write_json)
from aidlc_lib import SHELL, sh  # noqa: E402  (portable shell: bash on Windows, never cmd.exe)


# =============================================================================== DR / evals / upgrade
def snapshot() -> None:
    """Disaster recovery: archive .aidlc/state + team config into the Layer-2 store."""
    dest = artifact_store() / "snapshots"
    dest.mkdir(exist_ok=True)
    name = dest / f"{ROOT.name}-state-{time.strftime('%Y%m%d-%H%M%S')}.tar.gz"
    with tarfile.open(name, "w:gz") as tf:
        tf.add(STATE, arcname=".aidlc/state")
        if (AIDLC / "config.json").exists():
            tf.add(AIDLC / "config.json", arcname=".aidlc/config.json")
    with (STATE / "snapshots.jsonl").open("a") as fh:
        fh.write(json.dumps({"ts": now(), "file": str(name), "sha256": hashlib.sha256(name.read_bytes()).hexdigest(),
                             "head": git("rev-parse", "HEAD")}) + "\n")
    say(f"✅ snapshot {name}")


def restore(archive: str) -> None:
    """Restore .aidlc/state from a snapshot (into the working tree; review and commit)."""
    with tarfile.open(archive) as tf:
        if hasattr(tarfile, "data_filter"):           # Python 3.12+, and 3.8.17+/3.9.17+/3.10.12+/3.11.4+ backports
            tf.extractall(ROOT, filter="data")
        else:                                          # older patch releases (macOS's arm64 3.9 is 3.9.13): check by hand
            root = ROOT.resolve()
            for m in tf.getmembers():
                target = (root / m.name).resolve()
                if not (m.isfile() or m.isdir()) or (target != root and root not in target.parents):
                    raise SystemExit(f"❌ refusing unsafe archive member: {m.name}")
            tf.extractall(ROOT)
    say("✅ restored .aidlc/state. Review with `git status` and commit")


def eval_run(agent_cmd: str, limit: int = 20) -> None:
    """Agent regression: replay golden tasks at their base commit and score acceptance pass rate."""
    golden = sorted((AIDLC / "evals" / "golden").glob("G-*")) if (AIDLC / "evals" / "golden").exists() else []
    if not golden:
        say("no golden tasks in .aidlc/evals/golden/ (see .aidlc/evals/README.md)")
        return
    results = []
    for g in golden[:limit]:
        base = (g / "base_sha.txt").read_text().strip()
        wt = Path(tempfile.mkdtemp(prefix="aidlc-eval-"))
        git("worktree", "add", "--detach", str(wt), base, check=True)
        try:
            acc = read_json(g / "task" / "acceptance.json", {"criteria": []})
            prompt = (g / "task" / "context-package.md").read_text() if (g / "task" / "context-package.md").exists() else (g / "task" / "contract.md").read_text()
            t0 = time.time()
            subprocess.run(sh(agent_cmd), shell=SHELL, input=prompt, cwd=wt, capture_output=True, text=True, timeout=3600)
            passed = sum(subprocess.run(sh(c["verify"]), shell=SHELL, cwd=wt, capture_output=True).returncode == 0 for c in acc["criteria"])
            results.append({"golden": g.name, "passed": passed, "total": len(acc["criteria"]), "seconds": int(time.time() - t0)})
        finally:
            git("worktree", "remove", "--force", str(wt))
    out = AIDLC / "evals" / "results" / f"{now()[:10]}-{hashlib.sha1(agent_cmd.encode()).hexdigest()[:6]}.json"
    write_json(out, {"agent": agent_cmd, "policy": policy_hash(), "results": results,
                     "pass_rate": sum(r["passed"] for r in results) / max(1, sum(r["total"] for r in results))})
    say(f"✅ eval → {out.relative_to(ROOT).as_posix()}")


def upgrade(src: str) -> None:
    """Upgrade framework files from a newer kit, preserving state, enterprise context and config."""
    from governance import FRAMEWORK_PATHS, _lf_hash, write_lock
    kit = Path(src).resolve()
    changed = []
    for rel in FRAMEWORK_PATHS:
        s = kit / rel
        if not s.exists():
            continue
        for f in ([s] if s.is_file() else [x for x in s.rglob("*") if x.is_file() and "__pycache__" not in x.parts]):
            r = f.relative_to(kit)
            d = ROOT / r
            if d.exists() and d.read_bytes() == f.read_bytes():
                continue
            files = {k.replace("\\", "/"): v for k, v in ((read_json(AIDLC / "framework.lock", {}) or {}).get("files", {})).items()}
            locked = files.get(r.as_posix())
            if d.exists() and locked and _lf_hash(d) != locked:
                shutil.copy(f, d.with_name(d.name + ".aidlc-new"))
                changed.append(f"{r} (locally modified → .aidlc-new)")
                continue
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, d)
            changed.append(str(r))
    if (kit / ".aidlc" / "VERSION").exists():
        shutil.copy(kit / ".aidlc" / "VERSION", AIDLC / "VERSION")
    write_lock()
    say(f"✅ upgraded {len(changed)} files to {(AIDLC / 'VERSION').read_text().strip()}. Record an ADR (workflow versioning)")
    for c in changed[:40]:
        say(f"   {c}")

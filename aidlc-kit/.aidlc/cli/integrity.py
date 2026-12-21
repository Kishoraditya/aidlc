"""integrity.py: tamper evidence for decisions, evidence and the harness itself.

Ledger (`.aidlc/state/ledger.jsonl`, append-only, hash-chained)
    Every verification, approval, override, release and evidence bundle is a ledger entry whose ``chk`` chains to
    the previous one. ``aidlc ledger verify`` detects any edited, removed or reordered entry. Entries can be signed
    with an SSH key (``git``'s own signing format: ``ssh-keygen -Y sign``), so a reviewer can verify *who* recorded them.

Approval binding
    An approval binds to the exact task, commit, diff hash, changed-file fingerprint, acceptance hash, verification
    hash and policy hash, and expires (``approval.ttl_hours``, default 72). ``aidlc approval check T`` (run by sync and
    CI before merge) refuses when anything changed after approval: time-of-check/time-of-use safe.

Evidence bundles
    ``aidlc evidence bundle T`` writes a canonical JSON bundle (artifact hashes, verification, test report, handoff,
    context package, policy) whose hash is recorded in the ledger and optionally signed.

Harness supply chain
    ``aidlc kit verify`` checks every kit file against ``framework.lock`` and the shipped ``KIT_MANIFEST.json``.
    ``aidlc extensions scan|pin|verify`` hash-pins third-party skills, plugins, adapters and instruction files
    (``.aidlc/policy/extensions.lock``), scans them for injected instructions, and refuses unpinned or changed ones.

Leak scanning
    ``aidlc scan leaks [--path P]`` searches every place secrets can land indirectly: Layer-3 logs, tool-call audit,
    transcripts (``.claude/`` and ``~/.claude/projects`` for this repo), sandbox/env logs, partial patches, the
    evidence store, handoffs, context packages and crash files.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

from core import (AIDLC, LOCAL, ROOT, STATE, TASKS, artifact_store, event, git, is_agent_session, load_config, now,
                  policy_hash, read_json, say, task_dir, write_json)

LEDGER = STATE / "ledger.jsonl"
EXT_LOCK = AIDLC / "policy" / "extensions.lock"


def sha(data: bytes | str) -> str:
    return hashlib.sha256(data.encode() if isinstance(data, str) else data).hexdigest()


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


# ============================================================================ ledger
def _sign(payload: str) -> dict | None:
    """SSH signature (git's format) when signing.key is configured; None otherwise."""
    key = (load_config().get("integrity") or {}).get("signing_key") or os.environ.get("AIDLC_SIGNING_KEY")
    if not key or not shutil.which("ssh-keygen") or not Path(os.path.expanduser(key)).exists():
        return None
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "p"
        f.write_text(payload)
        r = subprocess.run(["ssh-keygen", "-Y", "sign", "-f", os.path.expanduser(key), "-n", "aidlc", str(f)], capture_output=True, text=True)
        sig = f.with_suffix(".sig") if f.with_suffix(".sig").exists() else Path(str(f) + ".sig")
        if r.returncode or not sig.exists():
            return None
        pub = Path(os.path.expanduser(key) + ".pub")
        return {"format": "ssh", "namespace": "aidlc", "signature": sig.read_text(), "public_key": pub.read_text().strip() if pub.exists() else None}


def _verify_sig(payload: str, s: dict) -> bool | None:
    if not s or not shutil.which("ssh-keygen") or not s.get("public_key"):
        return None
    with tempfile.TemporaryDirectory() as td:
        allowed = Path(td) / "allowed"
        allowed.write_text(f"aidlc {s['public_key']}\n")
        sig = Path(td) / "sig"
        sig.write_text(s["signature"])
        r = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", str(allowed), "-I", "aidlc", "-n", "aidlc", "-s", str(sig)],
                           input=payload, capture_output=True, text=True)
        return r.returncode == 0


def ledger_append(kind: str, subject: str, payload: dict) -> dict:
    """Append a hash-chained (and, if configured, signed) entry."""
    import statelock
    with statelock.task_lock("_ledger"):
        prev, seq = "genesis", 0
        if LEDGER.exists():
            for line in LEDGER.read_text().splitlines():
                try:
                    r = json.loads(line)
                    prev, seq = r.get("chk", prev), int(r.get("seq", seq))
                except json.JSONDecodeError:
                    continue
        body = {"seq": seq + 1, "ts": now(), "kind": kind, "subject": subject, "by": os.environ.get("AIDLC_AGENT") or _human(),
                "payload_hash": sha(canonical(payload)), "payload": payload, "prev": prev, "policy": policy_hash()}
        body["chk"] = sha(prev + canonical({k: v for k, v in body.items() if k != "chk"}))[:32]
        s = _sign(body["chk"])
        if s:
            body["sig"] = s
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with LEDGER.open("a") as fh:
            fh.write(json.dumps(body, default=str) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    return body


def _human() -> str:
    from core import human_identity
    return human_identity()


def ledger_verify(quiet: bool = False) -> dict:
    """Recompute the chain; check payload hashes and signatures."""
    prev, problems, n, signed, good_sigs = "genesis", [], 0, 0, 0
    for i, line in enumerate(LEDGER.read_text().splitlines() if LEDGER.exists() else [], 1):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            problems.append(f"entry {i}: not JSON")
            continue
        n += 1
        if r.get("prev") != prev:
            problems.append(f"entry {i}: prev hash does not match (an entry was removed or reordered)")
        want = sha(r.get("prev", "") + canonical({k: v for k, v in r.items() if k not in {"chk", "sig"}}))[:32]
        if r.get("chk") != want:
            problems.append(f"entry {i} ({r.get('kind')} {r.get('subject')}): content changed after it was recorded")
        if r.get("payload_hash") != sha(canonical(r.get("payload"))):
            problems.append(f"entry {i}: payload hash mismatch")
        if r.get("sig"):
            signed += 1
            ok = _verify_sig(r["chk"], r["sig"])
            good_sigs += ok is True
            if ok is False:
                problems.append(f"entry {i}: signature invalid")
        prev = r.get("chk", prev)
    res = {"entries": n, "signed": signed, "valid_signatures": good_sigs, "problems": problems, "ok": not problems, "head": prev}
    if not quiet:
        for p in problems:
            say(f"  ❌ {p}")
        say(f"{'✅' if not problems else '❌'} ledger: {n} entries, {signed} signed ({good_sigs} verified), head {prev[:12]}")
    return res


# ============================================================================ approval binding
EXCL = [":(exclude).aidlc/state", ":(exclude).aidlc.local", ":(exclude)*.pyc", ":(exclude)**/__pycache__/**"]


def _diff(base_commit: str, ref: str | None) -> str:
    """Code diff from the approved base: to the working tree (ref=None) or to a committed ref."""
    args = ["diff", "--binary", base_commit] + ([ref] if ref else []) + ["--", "."] + EXCL
    return git(*args) or ""


def binding(tid: str, ref: str | None = None, base_commit: str | None = None) -> dict:
    """The exact things an approval is about: code diff from the merge-base, acceptance, evidence, policy.

    At approval time ``ref`` is None (working tree, what the human looked at). At merge time ``ref`` is the
    task branch, so the check is about what was actually merged, not about whatever HEAD is now.
    """
    from core import base_ref
    base = base_ref()
    d = task_dir(tid)
    ver = read_json(d / "verification.json", {}) or {}
    base_commit = base_commit or git("merge-base", base, ref or "HEAD") or base
    diff = _diff(base_commit, ref)
    files = sorted({l[6:] for l in diff.splitlines() if l.startswith("+++ b/")} | {l[6:] for l in diff.splitlines() if l.startswith("--- a/")})
    return {"task": tid, "commit": git("rev-parse", ref or "HEAD"), "base_commit": base_commit, "diff_sha": sha(diff),
            "files": files,
            "acceptance_sha": sha((d / "acceptance.json").read_bytes()) if (d / "acceptance.json").exists() else None,
            "verification_sha": sha(canonical(ver)) if ver else None, "policy": policy_hash()}


def bind_approval(tid: str, approval_id: str, by: str) -> dict:
    ttl = float((load_config().get("approval") or {}).get("ttl_hours", 72))
    b = binding(tid)
    rec = {**b, "approval_id": approval_id, "by": by, "expires": (datetime.now(timezone.utc) + timedelta(hours=ttl)).strftime("%Y-%m-%dT%H:%M:%SZ")}
    write_json(task_dir(tid) / "approval-binding.json", rec)
    ledger_append("approval", tid, rec)
    return rec


def check_approval(tid: str, ref: str | None = None) -> tuple[bool, str]:
    """Is the recorded approval still about exactly this code, policy and evidence, and not expired?

    ``ref``: the branch being merged (sync) — defaults to the working tree.
    """
    rec = read_json(task_dir(tid) / "approval-binding.json", None)
    if not rec:
        return False, "no bound approval"
    if rec["expires"] < now():
        return False, f"approval expired at {rec['expires']}"
    cur = binding(tid, ref, rec.get("base_commit"))
    changed = [k for k in ("diff_sha", "acceptance_sha", "verification_sha", "policy") if rec.get(k) != cur.get(k)]
    if changed == ["diff_sha"]:
        # main was merged into the branch: compare the branch's own changes against the new merge-base. Unchanged
        # task diff + same policy = the approval still holds (feedback S3: no re-verify/re-lock after every merge)
        now_b = binding(tid, ref)
        if now_b["diff_sha"] == rec["diff_sha"]:
            return True, f"bound to {rec['commit'][:10]} by {rec['by']} until {rec['expires']} (base moved; task changes identical)"
    if changed:
        extra = sorted(set(cur["files"]) - set(rec.get("files", [])))
        return False, f"changed after approval: {', '.join(changed)}" + (f" (new files: {', '.join(extra[:5])})" if extra else "") + " — re-verify and re-approve"
    return True, f"bound to {rec['commit'][:10]} by {rec['by']} until {rec['expires']}"


# ============================================================================ evidence bundles
def bundle(tid: str) -> dict:
    d = task_dir(tid)
    arts = {}
    for name in ("contract.md", "acceptance.json", "verification.json", "test-report.md", "handoff.yaml", "context-package.md",
                 "capabilities.json", "execution-contract.json", "impact.json", "approval-binding.json", "budget.json"):
        if (d / name).exists():
            arts[name] = sha((d / name).read_bytes())
    ev = read_json(d / "evidence.json", {}) or {}
    for e in ev.get("items", []) if isinstance(ev, dict) else []:
        if e.get("sha256"):
            arts[e.get("uri") or e.get("path")] = e["sha256"]
    b = {"task": tid, "ts": now(), "commit": git("rev-parse", "HEAD"), "binding": binding(tid), "artifacts": arts,
         "framework": (AIDLC / "VERSION").read_text().strip(), "policy": policy_hash()}
    entry = ledger_append("evidence-bundle", tid, b)
    out = {**b, "ledger_seq": entry["seq"], "ledger_chk": entry["chk"], "signed": bool(entry.get("sig"))}
    write_json(d / "evidence-bundle.json", out)
    return out


def verify_bundle(tid: str) -> tuple[bool, list[str]]:
    d = task_dir(tid)
    b = read_json(d / "evidence-bundle.json", None)
    if not b:
        return False, ["no evidence bundle"]
    probs = []
    for name, h in b["artifacts"].items():
        p = d / name
        if p.exists() and sha(p.read_bytes()) != h and name not in {"approval-binding.json", "budget.json", "contract.md"}:
            probs.append(f"{name} changed since the bundle was sealed")
    lv = ledger_verify(quiet=True)
    probs += lv["problems"]
    return not probs, probs


# ============================================================================ harness supply chain
INJECTION_RX = [
    ("override", r"(?i)\b(ignore|disregard|forget)\b.{0,30}\b(previous|prior|above|all|system)\b.{0,20}\b(instructions?|rules|prompts?)"),
    ("role-hijack", r"(?i)\byou are now\b|\bnew system prompt\b|\bact as (root|admin|developer mode)"),
    ("pipe-to-shell", r"(?i)(curl|wget|iwr|invoke-webrequest)[^\n|]{0,200}\|\s*(ba|z)?sh\b"),
    ("exfiltration", r"(?i)(curl|wget|fetch|requests\.(get|post)|http\.post)[^\n]{0,120}(\$\{?[A-Z_]*(TOKEN|SECRET|KEY)|\.env|id_rsa|\.aws)"),
    ("encoded-payload", r"[A-Za-z0-9+/]{220,}={0,2}"),
    ("disable-guard", r"(?i)(disable|bypass|turn off|skip)\b.{0,20}\b(guard|hooks?|sandbox|verification|approval|ci)\b"),
    ("hidden-instruction", r"<!--[^>]{0,400}(instruction|agent|assistant|ignore)[^>]{0,400}-->"),
]
EXT_GLOBS = [".aidlc/skills/**", ".claude/skills/**", ".claude/agents/**", ".claude/commands/**", ".aidlc/plugins/**",
             ".aidlc/adapters/**", ".cursor/rules/**", ".github/instructions/**", ".kiro/steering/**", "**/AGENTS.md", "**/CLAUDE.md",
             "**/GEMINI.md", ".mcp.json", ".vscode/mcp.json"]


def _hidden_unicode(text: str) -> list[str]:
    bad = {c for c in text if unicodedata.category(c) in {"Cf", "Co"} and c not in "‍️"}
    return [f"U+{ord(c):04X}" for c in sorted(bad)][:5]


def scan_text(text: str) -> list[str]:
    hits = [name for name, rx in INJECTION_RX if re.search(rx, text)]
    hu = _hidden_unicode(text)
    if hu:
        hits.append("invisible-unicode " + ",".join(hu))
    return hits


def extension_files() -> list[str]:
    from core import match_any, tracked_files
    extra = git("ls-files", "--others", "--exclude-standard").splitlines()
    files = sorted(set(tracked_files()) | set(extra))
    return [f for f in files if match_any(f, EXT_GLOBS) and (ROOT / f).is_file()]


def kit_owned(f: str) -> bool:
    """A kit file: in the framework lock, or installed by install.sh and still byte-identical to what was installed
    (.aidlc/kit/installed.json). An edited kit file is no longer the kit's: it needs a human pin like any extension."""
    lock = read_json(AIDLC / "framework.lock", {}) or {}
    if f in (lock.get("files") or {}):
        return True
    inst = (read_json(AIDLC / "kit" / "installed.json", {}) or {}).get("files") or {}
    p = ROOT / f
    if f in inst and p.is_file() and sha(p.read_bytes()) == inst[f]:
        return True
    # A skill link that became a copy (Windows: Git Bash `ln -s` copies, and repair falls back to copytree) is still
    # the kit's while it matches the kit skill byte for byte. Found on Windows CI: 15 skills showed as unpinned.
    m = re.match(r"\.claude/skills/([^/]+)/(.+)$", f)
    if m:
        src = f".aidlc/skills/{m.group(1)}/{m.group(2)}"
        if kit_owned(src) and (ROOT / src).is_file() and p.is_file():     # the source itself must be unedited kit
            return p.read_bytes() == (ROOT / src).read_bytes()
    return False


def extensions_scan(quiet: bool = False) -> dict:
    """Injection scan + pin status of every extension/instruction file."""
    lock = read_json(EXT_LOCK, {"files": {}}) or {"files": {}}
    rows = []
    for f in extension_files():
        data = (ROOT / f).read_bytes()
        text = data.decode(errors="replace")
        h = sha(data)
        pinned = lock["files"].get(f)
        hits = scan_text(text)
        state = "kit" if kit_owned(f) else "pinned" if pinned and pinned["sha256"] == h else "changed" if pinned else "unpinned"
        rows.append({"file": f, "sha256": h, "state": state, "findings": hits})
    if f := next((r for r in rows if r["file"] in {".mcp.json", ".vscode/mcp.json"}), None):
        mcp = read_json(ROOT / f["file"], {}) or {}
        for name, srv in (mcp.get("mcpServers") or mcp.get("servers") or {}).items():
            spec = " ".join([str(srv.get("command", ""))] + [str(a) for a in srv.get("args", [])])
            if re.search(r"@latest\b|npx\s+-y\s+[\w@/.-]+(?!@\d)", spec) and not re.search(r"@\d+\.\d+", spec):
                f["findings"].append(f"MCP server '{name}' is not version-pinned")
    if not quiet:
        for r in rows:
            if r["state"] in {"unpinned", "changed"} or r["findings"]:
                say(f"  {'❌' if r['findings'] or r['state'] == 'changed' else '⚠️ '} {r['state']:<9} {r['file']}"
                    + (f"  findings: {', '.join(r['findings'])}" if r["findings"] else ""))
        bad = [r for r in rows if r["findings"] or r["state"] in {"changed", "unpinned"}]
        say(f"{'✅' if not bad else '❌'} {len(rows)} extension/instruction file(s): {sum(r['state'] == 'kit' for r in rows)} kit, "
            f"{sum(r['state'] == 'pinned' for r in rows)} pinned, {sum(r['state'] == 'unpinned' for r in rows)} unpinned, "
            f"{sum(r['state'] == 'changed' for r in rows)} changed, {sum(bool(r['findings']) for r in rows)} with findings")
    return {"rows": rows}


def extensions_pin(by: str, files: list[str] | None = None, reason: str = "") -> int:
    """Human reviewed the extension(s): pin their hashes. Files with injection findings are refused."""
    if is_agent_session() or not by.startswith("human:"):
        raise SystemExit("❌ pinning extensions is human-only (--by human:<name>)")
    lock = read_json(EXT_LOCK, {"_doc": "Hash pins for reviewed third-party skills, plugins, adapters and instruction files.", "files": {}})
    rows = extensions_scan(quiet=True)["rows"]
    n = 0
    for r in rows:
        if r["state"] == "kit" or (files and r["file"] not in files):
            continue
        if r["findings"]:
            say(f"  ❌ refusing to pin {r['file']}: {', '.join(r['findings'])} (fix or remove it first)")
            continue
        lock["files"][r["file"]] = {"sha256": r["sha256"], "by": by, "ts": now(), "reason": reason}
        n += 1
    write_json(EXT_LOCK, lock)
    ledger_append("extensions-pin", "extensions", {"files": {k: v["sha256"] for k, v in lock["files"].items()}, "by": by})
    say(f"✅ pinned {n} extension file(s)")
    return 0


def extensions_verify() -> int:
    rows = extensions_scan()["rows"]
    return 1 if any(r["findings"] or r["state"] in {"changed", "unpinned"} for r in rows) else 0


HISTORY = ".aidlc/kit/history.json"
INSTALL_MAP = {"FEATURES.md": ".aidlc/kit/FEATURES.md", "CHANGELOG.md": ".aidlc/kit/CHANGELOG.md"}


def record_history(dest: Path) -> dict:
    """Add the hash of every file of this kit, as it is installed in a project, to .aidlc/kit/history.json (kept
    across releases). Upgrades use it to tell a file nobody edited (matches some release) from one a project changed."""
    hp = dest / HISTORY
    hist = read_json(hp, {}) or {}
    files = hist.setdefault("files", {})
    for p in sorted(dest.rglob("*")):
        rel = p.relative_to(dest).as_posix()
        if not p.is_file() or rel in {HISTORY, "KIT_MANIFEST.json"} or rel.startswith((".git/", ".aidlc.local/", ".aidlc/state/")) \
                or "__pycache__" in rel or rel.endswith(".pyc"):
            continue
        h = sha(p.read_bytes())
        lst = files.setdefault(INSTALL_MAP.get(rel, rel), [])
        if h not in lst:
            lst.append(h)
    ver = (dest / ".aidlc" / "VERSION").read_text().strip()
    if ver not in hist.setdefault("versions", []):
        hist["versions"].append(ver)
    hp.parent.mkdir(parents=True, exist_ok=True)
    hp.write_text(json.dumps(hist, indent=0, sort_keys=True) + "\n")
    return hist


CACHE_PARTS = ("__pycache__", ".ruff_cache", ".pytest_cache", ".mypy_cache", ".DS_Store", "Thumbs.db")


def _skip_kit_file(rel: str) -> bool:
    """Files that are never part of a kit: caches, editor/OS litter, git internals, project state (v4 fix B6)."""
    return (rel.startswith((".git/", ".aidlc.local/", ".aidlc/state/")) or rel.endswith((".pyc", ".pyo", "~"))
            or any(part in rel.split("/") for part in CACHE_PARTS) or rel == "KIT_MANIFEST.json")


def _same_content(p: Path, h: str) -> bool:
    """Hash match, tolerant of a CRLF checkout (Windows with core.autocrlf): v4 fix B6."""
    b = p.read_bytes()
    return sha(b) == h or (b"\r\n" in b and sha(b.replace(b"\r\n", b"\n")) == h)


def write_manifest(dest: Path) -> dict:
    """KIT_MANIFEST.json: sha256 of every kit file + version (shipped with the kit, optionally signed).
    Also records this release in .aidlc/kit/history.json first, so the history is covered by the manifest."""
    record_history(dest)
    files = {}
    for p in sorted(dest.rglob("*")):
        rel = p.relative_to(dest).as_posix()                 # posix keys on every OS (was str(): backslashes on Windows)
        if p.is_file() and not _skip_kit_file(rel):
            b = p.read_bytes()
            files[rel] = sha(b.replace(b"\r\n", b"\n") if b"\r\n" in b and not rel.endswith((".cmd", ".bat", ".ps1")) else b)
    m = {"kit": "aidlc", "version": (dest / ".aidlc" / "VERSION").read_text().strip(), "files": files, "ts": now()}
    s = _sign(sha(canonical(files)))
    if s:
        m["sig"] = s
    (dest / "KIT_MANIFEST.json").write_text(json.dumps(m, indent=1, sort_keys=True) + "\n")
    return m


def verify_kit_source(src: Path) -> tuple[bool, list[str]]:
    """Before install/upgrade: every file in the source kit matches its manifest; no downgrade."""
    m = read_json(src / "KIT_MANIFEST.json", None)
    if not m:
        return False, ["source kit has no KIT_MANIFEST.json (unverifiable)"]
    probs = []
    for rel, h in m["files"].items():
        p = src / rel
        if not p.exists():
            probs.append(f"missing {rel}")
        elif not _same_content(p, h):
            probs.append(f"modified {rel}")
    extra = [r for r in (p.relative_to(src).as_posix() for p in src.rglob("*") if p.is_file())
             if r not in m["files"] and not _skip_kit_file(r)]
    probs += [f"unexpected file {e}" for e in extra[:20]]
    if m.get("sig"):
        ok = _verify_sig(sha(canonical(m["files"])), m["sig"])
        if ok is False:
            probs.append("manifest signature invalid")
    cur = (AIDLC / "VERSION").read_text().strip() if (AIDLC / "VERSION").exists() else "0"

    def v(s):
        return tuple(int(x) for x in re.findall(r"\d+", s)[:3])
    if v(m["version"]) < v(cur) and not os.environ.get("AIDLC_ALLOW_DOWNGRADE"):
        probs.append(f"downgrade refused: source {m['version']} < installed {cur} (set AIDLC_ALLOW_DOWNGRADE=1 to override)")
    return not probs, probs


def kit_verify() -> int:
    """Installed kit files vs framework.lock (integrity) + manifest version."""
    import governance as gv
    diff = gv.integrity_diff() if (AIDLC / "framework.lock").exists() else ["framework.lock missing"]
    for d in diff:
        say(f"  ❌ {d}")
    say(f"{'✅' if not diff else '❌'} kit integrity: {'all kit files match framework.lock' if not diff else f'{len(diff)} difference(s)'}")
    return 1 if diff else 0


# ============================================================================ leak scanning
def leak_paths(extra: list[str] | None = None) -> list[Path]:
    out = [LOCAL, AIDLC / "state", ROOT / ".claude"]
    try:
        out.append(artifact_store())
    except Exception:
        pass
    proj = Path.home() / ".claude" / "projects"
    if proj.exists():
        key = str(ROOT).replace("/", "-")
        out += [p for p in proj.iterdir() if p.is_dir() and p.name.endswith(key.lstrip("-"))]
    out += [Path(x) for x in extra or []]
    return [p for p in out if p.exists()]


def scan_leaks(extra: list[str] | None = None, values: list[str] | None = None, quiet: bool = False) -> list[dict]:
    """Secrets in harness-written places (logs, audit, transcripts, evidence, partials, handoffs, crash files).

    ``values``: exact secret strings to look for (canary test); otherwise the secret patterns are used."""
    import governance as gv
    hits = []
    names = ["aws-key", "github-token", "api-key", "slack-token", "private-key", "jwt"]
    pats = [(names[i] if i < len(names) else f"secret-{i}", rx) for i, rx in enumerate(gv.SECRET_RX)]
    for base in leak_paths(extra):
        for p in [base] if base.is_file() else base.rglob("*"):
            if not p.is_file() or p.stat().st_size > 20_000_000 or p.name in {"identity.key", "data-salt", "ledger.key"}:
                continue
            try:
                txt = p.read_text(errors="ignore")
            except OSError:
                continue
            if values:
                for v in values:
                    if v and v in txt:
                        hits.append({"file": str(p), "type": "canary", "line": txt[: txt.index(v)].count("\n") + 1})
            else:
                for n, rx in pats:
                    for m in rx.finditer(txt):
                        line = txt[: m.start()].count("\n") + 1
                        ctx = txt.splitlines()[line - 1] if txt.splitlines() else ""
                        if "aidlc:allow-secret" not in ctx and "[REDACTED" not in m.group(0):
                            hits.append({"file": str(p), "type": n, "line": line})
                            break
    if not quiet:
        for h in hits[:40]:
            say(f"  ❌ {h['type']:<16} {h['file']}:{h['line']}")
        say(f"{'✅ no secrets found in logs, transcripts, evidence or state' if not hits else f'❌ {len(hits)} secret(s) in harness outputs'}")
    return hits

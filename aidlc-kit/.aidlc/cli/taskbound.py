"""taskbound.py: a task's explicit boundary (v4) — what it may write and read, and recorded expansions.

    write = the task's `touches` + test files named in its test plan (never widened automatically: a write outside
            it needs a plan change, which a human approves)
    read  = write ∪ its context package ∪ the top retrieved files (retrieval.for_task) ∪ always-allowed docs
            ∪ expansions (each with a reason, logged as a `context-expand` event)

Enforcement points that call check_path(): the Claude Code PreToolUse hook (.aidlc/scripts/boundary-hook.py),
the MCP server's read/write tools, and the `boundary` gate at verify (files changed outside `write`).
Split out of retrieval.py (kit modules stay under 800 lines)."""
from __future__ import annotations

import os
import re
from pathlib import Path

import core
from core import ROOT, event, load_all_tasks, match_any, now, read_json, redact, task_dir
from retrieval import ALWAYS_READ, LAST, for_task, mode

_PATH_RX = re.compile(r"(?<![\w/.:-])((?:\.{0,2}/)?(?:[\w.-]+/)*[\w.-]+\.(?:py|ts|tsx|js|jsx|mjs|go|rs|java|kt|dart|rb|sh|"
                      r"md|json|ya?ml|toml|sql|txt))(?=$|[\s`'\",;:)\]|])")


def _paths_in(text: str) -> list[str]:
    """File paths mentioned in a text (backticked or bare), ``::test`` suffixes and URLs dropped."""
    out = []
    for m in _PATH_RX.finditer(re.sub(r"https?://\S+", " ", text)):
        p = m.group(1)
        p = p[2:] if p.startswith("./") else p
        if not p.startswith("../"):
            out.append(p)
    return sorted(set(out))


def _match(rel: str, globs: list[str]) -> bool:
    return rel in globs or match_any(rel, globs) or any(g.endswith("/") and rel.startswith(g) for g in globs)


def _rel(path: str) -> str | None:
    """Repository-relative POSIX path, or None when it escapes the repository."""
    p = Path(path)
    if p.is_absolute():
        try:
            p = p.resolve().relative_to(ROOT.resolve())
        except ValueError:
            return None
    rel = os.path.normpath(str(p)).replace("\\", "/")
    return None if rel == ".." or rel.startswith("../") else rel


def boundary(tid: str, k: int = 20) -> dict:
    """Write and read sets of a task (``boundary.json``); earlier expansions are kept."""
    import planq
    d = task_dir(tid)
    t = load_all_tasks()[tid]
    parts = planq.contract_parts((d / "contract.md").read_text())
    tests = _paths_in("\n".join(parts["test_plan"]))
    write = sorted(set(t["touches"]) | set(tests))
    pkg_file = d / "context-package.md"
    pkg = [p for p in re.findall(r"`([^`\s]+)`", pkg_file.read_text(errors="replace"))
           if "/" in p or "." in p] if pkg_file.exists() else []
    pkg = [p.split("#")[0] for p in pkg if (ROOT / p.split("#")[0]).is_file()]
    try:
        hits = for_task(tid, k)
    except Exception as e:                      # retrieval failure must not block a boundary
        hits, warn = [], f"retrieval unavailable: {redact(str(e))[:120]}"
    else:
        warn = ""
    from retrieval import strong                 # only clearly related files widen the read set
    retrieved = sorted({h["path"] for h in strong(hits)})
    kit_docs = {".aidlc/CONSTITUTION.md", ".aidlc/00-start-here.md", ".aidlc/process/**", ".aidlc/skills/**", ".aidlc/templates/**",
                "CLAUDE.md", "GEMINI.md", ".aidlc/state/learning-log.md"}       # how to work here: always readable
    read = sorted(set(write) | set(pkg) | set(retrieved) | set(ALWAYS_READ) | kit_docs | {f".aidlc/state/tasks/{tid}/**"})
    old = read_json(d / "boundary.json", {}) or {}
    b = {"task": tid, "built": now(), "mode": LAST.get("mode", mode()), "write": write, "tests": tests, "read": read,
         "retrieved": retrieved, "context_package": sorted(set(pkg)), "expansions": old.get("expansions", [])}
    if warn:
        b["warning"] = warn
    core.write_json(d / "boundary.json", b)
    return b


def _load_boundary(tid: str) -> dict:
    b = read_json(task_dir(tid) / "boundary.json")
    return b if isinstance(b, dict) and "write" in b else boundary(tid)


def check_path(tid: str, path: str, mode: str) -> tuple[bool, str]:
    """May this task read / write ``path``? Writes: only inside touches (or test files named in the test plan)."""
    if mode not in {"read", "write"}:
        raise ValueError("mode must be 'read' or 'write'")
    rel = _rel(path)
    if rel is None:
        return False, "outside the repository"
    import holdout
    if holdout.is_holdout(rel):              # v4.1: hold-out tests are never readable or writable by a builder
        return False, "hold-out acceptance material: written by a human, run only by the evaluator"
    b = _load_boundary(tid)
    if _match(rel, b.get("write", [])):
        return True, ("named in the test plan" if rel in b.get("tests", []) else "inside touches")
    if mode == "write":
        return False, "outside touches: ask for a plan change"
    if _match(rel, b.get("read", [])):
        return True, "inside the read boundary"
    for e in b.get("expansions", []):
        if _match(rel, [e["path"]]):
            return True, f"expanded: {e['reason']}"
    return False, f"outside the read boundary: expand with a reason (aidlc retrieval expand {tid} {rel} --reason ...)"


def expand(tid: str, path: str, reason: str) -> dict:
    """Allow one more path for reading, with a reason (redacted), recorded in boundary.json and as an event."""
    if not (reason or "").strip():
        raise ValueError("an expansion needs a reason")
    rel = _rel(path)
    if rel is None:
        raise ValueError(f"{path} is outside the repository")
    import holdout
    if holdout.is_holdout(rel):
        raise ValueError(f"{rel} is hold-out acceptance material: it cannot be added to a builder's read boundary")
    b = _load_boundary(tid)
    why = redact(reason.strip())[:500]
    b.setdefault("expansions", []).append({"path": rel, "reason": why, "ts": now(),
                                           "by": os.environ.get("AIDLC_AGENT") or core.human_identity()})
    core.write_json(task_dir(tid) / "boundary.json", b)
    event("context", "info", tid, "context-expand", path=rel, reason=why)
    return {"task": tid, "path": rel, "read": True, "write": check_path(tid, rel, "write")[0], "expansions": len(b["expansions"])}




# ------------------------------------------------------------------------------- v4.1: reads inside shell commands
READ_TOOLS = {"cat", "tac", "head", "tail", "less", "more", "bat", "batcat", "nl", "wc", "cut", "sort", "uniq", "diff", "cmp",
              "xxd", "od", "hexdump", "strings", "jq", "yq", "grep", "egrep", "fgrep", "rg", "ag", "ack", "sed", "awk", "gawk",
              "base64", "md5sum", "sha1sum", "sha256sum", "column", "fold", "fmt", "pr", "iconv", "source", "."}
PATTERN_FIRST = {"grep", "egrep", "fgrep", "rg", "ag", "ack", "sed", "awk", "gawk", "jq", "yq"}
_SPLIT_RX = re.compile(r"\s*(?:\|\||&&|;|\||\n|\$\(|`|\(|\))\s*")


def shell_reads(cmd: str) -> list[str]:
    """Paths a shell command reads with common read tools (cat, head, grep, sed, …) or `< file` redirection.

    Best effort by design: it parses the obvious forms an agent uses (`cat a.py`, `grep -n x src/a.py | head`,
    `sed -n 1,40p a.py`, `wc -l < a.py`). It does not run the command or expand variables and globs, so `cat $F`,
    `python -c "open(...)"` or an obfuscated command are not seen: the sandbox profile is the backstop for those."""
    import shlex
    out: list[str] = []
    for seg in _SPLIT_RX.split(cmd or ""):
        try:
            toks = shlex.split(seg, posix=True)
        except ValueError:
            continue
        i = 0
        while i < len(toks) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[i]):      # VAR=x cat file
            i += 1
        for j, t in enumerate(toks):                                                 # input redirection anywhere
            if t in {"<", "0<"} and j + 1 < len(toks):
                out.append(toks[j + 1])
            elif t.startswith("<") and len(t) > 1 and not t.startswith("<<") and not t.startswith("<("):
                out.append(t[1:])
        if i >= len(toks):
            continue
        tool = os.path.basename(toks[i])
        if tool in {"sudo", "env", "nice", "time", "command", "xargs"} and i + 1 < len(toks):
            i += 1
            tool = os.path.basename(toks[i])
        if tool not in READ_TOOLS:
            continue
        args, skip_next, pattern_done = [], False, tool not in PATTERN_FIRST
        for t in toks[i + 1:]:
            if skip_next:
                skip_next = False
                continue
            if t in {"<", ">", ">>", "2>", "&>", "|"} or t.startswith((">", "2>")):
                break
            if t.startswith("-") and t != "-":
                if t in {"-e", "-f", "--regexp", "--file", "--expression"}:
                    pattern_done = True
                    skip_next = t in {"-e", "--regexp", "--expression"}
                    if t in {"-f", "--file"}:
                        skip_next = False
                elif tool in {"head", "tail"} and t in {"-n", "-c"}:
                    skip_next = True
                elif tool in {"cut"} and t in {"-d", "-f", "-c"}:
                    skip_next = True
                elif tool in {"grep", "rg", "egrep", "fgrep"} and t in {"-A", "-B", "-C", "-m", "--max-count", "-g", "--glob", "-t", "--type"}:
                    skip_next = True
                continue
            if not pattern_done:
                pattern_done = True
                continue
            args.append(t)
        out += [a for a in args if a and a != "-" and not a.startswith("$")]
    return out


def check_shell(tid: str, cmd: str) -> list[tuple[str, str]]:
    """(path, why) for each path a shell command would read outside the task's boundary (hold-out paths always)."""
    import holdout
    bad = []
    for p in shell_reads(cmd):
        rel = _rel(p)
        if rel is None:
            continue                                   # outside the repo: the sandbox and path rules handle those
        target = ROOT / rel
        if holdout.is_holdout(rel):
            bad.append((rel, "hold-out acceptance material: written by a human, run only by the evaluator"))
            continue
        hdir = ROOT / ".aidlc" / "holdout"
        norm = rel.rstrip("/") or "."
        if target.is_dir() and hdir.is_dir() and any(hdir.iterdir()) and (norm == "." or ".aidlc/holdout".startswith(norm + "/")) \
                and not re.search(r"exclude-dir[= ]\S*holdout|!\S*holdout|--exclude[= ]\S*holdout", cmd):
            bad.append((rel, "this folder search would read hold-out tests: narrow the path or add --exclude-dir=holdout"))
            continue
        if target.is_dir() or not target.exists():
            continue                                   # directory searches and missing files are not file reads
        ok, why = check_path(tid, rel, "read")
        if not ok:
            bad.append((rel, why))
    return bad

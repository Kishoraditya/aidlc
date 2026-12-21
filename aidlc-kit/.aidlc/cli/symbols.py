"""Symbol-level code intelligence (v3.3): a Python AST symbol index and call graph, regex symbol extraction for
JS/TS/Go/Rust/Java, and symbol-level impact ("which functions call what this diff changed?").

Incremental: every file is indexed once per content hash (``.aidlc.local/cache/symbols.json``); a rebuild only
re-parses files whose hash changed, so large repos stay fast. ``perf()`` measures it against a budget.

Precision notes (honest): Python calls are resolved by name within the module, through ``from x import y`` and
``import x`` / ``x.y()`` forms; dynamic dispatch, ``getattr`` and monkey-patching are not resolved. Other
languages get definitions and name-based references only (no type resolution). Treat the result as a high-recall
candidate set for reviewers and test selection, not as proof that nothing else is affected.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import time
from collections import defaultdict
from pathlib import Path, PurePosixPath

from core import LOCAL, ROOT, git, load_config, now, project_files, read_json, write_json

CACHE = LOCAL / "cache" / "symbols.json"
OTHER_DEF = {
    ".js": r"(?:function\s+([A-Za-z_$][\w$]*)|(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\(|class\s+([A-Za-z_$][\w$]*))",
    ".ts": r"(?:function\s+([A-Za-z_$][\w$]*)|(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\(|class\s+([A-Za-z_$][\w$]*)|interface\s+([A-Za-z_$][\w$]*))",
    ".go": r"func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)",
    ".rs": r"fn\s+([A-Za-z_]\w*)",
    ".java": r"(?:public|private|protected|static|\s)+[\w<>\[\],\s]+\s+([A-Za-z_]\w*)\s*\([^;]*\)\s*\{",
}
OTHER_DEF[".tsx"] = OTHER_DEF[".jsx"] = OTHER_DEF[".ts"]
OTHER_DEF[".kt"] = r"fun\s+([A-Za-z_]\w*)"


def _mod(path: str) -> str:
    p = PurePosixPath(path)
    parts = list(p.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _index_python(path: str, src: str) -> dict:
    tree = ast.parse(src)
    defs, calls, imports = [], [], {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            base = node.module
            if node.level:
                pkg = _mod(path).split(".")[: -node.level] if node.level else []
                base = ".".join(pkg + ([node.module] if node.module else []))
            for a in node.names:
                imports[a.asname or a.name] = f"{base}.{a.name}"
        elif isinstance(node, ast.Import):
            for a in node.names:
                imports[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]

    def visit(node, scope: list[str]):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                q = ".".join(scope + [ch.name])
                defs.append({"name": ch.name, "qual": q, "kind": "class" if isinstance(ch, ast.ClassDef) else "function",
                             "line": ch.lineno, "end": getattr(ch, "end_lineno", ch.lineno)})
                for sub in ast.walk(ch):
                    if isinstance(sub, ast.Call):
                        f = sub.func
                        name = f.id if isinstance(f, ast.Name) else (f"{f.value.id}.{f.attr}" if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
                                                                      else f.attr if isinstance(f, ast.Attribute) else None)
                        if name:
                            calls.append({"from": q, "to": name, "line": sub.lineno})
                visit(ch, scope + [ch.name])
    visit(tree, [])
    return {"lang": "python", "defs": defs, "calls": calls, "imports": imports}


def _index_other(path: str, src: str) -> dict:
    rx = re.compile(OTHER_DEF[PurePosixPath(path).suffix])
    defs, lines = [], src.splitlines()
    for i, l in enumerate(lines, 1):
        for m in rx.finditer(l):
            n = next((g for g in m.groups() if g), None)
            if n and n not in {"if", "for", "while", "switch", "return", "catch"}:
                defs.append({"name": n, "qual": n, "kind": "function", "line": i, "end": i})
    for k, d in enumerate(defs):
        d["end"] = (defs[k + 1]["line"] - 1) if k + 1 < len(defs) else len(lines)
    names = {d["name"] for d in defs}
    calls = []
    call_rx = re.compile(r"\b([A-Za-z_$][\w$]*)\s*\(")
    for d in defs:
        for i in range(d["line"], d["end"] + 1):
            for m in call_rx.finditer(lines[i - 1]):
                if m.group(1) != d["name"]:
                    calls.append({"from": d["qual"], "to": m.group(1), "line": i})
    return {"lang": PurePosixPath(path).suffix[1:], "defs": defs, "calls": calls, "imports": {}, "_names": sorted(names)}


def build(files: list[str] | None = None) -> dict:
    """Incremental index of every source file. Returns {"files": {path: entry}, "stats": {...}}."""
    t0 = time.time()
    cache = read_json(CACHE, {}) or {}
    old = cache.get("files", {})
    files = files if files is not None else [f for f in project_files() if PurePosixPath(f).suffix in {".py"} | set(OTHER_DEF)]
    out, parsed, reused, errors = {}, 0, 0, []
    for f in files:
        p = ROOT / f
        try:
            data = p.read_bytes()
        except OSError:
            continue
        if len(data) > 1_500_000:
            continue
        h = hashlib.sha1(data).hexdigest()
        if old.get(f, {}).get("sha") == h:
            out[f] = old[f]
            reused += 1
            continue
        src = data.decode(errors="replace")
        try:
            entry = _index_python(f, src) if f.endswith(".py") else _index_other(f, src)
        except SyntaxError as e:
            errors.append(f"{f}: {e.msg} (line {e.lineno})")
            continue
        entry["sha"] = h
        out[f] = entry
        parsed += 1
    stats = {"files": len(out), "parsed": parsed, "reused": reused, "errors": errors[:20], "seconds": round(time.time() - t0, 3), "ts": now()}
    write_json(CACHE, {"files": out, "stats": stats})
    return {"files": out, "stats": stats}


def _resolver(index: dict):
    """name → set of qualified symbol ids ``path::qual``."""
    by_mod_name = {}
    by_name = defaultdict(set)
    for f, e in index["files"].items():
        m = _mod(f)
        for d in e["defs"]:
            sid = f"{f}::{d['qual']}"
            by_mod_name[f"{m}.{d['qual']}"] = sid
            by_name[d["name"]].add(sid)
    return by_mod_name, by_name


def callers_graph(index: dict) -> dict[str, set[str]]:
    """callee symbol id → caller symbol ids."""
    by_mod_name, by_name = _resolver(index)
    rev = defaultdict(set)
    for f, e in index["files"].items():
        m = _mod(f)
        local = {d["qual"] for d in e["defs"]}
        for c in e["calls"]:
            to = c["to"]
            caller = f"{f}::{c['from']}"
            targets = set()
            head, _, tail = to.partition(".")
            if to in local:
                targets.add(f"{f}::{to}")
            elif to in e.get("imports", {}):
                t = by_mod_name.get(e["imports"][to])
                targets |= {t} if t else set()
            elif tail and head in e.get("imports", {}):
                t = by_mod_name.get(f"{e['imports'][head]}.{tail}")
                targets |= {t} if t else set()
            elif f"{m}.{to}" in by_mod_name:
                targets.add(by_mod_name[f"{m}.{to}"])
            elif e["lang"] != "python":
                targets |= by_name.get(to.split(".")[-1], set())
            for t in targets:
                if t != caller:
                    rev[t].add(caller)
    return rev


def changed_symbols(base: str | None = None, index: dict | None = None) -> list[str]:
    """Symbols whose line range intersects this branch's changed lines (or whose file is new)."""
    base = base or (git("merge-base", __import__("core").base_ref(), "HEAD") or __import__("core").base_ref())
    index = index or build()
    out = []
    diff = git("diff", "-U0", base, "--", ".", ":(exclude).aidlc", ":(exclude).aidlc.local") or ""
    cur, lines = None, defaultdict(set)
    for l in diff.splitlines():
        if l.startswith("+++ "):
            cur = l[6:] if l.startswith("+++ b/") else None
        m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", l)
        if m and cur:
            new_start, new_n = int(m.group(3)), int(m.group(4) if m.group(4) is not None else 1)
            lines[cur] |= set(range(new_start, new_start + max(new_n, 1)))
    for f, ls in lines.items():
        for d in index["files"].get(f, {}).get("defs", []):
            if any(d["line"] <= x <= d["end"] for x in ls):
                out.append(f"{f}::{d['qual']}")
    return sorted(set(out))


def impact(symbols: list[str] | None = None, depth: int = 3, base: str | None = None) -> dict:
    index = build()
    syms = symbols or changed_symbols(base, index)
    rev = callers_graph(index)
    seen, frontier, levels = set(syms), set(syms), []
    for _ in range(depth):
        nxt = set()
        for s in frontier:
            nxt |= rev.get(s, set())
        nxt -= seen
        if not nxt:
            break
        levels.append(sorted(nxt))
        seen |= nxt
        frontier = nxt
    callers = sorted(seen - set(syms))
    test_rx = re.compile(r"(^|/)(tests?|__tests__|spec)/|(^|/)test_|_test\.|\.test\.|\.spec\.")
    tests = sorted({c.split("::")[0] for c in callers if test_rx.search(c.split("::")[0])})
    return {"changed": syms, "callers": callers, "levels": levels, "tests": tests, "files": sorted({c.split("::")[0] for c in callers}),
            "stats": index["stats"]}


def perf(budget_s: float | None = None) -> dict:
    """Cold vs warm (incremental) index time against a budget (config: perf.symbols_index_s, default 10s)."""
    budget = budget_s or float((load_config().get("perf") or {}).get("symbols_index_s", 10))
    CACHE.unlink(missing_ok=True)
    cold = build()["stats"]
    warm = build()["stats"]
    return {"cold_s": cold["seconds"], "warm_s": warm["seconds"], "files": cold["files"], "reused_warm": warm["reused"],
            "budget_s": budget, "ok": cold["seconds"] <= budget}

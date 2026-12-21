"""retrieval.py: hybrid context retrieval (lexical + code graph + optional semantic) and explicit task boundaries.

Why (v4): a task's context package was assembled from rules only: glob matches on ``touches``, keyword overlap
with architecture headings, and importers of touched files from a Python-only AST graph. A file that mattered but
shared no words with the contract and was not a Python importer (a TS caller, a Go package, a Rust module, a doc
section) was invisible, and nothing said where an agent was allowed to read or write, so agents wandered.

How it works:
  1. Chunking. Project files (kit files, binaries, lockfiles, vendored/generated dirs, files > 300 KB skipped) are
     cut into chunks: code by top-level definition (Python AST; the per-language regexes of symbols.py for
     JS/TS/Go/Rust/Java/Kotlin, plus Dart), markdown by heading, anything else (and over-long chunks) by 60-line
     windows with a 10-line overlap. A chunk is {id, path, start, end, symbol, text_hash}.
  2. Lexical ranker: BM25 (k1=1.2, b=0.75) over identifier-split, lower-cased, stop-worded, lightly stemmed tokens.
     Path tokens and the chunk's symbol name are counted 3x (field boost), so "invoice total" finds
     ``calculateInvoiceTotal`` in ``billing.py``.
  3. Graph ranker: file→file edges from imports (Python AST, JS/TS import/require/export-from, Go import paths via
     go.mod, Rust ``mod``/``use crate::``, Java/Kotlin packages, Dart ``package:``/relative) and from symbol
     references (an identifier used in file A and defined in at most 3 other files). Proximity from the task's
     touched files: 1 hop through an import = strong, through a symbol reference = medium, 2 hops = weak.
  4. Semantic ranker (optional): when ``models.roles.embed`` resolves (providers.py), chunks are embedded once per
     (text_hash, model) and cached in ``.aidlc.local/index/vectors.json``; the query is embedded and ranked by
     cosine. Not configured, or the call fails: silently skipped, mode reported as "lexical+graph".
  5. Fusion: reciprocal rank fusion (k=60) of the rankers that ran; at most 2 chunks per file; each result carries
     its reasons ("bm25 rank 2", "imports touched file x", "semantic 0.81").
  6. Boundaries: ``boundary(TASK)`` writes ``boundary.json`` with the write set (touches + test files named in
     the test plan) and the read set (write ∪ context-package files ∪ retrieved files ∪ always-allowed docs ∪ the
     task folder). Reads outside it need ``expand`` with a reason (logged as an event); writes outside touches
     are never auto-allowed: that is a plan change.

Cost: deterministic and local except the optional embeddings. The index is incremental per file (mtime+size, then
content hash), stored in ``.aidlc.local/index/`` (chunks.json, bm25.json). A cold build tokenises every file
(seconds on ~5k files); a warm build only stats files. Embeddings cost one API call per 64 changed chunks.

Honest limits: imports are resolved by convention (no tsconfig ``paths`` beyond ``@/``, no Python namespace
tricks, no Go vendoring, no Rust ``super::`` or re-exports); symbol references are name-based, so a common
name links unrelated files (names defined in more than 3 files are ignored for that reason). Stemming is
crude. BM25 knows words, not meaning: without an embedding model a synonym ("charge" vs "payment") is missed.
Pure-Python cosine over tens of thousands of chunks takes seconds. Boundaries are advisory unless a hook or the
sandbox calls ``check_path``; this module does not intercept file access by itself.
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import PurePosixPath

from core import LOCAL, ROOT, load_all_tasks, load_config, match_any, now, project_files, read_json, redact, say, task_dir
from aidlc_lib import atomic_write
import symbols

INDEX = LOCAL / "index"
CHUNKS_F, BM25_F, VECTORS_F = INDEX / "chunks.json", INDEX / "bm25.json", INDEX / "vectors.json"
SCHEMA = 1
MAX_BYTES = 300_000
WINDOW, OVERLAP, MAX_CHUNK = 60, 10, 120
K1, B, RRF_K, FIELD_BOOST = 1.2, 0.75, 60, 3
PER_FILE = 2                                   # at most this many chunks of one file in a result list
SKIP_DIRS = {".git", "node_modules", "vendor", "third_party", "dist", "build", "out", "target", "__pycache__", ".venv",
             "venv", ".tox", ".mypy_cache", ".pytest_cache", ".next", ".nuxt", "coverage", "generated", "gen", ".dart_tool",
             "Pods", ".gradle", ".idea", ".aidlc.local"}
LOCKFILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "Cargo.lock", "poetry.lock", "Pipfile.lock", "go.sum",
             "composer.lock", "Gemfile.lock", "pubspec.lock", "bun.lockb", "uv.lock"}
BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".tgz", ".tar", ".jar", ".class",
              ".so", ".dylib", ".dll", ".exe", ".bin", ".woff", ".woff2", ".ttf", ".otf", ".mp3", ".mp4", ".mov", ".wasm",
              ".pyc", ".db", ".sqlite", ".lockb", ".svgz", ".psd", ".xlsx", ".docx", ".pptx"}
ALWAYS_READ = ["AGENTS.md", "README*", ".aidlc/state/architecture.md", ".aidlc/state/project-context.md", "project-context.md"]

# Definition regexes: symbols.py's, plus Go/Rust type definitions and Dart (which symbols.py does not cover).
DEF_RX = {ext: rx for ext, rx in symbols.OTHER_DEF.items()}
DEF_RX[".go"] += r"|^type\s+([A-Za-z_]\w*)\s"
DEF_RX[".rs"] += r"|(?:struct|enum|trait|impl(?:<[^>]*>)?)\s+([A-Za-z_]\w*)"
DEF_RX[".dart"] = (r"^(?:abstract\s+)?(?:class|mixin|enum|extension|typedef)\s+([A-Za-z_]\w*)|"
                   r"^[A-Za-z_][\w<>?, ]*\s+([a-z_]\w*)\s*\([^;]*$")
DEF_RX = {k: re.compile(v) for k, v in DEF_RX.items()}
CODE_EXT = {".py"} | set(DEF_RX)
NOT_NAMES = {"if", "for", "while", "switch", "return", "catch", "new", "else", "function"}

STOP = set("""a an and are as at be but by can do does for from has have i if in into is it its no not of on or our
should so such that the their then there these this those to was we were will with you your shall must may when which
self cls def return import from class function const let var true false none null nil public private protected static
void int str string bool fn func pub package end elif else try except finally raise new type use mod impl""".split())

_CAMEL = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")
_WORD = re.compile(r"[A-Za-z0-9_]+(?:-[A-Za-z0-9_]+)*")


# ----------------------------------------------------------------------------------------------- tokens
def split_ident(word: str) -> list[str]:
    """``parseHTTPResponse2`` → parse, http, response, 2; snake_case and kebab-case split too (lower-cased)."""
    out = []
    for part in re.split(r"[_\-]+", word):
        out += [p.lower() for p in _CAMEL.findall(part)]
    return out


def stem(w: str) -> str:
    """Light suffix stripping (-ing/-ed/-es/-s, then a trailing -e) so parse/parsed/parsing/parses meet."""
    if len(w) > 5 and w.endswith("ing"):
        w = w[:-3]
    elif len(w) > 4 and w.endswith("ed"):
        w = w[:-2]
    elif len(w) > 4 and w.endswith("es") and w[:-2].endswith(("s", "x", "z", "ch", "sh")):
        w = w[:-2]
    elif len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    if len(w) > 4 and w.endswith("e"):
        w = w[:-1]
    return w


@lru_cache(maxsize=200_000)
def _word_tokens(word: str) -> tuple:
    parts = split_ident(word)
    if len(parts) > 1 and len(word) <= 40:
        parts.append(re.sub(r"[_\-]", "", word.lower()))
    return tuple(stem(p) for p in parts if len(p) > 1 and p not in STOP)


def tokens(text: str) -> list[str]:
    """Search tokens of a text: identifier parts (and the whole compound identifier), stop words and 1-char dropped.
    Memoised per word: source code repeats the same identifiers, so a cold index tokenises each one once."""
    out: list[str] = []
    for word in _WORD.findall(text):
        out += _word_tokens(word)
    return out


# ----------------------------------------------------------------------------------------------- chunking
def _windows(s: int, e: int):
    a = s
    while True:
        b = min(e, a + WINDOW - 1)
        yield a, b
        if b >= e:
            return
        a = b - OVERLAP + 1


def _py_spans(tree) -> list[tuple]:
    out = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = min([node.lineno] + [d.lineno for d in node.decorator_list])
            out.append((start, getattr(node, "end_lineno", None) or node.lineno, node.name))
    return out


def _regex_spans(ext: str, lines: list[str]) -> list[tuple]:
    """Definitions at the shallowest indentation found (top level for most languages, methods for Java)."""
    rx, hits = DEF_RX[ext], []
    for i, ln in enumerate(lines, 1):
        if len(ln) > 400:
            continue
        m = rx.search(ln)
        name = next((g for g in m.groups() if g), None) if m else None
        if name and name not in NOT_NAMES:
            hits.append((len(ln) - len(ln.lstrip()), i, name))
    if not hits:
        return []
    top = min(h[0] for h in hits)
    starts = [(i, n) for ind, i, n in hits if ind == top]
    return [(i, (starts[k + 1][0] - 1) if k + 1 < len(starts) else len(lines), n) for k, (i, n) in enumerate(starts)]


def _md_spans(lines: list[str]) -> list[tuple]:
    heads = [(i, re.sub(r"^#+\s*", "", ln).strip()) for i, ln in enumerate(lines, 1) if re.match(r"^#{1,6}\s", ln)]
    return [(i, (heads[k + 1][0] - 1) if k + 1 < len(heads) else len(lines), h) for k, (i, h) in enumerate(heads)]


def chunk_spans(path: str, text: str, tree=None) -> list[tuple]:
    """(start, end, symbol) spans covering the file's non-blank content, long spans windowed (``tree``: parsed .py)."""
    lines = text.splitlines()
    ext = PurePosixPath(path).suffix.lower()
    spans: list[tuple] = []
    try:
        if ext == ".py":
            spans = [] if tree is False else _py_spans(tree if tree is not None else ast.parse(text))
        elif ext in DEF_RX:
            spans = _regex_spans(ext, lines)
        elif ext in {".md", ".markdown", ".mdx"}:
            spans = _md_spans(lines)
    except (SyntaxError, ValueError):
        spans = []
    filled, cur = [], 1
    for s, e, name in sorted(spans):
        if s > cur:
            filled.append((cur, s - 1, None))
        if e >= max(s, cur):
            filled.append((max(s, cur), e, name))
            cur = e + 1
    if cur <= len(lines):
        filled.append((cur, len(lines), None))
    out = []
    for s, e, name in filled:
        if not any(lines[i - 1].strip() for i in range(s, e + 1)):
            continue
        out += [(a, b, name) for a, b in _windows(s, e)] if e - s + 1 > MAX_CHUNK else [(s, e, name)]
    return out


# ----------------------------------------------------------------------------------------------- imports (raw)
_JS_IMP = re.compile(r"""(?:import|export)\s[^'";]*?from\s*['"]([^'"]+)['"]|import\s*\(?\s*['"]([^'"]+)['"]|"""
                     r"""require\(\s*['"]([^'"]+)['"]\s*\)""")
_GO_BLOCK = re.compile(r"import\s*\(([^)]*)\)", re.S)
_GO_ONE = re.compile(r"import\s+(?:[\w.]+\s+)?\"([^\"]+)\"")
_RS_MOD = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+(\w+)\s*;", re.M)
_RS_USE = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?use\s+crate::([\w:]+)", re.M)
_JV_IMP = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+(?:\.\*)?)\s*;?", re.M)
_DART_IMP = re.compile(r"""^\s*(?:import|export|part)\s+['"]([^'"]+)['"]""", re.M)


def _stmts(nodes):
    """Every statement, nested ones included, without walking expressions (imports are statements)."""
    for n in nodes:
        yield n
        for field in ("body", "orelse", "finalbody", "handlers"):
            sub = getattr(n, field, None)
            if isinstance(sub, list):
                yield from _stmts(sub)


def _py_imports(path: str, tree) -> list[str]:
    """Absolute module specs: "a.b" for ``import a.b``, "a.b:c,d" for ``from a.b import c, d`` (relative resolved)."""
    out = []
    pkg = symbols._mod(path).split(".")
    if not path.endswith("__init__.py"):
        pkg = pkg[:-1]
    for node in _stmts(tree.body):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                up = pkg[: len(pkg) - (node.level - 1)] if node.level > 1 else pkg
                base = ".".join(up + ([node.module] if node.module else []))
            if base:
                out.append(base + ":" + ",".join(a.name for a in node.names if a.name != "*"))
    return out


def raw_imports(path: str, text: str, tree=None) -> list[str]:
    """Import specs of one file, unresolved (resolution needs the whole file list: see _Resolver)."""
    ext = PurePosixPath(path).suffix.lower()
    if ext == ".py":
        try:
            return _py_imports(path, tree if tree is not None else ast.parse(text))
        except (SyntaxError, ValueError):
            return []
    if ext in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}:
        return [next(g for g in m.groups() if g) for m in _JS_IMP.finditer(text)]
    if ext == ".go":
        specs = _GO_ONE.findall(text)
        for blk in _GO_BLOCK.findall(text):
            specs += re.findall(r"\"([^\"]+)\"", blk)
        return specs
    if ext == ".rs":
        return ["mod:" + m for m in _RS_MOD.findall(text)] + ["use:" + m for m in _RS_USE.findall(text)]
    if ext in {".java", ".kt"}:
        return _JV_IMP.findall(text)
    if ext == ".dart":
        return _DART_IMP.findall(text)
    return []


# ----------------------------------------------------------------------------------------------- import resolution
class _Resolver:
    """Maps raw import specs to project files, by language convention."""

    def __init__(self, files: list[str]):
        self.files = set(files)
        self.py, self.jv, self.dirs = defaultdict(set), defaultdict(set), defaultdict(list)
        self.gomods, self.cargo, self.pub = {}, [], {}
        for f in files:
            p = PurePosixPath(f)
            self.dirs[str(p.parent)].append(f)
            if p.suffix == ".py":
                parts = symbols._mod(f).split(".")
                for i in range(len(parts)):
                    self.py[".".join(parts[i:])].add(f)
            elif p.suffix in {".java", ".kt"}:
                parts = list(p.with_suffix("").parts)
                for i in range(len(parts)):
                    self.jv["/".join(parts[i:])].add(f)
            elif p.name in {"go.mod", "Cargo.toml", "pubspec.yaml"}:
                try:
                    txt = (ROOT / f).read_text(errors="replace")
                except OSError:
                    continue
                d = "" if str(p.parent) == "." else str(p.parent)
                if p.name == "go.mod" and re.search(r"^module\s+(\S+)", txt, re.M):
                    self.gomods[re.search(r"^module\s+(\S+)", txt, re.M).group(1)] = d
                elif p.name == "Cargo.toml":
                    self.cargo.append(d)
                elif re.search(r"^name:\s*(\S+)", txt, re.M):
                    self.pub[re.search(r"^name:\s*(\S+)", txt, re.M).group(1)] = d

    def _pick(self, cands: set, src: str) -> str | None:
        if not cands:
            return None
        src_dir = str(PurePosixPath(src).parent)
        return max(sorted(cands), key=lambda c: len(os.path.commonprefix([src_dir, c])))

    @staticmethod
    def _join(d: str, rel: str) -> str:
        return os.path.normpath(os.path.join(d, rel)).replace("\\", "/")

    def resolve(self, src: str, spec: str) -> list[str]:
        ext, d = PurePosixPath(src).suffix.lower(), str(PurePosixPath(src).parent)
        d = "" if d == "." else d
        if ext == ".py":
            mod, _, names = spec.partition(":")
            out = [self._pick(self.py.get(f"{mod}.{n}", set()), src) for n in names.split(",") if n]
            out = [o for o in out if o]
            return out or [o for o in [self._pick(self.py.get(mod, set()), src)] if o]
        if ext in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}:
            if spec.startswith("@/"):
                base = self._join("src", spec[2:])
            elif spec.startswith("."):
                base = self._join(d, spec)
            else:
                return []
            stem_ = re.sub(r"\.(m?js|cjs|jsx)$", "", base)
            for c in [base, *(stem_ + e for e in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")),
                      *(f"{base}/index{e}" for e in (".ts", ".tsx", ".js", ".jsx"))]:
                if c in self.files:
                    return [c]
            return []
        if ext == ".go":
            for mp, md in self.gomods.items():
                if spec == mp or spec.startswith(mp + "/"):
                    pd = self._join(md or ".", spec[len(mp):].lstrip("/") or ".")
                    pd = "." if pd in {"", "."} else pd
                    return [f for f in self.dirs.get(pd, []) if f.endswith(".go") and not f.endswith("_test.go")]
            return []
        if ext == ".rs":
            kind, _, rest = spec.partition(":")
            if kind == "mod":
                p = PurePosixPath(src)
                base = d if p.name in {"lib.rs", "main.rs", "mod.rs"} else self._join(d or ".", p.stem)
                base = "" if base == "." else base
                cands = [f"{base}/{rest}.rs" if base else f"{rest}.rs", f"{base}/{rest}/mod.rs" if base else f"{rest}/mod.rs"]
                return [c for c in cands if c in self.files][:1]
            root = max((c for c in self.cargo if not c or src.startswith(c + "/")), key=len, default="")
            srcdir = f"{root}/src" if root else "src"
            parts = [x for x in rest.split("::") if x]
            for n in range(len(parts), 0, -1):
                rel = "/".join(parts[:n])
                for c in (f"{srcdir}/{rel}.rs", f"{srcdir}/{rel}/mod.rs"):
                    if c in self.files:
                        return [c]
            return []
        if ext in {".java", ".kt"}:
            if spec.endswith(".*"):
                key = spec[:-2].replace(".", "/")
                return [f for dd, fs in self.dirs.items() if dd == key or dd.endswith("/" + key)
                        for f in fs if f.endswith((".java", ".kt"))]
            parts = spec.split(".")
            for n in (len(parts), len(parts) - 1):
                hit = self._pick(self.jv.get("/".join(parts[:n]), set()), src) if n > 0 else None
                if hit:
                    return [hit]
            return []
        if ext == ".dart":
            if spec.startswith("dart:"):
                return []
            if spec.startswith("package:"):
                name, _, rest = spec[8:].partition("/")
                if name not in self.pub:
                    return []
                c = self._join(self.pub[name] or ".", "lib/" + rest)
            else:
                c = self._join(d or ".", spec)
            return [c] if c in self.files else []
        return []


# ----------------------------------------------------------------------------------------------- index
# Process boilerplate (most of it installed by the kit itself): never product context, so never retrieved. Agents
# still read AGENTS.md through the always-allowed list; the kit's own files are the harness, not the product.
BOILERPLATE = {"CODE_OF_CONDUCT.md", "SECURITY.md", "CONTRIBUTING.md", "CHANGELOG.md", ".gitignore", ".gitattributes",
               ".env.example", ".editorconfig", ".gitmessage", ".pre-commit-config.yaml", "CODEOWNERS", "LICENSE", "AGENTS.md",
               "CLAUDE.md", "GEMINI.md", "aidlc", "aidlc.cmd", "aidlc.ps1", "llms.txt", "STATUS.md"}
BOILER_DIRS = (".aidlc/", ".github/", ".claude/", ".cursor/", ".kiro/", ".devcontainer/", ".gemini/", ".codex/")


@lru_cache(maxsize=1)
def _include_kit() -> bool:
    """retrieval.include_process_files: true when the product IS process files (e.g. developing the kit itself)."""
    return bool((load_config().get("retrieval") or {}).get("include_process_files"))


def _eligible(f: str) -> bool:
    p = PurePosixPath(f)
    if (f.startswith(BOILER_DIRS) or p.name in BOILERPLATE) and not _include_kit():
        return False
    if f.startswith(".aidlc/state/") or p.name in LOCKFILES or p.suffix.lower() in BINARY_EXT or p.name.endswith(".min.js"):
        return False
    return not (set(p.parts[:-1]) & SKIP_DIRS)


def _index_file(f: str, data: bytes) -> dict | None:
    """Chunk, tokenise and extract imports / definitions / identifiers of one file."""
    if b"\0" in data[:8192]:
        return None
    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines()
    path_toks = tokens(f)
    ext = PurePosixPath(f).suffix.lower()
    try:                                            # parse Python once for chunks and imports
        tree = ast.parse(text) if ext == ".py" else None
    except (SyntaxError, ValueError):
        tree = False                                # unparsable: windowed chunks, no imports
    chunks = []
    for s, e, sym in chunk_spans(f, text, tree):
        body = "\n".join(lines[s - 1:e])
        tf: dict[str, int] = defaultdict(int)
        for t in tokens(body):
            tf[t] += 1
        for t in path_toks + (tokens(sym) if sym else []):
            tf[t] += FIELD_BOOST
        chunks.append({"id": f"{f}#{s}-{e}", "path": f, "start": s, "end": e, "symbol": sym,
                       "text_hash": hashlib.sha1(body.encode()).hexdigest(), "tf": dict(tf), "len": sum(tf.values())})
    code = ext in CODE_EXT
    defs = sorted({c["symbol"] for c in chunks if c["symbol"] and code})
    idents = sorted(set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]{3,}\b", text)) - set(defs))[:3000] if code else []
    return {"sha": hashlib.sha1(data).hexdigest(), "chunks": chunks, "imports": [] if tree is False else raw_imports(f, text, tree),
            "defs": defs, "idents": idents}


_STATE: dict = {}


def _graph(files: dict) -> dict:
    """{"imports": {a: [b]}, "refs": {a: {b: symbol}}} over the indexed files."""
    res = _Resolver(list(files))
    imports = {}
    for f, meta in files.items():
        tgt = sorted({t for spec in meta.get("imports", []) for t in res.resolve(f, spec) if t != f})
        if tgt:
            imports[f] = tgt
    defined = defaultdict(set)
    for f, meta in files.items():
        for name in meta.get("defs", []):
            if len(name) >= 4 and not name.startswith("__"):
                defined[name].add(f)
    defined = {n: fs for n, fs in defined.items() if len(fs) <= 3}
    refs: dict = defaultdict(dict)
    for f, meta in files.items():
        for name in meta.get("idents", []):
            for b in defined.get(name, ()):
                if b != f:
                    refs[f].setdefault(b, name)
    return {"imports": imports, "refs": dict(refs)}


def build(force: bool = False) -> dict:
    """Incremental index: re-chunk only files whose size/mtime (then content hash) changed. Returns stats."""
    import time
    t0 = time.time()
    old = {} if force else (read_json(CHUNKS_F, {}) or {})
    old_files = old.get("files", {}) if old.get("schema") == SCHEMA else {}
    files, indexed, reused, skipped = {}, 0, 0, 0
    import holdout
    for f in sorted(project_files()):
        if not _eligible(f) or holdout.is_holdout(f):     # v4.1: hold-out tests never enter the index
            continue
        p = ROOT / f
        try:
            st = p.stat()
        except OSError:
            continue
        if st.st_size > MAX_BYTES or not p.is_file():
            skipped += 1
            continue
        prev = old_files.get(f)
        if prev and prev.get("size") == st.st_size and prev.get("mtime") == st.st_mtime:
            files[f], reused = prev, reused + 1
            continue
        data = p.read_bytes()
        if prev and prev.get("sha") == hashlib.sha1(data).hexdigest():
            files[f] = {**prev, "mtime": st.st_mtime}
            reused += 1
            continue
        meta = _index_file(f, data)
        if meta is None:
            skipped += 1
            continue
        files[f] = {**meta, "size": st.st_size, "mtime": st.st_mtime}
        indexed += 1
    changed = force or indexed or set(files) != set(old_files) or not BM25_F.exists()
    if changed:
        atomic_write(CHUNKS_F, json.dumps({"schema": SCHEMA, "built": now(), "files": files}, separators=(",", ":")))
        bm = _bm25_tables(files)
        bm["graph"] = _graph(files)
        atomic_write(BM25_F, json.dumps(bm, separators=(",", ":")))
    else:
        bm = read_json(BM25_F, {}) or {}
        if any(meta.get("mtime") != old_files.get(p, {}).get("mtime") for p, meta in files.items()):   # hash-equal touch
            atomic_write(CHUNKS_F, json.dumps({"schema": SCHEMA, "built": now(), "files": files}, separators=(",", ":")))
    _STATE.update(files=files, bm=bm)
    stats = {"files": len(files), "chunks": len(bm.get("docs", [])), "indexed": indexed, "reused": reused,
             "skipped": skipped, "mode": mode(), "seconds": round(time.time() - t0, 3)}
    if _embed_model():
        try:
            stats["embedded"] = _ensure_vectors(bm["docs"])
        except Exception as e:      # optional layer: never fatal
            stats["semantic_error"] = redact(str(e))[:200]
    return stats


def _bm25_tables(files: dict) -> dict:
    docs, lens, postings = [], [], defaultdict(list)
    for f in sorted(files):
        for c in files[f]["chunks"]:
            i = len(docs)
            docs.append([c["id"], c["path"], c["start"], c["end"], c["symbol"], c["text_hash"]])
            lens.append(c["len"])
            for t, n in c["tf"].items():
                postings[t].append([i, n])
    n = len(docs) or 1
    idf = {t: math.log(1 + (n - len(p) + 0.5) / (len(p) + 0.5)) for t, p in postings.items()}
    return {"N": len(docs), "avgdl": (sum(lens) / n) if lens else 1.0, "docs": docs, "lens": lens, "idf": idf,
            "postings": dict(postings)}


def _ensure() -> dict:
    if not _STATE:
        build()
    return _STATE


def edges(path: str) -> dict:
    """Graph neighbours of one file: what it imports, what imports it, symbol links both ways."""
    g = _ensure()["bm"].get("graph", {})
    imp, refs = g.get("imports", {}), g.get("refs", {})
    return {"imports": imp.get(path, []), "imported_by": sorted(a for a, bs in imp.items() if path in bs),
            "uses": refs.get(path, {}), "used_by": {a: m[path] for a, m in refs.items() if path in m}}


# ----------------------------------------------------------------------------------------------- rankers
def _bm25(q: list[str], st: dict) -> dict[int, float]:
    bm, scores = st["bm"], defaultdict(float)
    avg = bm.get("avgdl") or 1.0
    for t in set(q):
        idf = bm["idf"].get(t)
        if idf is None:
            continue
        for i, tf in bm["postings"][t]:
            dl = bm["lens"][i]
            scores[i] += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * dl / avg))
    return scores


def _proximity(seeds: list[str], st: dict) -> dict[str, tuple]:
    """file → (score, reason) by graph distance from the seed files (seeds themselves excluded)."""
    g = st["bm"].get("graph", {})
    imp, refs = g.get("imports", {}), g.get("refs", {})
    nb: dict = defaultdict(list)                   # undirected adjacency with edge kind and a phrase
    for a, bs in imp.items():
        for b in bs:
            nb[b].append((a, 1.0, "imports {seed} file " + b))
            nb[a].append((b, 1.0, "imported by {seed} file " + a))
    for a, m in refs.items():
        for b, name in m.items():
            nb[b].append((a, 0.7, f"uses symbol {name} from {{seed}} file {b}"))
            nb[a].append((b, 0.7, f"defines symbol {name} used by {{seed}} file {a}"))
    seeds_s, out = set(seeds), {}
    for s in seeds:
        for f, w, why in nb.get(s, ()):
            if f not in seeds_s and w > out.get(f, (0,))[0]:
                out[f] = (w, why.format(seed="touched"))
    for f1, (w1, _) in list(out.items()):
        for f2, w2, _ in nb.get(f1, ()):
            score = 0.35 * min(w1, w2)
            if f2 not in seeds_s and score > out.get(f2, (0,))[0]:
                out[f2] = (score, f"2 hops from a touched file via {f1}")
    return out


def _embed_model() -> str | None:
    try:
        import providers
        r = providers.resolve("embed")
        return f"{r['provider']}/{r['model']}" if r and r["configured"] else None
    except Exception:
        return None


def mode() -> str:
    """Which rankers are available: "lexical+graph", plus "+semantic" when an embedding model is configured."""
    return "lexical+graph+semantic" if _embed_model() else "lexical+graph"


def _chunk_text(doc: list) -> str:
    try:
        lines = (ROOT / doc[1]).read_text(errors="replace").splitlines()[doc[2] - 1:doc[3]]
    except OSError:
        lines = []
    return f"{doc[1]} {doc[4] or ''}\n" + "\n".join(lines)[:4000]


def _ensure_vectors(docs: list) -> int:
    """Embed chunks with no cached vector for the current model; prune vectors of chunks that no longer exist."""
    import providers
    model = _embed_model()
    store = read_json(VECTORS_F, {}) or {}
    vecs = store.get("vectors", {}) if store.get("model") == model else {}
    cap = int((load_config().get("retrieval") or {}).get("max_embed_chunks", 20000))
    todo = [d for d in docs if d[5] not in vecs][:cap]
    done = 0
    for i in range(0, len(todo), 64):
        batch = todo[i:i + 64]
        for d, v in zip(batch, providers.embed([_chunk_text(d) for d in batch])):
            vecs[d[5]] = [round(x, 5) for x in v]
        done += len(batch)
    live = {d[5] for d in docs}
    vecs = {h: v for h, v in vecs.items() if h in live}
    if done or len(vecs) != len(store.get("vectors", {})):
        atomic_write(VECTORS_F, json.dumps({"model": model, "vectors": vecs}, separators=(",", ":")))
    _STATE["vecs"] = vecs
    return done


def _semantic(text: str, st: dict) -> dict[int, float]:
    import providers
    vecs = st.get("vecs") or (read_json(VECTORS_F, {}) or {}).get("vectors", {})
    if not vecs:
        return {}
    q = providers.embed([text[:8000]])[0]
    qn = math.sqrt(sum(x * x for x in q)) or 1.0
    out = {}
    for i, d in enumerate(st["bm"]["docs"]):
        v = vecs.get(d[5])
        if v and len(v) == len(q):
            out[i] = sum(a * b for a, b in zip(q, v)) / (qn * (math.sqrt(sum(x * x for x in v)) or 1.0))
    return out


LAST: dict = {}


def query(text: str, k: int = 20, seed_files: list[str] | None = None) -> list[dict]:
    """Top-k chunks for a text, fusing BM25, graph proximity to ``seed_files`` and (if configured) embeddings."""
    st = _ensure()
    docs = st["bm"].get("docs", [])
    lex = _bm25(tokens(text), st)
    rankings: dict[str, list[int]] = {"bm25": sorted(lex, key=lambda i: (-lex[i], i))[:200]}
    reasons: dict[int, list[str]] = defaultdict(list)
    for r, i in enumerate(rankings["bm25"], 1):
        reasons[i].append(f"bm25 rank {r}")
    seeds = [s for s in (seed_files or []) if s in st["files"]]
    if seeds:
        prox = _proximity(seeds, st)
        first: dict[str, int] = {}
        for i, d in enumerate(docs):            # each graph-near file is represented by its best lexical chunk
            if d[1] in prox and (d[1] not in first or lex.get(i, 0) > lex.get(first[d[1]], 0)):
                first[d[1]] = i
        order = sorted(prox, key=lambda f: (-prox[f][0], f))
        rankings["graph"] = [first[f] for f in order if f in first]
        for f in order:
            if f in first:
                reasons[first[f]].append(prox[f][1])
    used = "lexical+graph"
    if _embed_model():
        try:
            sem = _semantic(text, st)
            if sem:
                rankings["semantic"] = sorted(sem, key=lambda i: (-sem[i], i))[:200]
                for i in rankings["semantic"][:50]:
                    reasons[i].append(f"semantic {sem[i]:.2f}")
                used = "lexical+graph+semantic"
        except Exception:                       # optional layer: skip silently, mode says so
            pass
    fused: dict[int, float] = defaultdict(float)
    for ranks in rankings.values():
        for r, i in enumerate(ranks, 1):
            fused[i] += 1.0 / (RRF_K + r)
    out, per_file = [], defaultdict(int)
    for i in sorted(fused, key=lambda x: (-fused[x], x)):
        d = docs[i]
        if per_file[d[1]] >= PER_FILE:
            continue
        per_file[d[1]] += 1
        why = reasons[i] + (["touched file"] if d[1] in seeds else [])
        out.append({"id": d[0], "path": d[1], "start": d[2], "end": d[3], "symbol": d[4], "score": round(fused[i], 5),
                    "bm25": round(lex.get(i, 0.0), 3), "graph": any("rank" not in w and "semantic" not in w for w in reasons[i]),
                    "reasons": why})
        if len(out) >= k:
            break
    LAST.clear()
    LAST.update(mode=used, rankers=sorted(rankings), seeds=seeds, ts=now())
    return out


def strong(hits: list[dict], limit: int = 12) -> list[dict]:
    """Clearly related hits only: a graph link, a semantic match, or a lexical score ≥ 40% of the best (small repos
    would otherwise call every file related)."""
    top = max((h.get("bm25", 0) for h in hits), default=0) or 1
    return [h for h in hits if h.get("graph") or any(r.startswith("semantic") for r in h.get("reasons", []))
            or h.get("bm25", 0) >= 0.4 * top][:limit]


def _task_query(tid: str) -> tuple[str, list[str]]:
    import planq
    d = task_dir(tid)
    t = load_all_tasks()[tid]
    parts = planq.contract_parts((d / "contract.md").read_text())
    acc = read_json(d / "acceptance.json", {}) or {}
    text = " ".join([str(t.get("title", ""))] + parts["goal"] + parts["scope_in"] + parts["approach"] + parts["steps"]
                    + [str(c.get("ears", "")) for c in acc.get("criteria", [])])
    return text, list(t["touches"])


def for_task(tid: str, k: int = 20) -> list[dict]:
    """Retrieval for a task: query = title + goal + scope + approach + steps + EARS; seeds = files in ``touches``."""
    text, touches = _task_query(tid)
    st = _ensure()
    return query(text, k, [f for f in st["files"] if f in touches or match_any(f, touches) or any(g.endswith("/") and f.startswith(g) for g in touches)])


# ----------------------------------------------------------------------------------------------- boundaries (taskbound.py)
def boundary(tid: str, k: int = 20) -> dict:
    """Write and read sets of a task: see taskbound.boundary."""
    import taskbound
    return taskbound.boundary(tid, k)


def check_path(tid: str, path: str, mode: str) -> tuple[bool, str]:
    """May this task read / write ``path``? See taskbound.check_path."""
    import taskbound
    return taskbound.check_path(tid, path, mode)


def expand(tid: str, path: str, reason: str) -> dict:
    """Allow one more read path, with a reason. See taskbound.expand."""
    import taskbound
    return taskbound.expand(tid, path, reason)


# ----------------------------------------------------------------------------------------------- CLI
def _show(results: list[dict]) -> None:
    say(f"mode: {LAST.get('mode', mode())} · rankers: {', '.join(LAST.get('rankers', []))}")
    for n, r in enumerate(results, 1):
        sym = f" {r['symbol']}" if r.get("symbol") else ""
        say(f"{n:>2}. {r['path']}:{r['start']}-{r['end']}{sym}  ({r['score']})  " + "; ".join(r["reasons"]))


def run(args) -> int:
    """``aidlc retrieval build|query|task|boundary|check|expand`` (``--json`` for machine output)."""
    act, as_json = getattr(args, "action", "build"), getattr(args, "json", False)
    k = int(getattr(args, "k", None) or 20)
    try:
        if act == "build":
            out = build(force=bool(getattr(args, "force", False)))
            say(json.dumps(out, indent=2) if as_json else
                f"index: {out['files']} files, {out['chunks']} chunks ({out['indexed']} re-indexed, {out['reused']} reused) "
                f"in {out['seconds']}s · mode {out['mode']}")
            return 0
        if act in {"query", "task"}:
            res = query(args.text, k) if act == "query" else for_task(args.id, k)
            say(json.dumps({"mode": LAST.get("mode"), "results": res}, indent=2)) if as_json else _show(res)
            return 0
        if act == "boundary":
            b = boundary(args.id, k)
            say(json.dumps(b, indent=2) if as_json else
                f"{b['task']} · write ({len(b['write'])}): {', '.join(b['write']) or '(none: set touches)'}\n"
                f"read ({len(b['read'])}): {', '.join(b['read'][:30])}{' …' if len(b['read']) > 30 else ''}\n"
                f"expansions: {len(b['expansions'])} · written to .aidlc/state/tasks/{b['task']}/boundary.json")
            return 0
        if act == "check":
            ok, why = check_path(args.id, args.path, args.mode)
            say(json.dumps({"allowed": ok, "reason": why}) if as_json else f"{'✅ allowed' if ok else '❌ refused'}: {why}")
            return 0 if ok else 1
        if act == "expand":
            out = expand(args.id, args.path, getattr(args, "reason", "") or "")
            say(json.dumps(out) if as_json else f"✅ {out['path']} readable for {out['task']} (expansion #{out['expansions']})")
            return 0
    except ValueError as e:
        say(f"❌ {e}")
        return 2
    say(f"❌ unknown retrieval action {act}")
    return 2

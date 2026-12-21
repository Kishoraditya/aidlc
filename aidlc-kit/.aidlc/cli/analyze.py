"""analyze.py: deterministic repository discovery and architecture checks (stdlib only).

Outputs to ``.aidlc/state/analysis/`` (small, regenerable, shared knowledge in Layer 1):
  repo-map.md          languages, manifests, CI/infra, entry points, test dirs
  dependencies.json    every dependency with declared spec and resolved version (from lockfiles)
  docs-index.md        version-pinned official docs / release-notes / issue-search links per dependency
  env-vars.md          environment variable NAMES (never values) and where they are used
  module-graph.json    internal import graph (Python + JS/TS relative imports)
  module-graph.mmd     Mermaid flowchart of the graph collapsed to directories
  er-diagram.mmd       Mermaid erDiagram parsed from SQL CREATE TABLE statements
  sbom.cdx.json        minimal CycloneDX 1.5 SBOM from declared/resolved dependencies

Architecture fitness (config ``fitness``): forbidden dependencies, cycles, max fan-out; drift vs a saved
baseline; impact analysis (reverse dependencies + tasks + contracts + tests for a path).
For deeper per-language analysis plug in dependency-cruiser (JS/TS), import-linter/grimp (Python), ArchUnit (JVM).
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

from core import AIDLC, ROOT, load_all_tasks, load_config, match_any, now, read_json, tracked_files, write_json

OUT = AIDLC / "state" / "analysis"
LANG = {".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript", ".jsx": "JavaScript",
        ".go": "Go", ".rs": "Rust", ".java": "Java", ".kt": "Kotlin", ".cs": "C#", ".rb": "Ruby", ".php": "PHP",
        ".dart": "Dart", ".swift": "Swift", ".sql": "SQL", ".tf": "Terraform/OpenTofu", ".sh": "Shell"}
CODE_EXT = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}


# ------------------------------------------------------------------ dependencies
def _pep508_name(spec: str) -> tuple[str, str]:
    m = re.match(r"\s*([A-Za-z0-9_.\-]+)(\[[^\]]*\])?\s*(.*)", spec)
    return (m.group(1).lower(), m.group(3).strip()) if m else (spec.strip(), "")


def toml_loads(text: str) -> dict:
    """tomllib (3.11+) → tomli → a minimal fallback that reads the dependency arrays/tables we need (3.9/3.10)."""
    try:
        import tomllib
        return tomllib.loads(text)
    except ImportError:
        pass
    try:
        import tomli  # type: ignore
        return tomli.loads(text)
    except ImportError:
        pass
    out: dict = {}
    cur = out
    for raw in re.sub(r"#[^\n\"']*$", "", text, flags=re.M).replace("\r", "").split("\n[")[0:1] + ["[" + s for s in re.split(r"\n\[", text)[1:]]:
        head = re.match(r"\[+([^\]]+)\]+", raw.strip())
        body = raw
        if head:
            cur = out
            for k in head.group(1).strip().split("."):
                cur = cur.setdefault(k.strip().strip('"'), {})
            body = raw.strip()[head.end():]
        for m in re.finditer(r'(?ms)^\s*([\w.-]+|"[^"]+")\s*=\s*(\[.*?\]|"[^"]*"|\{[^}]*\}|[^\n]+)', body):
            k, v = m.group(1).strip('"'), m.group(2).strip()
            if v.startswith("["):
                cur[k] = re.findall(r'"([^"]*)"|\'([^\']*)\'', v) and [a or b for a, b in re.findall(r'"([^"]*)"|\'([^\']*)\'', v)]
            elif v.startswith("{"):
                cur[k] = dict(re.findall(r'([\w-]+)\s*=\s*"([^"]*)"', v))
            else:
                cur[k] = v.strip('"')
    return out


def parse_dependencies(files: list[str]) -> list[dict]:
    """Collect dependencies from common manifests and lockfiles."""
    deps: dict[tuple[str, str], dict] = {}

    def add(eco, name, spec="", resolved="", source=""):
        key = (eco, name)
        d = deps.setdefault(key, {"ecosystem": eco, "name": name, "spec": spec, "resolved": resolved, "sources": []})
        d["spec"] = d["spec"] or spec
        d["resolved"] = d["resolved"] or resolved
        if source and source not in d["sources"]:
            d["sources"].append(source)

    for f in files:
        p = ROOT / f
        name = PurePosixPath(f).name
        try:
            if name == "pyproject.toml":
                data = toml_loads(p.read_text())
                for s in data.get("project", {}).get("dependencies", []):
                    add("pypi", *_pep508_name(s), source=f)
                for group in data.get("project", {}).get("optional-dependencies", {}).values():
                    for s in group:
                        add("pypi", *_pep508_name(s), source=f)
                for n, v in data.get("tool", {}).get("poetry", {}).get("dependencies", {}).items():
                    if n.lower() != "python":
                        add("pypi", n.lower(), v if isinstance(v, str) else json.dumps(v), source=f)
            elif re.fullmatch(r"requirements.*\.txt", name):
                for line in p.read_text().splitlines():
                    line = line.split("#")[0].strip()
                    if line and not line.startswith("-"):
                        n, spec = _pep508_name(line)
                        add("pypi", n, spec, spec[2:] if spec.startswith("==") else "", f)
            elif name in {"poetry.lock", "uv.lock"}:
                for m in re.finditer(r'\[\[package\]\]\s*name\s*=\s*"([^"]+)"\s*version\s*=\s*"([^"]+)"', p.read_text()):
                    add("pypi", m.group(1).lower(), resolved=m.group(2), source=f)
            elif name == "package.json" and "node_modules" not in f:
                data = json.loads(p.read_text())
                for sect in ("dependencies", "devDependencies", "peerDependencies"):
                    for n, v in data.get(sect, {}).items():
                        add("npm", n, v, source=f)
            elif name == "package-lock.json":
                data = json.loads(p.read_text())
                for path, meta in data.get("packages", {}).items():
                    if path.startswith("node_modules/") and path.count("node_modules/") == 1:
                        add("npm", path[len("node_modules/"):], resolved=meta.get("version", ""), source=f)
            elif name == "go.mod":
                for m in re.finditer(r"^\s*([\w./\-]+)\s+(v[\w.\-+]+)", p.read_text(), re.M):
                    if "." in m.group(1):
                        add("go", m.group(1), m.group(2), m.group(2), f)
            elif name == "Cargo.toml":
                data = toml_loads(p.read_text())
                for n, v in data.get("dependencies", {}).items():
                    add("cargo", n, v if isinstance(v, str) else v.get("version", ""), source=f)
        except (OSError, ValueError, ImportError, json.JSONDecodeError, AttributeError):
            continue
    return sorted(deps.values(), key=lambda d: (d["ecosystem"], d["name"]))


def docs_links(d: dict) -> dict:
    """Version-pinned discovery links (official registry page first; it links to official docs & repo)."""
    v = d["resolved"] or re.sub(r"^[^\d]*", "", d["spec"].split(",")[0]) if (d["resolved"] or d["spec"]) else ""
    n = d["name"]
    if d["ecosystem"] == "pypi":
        reg = f"https://pypi.org/project/{n}/{v}/" if v else f"https://pypi.org/project/{n}/"
    elif d["ecosystem"] == "npm":
        reg = f"https://www.npmjs.com/package/{n}/v/{v}" if v else f"https://www.npmjs.com/package/{n}"
    elif d["ecosystem"] == "go":
        reg = f"https://pkg.go.dev/{n}@{v}" if v else f"https://pkg.go.dev/{n}"
    else:
        reg = f"https://docs.rs/{n}/{v}" if v else f"https://crates.io/crates/{n}"
    return {"version": v or "unpinned", "registry": reg,
            "deps_dev": f"https://deps.dev/{ {'pypi': 'pypi', 'npm': 'npm', 'go': 'go', 'cargo': 'cargo'}[d['ecosystem']] }/{n}",
            "osv": f"https://osv.dev/list?ecosystem={ {'pypi': 'PyPI', 'npm': 'npm', 'go': 'Go', 'cargo': 'crates.io'}[d['ecosystem']] }&q={n}"}


# ------------------------------------------------------------------ env vars
ENV_PATTERNS = [r"os\.environ(?:\.get)?\(\s*['\"]([A-Z][A-Z0-9_]+)", r"os\.environ\[\s*['\"]([A-Z][A-Z0-9_]+)",
                r"os\.getenv\(\s*['\"]([A-Z][A-Z0-9_]+)", r"process\.env\.([A-Z][A-Z0-9_]+)",
                r"process\.env\[\s*['\"]([A-Z][A-Z0-9_]+)", r"env::var\(\s*\"([A-Z][A-Z0-9_]+)",
                r"os\.Getenv\(\s*\"([A-Z][A-Z0-9_]+)", r"\$\{([A-Z][A-Z0-9_]+)(?::-[^}]*)?\}"]


def env_vars(files: list[str]) -> dict[str, list[str]]:
    """Map env var NAME → files using it. Values are never read."""
    found: dict[str, set[str]] = defaultdict(set)
    rxs = [re.compile(p) for p in ENV_PATTERNS]
    for f in files:
        if PurePosixPath(f).name.startswith(".env") and not f.endswith(".example"):
            continue  # never read real env files
        if Path(f).suffix in CODE_EXT | {".go", ".rs", ".yml", ".yaml", ".toml", ".sh"} or f.endswith(".env.example"):
            try:
                text = (ROOT / f).read_text(errors="ignore")
            except OSError:
                continue
            for rx in rxs:
                for m in rx.finditer(text):
                    found[m.group(1)].add(f)
    return {k: sorted(v) for k, v in sorted(found.items())}


# ------------------------------------------------------------------ module graph
PY_IMPORT = re.compile(r"^\s*(?:from\s+(\.*[\w.]*)\s+import\s+\(?([\w, \t]+)|import\s+([\w.]+))", re.M)
JS_IMPORT = re.compile(r"""(?:import\s[^'"]*from\s*|import\s*\(|require\s*\()\s*['"](\.{1,2}/[^'"]+)['"]""")


def module_graph(files: list[str]) -> dict[str, list[str]]:
    """Internal dependency edges file → file (Python absolute/relative module imports, JS/TS relative imports)."""
    code = [f for f in files if Path(f).suffix in CODE_EXT]
    py_index: dict[str, str] = {}
    for f in code:
        if f.endswith(".py"):
            mod = f[:-3].replace("/", ".")
            for prefix in ("src.", "app.", "lib."):
                if mod.startswith(prefix):
                    py_index.setdefault(mod[len(prefix):].removesuffix(".__init__"), f)
            py_index[mod.removesuffix(".__init__")] = f
    fileset = set(code)
    edges: dict[str, set[str]] = defaultdict(set)
    for f in code:
        try:
            text = (ROOT / f).read_text(errors="ignore")
        except OSError:
            continue
        if f.endswith(".py"):
            pkg = f[:-3].replace("/", ".").rsplit(".", 1)[0]
            for m in PY_IMPORT.finditer(text):
                mod = m.group(1) if m.group(1) is not None else m.group(3)
                names = [n.strip() for n in (m.group(2) or "").split(",") if n.strip()]
                if mod.startswith("."):
                    up = len(mod) - len(mod.lstrip("."))
                    base = pkg.rsplit(".", up - 1)[0] if up > 1 else pkg
                    mod = f"{base}.{mod.lstrip('.')}".strip(".")
                candidates = [f"{mod}.{n}" for n in names] + [mod]
                for cand in candidates:
                    parts = cand.split(".")
                    for i in range(len(parts), 0, -1):
                        tgt = py_index.get(".".join(parts[:i]))
                        if tgt and tgt != f:
                            edges[f].add(tgt)
                            break
        else:
            for m in JS_IMPORT.finditer(text):
                base = (PurePosixPath(f).parent / m.group(1)).as_posix()
                norm = str(PurePosixPath(*[p for p in PurePosixPath(base).parts]))
                parts: list[str] = []
                for seg in norm.split("/"):
                    if seg == "..":
                        parts = parts[:-1]
                    elif seg not in ("", "."):
                        parts.append(seg)
                cand = "/".join(parts)
                for c in (cand, *(cand + e for e in (".ts", ".tsx", ".js", ".jsx", ".mjs")),
                          *(cand + "/index" + e for e in (".ts", ".tsx", ".js"))):
                    if c in fileset and c != f:
                        edges[f].add(c)
                        break
    return {k: sorted(v) for k, v in sorted(edges.items())}


def collapse(graph: dict[str, list[str]], depth: int = 2) -> dict[str, set[str]]:
    """Collapse a file graph to directory nodes (for readable diagrams)."""
    def node(p: str) -> str:
        parts = PurePosixPath(p).parent.parts
        return "/".join(parts[:depth]) or "."
    out: dict[str, set[str]] = defaultdict(set)
    for a, bs in graph.items():
        for b in bs:
            na, nb = node(a), node(b)
            if na != nb:
                out[na].add(nb)
            else:
                out.setdefault(na, set())
    return out


def _mid(s: str) -> str:
    return "n_" + re.sub(r"[^A-Za-z0-9_]", "_", s)


def graph_mermaid(collapsed: dict[str, set[str]], violations: set[tuple[str, str]] | None = None) -> str:
    """Mermaid flowchart for a collapsed graph; violating edges are styled red."""
    lines, idx, links = ["flowchart LR"], 0, []
    nodes = set(collapsed) | {b for bs in collapsed.values() for b in bs}
    for n in sorted(nodes):
        lines.append(f'  {_mid(n)}["{n}"]')
    for a in sorted(collapsed):
        for b in sorted(collapsed[a]):
            lines.append(f"  {_mid(a)} --> {_mid(b)}")
            if violations and (a, b) in violations:
                links.append(idx)
            idx += 1
    for i in links:
        lines.append(f"  linkStyle {i} stroke:#d33,stroke-width:3px")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ ER diagram from SQL
CREATE = re.compile(r"create\s+table\s+(?:if\s+not\s+exists\s+)?[`\"\[]?([\w.]+)[`\"\]]?\s*\((.*?)\);", re.I | re.S)


def er_from_sql(files: list[str]) -> str:
    """Parse CREATE TABLE statements into a Mermaid erDiagram (columns, PK, FK relations)."""
    tables: dict[str, list[tuple[str, str, str]]] = {}
    rels: set[tuple[str, str, str]] = set()
    for f in files:
        if not f.endswith(".sql"):
            continue
        try:
            sql = (ROOT / f).read_text(errors="ignore")
        except OSError:
            continue
        for m in CREATE.finditer(sql):
            t = m.group(1).split(".")[-1]
            cols = tables.setdefault(t, [])
            for raw in re.split(r",\s*(?![^()]*\))", m.group(2)):
                line = raw.strip()
                fk = re.search(r"foreign\s+key\s*\(\s*(\w+)\s*\)\s*references\s+[`\"]?([\w.]+)", line, re.I)
                if fk:
                    rels.add((fk.group(2).split(".")[-1], t, fk.group(1)))
                    continue
                cm = re.match(r"[`\"]?(\w+)[`\"]?\s+([\w()]+)(.*)", line)
                if cm and cm.group(1).lower() not in {"primary", "constraint", "unique", "check", "index", "key"}:
                    flags = "PK" if "primary key" in cm.group(3).lower() else ""
                    ref = re.search(r"references\s+[`\"]?([\w.]+)", cm.group(3), re.I)
                    if ref:
                        flags = (flags + ",FK").strip(",")
                        rels.add((ref.group(1).split(".")[-1], t, cm.group(1)))
                    cols.append((re.sub(r"\W", "_", cm.group(2)), cm.group(1), flags))
    lines = ["erDiagram"]
    for t, cols in sorted(tables.items()):
        lines.append(f"  {t} {{")
        lines += [f"    {typ} {name}{' ' + flg if flg else ''}" for typ, name, flg in cols]
        lines.append("  }")
    for parent, child, col in sorted(rels):
        lines.append(f'  {parent} ||--o{{ {child} : "{col}"')
    return "\n".join(lines) + "\n" if tables else ""


# ------------------------------------------------------------------ SBOM
def sbom(deps: list[dict]) -> dict:
    """Minimal CycloneDX 1.5 SBOM (use Syft/cdxgen in CI for a complete one)."""
    purl_type = {"pypi": "pypi", "npm": "npm", "go": "golang", "cargo": "cargo"}
    comps = []
    for d in deps:
        v = d["resolved"] or ""
        comps.append({"type": "library", "name": d["name"], "version": v or "unresolved",
                      "purl": f"pkg:{purl_type[d['ecosystem']]}/{d['name']}" + (f"@{v}" if v else "")})
    return {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
            "metadata": {"timestamp": now(), "component": {"type": "application", "name": ROOT.name},
                         "tools": [{"name": "aidlc analyze"}]}, "components": comps}


# ------------------------------------------------------------------ fitness, drift, impact
def find_cycles(graph: dict[str, set[str]]) -> list[list[str]]:
    """Simple cycles in a directed graph (deduplicated, DFS)."""
    cycles, seen = [], set()
    color: dict[str, int] = {}

    def dfs(n: str, stack: list[str]) -> None:
        color[n] = 1
        for m in graph.get(n, ()):
            if color.get(m) == 1:
                cyc = stack[stack.index(m):] + [m] if m in stack else [n, m]
                key = tuple(sorted(set(cyc)))
                if key not in seen:
                    seen.add(key)
                    cycles.append(cyc)
            elif not color.get(m):
                dfs(m, stack + [m])
        color[n] = 2

    for n in list(graph):
        if not color.get(n):
            dfs(n, [n])
    return cycles


def fitness(graph: dict[str, list[str]]) -> dict:
    """Evaluate configured fitness functions against the file-level graph."""
    cfg = load_config()["fitness"]
    violations = []
    for rule in cfg.get("forbidden", []):
        for a, bs in graph.items():
            if match_any(a, [rule["from"]]):
                for b in bs:
                    if match_any(b, [rule["to"]]):
                        violations.append({"rule": "forbidden", "from": a, "to": b, "why": rule.get("why", ""),
                                           "fix": f"Invert the dependency: define an interface/port near {a.rsplit('/', 1)[0]} and implement it in {b.rsplit('/', 1)[0]}, or move the shared code to an allowed layer."})
    dirs = collapse(graph)
    if cfg.get("no_cycles", True):
        for c in find_cycles(dirs):
            violations.append({"rule": "cycle", "path": " → ".join(c),
                               "fix": "Break the cycle: extract the shared types into a lower-level module both can import, or invert one edge with an interface."})
    for a, bs in graph.items():
        if len(bs) > cfg.get("max_fan_out", 25):
            violations.append({"rule": "fan_out", "from": a, "count": len(bs),
                               "fix": "Split this module by responsibility; it depends on too many others (change amplification)."})
    max_lines = cfg.get("max_file_lines")
    if max_lines:
        for f in tracked_files():
            if Path(f).suffix in CODE_EXT and not re.search(r"(^|/)(tests?|vendor|migrations)/", f):
                try:
                    n = sum(1 for _ in (ROOT / f).open(errors="ignore"))
                except OSError:
                    continue
                if n > max_lines:
                    violations.append({"rule": "file_size", "from": f, "count": n,
                                       "fix": f"Split {f} ({n} lines > {max_lines}) into cohesive modules; large files degrade agent edits and review."})
    return {"ts": now(), "violations": violations, "ok": not violations}


def drift(graph: dict[str, list[str]]) -> dict:
    """Compare the directory graph with the accepted baseline (``aidlc arch baseline``)."""
    base = read_json(OUT / "architecture-baseline.json")
    cur = {f"{a} -> {b}" for a, bs in collapse(graph).items() for b in bs}
    if base is None:
        return {"baseline": False, "added": [], "removed": []}
    old = set(base.get("edges", []))
    return {"baseline": True, "added": sorted(cur - old), "removed": sorted(old - cur), "since": base.get("ts")}


def impact(path: str) -> dict:
    """Reverse dependencies, tasks, contracts and tests affected by changing ``path``."""
    graph = read_json(OUT / "module-graph.json") or {}
    rev: dict[str, set[str]] = defaultdict(set)
    for a, bs in graph.items():
        for b in bs:
            rev[b].add(a)
    targets = [f for f in set(graph) | set(rev) if f == path or f.startswith(path.rstrip("/") + "/")] or [path]
    seen, frontier = set(targets), list(targets)
    while frontier:
        n = frontier.pop()
        for m in rev.get(n, ()):
            if m not in seen:
                seen.add(m)
                frontier.append(m)
    importers = sorted(seen - set(targets))
    tasks = [tid for tid, t in load_all_tasks().items()
             if t["status"] not in {"done", "dropped"} and any(match_any(x, t["touches"]) for x in targets + importers)]
    stem = PurePosixPath(path).stem
    files = tracked_files()
    tests = [f for f in files if ("test" in f.lower()) and (stem in f or any(PurePosixPath(i).stem in f for i in importers[:50]))]
    contracts = [f for f in files if match_any(f, load_config()["contracts_globs"]) and stem in f]
    return {"path": path, "direct_and_transitive_importers": importers, "open_tasks": tasks,
            "likely_tests": sorted(set(tests))[:100], "related_contracts": contracts}


# ------------------------------------------------------------------ main entry
def run_analysis() -> dict:
    """Run the full discovery and write all outputs. Returns a summary dict."""
    OUT.mkdir(parents=True, exist_ok=True)
    files = [f for f in tracked_files() if not f.startswith((".aidlc/", ".aidlc.local/"))]
    langs = Counter(LANG[Path(f).suffix] for f in files if Path(f).suffix in LANG)
    deps = parse_dependencies(files)
    envs = env_vars(files)
    graph = module_graph(files)
    er = er_from_sql(files)
    infra = {k: [f for f in files if match_any(f, g)] for k, g in {
        "ci": [".github/workflows/*", ".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml"],
        "containers": ["**/Dockerfile*", "**/docker-compose*.y*ml", "**/compose*.y*ml"],
        "iac": ["**/*.tf", "**/*.tofu", "**/Pulumi.*", "**/*.bicep", "**/cdk.json"],
        "k8s": ["**/k8s/**", "**/helm/**", "**/charts/**", "**/kustomization.y*ml"],
        "contracts": load_config()["contracts_globs"]}.items()}
    tests = sorted({str(PurePosixPath(f).parent) for f in files if re.search(r"(^|/)(tests?|__tests__|spec)(/|$)|_test\.|\.test\.|\.spec\.", f)})
    write_json(OUT / "dependencies.json", deps)
    write_json(OUT / "module-graph.json", graph)
    write_json(OUT / "sbom.cdx.json", sbom(deps))
    (OUT / "module-graph.mmd").write_text(graph_mermaid(collapse(graph)))
    if er:
        (OUT / "er-diagram.mmd").write_text(er)
    example = (ROOT / ".env.example").read_text() if (ROOT / ".env.example").exists() else ""
    env_md = ["# Environment variables (names only; values never read or stored)", "",
              "| Name | In .env.example | Used in |", "|---|---|---|"]
    env_md += [f"| `{k}` | {'✅' if re.search(rf'^{k}=', example, re.M) else '❌ add it'} | {', '.join(v[:5])}{' …' if len(v) > 5 else ''} |"
               for k, v in envs.items()]
    (OUT / "env-vars.md").write_text("\n".join(env_md) + "\n")
    docs = ["# Documentation index (version-pinned, official sources first)", "",
            "Source hierarchy: official docs → project conventions → verified references → community → inference.",
            "For agents: fetch docs for the **resolved version** below (e.g. via a versioned-docs MCP such as Context7).", "",
            "| Ecosystem | Package | Version | Registry (links to official docs/repo) | Advisories |", "|---|---|---|---|---|"]
    for d in deps:
        L = docs_links(d)
        docs.append(f"| {d['ecosystem']} | `{d['name']}` | {L['version']} | {L['registry']} | {L['osv']} |")
    (OUT / "docs-index.md").write_text("\n".join(docs) + "\n")
    summary = {"ts": now(), "files": len(files), "languages": dict(langs.most_common()), "dependencies": len(deps),
               "unpinned_dependencies": sum(1 for d in deps if not d["resolved"]), "env_vars": len(envs),
               "modules": len(graph), "edges": sum(len(v) for v in graph.values()), "er_tables": er.count(" {"),
               "infra": {k: len(v) for k, v in infra.items()}, "test_dirs": tests[:30]}
    md = [f"# Repository map ({summary['ts']})", "", f"- Files: {summary['files']}",
          f"- Languages: {', '.join(f'{k} ({v})' for k, v in langs.most_common())}",
          f"- Dependencies: {len(deps)} ({summary['unpinned_dependencies']} without a resolved version, so lock them for reproducible builds)",
          f"- Env vars referenced: {len(envs)} → `env-vars.md`", f"- Internal modules with imports: {len(graph)}, edges: {summary['edges']} → `module-graph.mmd`",
          f"- ER tables parsed: {summary['er_tables']}" + (" → `er-diagram.mmd`" if er else ""), "", "## CI / infra / contracts"]
    md += [f"- **{k}**: {', '.join(v[:8]) or '—'}" for k, v in infra.items()]
    md += ["", "## Test locations", *(f"- `{t}`" for t in tests[:30])]
    (OUT / "repo-map.md").write_text("\n".join(md) + "\n")
    write_json(OUT / "fitness.json", fitness(graph))
    write_json(OUT / "summary.json", summary)
    return summary

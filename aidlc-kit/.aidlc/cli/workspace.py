"""Monorepo workspaces and cross-repo work (v3.3).

Packages
  Detects workspace packages from pnpm-workspace.yaml, package.json ``workspaces``, go.work, Cargo ``[workspace]``,
  uv ``[tool.uv.workspace]``, and nx/turbo/lerna layouts. Maps every changed file to its package, finds the
  packages that depend on it inside the repo, and runs each affected package's own test command in its directory.

Cross-repo
  ``.aidlc/workspace.json`` lists sibling repositories with what they provide and consume (APIs, events, schemas,
  packages). ``xrepo_impact`` tells you which other repos a change here can break, so their owners are asked to
  review and their contract tests are run before merge. Repos can be local paths or URLs (URLs are listed only).
"""
from __future__ import annotations

import fnmatch
import json
import re
import subprocess
from pathlib import Path, PurePosixPath

from core import AIDLC, ROOT, git, load_config, now, project_files, read_json
from aidlc_lib import SHELL, sh  # noqa: E402  (portable shell: bash on Windows, never cmd.exe)

WS = AIDLC / "workspace.json"


def _globs_to_dirs(globs: list[str]) -> list[str]:
    out = []
    for g in globs:
        g = g.strip().strip("'\"").rstrip("/")
        if g.startswith("!"):
            continue
        for p in sorted(ROOT.glob(g)) if any(c in g for c in "*?[") else [ROOT / g]:
            if p.is_dir() and not any(x in p.parts for x in ("node_modules", ".git")):
                out.append(p.relative_to(ROOT).as_posix())
    return out


def packages() -> list[dict]:
    pk: dict[str, dict] = {}

    def add(d: str, tool: str):
        if d in pk:
            return
        p = ROOT / d
        name, test, deps = PurePosixPath(d).name, None, set()
        if (p / "package.json").exists():
            try:
                j = json.loads((p / "package.json").read_text())
                name = j.get("name", name)
                deps = set(j.get("dependencies", {})) | set(j.get("devDependencies", {}))
                test = "npm test --silent" if "test" in j.get("scripts", {}) else None
            except json.JSONDecodeError:
                pass
        elif (p / "go.mod").exists():
            m = re.search(r"^module\s+(\S+)", (p / "go.mod").read_text(), re.M)
            name = m.group(1) if m else name
            deps = set(re.findall(r"^\s*([\w./-]+\.[\w./-]+)\s+v", (p / "go.mod").read_text(), re.M))
            test = "go test ./..."
        elif (p / "Cargo.toml").exists():
            t = (p / "Cargo.toml").read_text()
            m = re.search(r'^name\s*=\s*"([^"]+)"', t, re.M)
            name = m.group(1) if m else name
            deps = set(re.findall(r'^([\w-]+)\s*=\s*\{[^}]*path\s*=', t, re.M))
            test = "cargo test"
        elif (p / "pyproject.toml").exists():
            import analyze
            data = analyze.toml_loads((p / "pyproject.toml").read_text())
            name = (data.get("project") or {}).get("name", name)
            deps = {re.split(r"[<>=!~ \[;]", s, 1)[0].lower() for s in (data.get("project") or {}).get("dependencies", [])}
            test = "python3 -m pytest -q"
        pk[d] = {"path": d, "name": name, "tool": tool, "deps": sorted(deps), "test": test}

    pw = ROOT / "pnpm-workspace.yaml"
    if pw.exists():
        for d in _globs_to_dirs(re.findall(r"^\s*-\s*(.+)$", pw.read_text(), re.M)):
            add(d, "pnpm")
    pj = ROOT / "package.json"
    if pj.exists():
        try:
            ws = json.loads(pj.read_text()).get("workspaces")
            ws = ws.get("packages", []) if isinstance(ws, dict) else ws or []
            for d in _globs_to_dirs(ws):
                add(d, "npm-workspaces")
        except json.JSONDecodeError:
            pass
    gw = ROOT / "go.work"
    if gw.exists():
        txt = gw.read_text()
        block = re.search(r"use\s*\((.*?)\)", txt, re.S)
        uses = re.findall(r"^\s*(\S+)\s*$", block.group(1), re.M) if block else re.findall(r"^use\s+(\S+)", txt, re.M)
        for d in _globs_to_dirs([u for u in uses if u != "."]):
            add(d, "go.work")
    for f, key, tool in ((ROOT / "Cargo.toml", "workspace", "cargo"), (ROOT / "pyproject.toml", "tool.uv.workspace", "uv")):
        if f.exists():
            import analyze
            data = analyze.toml_loads(f.read_text())
            node = data
            for k in key.split("."):
                node = (node or {}).get(k) if isinstance(node, dict) else None
            if isinstance(node, dict):
                for d in _globs_to_dirs(node.get("members", [])):
                    add(d, tool)
    for marker, tool in (("nx.json", "nx"), ("turbo.json", "turbo"), ("lerna.json", "lerna")):
        if (ROOT / marker).exists():
            for d in _globs_to_dirs(["packages/*", "apps/*", "libs/*"]):
                add(d, tool)
    names = {v["name"]: k for k, v in pk.items()}
    for v in pk.values():
        v["internal_deps"] = sorted(names[n] for n in v["deps"] if n in names and names[n] != v["path"])
    return sorted(pk.values(), key=lambda x: x["path"])


def package_of(path: str, pkgs: list[dict] | None = None) -> str | None:
    best = None
    for p in pkgs if pkgs is not None else packages():
        if path == p["path"] or path.startswith(p["path"] + "/"):
            if best is None or len(p["path"]) > len(best):
                best = p["path"]
    return best


def affected(base: str | None = None) -> dict:
    base = base or (git("merge-base", __import__("core").base_ref(), "HEAD") or __import__("core").base_ref())
    files = [f for f in (git("diff", "--name-only", "--relative", base) or "").splitlines() + (git("ls-files", "--others", "--exclude-standard") or "").splitlines()
             if f and not f.startswith((".aidlc/", ".aidlc.local/"))]
    pkgs = packages()
    direct = sorted({p for p in (package_of(f, pkgs) for f in files) if p})
    root_files = [f for f in files if not package_of(f, pkgs)]
    rev = {}
    for p in pkgs:
        for d in p["internal_deps"]:
            rev.setdefault(d, set()).add(p["path"])
    seen, frontier = set(direct), set(direct)
    while frontier:
        nxt = set()
        for p in frontier:
            nxt |= rev.get(p, set())
        frontier = nxt - seen
        seen |= frontier
    shared = bool(root_files) and any(re.search(r"(^|/)(package\.json|pnpm-lock\.yaml|go\.work|Cargo\.lock|tsconfig.*\.json|uv\.lock)$", f) for f in root_files)
    return {"files": files, "direct": direct, "dependents": sorted(seen - set(direct)), "all": sorted(pkgs and (seen | ({p["path"] for p in pkgs} if shared else set()))),
            "root_files": root_files, "shared_config_changed": shared}


def run_affected(base: str | None = None, timeout: int = 1800) -> dict:
    """Each affected package's own test command, in its own directory."""
    a = affected(base)
    by = {p["path"]: p for p in packages()}
    rows = []
    for d in a["all"]:
        p = by[d]
        if not p.get("test"):
            rows.append({"package": d, "result": "not_configured"})
            continue
        try:
            r = subprocess.run(sh(p["test"]), shell=SHELL, cwd=ROOT / d, capture_output=True, text=True, timeout=timeout)
            rows.append({"package": d, "cmd": p["test"], "result": "pass" if r.returncode == 0 else "fail",
                         "tail": "\n".join((r.stdout + r.stderr).strip().splitlines()[-8:])})
        except subprocess.TimeoutExpired:
            rows.append({"package": d, "cmd": p["test"], "result": "fail", "tail": "timeout"})
    return {"ts": now(), "affected": a, "results": rows, "ok": all(r["result"] in {"pass", "not_configured"} for r in rows)}


# ---------------------------------------------------------------------------------------------------- cross-repo
def xrepo() -> dict:
    return read_json(WS, {"repos": []}) or {"repos": []}


def _provides_here() -> list[dict]:
    ws = xrepo()
    me = next((r for r in ws["repos"] if r.get("self")), None)
    return (me or {}).get("provides", [])


def xrepo_impact(base: str | None = None) -> dict:
    """Which sibling repos consume something this branch changed."""
    a = affected(base)
    files = a["files"]
    changed = []
    for prov in _provides_here():
        globs = prov.get("files", [])
        if any(fnmatch.fnmatch(f, g) for f in files for g in globs):
            changed.append(prov["id"])
    hits = []
    for r in xrepo()["repos"]:
        if r.get("self"):
            continue
        used = [c for c in r.get("consumes", []) if c in changed]
        if used:
            local = r.get("path") and (ROOT / r["path"]).resolve().exists()
            hits.append({"repo": r["name"], "consumes": used, "owners": r.get("owners", []), "contract_test": r.get("contract_test"),
                         "location": r.get("path") or r.get("url"), "local": bool(local)})
    return {"changed_interfaces": changed, "impacted_repos": hits}


def run_xrepo_contracts(base: str | None = None, timeout: int = 1800) -> list[dict]:
    rows = []
    for h in xrepo_impact(base)["impacted_repos"]:
        if not (h["local"] and h.get("contract_test")):
            rows.append({**h, "result": "manual", "detail": "not checked out locally: ask its owners to run their contract tests"})
            continue
        r = subprocess.run(sh(h["contract_test"]), shell=SHELL, cwd=(ROOT / h["location"]).resolve(), capture_output=True, text=True, timeout=timeout)
        rows.append({**h, "result": "pass" if r.returncode == 0 else "fail", "tail": "\n".join((r.stdout + r.stderr).splitlines()[-6:])})
    return rows

"""ecosystems.py: language / build / test / infrastructure / database adapters (declarative, extensible).

The core harness does not know how to build every project. Adapters in ``.aidlc/adapters/`` describe each
ecosystem as data: how to detect it, which runtime + version it needs (and where that version is declared),
how to install dependencies, build, test, lint, typecheck and audit, and which globs are source vs tests.
Add a JSON file to support a new ecosystem: no code change needed.

    detect(files)          → adapters that apply to this repository, with commands resolved for it
    runtime_check(adapter) → {bin, required, found, ok}
    gate_candidates()      → quality gates derived from adapters (used by `aidlc init`)
    databases(files, deps) → database adapters that apply (health + safe reset)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from core import AIDLC, ROOT, match_any, project_files
from aidlc_lib import SHELL, sh  # noqa: E402  (portable shell: bash on Windows, never cmd.exe)

ADAPTERS = AIDLC / "adapters"


def _load(kind: str) -> list[dict]:
    """All adapter definitions of one kind (ecosystems, databases, ci, vcs)."""
    d = ADAPTERS / kind
    out = []
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        try:
            out.append(json.loads(p.read_text()))
        except json.JSONDecodeError:
            continue
    return out


def _deps(files: list[str]) -> set[str]:
    """Declared dependency names (lower-case)."""
    import analyze as an
    return {d["name"].lower() for d in an.parse_dependencies(files)}


def _scripts() -> dict:
    p = ROOT / "package.json"
    try:
        return json.loads(p.read_text()).get("scripts", {}) if p.exists() else {}
    except json.JSONDecodeError:
        return {}


def _globs(pats: list[str]) -> list[str]:
    """Manifest names match at any depth (monorepos): 'go.mod' → also '**/go.mod'."""
    out = []
    for p in pats or []:
        out.append(p)
        if "/" not in p:
            out.append(f"**/{p}")
    return out


def _pick(options: list[dict], files: list[str], deps: set[str], scripts: dict) -> str | None:
    """First option whose condition holds (when=file glob, if_dep, if_script, if_bin)."""
    for o in options or []:
        if o.get("when") and not any(match_any(f, [o["when"]]) for f in files):   # install commands: root manifests only
            continue
        if o.get("if_dep") and o["if_dep"].lower() not in deps:
            continue
        if o.get("if_script") and o["if_script"] not in scripts:
            continue
        if o.get("if_bin") and not shutil.which(o["if_bin"]):
            continue
        if o.get("bin") and not shutil.which(o["bin"]):
            continue
        return o["cmd"]
    return None


def detect(files: list[str] | None = None) -> list[dict]:
    """Ecosystems present in the repo, each with resolved install/build/test/lint/typecheck commands."""
    files = files if files is not None else project_files()
    deps, scripts = _deps(files), _scripts()
    out = []
    for a in _load("ecosystems"):
        hits = [f for f in files if match_any(f, _globs(a.get("detect", [])))]
        if not hits:
            continue
        resolved = {k: _pick(a.get(k, []), files, deps, scripts) for k in ("install", "build", "test", "lint", "typecheck")}
        n_src = sum(1 for f in files if match_any(f, a.get("source_globs", [])))
        out.append({"name": a["name"], "evidence": hits[:5], "source_files": n_src, **resolved, "fallback_only": bool(a.get("fallback_only")),
                    "audit": a.get("audit") or None, "runtime": a.get("runtime", {}), "image": a.get("image"),
                    "source_globs": a.get("source_globs", []), "test_globs": a.get("test_globs", [])})
    # docs-only / iac-only describe repositories that are *only* that: drop them when a code ecosystem is present
    if any(not e["fallback_only"] for e in out if e["name"] not in {"docker", "sql", "kubernetes", "terraform"}):
        out = [e for e in out if not e["fallback_only"]]
    return out


def _ver(s: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", s)
    return tuple(int(x) for x in nums[:3]) or (0,)


def satisfies(found: str, required: str) -> bool | None:
    """Very small version-range check (>=, >, <, ==, ^, ~, x.y). None when it cannot judge."""
    if not found or not required:
        return None
    req = required.split(",")
    f = _ver(found)
    ok = True
    for r in (x.strip() for x in req):
        m = re.match(r"^(>=|<=|>|<|==|=|\^|~|~=)?\s*v?([0-9][0-9.x*]*)", r)
        if not m:
            return None
        op, v = m.group(1) or "", _ver(m.group(2))
        if op in {">="}:
            ok &= f >= v
        elif op == ">":
            ok &= f > v
        elif op == "<":
            ok &= f < v
        elif op == "<=":
            ok &= f <= v
        elif op in {"^"}:
            ok &= f[:1] == v[:1] and f >= v
        elif op in {"~", "~="}:
            ok &= f[:2] == v[:2] and f >= v
        else:  # exact / prefix (e.g. "3.11" matches 3.11.4)
            ok &= f[:len(v)] == v
    return ok


def runtime_check(eco: dict) -> dict:
    """Is the runtime installed, and does its version satisfy what the repo declares?"""
    rt = eco.get("runtime") or {}
    if not rt.get("bin"):
        return {"ecosystem": eco["name"], "bin": None, "ok": True, "note": "no runtime needed"}
    required, source = None, None
    for fname, rx in (rt.get("version_files") or {}).items():
        p = ROOT / fname
        if p.exists():
            m = re.search(rx, p.read_text(errors="replace"), re.M)
            if m:
                required, source = m.group(1), fname
                break
    found = None
    if shutil.which(rt["bin"]):
        try:
            p = subprocess.run(sh(rt.get("version_cmd", f"{rt['bin']} --version")), shell=SHELL, capture_output=True, text=True, timeout=20)
            m = re.search(r"(\d+\.\d+(?:\.\d+)?)", p.stdout + p.stderr)
            found = m.group(1) if m else "unknown"
        except (OSError, subprocess.SubprocessError):
            found = "unknown"
    sat = satisfies(found or "", required or "")
    return {"ecosystem": eco["name"], "bin": rt["bin"], "required": required, "declared_in": source, "found": found,
            "ok": bool(found) and sat is not False,
            "note": "not installed" if not found else ("version mismatch" if sat is False else "")}


def gate_candidates(files: list[str] | None = None) -> list[dict]:
    """Quality gates derived from adapters, for ecosystems the built-in detector does not cover."""
    gates = []
    ecos = detect(files)
    multi = len([e for e in ecos if e["test"]]) > 1
    for e in ecos:
        when = e["source_globs"] or ["**"]
        for kind in ("test", "lint", "typecheck"):
            if e[kind]:
                name = {"test": "unit"}.get(kind, kind)
                gates.append({"name": f"{name}-{e['name']}" if multi or e["name"] not in {"python", "node"} else name,
                              "cmd": e[kind], "when": when, "required": kind == "test", "timeout_s": 1800,
                              "adapter": e["name"]})
        if e.get("build"):
            gates.append({"name": f"build-{e['name']}", "cmd": e["build"], "when": when, "required": False,
                          "timeout_s": 1800, "adapter": e["name"]})
    return gates


def databases(files: list[str] | None = None) -> list[dict]:
    """Database adapters that apply (by dependency or by compose image)."""
    files = files if files is not None else project_files()
    deps = _deps(files)
    compose = " ".join((ROOT / f).read_text(errors="replace") for f in files
                       if re.search(r"(^|/)(docker-)?compose[^/]*\.ya?ml$", f) and (ROOT / f).exists())
    out = []
    for d in _load("databases"):
        by_dep = [x for x in d.get("detect_deps", []) if x in deps]
        by_img = [x for x in d.get("detect_images", []) if re.search(rf"image:\s*['\"]?{re.escape(x)}[:'\"\s]", compose)]
        if by_dep or by_img:
            out.append({**d, "evidence": by_dep + [f"image:{x}" for x in by_img]})
    return out


def compose_services(files: list[str] | None = None) -> list[dict]:
    """Services declared in docker compose files (name, image, ports)."""
    import tiny_yaml
    files = files if files is not None else project_files()
    out = []
    for f in files:
        if re.search(r"(^|/)(docker-)?compose[^/]*\.ya?ml$", f) and (ROOT / f).exists():
            data = tiny_yaml.load_file(ROOT / f) or {}
            for name, svc in ((data.get("services") or {}) if isinstance(data, dict) else {}).items():
                svc = svc if isinstance(svc, dict) else {}
                out.append({"file": f, "name": name, "image": svc.get("image"), "build": bool(svc.get("build")),
                            "ports": svc.get("ports") or [], "healthcheck": bool(svc.get("healthcheck"))})
    return out

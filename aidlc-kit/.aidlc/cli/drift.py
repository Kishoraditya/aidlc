"""drift.py: continuous repository drift engine. Detect → Explain → Propose → Approve → Fix → Verify.

    aidlc drift scan              detect + explain every drift (writes .aidlc/state/drift.json + drift.md)
    aidlc drift propose ID… | --all   draft fix tasks (each with a verify command = the drift check itself)
    aidlc drift check --id ID     exit 0 when that drift is gone (used as the task's acceptance verify)

It never fixes anything by itself and never triggers large refactors: a proposal is a *draft* task that a
human approves (Gate 1), an agent fixes, and the same detector verifies.

Detectors (on top of `garden`: broken links, orphan modules, TODO debt, stale docs, expired facts, stale
branches, fitness): README/doc commands that no longer work · docs referencing missing code paths · stale
analysis/intelligence/diagrams · changed modules without test changes · unused dependencies · circular
dependencies · abandoned modules · deprecated APIs still used · stale ADRs · config drift (.env.example vs
code) · gate commands whose tools are missing · instruction conflicts · security-policy drift (framework lock)
· contract drift (breaking changes vs baseline).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from core import (AIDLC, ROOT, STATE, git, load_config, new_task, now, project_files, read_json, say, tracked_files,
                  write_json)

DRIFT_JSON = STATE / "drift.json"
IMPORT_NAME = {"pyyaml": "yaml", "beautifulsoup4": "bs4", "scikit-learn": "sklearn", "pillow": "PIL", "python-dateutil": "dateutil",
               "opencv-python": "cv2", "opencv-python-headless": "cv2", "python-dotenv": "dotenv", "psycopg2-binary": "psycopg2",
               "pyjwt": "jwt", "protobuf": "google.protobuf", "google-cloud-storage": "google.cloud", "msgpack-python": "msgpack",
               "attrs": "attr", "typing-extensions": "typing_extensions", "pymysql": "pymysql", "mysqlclient": "MySQLdb"}
TOOLING = {"pytest", "pytest-cov", "ruff", "black", "flake8", "mypy", "pyright", "isort", "pre-commit", "tox", "nox", "coverage",
           "pip-audit", "bandit", "eslint", "prettier", "typescript", "jest", "vitest", "ts-node", "nodemon", "husky", "lint-staged",
           "webpack", "vite", "rollup", "esbuild", "@playwright/test", "playwright", "gunicorn", "uvicorn", "wheel", "setuptools", "build", "twine"}


def _f(kind: str, where: str, explain: str, proposal: str, severity: str = "low", evidence: str = "") -> dict:
    fid = f"{kind}:{hashlib.sha1(where.encode()).hexdigest()[:8]}"
    return {"id": fid, "kind": kind, "where": where, "explain": explain, "proposal": proposal, "severity": severity, "evidence": evidence}


def _read(f: str) -> str:
    try:
        return (ROOT / f).read_text(errors="replace")
    except OSError:
        return ""


def readme_commands(files: list[str]) -> list[dict]:
    """Commands in README/docs code blocks whose script, make target, npm script or binary no longer exists."""
    out = []
    pkg = read_json(ROOT / "package.json", {}) or {}
    scripts = set((pkg.get("scripts") or {}).keys())
    targets = set(re.findall(r"^([\w.-]+):", _read("Makefile"), re.M)) if (ROOT / "Makefile").exists() else set()
    fs = set(files)
    for doc in [f for f in files if re.search(r"(^|/)(README|CONTRIBUTING|docs/.*)\.md$", f, re.I)]:
        txt = _read(doc)
        for block in re.findall(r"```(?:bash|sh|shell|console|zsh)?\n(.*?)```", txt, re.S):
            for line in block.splitlines():
                cmd = line.strip().lstrip("$ ").strip()
                if not cmd or cmd.startswith("#"):
                    continue
                first = cmd.split()[0]
                problem = None
                if first == "make" and not (ROOT / "Makefile").exists():
                    problem = "there is no Makefile"
                elif first in {"make"} and len(cmd.split()) > 1 and targets and cmd.split()[1] not in targets and "=" not in cmd.split()[1]:
                    problem = f"make target `{cmd.split()[1]}` does not exist"
                elif first in {"npm", "yarn", "pnpm"} and len(cmd.split()) > 2 and cmd.split()[1] == "run" and cmd.split()[2] not in scripts:
                    problem = f"npm script `{cmd.split()[2]}` does not exist"
                elif first.startswith("./") and first[2:] not in fs and not (ROOT / first[2:]).exists():
                    problem = f"script `{first}` does not exist"
                elif first in {"python", "python3"} and len(cmd.split()) > 1 and cmd.split()[1].endswith(".py") and cmd.split()[1] not in fs:
                    problem = f"`{cmd.split()[1]}` does not exist"
                if problem:
                    out.append(_f("doc-command", f"{doc}: {cmd[:60]}", f"{problem}; readers and agents copying it will fail",
                                  f"Update or remove the command in {doc}", "medium", cmd))
    return out


def doc_paths(files: list[str]) -> list[dict]:
    """Docs that reference code paths that no longer exist."""
    out, fs = [], set(files)
    for doc in [f for f in files if f.endswith(".md") and not f.startswith((".aidlc/", ".github/")) and f not in {"CHANGELOG.md"}]:
        for ref in set(re.findall(r"`((?:src|app|lib|pkg|packages|services|cmd|internal|api|tests?)/[\w./-]+)`", _read(doc))):
            if ref not in fs and not any(x.startswith(ref.rstrip("/") + "/") for x in fs):
                out.append(_f("doc-code-mismatch", f"{doc} → {ref}", f"{doc} documents `{ref}` but it does not exist (renamed or removed?)",
                              f"Update {doc} to the current path", "low", ref))
    return out


def test_gaps(files: list[str], commits: int = 30) -> list[dict]:
    """Source files changed in recent commits without any test change in the same commit."""
    out = []
    log = git("log", f"-{commits}", "--name-only", "--format=@@%h")
    for chunk in log.split("@@")[1:]:
        lines = [x for x in chunk.strip().splitlines() if x]
        if not lines:
            continue
        sha, changed = lines[0], lines[1:]
        src = [f for f in changed if PurePosixPath(f).suffix in {".py", ".ts", ".tsx", ".js", ".go", ".rs", ".java"} and not re.search(r"(^|/)(tests?|__tests__|spec)/|_test\.|\.test\.|\.spec\.|(^|/)test_|\.aidlc/", f)]
        tests = [f for f in changed if re.search(r"(^|/)(tests?|__tests__|spec)/|_test\.|\.test\.|\.spec\.|(^|/)test_", f)]
        if src and not tests and len(src) <= 20:
            out.append(_f("untested-change", f"{sha}: {', '.join(src[:3])}", f"commit {sha} changed {len(src)} source file(s) with no test change",
                          f"Add tests covering {', '.join(src[:3])}", "medium"))
    return out[:15]


def unused_deps(files: list[str]) -> list[dict]:
    """Declared dependencies never imported (Python, JS/TS)."""
    import analyze as an
    out = []
    deps = an.parse_dependencies(files)
    py_src = "\n".join(_read(f) for f in files if f.endswith(".py"))[:5_000_000]
    js_src = "\n".join(_read(f) for f in files if re.search(r"\.(m?[jt]sx?)$", f))[:5_000_000]
    pkg = read_json(ROOT / "package.json", {}) or {}
    dev = set((pkg.get("devDependencies") or {}).keys())
    py_imports = set()
    for m in re.finditer(r"^\s*import\s+([\w., ]+)|^\s*from\s+([\w.]+)\s+import", py_src, re.M):
        if m.group(1):
            py_imports |= {x.strip().split(" ")[0].split(".")[0].lower() for x in m.group(1).split(",") if x.strip()}
        else:
            py_imports.add(m.group(2).split(".")[0].lower())
    for d in deps:
        manifests = [s for s in d.get("sources", []) if re.search(r"(package\.json|pyproject\.toml|requirements[^/]*\.txt|Pipfile)$", s)]
        if not manifests:
            continue                                  # lockfile-only = transitive dependency
        d["file"] = manifests[0]
        d["dev"] = d["name"] in dev or "dev" in manifests[0]
        name = d["name"].lower()
        if name in TOOLING or name.startswith(("@types/", "types-", "eslint-", "pytest-", "flake8-", "mypy-", "@typescript-eslint")):
            continue
        eco = d.get("ecosystem")
        if eco in {"pypi", "python"}:
            imp = IMPORT_NAME.get(name, name.replace("-", "_")).split(".")[0].lower()
            if py_src and imp not in py_imports:
                out.append(_f("unused-dependency", f"{d.get('file')}: {d['name']}", f"{d['name']} is declared but never imported",
                              f"Remove {d['name']} from {d.get('file')} (or document why it is needed)", "low"))
        elif eco in {"npm", "node"} and not d.get("dev"):
            if js_src and not re.search(rf"""(from\s+|require\(|import\()\s*['"]{re.escape(d['name'])}(/[^'"]*)?['"]""", js_src):
                out.append(_f("unused-dependency", f"{d.get('file')}: {d['name']}", f"{d['name']} is declared but never imported",
                              f"Remove {d['name']} from {d.get('file')}", "low"))
    return out[:25]


def deprecated_usage(files: list[str]) -> list[dict]:
    """Symbols marked deprecated in this repo that are still referenced elsewhere."""
    out = []
    code = [f for f in files if PurePosixPath(f).suffix in {".py", ".ts", ".tsx", ".js", ".go", ".java", ".rs"}]
    dep = {}
    for f in code:
        txt = _read(f)
        for m in re.finditer(r"(?:@deprecated|@Deprecated|#\s*deprecated|//\s*Deprecated:|DeprecationWarning)[^\n]*\n\s*(?:export\s+)?(?:async\s+)?(?:def|function|func|class|public\s+\w+)\s+(\w+)", txt, re.I):
            dep[m.group(1)] = f
    for name, f in dep.items():
        users = [u for u in code if u != f and re.search(rf"\b{re.escape(name)}\b", _read(u))]
        if users:
            out.append(_f("deprecated-api", f"{name} ({f})", f"deprecated `{name}` is still used in {len(users)} file(s): {', '.join(users[:3])}",
                          f"Migrate callers off {name}, then remove it", "medium"))
    return out


def stale_adrs(days: int = 30) -> list[dict]:
    out = []
    d = STATE / "decisions"
    for p in sorted(d.glob("ADR-*.md")) if d.exists() else []:
        t = p.read_text()
        if re.search(r"(?im)^status:\s*proposed|\*\*Status:\*\*\s*proposed", t):
            mod = git("log", "-1", "--format=%cI", "--", p.relative_to(ROOT).as_posix())
            if mod:
                age = (datetime.now(timezone.utc) - datetime.fromisoformat(mod.replace("Z", "+00:00"))).days
                if age > days:
                    out.append(_f("stale-adr", p.stem, f"{p.stem} has been 'proposed' for {age} days: decisions in limbo block agents",
                                  f"Accept, reject or supersede {p.stem} (human)", "medium"))
    return out


def config_drift(files: list[str]) -> list[dict]:
    import analyze as an
    out = []
    code_vars = set(an.env_vars(files))
    ex = set(re.findall(r"^\s*(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=", _read(".env.example"), re.M)) if (ROOT / ".env.example").exists() else set()
    for v in sorted(code_vars - ex):
        out.append(_f("config-drift", f".env.example: {v}", f"{v} is read by the code but missing from .env.example",
                      f"Add {v}= to .env.example (name only, no value)", "low"))
    for v in sorted(ex - code_vars) if code_vars else []:
        out.append(_f("config-drift", f".env.example: {v} (unused)", f"{v} is documented but no code reads it",
                      f"Remove {v} from .env.example or wire it up", "low"))
    return out[:30]


def invalid_gates() -> list[dict]:
    out = []
    pkg = read_json(ROOT / "package.json", {}) or {}
    for g in load_config()["gates"]:
        if not g.get("required"):
            continue
        first = g["cmd"].split()[0]
        if first.startswith("./"):
            ok = (ROOT / first[2:]).exists()
        elif first in {"npm", "yarn", "pnpm"} and " run " in f" {g['cmd']} ":
            ok = g["cmd"].split()[g["cmd"].split().index("run") + 1] in (pkg.get("scripts") or {})
        else:
            ok = bool(shutil.which(first))
        if not ok:
            out.append(_f("invalid-gate", g["name"], f"required gate `{g['name']}` runs `{g['cmd']}` but `{first}` is not available here",
                          f"Install `{first}` (add it to the environment bootstrap) or fix the gate command", "high"))
    return out


def stale_models() -> list[dict]:
    out = []
    import intel
    if (AIDLC / "intelligence" / "repository.json").exists() and \
            read_json(AIDLC / "intelligence" / "repository.json", {}).get("structural_hash") != intel.structural_hash(project_files()):
        out.append(_f("stale-intelligence", ".aidlc/intelligence/repository.json", "structure changed since the repository model was built",
                      "Run ./aidlc intel build", "medium"))
    vis = STATE / "visuals"
    graph = STATE / "analysis" / "module-graph.json"
    code_mod = git("log", "-1", "--format=%ct", "--", *[f for f in project_files() if PurePosixPath(f).suffix in {".py", ".ts", ".js", ".go"}][:400])
    for p in ([graph] + sorted(vis.glob("*.mmd"))) if vis.exists() else [graph]:
        if p.exists() and code_mod and int(code_mod) > p.stat().st_mtime + 7 * 86400:
            out.append(_f("stale-diagram", p.relative_to(ROOT).as_posix(), "code changed more than a week after this diagram/analysis was generated",
                          "Run ./aidlc analyze && ./aidlc visualize", "low"))
    return out


def abandoned_modules(files: list[str], days: int = 365) -> list[dict]:
    out = []
    dirs = Counter(str(PurePosixPath(f).parent) for f in files if PurePosixPath(f).suffix in {".py", ".ts", ".js", ".go", ".java"})
    for d, n in dirs.most_common(60):
        if d in {".", ""} or n < 2:
            continue
        last = git("log", "-1", "--format=%ct", "--", d)
        if last and (datetime.now(timezone.utc).timestamp() - int(last)) / 86400 > days:
            out.append(_f("abandoned-module", d, f"{d}/ ({n} files) has not changed in over {days} days",
                          f"Confirm ownership of {d}/ or deprecate/remove it", "low"))
    return out[:10]


def policy_drift() -> list[dict]:
    import governance as gv
    diff = gv.integrity_diff() if (AIDLC / "framework.lock").exists() else []
    return [_f("policy-drift", d, f"framework/policy file changed since framework.lock: {d}",
               "Review the change (CODEOWNERS) and re-lock with ./aidlc lock (human)", "high") for d in diff[:20]]


def contract_drift() -> list[dict]:
    try:
        import contracts
        r = contracts.diff(quiet=True)
    except Exception:
        return []
    return [_f("contract-drift", f"{c['file']} {c['element']}", f"breaking change vs the accepted contract baseline ({c['change']})",
               "Restore compatibility or add a migration plan + new baseline", "high") for c in r.get("breaking", [])[:20]]


def instruction_drift() -> list[dict]:
    import instructions
    r = instructions.check()
    return [_f("instruction-" + x["type"], " ↔ ".join(x["files"]), x["detail"], "Resolve the instruction files so agents get one consistent rule",
               "high" if x["type"] in {"conflict", "relaxes-non-overridable", "command-conflict"} else "low") for x in r["findings"]]


def scan(quiet: bool = False) -> dict:
    """Run every detector and write the drift report."""
    import extras
    files = project_files()
    g = extras.garden(quiet=True)
    findings = [_f(k, w, d, {"broken-link": "Fix or remove the link", "orphan-module?": "Delete dead code or document the entry point",
                             "todo-debt": "Fix or register the TODOs as debt", "stale-doc": "Update the architecture doc",
                             "stale-enterprise": "Owner re-reviews the enterprise doc", "expired-fact": "Re-verify or retire the fact",
                             "stale-branch": "Delete the branch (human)", "fitness": "Fix the architecture violation"}.get(k, "Fix it"),
                   "medium" if k in {"fitness", "stale-doc"} else "low")
                for k, w, d in g.get("items", []) if not w.startswith(".aidlc/")]
    for det in (lambda: readme_commands(files), lambda: doc_paths(files), lambda: test_gaps(files), lambda: unused_deps(files),
                lambda: deprecated_usage(files), stale_adrs, lambda: config_drift(files), invalid_gates, stale_models,
                lambda: abandoned_modules(files), policy_drift, contract_drift, instruction_drift):
        try:
            findings += det()
        except Exception as e:  # one broken detector must not hide the others
            findings.append(_f("detector-error", getattr(det, "__name__", "detector"), str(e)[:120], "Report this detector bug", "low"))
    import analyze as an
    cyc = an.find_cycles(an.collapse(an.module_graph(files)))
    findings += [_f("circular-dependency", " → ".join(c), "modules depend on each other in a cycle", "Break the cycle (extract an interface or move code)", "medium") for c in cyc[:10]]
    prev = {f["id"]: f for f in (read_json(DRIFT_JSON, {}) or {}).get("findings", [])}
    for f in findings:
        f["first_seen"] = prev.get(f["id"], {}).get("first_seen", now())
        f["task"] = prev.get(f["id"], {}).get("task")
    rep = {"ts": now(), "findings": findings, "by_kind": dict(Counter(f["kind"] for f in findings)),
           "by_severity": dict(Counter(f["severity"] for f in findings))}
    write_json(DRIFT_JSON, rep)
    md = [f"# Drift report ({now()})", "", "Detect → Explain → Propose → Approve → Fix → Verify. Nothing here is fixed automatically.", "",
          "| ID | Severity | Kind | Where | Explanation | Proposal |", "|---|---|---|---|---|---|"]
    md += [f"| `{f['id']}` | {f['severity']} | {f['kind']} | `{f['where'][:60]}` | {f['explain'][:110]} | {f['proposal'][:70]} |"
           for f in sorted(findings, key=lambda x: ({"high": 0, "medium": 1, "low": 2}[x["severity"]], x["kind"]))]
    (STATE / "drift.md").write_text("\n".join(md) + "\n")
    if not quiet:
        say(f"Drift: {len(findings)} finding(s) · {', '.join(f'{k} {v}' for k, v in rep['by_severity'].items()) or 'clean'} → .aidlc/state/drift.md")
        for f in sorted(findings, key=lambda x: {"high": 0, "medium": 1, "low": 2}[x["severity"]])[:15]:
            say(f"  {'❌' if f['severity'] == 'high' else '⚠️ ' if f['severity'] == 'medium' else '• '} {f['id']:<28} {f['explain'][:100]}")
        if findings:
            say("  Propose fixes: ./aidlc drift propose <ID>… | --all   (draft tasks; a human approves them)")
    return rep


def propose(ids: list[str], all_: bool = False) -> list[str]:
    """Draft one small fix task per finding (verify = this detector reports the finding gone)."""
    rep = read_json(DRIFT_JSON, None) or scan(quiet=True)
    made = []
    for f in rep["findings"]:
        if not (all_ or f["id"] in ids) or f.get("task"):
            continue
        tid = new_task(f"Drift: {f['proposal']}"[:70], "chore", 1, "S" if f["severity"] != "high" else "M",
                       goal=f"Remove drift {f['id']}: {f['explain']}",
                       criteria=[{"ears": f"WHEN ./aidlc drift check --id {f['id']} runs THE repository SHALL no longer show drift {f['id']}",
                                  "verify": f"./aidlc drift check --id {f['id']}"},
                                 {"ears": "IF the fix changes behaviour THEN THE test suite SHALL still pass", "kind": "failure",
                                  "verify": next((g["cmd"] for g in load_config()["gates"] if g["name"] == "unit"), "true")}],
                       front={"touches": [f["where"].split(":")[0].split(" ")[0]] if "/" in f["where"] or "." in f["where"] else []},
                       notes=f"Drift finding {f['id']} ({f['kind']}, {f['severity']})\n\nWhere: {f['where']}\n\n{f['explain']}")
        f["task"] = tid
        made.append(tid)
    write_json(DRIFT_JSON, rep)
    say(f"✅ {len(made)} draft task(s): {', '.join(made) or '-'}. Next: ./aidlc plan --validate → human approves (Gate 1).")
    return made


def check_one(fid: str) -> int:
    rep = scan(quiet=True)
    still = [f for f in rep["findings"] if f["id"] == fid]
    say(f"{'❌ drift ' + fid + ' still present: ' + still[0]['explain'] if still else '✅ drift ' + fid + ' resolved'}")
    return 1 if still else 0


def cli(action: str, ids: list[str], all_: bool, fid: str | None) -> int:
    if action == "scan":
        r = scan()
        return 1 if any(f["severity"] == "high" for f in r["findings"]) else 0
    if action == "propose":
        propose(ids, all_)
        return 0
    if not fid:
        raise SystemExit("usage: aidlc drift check --id KIND:hash")
    return check_one(fid)

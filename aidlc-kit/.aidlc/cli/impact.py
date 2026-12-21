"""impact.py: quantitative change impact / blast radius, derived from the repository graph (not just rules).

    aidlc impact TASK            for the task's changed files (or its `touches` before any change)
    aidlc impact --files a b     for arbitrary files

Dimensions: files · modules · public APIs (endpoints) · data (migrations, destructive DDL) · dependencies
(manifest changes) · tests (relevant tests to run) · consumers (reverse dependencies) · security (auth/R paths)
· deployment (infra/CI/Dockerfiles) · contracts (interface files) · rollback (reversible / difficult /
irreversible). The score drives: autonomy cap, required reviewers (CODEOWNERS + independent review), test
selection, deployment sequencing, rollback strategy and task-size advice. Written to ``impact.json``.
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath

from core import ROOT, TASKS, load_all_tasks, load_config, match_any, now, project_files, read_json, say, write_json

MANIFESTS = ["**/package.json", "**/pyproject.toml", "**/requirements*.txt", "**/go.mod", "**/Cargo.toml", "**/pom.xml",
             "**/build.gradle*", "**/*.csproj", "**/Gemfile", "**/composer.json", "**/*.lock", "**/package-lock.json", "**/pnpm-lock.yaml"]
INFRA = ["**/Dockerfile*", "**/*compose*.y*ml", "**/*.tf", "**/k8s/**", "**/helm/**", "**/Chart.yaml", ".github/workflows/**",
         ".gitlab-ci.yml", "**/serverless.y*ml", "**/Procfile", "**/nginx*.conf"]
DESTRUCTIVE_DDL = re.compile(r"(?i)\b(drop\s+(table|column|index|schema|database)|alter\s+table\s+\w+\s+drop|truncate\s+|rename\s+(column|to)|"
                             r"alter\s+column\s+\w+\s+type|remove_column|drop_table|rename_column|op\.drop_)")
DATA_MIGRATION = re.compile(r"(?i)\b(update\s+\w+\s+set|insert\s+into|RunPython|op\.execute|bulk_update|backfill)")


def _module(f: str) -> str:
    parts = PurePosixPath(f).parts
    return "/".join(parts[:2]) if len(parts) > 2 else (parts[0] if parts else f)


def _files_for(tid: str | None, files: list[str] | None) -> list[str]:
    if files:
        return files
    if not tid:
        import verify as vmod
        return vmod.changed_files(load_config()["base_branch"])
    t = load_all_tasks()[tid]
    import verify as vmod
    ver = read_json(TASKS / tid / "verification.json", {}) or {}
    changed = ver.get("changed_files") or []
    if not changed:
        changed = [f for f in vmod.changed_files(load_config()["base_branch"]) if not f.startswith(".aidlc/")]
    if not changed:   # before any change: expand the declared touches
        pf = project_files()
        changed = [f for f in pf if match_any(f, t["touches"])] or t["touches"]
    return [f for f in changed if not f.startswith(".aidlc/")]


def assess(tid: str | None = None, files: list[str] | None = None, write: bool = True) -> dict:
    """Compute the impact vector, score and recommendations."""
    import analyze as an
    import intel
    files = _files_for(tid, files)
    pf = project_files()
    graph = an.module_graph(pf)
    rev: dict[str, set[str]] = {}
    for src, dsts in graph.items():
        for d in dsts:
            rev.setdefault(d, set()).add(src)
    fset = set(files)
    consumers = set()
    frontier = set(fset)
    for _ in range(2):                                   # two hops of reverse dependencies
        nxt = set()
        for f in frontier:
            nxt |= rev.get(f, set())
        nxt -= fset | consumers
        consumers |= nxt
        frontier = nxt
    model = intel.load()
    sl = intel.for_files(files)
    endpoints = sl["endpoints"]
    migrations = [f for f in files if "/migrations/" in f or f.startswith("migrations/") or "alembic/versions" in f or f.endswith(".sql")]
    destructive = [f for f in migrations if (ROOT / f).exists() and DESTRUCTIVE_DDL.search((ROOT / f).read_text(errors="replace"))]
    data_mig = [f for f in migrations if (ROOT / f).exists() and DATA_MIGRATION.search((ROOT / f).read_text(errors="replace"))]
    manifests = [f for f in files if match_any(f, MANIFESTS)]
    infra = [f for f in files if match_any(f, INFRA)]
    cfg = load_config()
    security = [f for f in files if match_any(f, [r["pattern"] for r in cfg["risk_rules"] if r["class"] == "R"])
                or re.search(r"(^|/)(auth|security|permissions?|crypto|secrets?|iam)(/|_|\.)", f, re.I)]
    contracts = [f for f in files if match_any(f, cfg["contracts_globs"])]
    breaking = []
    try:
        import contracts as cmod
        breaking = [c for c in cmod.diff(quiet=True).get("breaking", []) if any(c.get("file") == f for f in files)]
    except Exception:
        pass
    stems = {PurePosixPath(f).stem.replace("test_", "").replace("_test", "") for f in files}
    tests = sorted({f for f in pf if re.search(r"(^|/)(tests?|__tests__|spec)/|_test\.|\.test\.|\.spec\.|(^|/)test_", f)
                    and (any(s and s in PurePosixPath(f).stem for s in stems) or f in consumers or any(d in fset for d in graph.get(f, [])))})
    modules = sorted({_module(f) for f in files})
    sym = {"changed": [], "callers": [], "tests": []}
    try:                                   # v3.3: symbol-level impact (AST call graph for Python; name-based elsewhere)
        import symbols
        sym = symbols.impact()
        consumers |= {f for f in sym["files"] if f not in fset}
        tests = sorted(set(tests) | set(sym["tests"]))
    except Exception:
        pass
    rollback = "irreversible" if destructive else ("difficult" if data_mig or (infra and any(f.endswith(".tf") for f in infra)) else "reversible")
    pub_eps = [e for e in endpoints if not re.search(r"(?i)internal|admin|debug|health", e["path"])]
    score = (min(len(files), 30) * 1 + len(modules) * 3 + len(pub_eps) * 4 + len(migrations) * 6 + len(destructive) * 15
             + len(manifests) * 4 + min(len(consumers), 20) * 1.5 + len(security) * 8 + len(infra) * 6 + len(contracts) * 5
             + len(breaking) * 15 + {"reversible": 0, "difficult": 8, "irreversible": 20}[rollback])
    level = "critical" if score >= 80 or destructive or breaking else "high" if score >= 45 else "medium" if score >= 20 else "low"
    owners = sl["owners"]
    rec = {
        "autonomy_cap": {"critical": "L1", "high": "L2", "medium": "L3", "low": "L4"}[level],
        "independent_review": level in {"high", "critical"} or bool(security),
        "required_reviewers": owners or (["security owner"] if security else []),
        "tests_to_run": tests[:60],
        "deployment_sequencing": (["apply expand-only migrations first, deploy code, then contract (expand/contract)"] if migrations else [])
                                 + (["coordinate infrastructure change before the application deploy"] if infra else [])
                                 + (["version the API or keep the old fields until consumers migrate"] if breaking else []),
        "rollback_strategy": {"reversible": "revert the commit / redeploy the previous artifact",
                              "difficult": "feature-flag the change; prepare a compensating data migration",
                              "irreversible": "backup + restore plan and explicit human approval before deploy"}[rollback],
        "split_task": len(files) > 15 or len(modules) > 3,
    }
    out = {"ts": now(), "task": tid, "files": files, "score": round(score, 1), "level": level,
           "dimensions": {"files": len(files), "modules": modules, "public_endpoints": [f"{e['method']} {e['path']}" for e in pub_eps],
                          "migrations": migrations, "destructive_migrations": destructive, "data_migrations": data_mig,
                          "dependency_changes": manifests, "consumers": sorted(consumers)[:60], "security": security,
                          "deployment": infra, "contracts": contracts, "breaking_contracts": breaking, "rollback": rollback,
                          "relevant_tests": len(tests), "changed_symbols": sym["changed"][:60], "symbol_callers": sym["callers"][:80]},
           "recommendations": rec}
    if write and tid and (TASKS / tid).exists():
        write_json(TASKS / tid / "impact.json", out)
    return out


def print_report(r: dict) -> None:
    d, rec = r["dimensions"], r["recommendations"]
    say(f"Impact {r['level'].upper()} (score {r['score']}) for {r['task'] or 'changed files'}")
    rows = [("Files", d["files"]), ("Modules", len(d["modules"])), ("Public endpoints", len(d["public_endpoints"])),
            ("Migrations", f"{len(d['migrations'])} ({len(d['destructive_migrations'])} destructive)"),
            ("Dependency changes", len(d["dependency_changes"])), ("Relevant tests", d["relevant_tests"]),
            ("Consumers (2 hops)", len(d["consumers"])), ("Security-sensitive", len(d["security"])),
            ("Deployment/infra", len(d["deployment"])), ("Contracts", f"{len(d['contracts'])} ({len(d['breaking_contracts'])} breaking)"),
            ("Rollback", d["rollback"])]
    for k, v in rows:
        say(f"  {k:<20} {v}")
    say(f"  → autonomy cap {rec['autonomy_cap']} · independent review {'yes' if rec['independent_review'] else 'no'}"
        f" · reviewers {', '.join(rec['required_reviewers']) or '-'}")
    for s in rec["deployment_sequencing"]:
        say(f"  → {s}")
    say(f"  → rollback: {rec['rollback_strategy']}")
    if rec["split_task"]:
        say("  → consider splitting this task (> 15 files or > 3 modules)")

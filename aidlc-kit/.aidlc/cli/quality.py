"""Test-quality and reward-hacking defence, mutation testing, dependency hallucination checks, conventions lint
and deterministic-enforcement bootstrap (v3.3).

Why this exists: an agent rewarded for "tests pass" can make tests pass by weakening them. The cheapest, most
reliable defences are deterministic and run before any human looks:

* ``test_integrity``  : compares the test files on this branch with the base. Flags removed assertions, new
  skip/xfail/only markers, ``assert True``-style tautologies, test functions with no assertion, changed expected
  values in tests that changed alongside the code they test, and deleted test files.
* ``mutate``          : stdlib-only AST mutation testing for Python (no mutmut/cosmic-ray needed). Mutates the
  lines this branch changed, runs the unit gate, and reports the fraction of mutants killed. A suite that
  passes against the mutated code is not testing the change.
* ``deps_check``      : new dependencies must exist in their registry, not be brand new, and not sit one edit
  away from a popular name (slopsquatting / package hallucination). Works offline (typosquat distance only) and
  says so.
* ``lint``            : repository conventions as data (``.aidlc/policy/conventions.json``): layering
  (forbidden imports per path), banned patterns, required headers, file-size limits, naming rules.
* ``bootstrap``       : writes ``.pre-commit-config.yaml`` and formatter/linter config per detected ecosystem,
  never overwriting the team's own files.

All checks return findings; ``./aidlc quality tests``, ``./aidlc mutate``, ``./aidlc deps check`` and
``./aidlc lint`` exit non-zero on blocking findings so they work as verification gates.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from core import AIDLC, ROOT, STATE, event, git, load_config, match_any, now, project_files, read_json, say, write_json
from aidlc_lib import SHELL, sh  # noqa: E402  (portable shell: bash on Windows, never cmd.exe)

TEST_RX = re.compile(r"(^|/)(tests?|__tests__|spec|specs)/|(^|/)test_[^/]*\.py$|_test\.(py|go)$|\.(test|spec)\.[jt]sx?$")
SKIP_RX = re.compile(
    r"@pytest\.mark\.(skip|xfail)|pytest\.skip\(|@unittest\.skip|self\.skipTest\(|\bit\.(only|skip)\(|\bdescribe\.(only|skip)\(|"
    r"\btest\.(only|skip)\(|\bxit\(|\bxdescribe\(|\bfit\(|\bfdescribe\(|t\.Skip\(|#\[ignore\]|@Disabled|@Ignore\b|\[Ignore\]|"
    r"\.skip\(\s*['\"]")
ASSERT_RX = re.compile(r"\bassert\b|\bexpect\(|\.assert[A-Z_]\w*\(|\bassert_\w+\(|\bt\.(Error|Fatal|Fail)|\bassertThat\(|\bshould\b|"
                       r"pytest\.raises|\.toBe|\.toEqual|\.toThrow|\brequire\.\w+\(")
TAUTOLOGY_RX = re.compile(r"^\s*(assert\s+(True|1|not\s+False)\s*(,.*)?$|self\.assertTrue\(\s*True\s*\)|expect\(\s*true\s*\)\.toBe\(\s*true\s*\)|"
                          r"assert\s+(?P<same>\w+)\s*==\s*(?P=same)\s*$)")


def _base() -> str:
    b = load_config()["base_branch"]
    return git("merge-base", b, "HEAD") or b


def _show(rev: str, path: str) -> str:
    return git("show", f"{rev}:./{path}") or ""


def _kit_unmodified() -> set[str]:
    """Files install.sh put here and nobody has edited since (.aidlc/kit/installed.json hashes). These are the kit's
    own files, not the project's work: the kit's tests have skip markers by design, so counting them made a fresh
    install report 3 'weakened test' blockers (found in the v4 dry run). An edited kit file counts again."""
    inst = (read_json(AIDLC / "kit" / "installed.json", {}) or {}).get("files") or {}
    out = set()
    for f, h in inst.items():
        p = ROOT / f
        try:
            if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == h:
                out.add(f)
        except OSError:
            pass
    return out


def changed(base: str | None = None) -> list[tuple[str, str]]:
    """(status, path) for files changed on the branch + working tree, excluding harness state and unedited kit files."""
    base = base or _base()
    rows = []
    kit = _kit_unmodified()
    for line in (git("diff", "--name-status", "--no-renames", base) or "").splitlines():
        st, _, p = line.partition("\t")
        if p and not p.startswith((".aidlc/state/", ".aidlc.local/")) and p not in kit:
            rows.append((st[:1], p))
    for p in (git("ls-files", "--others", "--exclude-standard") or "").splitlines():
        if p and not p.startswith((".aidlc/state/", ".aidlc.local/")) and p not in kit:
            rows.append(("A", p))
    return rows


# ================================================================================ 1. test integrity
def _py_tests_without_asserts(src: str) -> list[str]:
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return []
    out = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            body = ast.get_source_segment(src, node) or ""
            has = any(isinstance(n, ast.Assert) for n in ast.walk(node)) or bool(re.search(
                r"\.assert\w*\(|pytest\.raises|pytest\.warns|self\.fail\(|\bexpect\(|assert_\w+\(|mock\.\w+\.assert", body))
            if not has:
                out.append(node.name)
    return out


def _count(rx: re.Pattern, text: str) -> int:
    return sum(1 for line in text.splitlines() if rx.search(line) and not line.lstrip().startswith(("#", "//")))


def test_integrity(base: str | None = None) -> dict:
    """Findings that suggest tests were weakened to make them pass. severity: block | warn."""
    base = base or _base()
    rows = changed(base)
    code_changed = [p for s, p in rows if not TEST_RX.search(p) and p.endswith((".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".kt", ".cs", ".rb"))]
    findings = []
    for st, p in rows:
        if not TEST_RX.search(p):
            continue
        old = _show(base, p) if st != "A" else ""
        new = (ROOT / p).read_text(errors="replace") if (ROOT / p).is_file() else ""
        if st == "D":
            findings.append({"file": p, "rule": "test-deleted", "severity": "block",
                             "detail": "test file deleted. Deleting tests needs a human decision (record it in the task's decisions)."})
            continue
        a_old, a_new = _count(ASSERT_RX, old), _count(ASSERT_RX, new)
        if old and a_new < a_old:
            findings.append({"file": p, "rule": "assertions-removed", "severity": "block" if code_changed else "warn",
                             "detail": f"assertions went {a_old} → {a_new} while code changed: tests may have been weakened to pass"})
        s_old, s_new = _count(SKIP_RX, old), _count(SKIP_RX, new)
        if s_new > s_old:
            findings.append({"file": p, "rule": "skip-or-only-added", "severity": "block",
                             "detail": f"{s_new - s_old} new skip/xfail/only marker(s): skipped tests do not count as passing"})
        taut = [l.strip() for l in new.splitlines() if TAUTOLOGY_RX.search(l)]
        taut_old = {l.strip() for l in old.splitlines() if TAUTOLOGY_RX.search(l)}
        if [t for t in taut if t not in taut_old]:
            findings.append({"file": p, "rule": "tautological-assert", "severity": "block",
                             "detail": f"assertion that can never fail: {next(t for t in taut if t not in taut_old)[:80]}"})
        if p.endswith(".py"):
            empty = set(_py_tests_without_asserts(new)) - set(_py_tests_without_asserts(old))
            if empty:
                findings.append({"file": p, "rule": "test-without-assertion", "severity": "block",
                                 "detail": f"new/changed test(s) assert nothing: {', '.join(sorted(empty)[:5])}"})
        if old and code_changed:
            # expected values rewritten in the same branch as the code: the classic "make the test match the bug"
            lit = re.compile(r"(==|assertEqual\([^,]+,|toBe\(|toEqual\()\s*([-\w.'\"]+)")
            o = {m.group(2) for m in lit.finditer(old)}
            n = {m.group(2) for m in lit.finditer(new)}
            gone = o - n
            if gone and len(gone) >= max(1, len(o) // 3):
                findings.append({"file": p, "rule": "expected-values-changed", "severity": "warn",
                                 "detail": f"{len(gone)} expected value(s) changed alongside the code ({', '.join(sorted(gone)[:4])}). "
                                           "A reviewer must confirm the new expectations are the spec, not the new behaviour."})
    if code_changed and not any(TEST_RX.search(p) for _, p in rows):
        findings.append({"file": "-", "rule": "code-without-tests", "severity": "warn",
                         "detail": f"{len(code_changed)} code file(s) changed and no test file changed"})
    blocking = [f for f in findings if f["severity"] == "block"]
    rec = {"ts": now(), "base": base, "findings": findings, "blocking": len(blocking), "ok": not blocking}
    event("gate", "ok" if not blocking else "fail", os.environ.get("AIDLC_TASK", ""), "test-integrity", findings=len(findings))
    return rec


# ================================================================================ 2. mutation testing
class _Mutator(ast.NodeTransformer):
    """Generates one mutant at a time: the ``target``-th mutable site inside ``lines``."""
    SWAP = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.FloorDiv, ast.Div: ast.Mult, ast.FloorDiv: ast.Mult, ast.Mod: ast.Mult,
            ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.LtE: ast.Gt, ast.Gt: ast.LtE, ast.GtE: ast.Lt,
            ast.And: ast.Or, ast.Or: ast.And, ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In}

    def __init__(self, lines: set[int], target: int):
        self.lines, self.target, self.i, self.done = lines, target, -1, None

    def _hit(self, node, desc) -> bool:
        if getattr(node, "lineno", None) not in self.lines or self.done:
            return False
        self.i += 1
        if self.i == self.target:
            self.done = (node.lineno, desc)
            return True
        return False

    def visit_BinOp(self, node):
        self.generic_visit(node)
        t = type(node.op)
        if t in self.SWAP and self._hit(node, f"{t.__name__}→{self.SWAP[t].__name__}"):
            node.op = self.SWAP[t]()
        return node

    def visit_Compare(self, node):
        self.generic_visit(node)
        t = type(node.ops[0])
        if t in self.SWAP and self._hit(node, f"{t.__name__}→{self.SWAP[t].__name__}"):
            node.ops[0] = self.SWAP[t]()
        return node

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        t = type(node.op)
        if self._hit(node, f"{t.__name__}→{self.SWAP[t].__name__}"):
            node.op = self.SWAP[t]()
        return node

    def visit_UnaryOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.Not) and self._hit(node, "drop not"):
            return node.operand
        return node

    def visit_Constant(self, node):
        if isinstance(node.value, bool) and self._hit(node, f"{node.value}→{not node.value}"):
            return ast.copy_location(ast.Constant(not node.value), node)
        if type(node.value) is int and self._hit(node, f"{node.value}→{node.value + 1}"):
            return ast.copy_location(ast.Constant(node.value + 1), node)
        return node

    def visit_Return(self, node):
        self.generic_visit(node)
        if node.value is not None and self._hit(node, "return → return None"):
            return ast.copy_location(ast.Return(ast.Constant(None)), node)
        return node

    def visit_If(self, node):
        self.generic_visit(node)
        if self._hit(node, "negate if"):
            node.test = ast.UnaryOp(ast.Not(), node.test)
        return node


def _changed_lines(path: str, base: str) -> set[int]:
    out, cur = set(), 0
    diff = git("diff", "-U0", base, "--", path) or ""
    if not diff and not git("ls-files", "--error-unmatch", path):
        return set(range(1, len((ROOT / path).read_text().splitlines()) + 1))
    for line in diff.splitlines():
        m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", line)
        if m:
            start, n = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            out |= set(range(start, start + n))
    return out


def _unit_cmd() -> str | None:
    for g in load_config().get("gates", []):
        if g.get("name") == "unit":
            return g["cmd"]
    return None


def mutate(paths: list[str] | None = None, test_cmd: str | None = None, max_mutants: int = 25, timeout_s: int = 120,
           base: str | None = None) -> dict:
    """Mutation score of the tests against the changed lines. Runs in a throwaway copy; the repo is never modified."""
    base = base or _base()
    test_cmd = test_cmd or _unit_cmd()
    if not test_cmd:
        return {"ok": False, "error": "no unit gate configured: pass --cmd", "mutants": []}
    targets = paths or [p for s, p in changed(base) if p.endswith(".py") and s != "D" and not TEST_RX.search(p) and (ROOT / p).is_file()]
    sites = []
    for p in targets:
        src = (ROOT / p).read_text()
        lines = _changed_lines(p, base) if not paths else set(range(1, len(src.splitlines()) + 1))
        if not lines:
            continue
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        m = _Mutator(lines, 10 ** 9)
        m.visit(tree)
        sites += [(p, i) for i in range(m.i + 1)]
    if len(sites) > max_mutants:                       # deterministic spread across all sites
        step = len(sites) / max_mutants
        sites = [sites[int(k * step)] for k in range(max_mutants)]
    tmp = Path(tempfile.mkdtemp(prefix="aidlc-mutate-"))
    work = tmp / "repo"
    shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", ".aidlc.local", "node_modules", "__pycache__", ".venv", "venv"), symlinks=True)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    base_rc = subprocess.run(sh(test_cmd), shell=SHELL, cwd=work, capture_output=True, timeout=timeout_s, env=env).returncode
    if base_rc != 0:
        shutil.rmtree(tmp, ignore_errors=True)
        return {"ok": False, "error": "tests fail on the unmutated code; fix them before measuring mutation score", "mutants": []}
    results = []
    for p, i in sites:
        src = (ROOT / p).read_text()
        tree = ast.parse(src)
        m = _Mutator(_changed_lines(p, base) if not paths else set(range(1, len(src.splitlines()) + 1)), i)
        tree = ast.fix_missing_locations(m.visit(tree))
        if not m.done:
            continue
        (work / p).write_text(ast.unparse(tree))
        t0 = time.time()
        try:
            rc = subprocess.run(sh(test_cmd), shell=SHELL, cwd=work, capture_output=True, timeout=timeout_s, env=env).returncode
            state = "killed" if rc != 0 else "survived"
        except subprocess.TimeoutExpired:
            state = "killed"                                  # infinite loop caught by the suite's timeout counts as killed
        results.append({"file": p, "line": m.done[0], "mutation": m.done[1], "state": state, "s": round(time.time() - t0, 2)})
        (work / p).write_text(src)
    shutil.rmtree(tmp, ignore_errors=True)
    killed = sum(r["state"] == "killed" for r in results)
    score = round(killed / len(results), 3) if results else None
    rec = {"ts": now(), "cmd": test_cmd, "mutants": results, "killed": killed, "total": len(results), "score": score,
           "survivors": [r for r in results if r["state"] == "survived"], "ok": True}
    tid = os.environ.get("AIDLC_TASK", "")
    write_json((STATE / "tasks" / tid / "mutation.json") if tid and (STATE / "tasks" / tid).exists() else (STATE / "mutation.json"), rec)
    event("gate", "ok", tid, "mutation", score=score, total=len(results))
    return rec


# ================================================================================ 3. dependency hallucination
POPULAR = {
    "pypi": "requests numpy pandas django flask fastapi pydantic sqlalchemy pytest boto3 botocore urllib3 setuptools six certifi idna "
            "charset-normalizer python-dateutil pyyaml jinja2 click attrs packaging cryptography pillow scipy matplotlib scikit-learn "
            "tensorflow torch transformers httpx aiohttp celery redis psycopg2 psycopg2-binary pymysql alembic gunicorn uvicorn starlette "
            "beautifulsoup4 lxml selenium playwright openai anthropic langchain tiktoken tqdm rich typer marshmallow jsonschema "
            "protobuf grpcio google-cloud-storage azure-storage-blob kafka-python pika paramiko fabric black ruff mypy flake8 pylint "
            "isort coverage tox nox poetry virtualenv pip wheel docker kubernetes pyjwt passlib bcrypt arrow pendulum orjson ujson "
            "simplejson networkx sympy statsmodels seaborn plotly dash streamlit gradio huggingface-hub datasets accelerate "
            "sentence-transformers faiss-cpu chromadb qdrant-client pinecone-client llama-index dspy-ai litellm instructor "
            "pytest-cov pytest-mock hypothesis faker factory-boy freezegun responses requests-mock moto",
    "npm": "react react-dom next vue angular svelte express koa fastify lodash underscore axios node-fetch moment dayjs date-fns "
           "typescript webpack vite rollup esbuild babel-core @babel/core jest mocha chai vitest eslint prettier tailwindcss "
           "postcss autoprefixer sass styled-components @emotion/react redux @reduxjs/toolkit zustand mobx rxjs jquery chalk "
           "commander yargs inquirer dotenv cors body-parser helmet morgan jsonwebtoken bcrypt bcryptjs passport mongoose "
           "sequelize prisma @prisma/client typeorm pg mysql2 redis ioredis socket.io ws uuid nanoid zod yup joi ajv "
           "classnames clsx framer-motion three d3 chart.js puppeteer playwright @playwright/test cypress supertest nodemon "
           "ts-node tsx concurrently cross-env rimraf glob minimist debug winston pino openai @anthropic-ai/sdk langchain",
}


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _norm(n: str) -> str:
    return re.sub(r"[-_.]+", "-", n.lower())


def typosquat(name: str, eco: str) -> str | None:
    n = _norm(name)
    pop = {_norm(x) for x in POPULAR.get(eco, "").split()}
    if n in pop:
        return None
    for p in pop:
        if abs(len(p) - len(n)) <= 2 and len(n) >= 4 and levenshtein(n, p) <= (1 if len(p) <= 6 else 2):
            return p
        if n.replace("-", "") == p.replace("-", "") and n != p:
            return p
    return None


def _registry(name: str, eco: str, timeout: int = 8) -> dict:
    url = f"https://pypi.org/pypi/{name}/json" if eco == "pypi" else f"https://registry.npmjs.org/{name.replace('/', '%2F')}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "aidlc-deps-check"}), timeout=timeout) as r:
            data = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"reachable": True, "exists": e.code != 404, "status": e.code}
    except (urllib.error.URLError, OSError, ValueError) as e:
        return {"reachable": False, "error": str(e)[:120]}
    if eco == "pypi":
        rel = data.get("releases") or {}
        times = sorted(f["upload_time_iso_8601"] for files in rel.values() for f in files if f.get("upload_time_iso_8601"))
        first = times[0] if times else None
        return {"reachable": True, "exists": True, "first_release": first, "releases": len(rel)}
    t = data.get("time") or {}
    return {"reachable": True, "exists": True, "first_release": t.get("created"), "releases": len(data.get("versions") or {})}


def _new_deps(base: str) -> list[tuple[str, str, str]]:
    """(name, ecosystem, file) for dependencies added on this branch."""
    import analyze as an
    files = [p for s, p in changed(base) if Path(p).name in {"pyproject.toml", "package.json", "setup.cfg", "Pipfile"}
             or re.match(r"requirements.*\.txt$", Path(p).name)]
    out = []
    for f in files:
        new = {d["name"] for d in an.parse_dependencies([f])}
        oldtxt = _show(base, f)
        old = set()
        if oldtxt:
            tmp = Path(tempfile.mkdtemp()) / Path(f).name
            tmp.write_text(oldtxt)
            old = {d["name"] for d in an.parse_dependencies([tmp.as_posix()])}   # absolute (POSIX form, also on Windows): ROOT / abs == abs
            shutil.rmtree(tmp.parent, ignore_errors=True)
        eco = "npm" if f.endswith("package.json") else "pypi"
        out += [(n, eco, f) for n in sorted(new - old)]
    return out


def deps_check(names: list[str] | None = None, eco: str = "pypi", base: str | None = None, offline: bool = False,
               min_age_days: int = 30) -> dict:
    base = base or _base()
    items = [(n, eco, "-") for n in names] if names else _new_deps(base)
    rows = []
    for n, e, f in items:
        row = {"name": n, "ecosystem": e, "file": f, "findings": []}
        sq = typosquat(n, e)
        if sq:
            row["findings"].append({"severity": "block", "detail": f"one edit away from the popular package '{sq}' (typosquat/slopsquat?)"})
        if not offline and not os.environ.get("AIDLC_OFFLINE"):
            reg = _registry(n, e)
            row["registry"] = reg
            if not reg.get("reachable"):
                row["findings"].append({"severity": "warn", "detail": "registry unreachable: existence and age NOT verified"})
            elif not reg.get("exists"):
                row["findings"].append({"severity": "block", "detail": "package does not exist in the registry (hallucinated name?)"})
            elif reg.get("first_release"):
                from datetime import datetime, timezone
                try:
                    age = (datetime.now(timezone.utc) - datetime.fromisoformat(reg["first_release"].replace("Z", "+00:00"))).days
                    row["age_days"] = age
                    if age < min_age_days:
                        row["findings"].append({"severity": "block", "detail": f"first published {age} day(s) ago (< {min_age_days}): wait or get human review"})
                except ValueError:
                    pass
                if reg.get("releases", 0) <= 1:
                    row["findings"].append({"severity": "warn", "detail": "only one release ever published"})
        else:
            row["findings"].append({"severity": "warn", "detail": "offline: only typosquat distance checked"})
        rows.append(row)
    blocking = sum(1 for r in rows for x in r["findings"] if x["severity"] == "block")
    rec = {"ts": now(), "rows": rows, "blocking": blocking, "ok": not blocking}
    write_json(STATE / "deps-check.json", rec)
    return rec


# ================================================================================ 4. conventions lint
CONV = AIDLC / "policy" / "conventions.json"
CONV_TEMPLATE = {
    "_doc": "Repository conventions as data. Enforced by `./aidlc lint` (a verification gate). Edit to match your codebase; "
            "an agent never edits this file (harness-protected).",
    "layers": [
        {"name": "domain must not import infrastructure", "paths": ["src/domain/**"], "forbid_imports": ["src.infra", "src.api", "sqlalchemy", "requests"]},
    ],
    "banned": [
        {"pattern": r"\bprint\(", "paths": ["src/**/*.py"], "message": "use the logger, not print()", "severity": "warn"},
        {"pattern": r"console\.log\(", "paths": ["src/**/*.ts", "src/**/*.tsx", "src/**/*.js"], "message": "use the logger", "severity": "warn"},
        {"pattern": r"(?i)TODO(?!\(\w)", "paths": ["**/*"], "message": "TODOs need an owner: TODO(name)", "severity": "warn"},
        {"pattern": r"except\s*:\s*(pass)?\s*$", "paths": ["**/*.py"], "message": "bare except swallows errors", "severity": "block"},
    ],
    "max_lines": {"**/*.py": 800, "**/*.ts": 800, "**/*.tsx": 600},
    "naming": [{"paths": ["src/**/*.py"], "regex": r"^[a-z0-9_]+\.py$", "message": "python modules are snake_case"}],
    "headers": [],
}


def lint(changed_only: bool = True) -> dict:
    conv = read_json(CONV, None) or {}
    files = [p for s, p in changed()] if changed_only else project_files()
    files = [p for p in files if (ROOT / p).is_file() and not p.startswith(".aidlc/")]
    out = []
    for p in files:
        try:
            text = (ROOT / p).read_text(errors="replace")
        except OSError:
            continue
        lines = text.splitlines()
        for layer in conv.get("layers", []):
            if match_any(p, layer.get("paths", [])):
                for i, l in enumerate(lines, 1):
                    m = re.match(r"\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))|.*(?:require\(|from\s+)['\"]([@\w./-]+)['\"]", l)
                    mod = m and (m.group(1) or m.group(2) or m.group(3))
                    if mod and any(mod == f or mod.startswith(f + ".") or mod.startswith(f + "/") for f in layer.get("forbid_imports", [])):
                        out.append({"file": p, "line": i, "rule": layer["name"], "severity": "block", "detail": f"imports {mod}"})
        for b in conv.get("banned", []):
            if match_any(p, b.get("paths", ["**"])):
                rx = re.compile(b["pattern"])
                for i, l in enumerate(lines, 1):
                    if rx.search(l) and "aidlc:allow" not in l:
                        out.append({"file": p, "line": i, "rule": b["message"], "severity": b.get("severity", "warn"), "detail": l.strip()[:80]})
        for glob, mx in (conv.get("max_lines") or {}).items():
            if match_any(p, [glob]) and len(lines) > mx:
                out.append({"file": p, "line": 0, "rule": f"file longer than {mx} lines", "severity": "warn", "detail": f"{len(lines)} lines: split it"})
        for n in conv.get("naming", []):
            if match_any(p, n.get("paths", [])) and not re.match(n["regex"], Path(p).name):
                out.append({"file": p, "line": 0, "rule": n["message"], "severity": "block", "detail": Path(p).name})
        for h in conv.get("headers", []):
            if match_any(p, h.get("paths", [])) and not text.startswith(h["text"]):
                out.append({"file": p, "line": 1, "rule": "required header missing", "severity": "block", "detail": h["text"][:40]})
    blocking = [x for x in out if x["severity"] == "block"]
    return {"ts": now(), "configured": bool(conv), "findings": out, "blocking": len(blocking), "ok": not blocking}


# ================================================================================ 5. deterministic enforcement bootstrap
PRECOMMIT = {
    "python": ["  - repo: https://github.com/astral-sh/ruff-pre-commit\n    rev: v0.8.4\n    hooks:\n      - id: ruff\n        args: [--fix]\n      - id: ruff-format\n"],
    "node": ["  - repo: https://github.com/pre-commit/mirrors-prettier\n    rev: v3.1.0\n    hooks:\n      - id: prettier\n"],
    "go": ["  - repo: https://github.com/dnephin/pre-commit-golang\n    rev: v0.5.1\n    hooks:\n      - id: go-fmt\n      - id: go-vet\n"],
    "rust": ["  - repo: https://github.com/doublify/pre-commit-rust\n    rev: v1.0\n    hooks:\n      - id: fmt\n      - id: clippy\n"],
    "terraform": ["  - repo: https://github.com/antonbabenko/pre-commit-terraform\n    rev: v1.96.2\n    hooks:\n      - id: terraform_fmt\n      - id: terraform_validate\n"],
}
COMMON = ("  - repo: https://github.com/pre-commit/pre-commit-hooks\n    rev: v5.0.0\n    hooks:\n      - id: check-merge-conflict\n"
          "      - id: check-added-large-files\n      - id: detect-private-key\n      - id: end-of-file-fixer\n      - id: trailing-whitespace\n"
          "  - repo: https://github.com/gitleaks/gitleaks\n    rev: v8.21.2\n    hooks:\n      - id: gitleaks\n"
          "  - repo: local\n    hooks:\n      - id: aidlc-fast-gates\n        name: AI-DLC fast gates (secrets, test integrity, conventions)\n"
          "        entry: sh -c './aidlc scan secrets --changed && ./aidlc quality tests && ./aidlc lint'\n        language: system\n"
          "        pass_filenames: false\n")
CONFIGS = {
    "python": {"ruff.toml": "line-length = 120\n[lint]\nselect = [\"E\", \"F\", \"B\", \"I\", \"UP\", \"S\"]\nignore = [\"S101\"]\n"},
    "node": {".prettierrc.json": "{\n  \"printWidth\": 110\n}\n", "eslint.config.mjs":
             "import js from \"@eslint/js\";\nexport default [js.configs.recommended, {rules: {\"no-console\": \"warn\", \"eqeqeq\": \"error\"}}];\n"},
    "go": {".golangci.yml": "linters:\n  enable: [govet, errcheck, staticcheck, gosec]\n"},
}


def bootstrap(dry_run: bool = False) -> dict:
    import ecosystems
    ecos = {str(e["name"]).lower() for e in ecosystems.detect(project_files())}
    files = project_files()
    if any(f.endswith(".py") for f in files):
        ecos.add("python")
    if any(f.endswith(("package.json",)) for f in files):
        ecos.add("node")
    if any(f.endswith(".go") for f in files):
        ecos.add("go")
    if any(f.endswith(".rs") for f in files):
        ecos.add("rust")
    if any(f.endswith(".tf") for f in files):
        ecos.add("terraform")
    written, skipped = [], []
    pc = ROOT / ".pre-commit-config.yaml"
    body = "# Written by `./aidlc enforce bootstrap`: cheap deterministic checks before any agent or human review.\nrepos:\n" + COMMON + \
           "".join("".join(PRECOMMIT[e]) for e in sorted(ecos) if e in PRECOMMIT)
    plan = [(pc, body)] + [(ROOT / n, c) for e in sorted(ecos) for n, c in CONFIGS.get(e, {}).items()]
    if not CONV.exists():
        plan.append((CONV, json.dumps(CONV_TEMPLATE, indent=2) + "\n"))
    for p, c in plan:
        kit_template = p.name == ".pre-commit-config.yaml" and p.exists() and p.read_text().startswith("# Install: pip install pre-commit")
        if p.exists() and not kit_template:            # the kit's own starter file may be upgraded; the team's never is
            skipped.append(p.relative_to(ROOT).as_posix())
        else:
            if not dry_run:
                p.write_text(c)
            written.append(p.relative_to(ROOT).as_posix())
    return {"ecosystems": sorted(ecos), "written": written, "skipped_existing": skipped, "dry_run": dry_run}

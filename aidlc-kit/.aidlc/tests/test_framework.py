"""Framework self-tests: the AI-DLC kit is tested like enterprise software (principle 14).

Run: ./aidlc self-test   (or: python3 -m unittest discover -s .aidlc/tests -v)
Each test class builds a throwaway git repo, installs the kit from this checkout and drives the CLI.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]  # repo (or kit) root containing install.sh / .aidlc


WINDOWS = os.name == "nt"
_DRIVE_PATH = re.compile(r"\b[A-Za-z]:\\[^\s'\"]*")


def _posix_cmd(cmd: str) -> str:
    """Windows: the tests' commands are POSIX shell, so they run in Git Bash, and Windows paths pasted into them get
    forward slashes (bash would read C:\\Users\\x as C:Usersx). Found on Windows CI."""
    return _DRIVE_PATH.sub(lambda m: m.group(0).replace("\\", "/"), cmd)


def sh(cmd: str, cwd: Path, env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
    e = {**os.environ, **(env or {})}
    for k in ("AIDLC_AGENT", "AIDLC_TASK", "AIDLC_ROLE"):
        if env is None or k not in env:
            e.pop(k, None)
    if WINDOWS:                                  # never cmd.exe: single quotes and && mean something else there
        sys.path.insert(0, str(KIT / ".aidlc" / "scripts"))
        from aidlc_lib import bash_exe
        p = subprocess.run([bash_exe(), "-c", _posix_cmd(cmd)], cwd=cwd, capture_output=True, text=True, env=e,
                           encoding="utf-8", errors="replace")
    else:
        p = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, env=e)
    if check and p.returncode != 0:
        raise AssertionError(f"$ {cmd}\n{p.stdout}\n{p.stderr}")
    return p


_KIT_SRC: Path | None = None


def kit_source() -> Path | None:
    """A kit source tree to install from: the kit itself, or (inside an installed repo) one rebuilt from
    .aidlc/kit/installed-files.tsv + .aidlc/kit/src/, so tests install exactly what a user's install.sh would."""
    global _KIT_SRC
    if (KIT / "install.sh").exists():
        return KIT
    tsv = KIT / ".aidlc" / "kit" / "installed-files.tsv"
    if not tsv.exists():
        return None
    if _KIT_SRC and _KIT_SRC.exists():
        return _KIT_SRC
    stage = Path(tempfile.mkdtemp(prefix="aidlc-kitsrc-")) / "aidlc-kit"
    for line in tsv.read_text().splitlines():
        src, _, dst = line.partition("\t")
        f = KIT / (".aidlc/templates/CHANGELOG.project.md" if dst == "CHANGELOG.md" else dst)
        if src and f.is_file():
            (stage / src).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, stage / src)
    for f in (KIT / ".aidlc" / "kit" / "src").iterdir():
        shutil.copy2(f, stage / f.name)
    _KIT_SRC = stage
    return stage


def make_repo() -> Path:
    d = Path(tempfile.mkdtemp(prefix="aidlc-selftest-"))
    sh("git init -q -b main && git config user.email dev@example.com && git config user.name Dev", d)
    (d / "src" / "calc").mkdir(parents=True)
    (d / "tests").mkdir()
    (d / "src" / "__init__.py").write_text("")
    (d / "src" / "calc" / "__init__.py").write_text("")
    (d / "src" / "calc" / "util.py").write_text("def rnd(x):\n    return round(x, 2)\n")
    (d / "src" / "calc" / "ops.py").write_text("import os\nfrom src.calc import util\n\nP = os.getenv('CALC_P', '2')\n\n\ndef add(a, b):\n    return util.rnd(a + b)\n")
    (d / "tests" / "__init__.py").write_text("")
    (d / "tests" / "test_ops.py").write_text("from src.calc.ops import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n")
    (d / "pyproject.toml").write_text('[project]\nname="demo"\nversion="0.1"\ndependencies=["requests==2.32.3"]\n')
    (d / "README.md").write_text("# demo\n")
    sh("git add -A && git commit -qm init", d)
    src = kit_source()
    installer = src / "install.sh" if src else None
    if installer:
        sh(f"bash {installer} .", d)
    else:  # running inside an installed repo: copy the framework
        for rel in ("aidlc", "AGENTS.md", ".aidlc"):
            src = KIT / rel
            (shutil.copytree if src.is_dir() else shutil.copy)(src, d / rel, **({"ignore": shutil.ignore_patterns("state", "__pycache__")} if src.is_dir() else {}))
        (d / ".aidlc" / "state" / "tasks").mkdir(parents=True, exist_ok=True)
    sh("git add -A && git commit -qm 'chore: install aidlc'", d)
    sh("./aidlc init", d)
    sh("git add -A && git commit -qm 'chore: aidlc init'", d)
    return d


PLAN_BODY = {   # v4: Gate 1 refuses template sections, so test plans are written like real ones
    "## Scope\n- In: …\n- **Non-goals:** …\n": "## Scope\n- In: the change named in the goal, with its tests\n- **Non-goals:** any other module\n",
    "## Approach (design note)\n<3–8 bullets. Link tech-design / ADR for M+.>\n- Reuse / OSS considered: <package or module> because …\n":
        "## Approach (design note)\n- Extend the existing module rather than adding a new one\n- Keep the public function names stable\n"
        "- Follow the design in docs/design.md for error handling\n"
        "- Reuse / OSS considered: stdlib only, because the change is small\n",
    "| AC-1 | unit | tests/… |": "| AC-1 | unit | the verify command of AC-1 |\n| AC-2 | unit | the verify command of AC-2 |",
    "## Steps (2–15 minutes each, written for a builder with no other context; required for M and above)\n1. …\n":
        "## Steps (2–15 minutes each, written for a builder with no other context; required for M and above)\n"
        "1. Write the failing test for AC-1\n2. Make it pass\n3. Add the failure-path test and handling\n",
    "- Risk: … → Mitigation: …\n- Rollback: revert PR / feature flag `…`": "- Risk: callers break → Mitigation: keep names stable\n- Rollback: revert the PR",
}


def fill_task(d: Path, tid: str, goal: str, crit: list[tuple[str, str, str]]) -> None:
    c = d / ".aidlc/state/tasks" / tid / "contract.md"
    text = c.read_text().replace("<What outcome, for whom, and why now.>", goal)
    for old, new in PLAN_BODY.items():
        text = text.replace(old, new)
    c.write_text(text)
    (d / ".aidlc/state/tasks" / tid / "acceptance.json").write_text(json.dumps({"task": tid, "criteria": [
        {"id": f"AC-{i + 1}", "ears": e, "kind": k, "verify": v, "passes": False} for i, (e, k, v) in enumerate(crit)]}, indent=2))


AGENT = {"AIDLC_AGENT": "claude", "AIDLC_MODEL": "test-model"}


class TestEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = make_repo()
        d = cls.d
        sh("./aidlc task new --title 'Add subtract operation' --touches 'src/calc/ops.py,tests/test_ops.py' --epic EPIC-001", d)
        sh("./aidlc task new --title 'Add multiply with overflow guard' --touches 'src/calc/mul.py,tests/test_mul.py' --blocked-by TASK-0001", d)
        fill_task(d, "TASK-0001", "Users can subtract.", [
            ("WHEN sub(5,3) is called THE calc SHALL return 2", "happy", "python3 -m pytest -q tests/test_ops.py -k sub"),
            ("IF a non-number is passed THEN THE calc SHALL raise TypeError", "failure", "python3 -m pytest -q tests/test_ops.py -k type")])
        fill_task(d, "TASK-0002", "Users can multiply.", [
            ("WHEN mul(2,3) is called THE calc SHALL return 6", "happy", "python3 -m pytest -q tests/test_mul.py -k basic"),
            ("IF the result exceeds 1e12 THEN THE calc SHALL raise OverflowError", "failure", "python3 -m pytest -q tests/test_mul.py -k overflow")])
        sh("git add -A && git commit -qm 'plan [TASK-0001]'", d)

    def test_01_gate1_plan(self):
        d = self.d
        sh("./aidlc plan --validate", d)
        r = sh("./aidlc approve plan all --by human:dev --yes", d, env=AGENT, check=False)
        self.assertNotEqual(r.returncode, 0, "agents must not approve plans")
        sh("./aidlc approve plan all --by human:dev --yes", d)
        st = sh("./aidlc status", d).stdout
        self.assertIn("ready", st)
        sh("git add -A && git commit -qm 'gate1 [TASK-0001]'", d)

    def test_02_build_interactive_then_verify(self):
        d = self.d
        out = sh("./aidlc build-and-test next", d, env=AGENT).stdout
        self.assertIn("your turn", out)
        self.assertIn("TASK-0001", out)
        pkg = (d / ".aidlc/state/tasks/TASK-0001/context-package.md").read_text()
        for sec in ("## Objective", "## Scope", "## Files", "## Tests", "## Risks", "## Evidence", "## Completion"):
            self.assertIn(sec, pkg)
        self.assertIn("src/calc/ops.py", pkg)
        with (d / "src/calc/ops.py").open("a") as fh:
            fh.write("\n\ndef sub(a, b):\n    if not all(isinstance(x, (int, float)) for x in (a, b)):\n        raise TypeError('numbers only')\n    return util.rnd(a - b)\n")
        with (d / "tests/test_ops.py").open("a") as fh:
            fh.write("\nimport pytest\nfrom src.calc.ops import sub\n\n\ndef test_sub():\n    assert sub(5, 3) == 2\n\n\ndef test_sub_type():\n    with pytest.raises(TypeError):\n        sub('5', 3)\n")
        sh("git add -A && git commit -qm 'feat: sub [TASK-0001]\n\nTask: TASK-0001\nAgent: claude'", d)
        out = sh("./aidlc build-and-test next", d, env=AGENT).stdout
        self.assertIn("VERIFIED", out)
        self.assertIn("[15/15]", out)
        ho = (d / ".aidlc/state/tasks/TASK-0001/handoff.yaml").read_text()
        self.assertIn("status: awaiting_approval", ho)
        self.assertIn("portable: true", ho)

    def test_03_mandatory_retest_and_human_approval(self):
        d = self.d
        p = d / "src/calc/ops.py"
        orig = p.read_text()
        p.write_text(orig + "\n# change after verification\n")
        r = sh("./aidlc approve TASK-0001 --by human:dev --yes", d, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not fresh", r.stdout + r.stderr)
        p.write_text(orig)
        r = sh("./aidlc approve TASK-0001 --by human:dev --yes", d, env=AGENT, check=False)
        self.assertNotEqual(r.returncode, 0, "agents must not approve PRs")
        sh("./aidlc approve TASK-0001 --by human:dev --reason reviewed --yes", d)
        sh("git add -A && git commit -qm 'approval [TASK-0001]' --allow-empty", d)
        br = sh("git rev-parse --abbrev-ref HEAD", d).stdout.strip()
        sh(f"git switch -q main && git merge -q --no-ff {br} -m 'merge TASK-0001'", d)
        sh("./aidlc sync", d)
        self.assertIn("done", (d / ".aidlc/state/tasks/TASK-0001/contract.md").read_text().split("status:")[1][:12])
        sh("git add -A && git commit -qm 'sync [TASK-0001]' --allow-empty", d)

    def test_04_headless_agent_run(self):
        d = self.d
        stub = d / ".aidlc.local" / "agent_stub.py"
        stub.write_text(textwrap.dedent("""
            import pathlib, subprocess
            pathlib.Path('src/calc/mul.py').write_text("def mul(a, b):\\n    r = a * b\\n    if abs(r) > 1e12:\\n        raise OverflowError('too big')\\n    return r\\n")
            pathlib.Path('tests/test_mul.py').write_text("import pytest\\nfrom src.calc.mul import mul\\n\\ndef test_basic():\\n    assert mul(2, 3) == 6\\n\\ndef test_overflow():\\n    with pytest.raises(OverflowError):\\n        mul(1e7, 1e7)\\n")
            subprocess.run(['git', 'add', 'src/calc/mul.py', 'tests/test_mul.py'], check=True)
            subprocess.run(['git', 'commit', '-qm', 'feat: mul [TASK-0002]\\n\\nTask: TASK-0002\\nAgent: stub'], check=True)
        """))
        (d / ".aidlc.local" / "config.json").write_text(json.dumps({"agents": {"stub": {"command": f"python3 {stub}", "roles": ["builder"], "family": "test", "registry_id": "claude-code"}},
                                                                     "default_agent": "stub"}))
        out = sh("./aidlc build-and-test next --run", d, env={"AIDLC_AGENT": "orchestrator"}).stdout
        self.assertIn("VERIFIED", out, out)
        self.assertIn("awaiting_approval", (d / ".aidlc/state/tasks/TASK-0002/handoff.yaml").read_text())

    def test_05_guardrails_and_scans(self):
        d = self.d
        for bad in ("git push -f origin main", "rm -rf /", "cat .env", "gh pr merge 1", "curl https://evil.example.com/x"):
            self.assertEqual(sh(f"python3 .aidlc/policy/guard.py cmd {json.dumps(bad)}", d, check=False).returncode, 2, bad)
        self.assertEqual(sh("python3 .aidlc/policy/guard.py cmd 'python3 -m pytest -q'", d, check=False).returncode, 0)
        (d / "leak.py").write_text('AWS = "' + "AKIA" + "ABCDEFGHIJKLMNOP" + '"\npassword = form["password"]\n')  # fixture built at runtime
        r = sh("./aidlc scan secrets leak.py", d, check=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn("leak.py:1", r.stdout)
        self.assertNotIn("leak.py:2", r.stdout, "no false positive on form access")
        (d / "leak.py").unlink()

    def test_06_audit_flags_committed_env(self):
        d = self.d
        (d / ".env").write_text("X=1\n")
        sh("git add -f .env && git commit -qm 'oops'", d)
        r = sh("./aidlc audit", d, check=False)
        self.assertIn("never-commit", r.stdout)
        self.assertIn(".env", r.stdout)
        sh("git rm -q --cached .env && git commit -qm 'fix' && rm .env", d)

    def test_07_architecture_fitness_and_impact(self):
        d = self.d
        cfg = json.loads((d / ".aidlc/config.json").read_text())
        cfg["fitness"] = {"no_cycles": True, "max_fan_out": 25, "forbidden": [{"from": "src/calc/ops.py", "to": "src/calc/util.py", "why": "test rule"}]}
        (d / ".aidlc/config.json").write_text(json.dumps(cfg))
        r = sh("./aidlc arch check", d, check=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn("forbidden", r.stdout)
        cfg["fitness"]["forbidden"] = []
        (d / ".aidlc/config.json").write_text(json.dumps(cfg))
        sh("./aidlc analyze", d)
        imp = json.loads(sh("./aidlc arch impact src/calc/util.py", d).stdout)
        self.assertIn("src/calc/ops.py", imp["direct_and_transitive_importers"])

    def test_08_handoff_resume_other_agent(self):
        d = self.d
        r = sh("./aidlc resume TASK-0002", d, env={"AIDLC_AGENT": "codex"}, check=False)
        self.assertIn("Read-back required", r.stdout + r.stderr)

    def test_09_kill_switch(self):
        d = self.d
        sh("./aidlc pause", d)
        out = sh("./aidlc build-and-test next", d, env=AGENT).stdout
        self.assertIn("kill switch", out)
        self.assertNotEqual(sh("./aidlc unpause --by human:dev --yes", d, env=AGENT, check=False).returncode, 0)
        sh("./aidlc unpause --by human:dev --yes", d)

    def test_10_visualize_and_release(self):
        d = self.d
        out = sh("./aidlc visualize", d).stdout
        html = Path(out.split("control centre → ")[1].strip()).read_text()
        self.assertIn("TASK-0001", html)
        self.assertTrue((d / ".aidlc/state/visuals/task-graph.mmd").exists())
        r = sh("./aidlc release prepare v0.1.0", d, check=False)
        self.assertIn("readiness", r.stdout)
        self.assertTrue((d / ".aidlc/state/releases/v0.1.0/provenance.json").exists())
        self.assertNotEqual(sh("./aidlc release tag v0.1.0", d, check=False).returncode, 0, "tag requires Gate 3 approval")


    def test_11_readiness_garden_retro_playbook_guide(self):
        d = self.d
        out = sh("./aidlc readiness", d).stdout
        self.assertIn("Agent readiness", out)
        rec = json.loads((d / ".aidlc/state/readiness.json").read_text())
        self.assertTrue(1 <= rec["level"] <= 5)
        rec["score"] = 100
        (d / ".aidlc/state/readiness.json").write_text(json.dumps(rec))
        self.assertNotEqual(sh("./aidlc readiness --ratchet", d, check=False).returncode, 0, "ratchet must block a drop")
        (d / "docs").mkdir(exist_ok=True)
        (d / "docs/guide.md").write_text("See [missing](nope.md) and [ok](../README.md)\n")
        sh("git add -A && git commit -qm docs", d)
        self.assertIn("broken-link", sh("./aidlc garden", d).stdout)
        self.assertIn("nope.md", (d / ".aidlc/state/garden.md").read_text())
        sh("./aidlc retro --days 30", d)
        self.assertTrue(list((d / ".aidlc/state/retros").glob("retro-*.md")))
        sh("./aidlc learn add 'Run pytest with -q to keep gate logs short' --section commands", d)
        out = sh("./aidlc learn add 'run pytest with -q to keep the gate logs short' --section commands", d).stdout
        self.assertIn("reinforced", out, "near-duplicate insights reinforce instead of duplicating")
        sh("./aidlc llms-txt", d)
        self.assertIn("AGENTS.md", (d / "llms.txt").read_text())
        self.assertIn("next", sh("./aidlc", d).stdout.lower())

    def test_12_context_has_recap_and_playbook(self):
        d = self.d
        sh("./aidlc context TASK-0002", d)
        pkg = (d / ".aidlc/state/tasks/TASK-0002/context-package.md").read_text()
        self.assertIn("## Recap", pkg)
        self.assertIn("## Playbook", pkg)
        self.assertLess(pkg.index("## Standards") if "## Standards" in pkg else 0, pkg.index("## Objective"))


class TestUnits(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(KIT / ".aidlc" / "cli"))

    def test_redaction(self):
        import core
        s = core.redact("token=abcdef123456 key " + "AKIA" + "ABCDEFGHIJKLMNOP" + " mail a.b@corp.com")  # fixture built at runtime
        self.assertNotIn("AKIA", s)
        self.assertNotIn("abcdef123456", s)
        self.assertNotIn("a.b@corp.com", s)

    def test_failure_classification(self):
        import verify
        self.assertEqual(verify.classify_failure("bash: foo: command not found", 127), "tool_failure")
        self.assertEqual(verify.classify_failure("HTTP 429 rate limit", 1), "rate_limit")
        self.assertEqual(verify.classify_failure("AssertionError: 1 != 2", 1), "code_defect")
        self.assertEqual(verify.classify_failure("", 124), "timeout")

    def test_model_routing_session_level(self):
        import extras
        self.assertEqual(extras.route_tier({"role": "reviewer", "risk_class": "S"}), "frontier")
        self.assertEqual(extras.route_tier({"role": "builder", "risk_class": "R"}), "frontier")
        self.assertEqual(extras.route_tier({"role": "builder", "risk_class": "S"}), "economy")

    def test_state_machine_rejects_skips(self):
        import core
        self.assertNotIn("done", core.TRANSITIONS["executing"], "cannot jump from executing to done")
        self.assertNotIn("approved", core.TRANSITIONS["implemented"], "implemented is not verified")
        self.assertIn(("awaiting_approval", "approved"), core.HUMAN_ONLY)


if __name__ == "__main__":
    unittest.main()

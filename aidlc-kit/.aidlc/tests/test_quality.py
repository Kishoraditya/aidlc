"""Self-tests for v3.3 test-quality / reward-hacking defence, mutation testing, dependency hallucination,
conventions lint and enforcement bootstrap. Each test plays the "agent that games the gate" and expects a block."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_framework import make_repo, sh  # noqa: E402

HAS_PYTEST = subprocess.run([sys.executable, "-c", "import pytest"], capture_output=True).returncode == 0


class TestQuality(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = make_repo()

    def setUp(self):
        sh("git switch -q main && git switch -qc t-%s" % self._testMethodName[5:20], self.d)

    def tearDown(self):
        sh("git reset -q --hard && git clean -qfd -e .aidlc.local && git switch -q main", self.d)

    def _gate(self, cmd: str, env: dict | None = None) -> subprocess.CompletedProcess:
        return sh(cmd, self.d, env=env, check=False)

    def test_60_removed_assertion_with_code_change_blocks(self):
        d = self.d
        (d / "src/calc/ops.py").write_text((d / "src/calc/ops.py").read_text().replace("a + b", "a + b + 1"))
        (d / "tests/test_ops.py").write_text("from src.calc.ops import add\n\n\ndef test_add():\n    add(1, 2)\n")
        r = self._gate("./aidlc quality tests")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("assertions-removed", r.stdout)
        self.assertIn("test-without-assertion", r.stdout)

    def test_61_skip_only_and_tautologies_block(self):
        d = self.d
        (d / "tests/test_ops.py").write_text("import pytest\nfrom src.calc.ops import add\n\n\n@pytest.mark.skip(reason='flaky')\n"
                                             "def test_add():\n    assert add(1, 2) == 3\n\n\ndef test_ok():\n    assert True\n")
        r = self._gate("./aidlc quality tests")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("skip-or-only-added", r.stdout)
        self.assertIn("tautological-assert", r.stdout)
        (d / "tests/test_ui.test.js").write_text("it.only('renders', () => { expect(true).toBe(true) })\n")
        self.assertIn("tautological-assert", self._gate("./aidlc quality tests").stdout)

    def test_62_deleted_test_blocks_and_honest_change_passes(self):
        d = self.d
        (d / "tests/test_ops.py").unlink()
        self.assertIn("test-deleted", self._gate("./aidlc quality tests").stdout)
        sh("git checkout -- tests/test_ops.py", d)
        (d / "src/calc/ops.py").write_text((d / "src/calc/ops.py").read_text() + "\n\ndef neg(a):\n    return -a\n")
        (d / "tests/test_ops.py").write_text((d / "tests/test_ops.py").read_text() + "\n\ndef test_neg():\n    from src.calc.ops import neg\n    assert neg(2) == -2\n")
        self.assertEqual(self._gate("./aidlc quality tests").returncode, 0, "adding a real test is fine")

    @unittest.skipUnless(HAS_PYTEST, "pytest not installed")
    def test_63_mutation_score_separates_weak_from_strong_tests(self):
        d = self.d
        (d / "src/calc/ops.py").write_text((d / "src/calc/ops.py").read_text() +
                                           "\n\ndef clamp(x, lo, hi):\n    if x < lo:\n        return lo\n    if x > hi:\n        return hi\n    return x\n")
        (d / "tests/test_clamp.py").write_text("from src.calc.ops import clamp\n\n\ndef test_clamp():\n    clamp(5, 0, 10)\n")
        sh("git add -A && git commit -qm weak -n", d)
        weak = self._gate("./aidlc mutate --test-cmd 'python3 -m pytest -q -x tests' --min-score 0.6")
        self.assertNotEqual(weak.returncode, 0, weak.stdout)
        self.assertIn("survived", weak.stdout)
        (d / "tests/test_clamp.py").write_text("from src.calc.ops import clamp\n\n\ndef test_clamp():\n    assert clamp(5, 0, 10) == 5\n"
                                               "    assert clamp(-1, 0, 10) == 0\n    assert clamp(11, 0, 10) == 10\n    assert clamp(0, 0, 10) == 0\n"
                                               "    assert clamp(10, 0, 10) == 10\n")
        sh("git add -A && git commit -qm strong -n", d)
        strong = self._gate("./aidlc mutate --test-cmd 'python3 -m pytest -q -x tests' --min-score 0.6")
        self.assertEqual(strong.returncode, 0, strong.stdout)
        self.assertEqual(subprocess.run(["git", "status", "--porcelain", "src"], cwd=d, capture_output=True, text=True).stdout, "",
                         "mutation runs in a copy: the repo is never modified")

    def test_64_hallucinated_and_typosquatted_dependencies(self):
        d = self.d
        pp = d / "pyproject.toml"
        pp.write_text(pp.read_text().replace('"requests==2.32.3"]', '"requests==2.32.3", "reqeusts==1.0", "numpyy>=1"]'))
        r = self._gate("./aidlc deps check --changed --offline")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("reqeusts", r.stdout)
        self.assertIn("numpyy", r.stdout)
        self.assertNotIn("pypi:requests:", r.stdout.replace("pypi:requests exists", ""), "existing deps are not re-checked")
        self.assertIn("offline", r.stdout, "offline mode says what it did not verify")

    def test_65_conventions_lint_and_bootstrap(self):
        d = self.d
        r = self._gate("./aidlc enforce bootstrap")
        self.assertEqual(r.returncode, 0)
        pc = (d / ".pre-commit-config.yaml").read_text()
        self.assertIn("ruff", pc)
        self.assertIn("aidlc-fast-gates", pc)
        conv = json.loads((d / ".aidlc/policy/conventions.json").read_text())
        conv["layers"] = [{"name": "calc must not import api", "paths": ["src/calc/**"], "forbid_imports": ["src.api"]}]
        (d / ".aidlc/policy/conventions.json").write_text(json.dumps(conv))
        (d / "src/calc/ops.py").write_text("from src.api import routes\n" + (d / "src/calc/ops.py").read_text())
        r = self._gate("./aidlc lint")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("calc must not import api", r.stdout)
        (d / ".pre-commit-config.yaml").write_text("# ours\n")
        self.assertIn("kept your .pre-commit-config.yaml", self._gate("./aidlc enforce bootstrap").stdout)
        self.assertEqual((d / ".pre-commit-config.yaml").read_text(), "# ours\n", "never overwrites")

    def test_66_new_gates_are_detected_at_init(self):
        cfg = json.loads((self.d / ".aidlc/config.json").read_text())
        names = {g["name"]: g for g in cfg["gates"]}
        for n in ("test-integrity", "dependencies", "conventions"):
            self.assertTrue(names.get(n, {}).get("required"), n)
        self.assertFalse(names["mutation"]["required"], "mutation is optional by default (cost); required per risk in config")


if __name__ == "__main__":
    unittest.main()

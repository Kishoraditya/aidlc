"""Self-tests for v3.3 platform, lifecycle and scale: cloud agent environments, upgrade/rollback/migrate/eject/repair,
symbol-level impact (incremental), monorepo workspaces, cross-repo impact, OTLP export, repo-type adapters and the
SWE-bench-style A/B experiment runner (mechanics only, with a deterministic fake agent)."""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_collab import Server, set_cfg  # noqa: E402
from test_framework import KIT, make_repo, sh  # noqa: E402
from test_integrity import py  # noqa: E402


class TestScale(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = make_repo()

    # ---------------------------------------------------------------- cloud / remote agents
    def test_80_cloud_agent_environments(self):
        d = self.d
        if not (d / ".github/workflows/copilot-setup-steps.yml").exists():
            self.skipTest("kit copy without cloud files")
        self.assertEqual(sh("./aidlc cloud check", d, check=False).returncode, 0, sh("./aidlc cloud check", d, check=False).stdout)
        ss = d / ".github/workflows/copilot-setup-steps.yml"
        o = ss.read_text()
        ss.write_text(o.replace("  copilot-setup-steps:\n", "  setup:\n"))
        self.assertIn("must be named", sh("./aidlc cloud check", d, check=False).stdout)
        ss.write_text(o)
        ag = d / ".github/workflows/aidlc-agent.yml"
        o2 = ag.read_text()
        ag.write_text(o2.replace("  workflow_dispatch:", "  pull_request_target:\n  workflow_dispatch:", 1))
        r = sh("./aidlc cloud check", d, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("pull_request_target", r.stdout)
        ag.write_text(o2)
        out = sh("./aidlc cloud detect", d, env={"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted", "CLAUDE_CODE_REMOTE": ""}).stdout
        self.assertIn('"ephemeral_vm": true', out)

    # ---------------------------------------------------------------- lifecycle
    def _kit_copy(self, version: str) -> Path:
        tmp = Path(tempfile.mkdtemp(prefix="aidlc-newkit-"))
        kit = tmp / "kit"
        shutil.copytree(KIT, kit, ignore=shutil.ignore_patterns(".git", "state", "__pycache__", ".aidlc.local", "KIT_MANIFEST.json"))
        (kit / ".aidlc/VERSION").write_text(version + "\n")
        (kit / ".aidlc/cli/NEW_MODULE.py").write_text("# added in the new version\n")
        return kit

    def test_81_upgrade_dry_run_snapshot_rollback(self):
        if not (KIT / "install.sh").exists():
            self.skipTest("installed copy")
        d = self.d
        old_v = (d / ".aidlc/VERSION").read_text().strip()
        kit = self._kit_copy("9.0.0")
        sh(f"{sys.executable} {kit}/.aidlc/cli/aidlc.py kit manifest {kit}", d)
        r = sh(f"./aidlc upgrade --from {kit} --dry-run", d)
        self.assertIn("dry run", r.stdout)
        self.assertIn(".aidlc/cli/NEW_MODULE.py", r.stdout)
        self.assertFalse((d / ".aidlc/cli/NEW_MODULE.py").exists(), "dry run changes nothing")
        r = sh(f"./aidlc upgrade --from {kit}", d)
        self.assertIn("Snapshot", r.stdout)
        self.assertEqual((d / ".aidlc/VERSION").read_text().strip(), "9.0.0")
        self.assertTrue((d / ".aidlc/cli/NEW_MODULE.py").exists())
        r = sh("./aidlc upgrade --rollback", d)
        self.assertIn(f"rolled back to {old_v}", r.stdout)
        self.assertEqual((d / ".aidlc/VERSION").read_text().strip(), old_v)
        self.assertFalse((d / ".aidlc/cli/NEW_MODULE.py").exists(), "files added by the upgrade are removed on rollback")
        # tampered source is refused before anything is touched
        (kit / ".aidlc/cli/core.py").write_text((kit / ".aidlc/cli/core.py").read_text() + "\n# tampered\n")
        r = sh(f"./aidlc upgrade --from {kit}", d, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("verify", r.stdout)
        shutil.rmtree(kit.parent, ignore_errors=True)

    def test_82_schema_migration_chains_legacy_journals(self):
        d = self.d
        sh("./aidlc task new --title 'Legacy' --touches 'docs/l.md'", d)
        tid = sorted(p.name for p in (d / ".aidlc/state/tasks").iterdir())[-1]
        st = d / f".aidlc/state/tasks/{tid}/state.jsonl"
        legacy = [{"ts": "2025-01-01T00:00:00Z", "from": None, "to": "draft", "by": "human:old"}]
        st.write_text("\n".join(json.dumps(x) for x in legacy) + "\n")
        (d / ".aidlc/state/schema.json").write_text(json.dumps({"schema_version": 2}))
        r = sh("./aidlc migrate", d)
        self.assertIn("2 → 3", r.stdout)
        rec = json.loads(st.read_text().splitlines()[0])
        self.assertIn("chk", rec)
        self.assertTrue((st.with_suffix(".jsonl.pre-v3.3")).exists(), "original kept")
        self.assertEqual(json.loads(py(d, f"import statelock, core, json; print(json.dumps(statelock.verify_journal(core.task_dir('{tid}') / 'state.jsonl')))").stdout)["state"], "ok")
        self.assertIn("already 3", sh("./aidlc migrate", d).stdout, "idempotent")

    def test_83_doctor_repair_and_eject(self):
        d = Path(tempfile.mkdtemp(prefix="aidlc-eject-"))
        shutil.copytree(self.d, d / "r", symlinks=True)
        d = d / "r"
        if os.name == "posix":
            (d / "aidlc").chmod(0o644)
            fix = "chmod +x aidlc"
        else:                                    # Windows: no exec bit on disk; it lives in git's index (core.filemode=false)
            sh("git update-index --chmod=-x aidlc", d)
            fix = "git update-index --chmod=+x aidlc"
        r = sh("python3 .aidlc/cli/aidlc.py doctor --repair", d)
        self.assertIn(fix, r.stdout)
        sh("python3 .aidlc/cli/aidlc.py doctor --repair --yes", d)
        self.assertTrue(os.access(d / "aidlc", os.X_OK))
        self.assertTrue(sh("git ls-files -s aidlc", d).stdout.startswith("100755"), "executable in git's index too")
        r = sh("./aidlc eject", d)
        self.assertIn("would remove .aidlc/cli", r.stdout)
        self.assertTrue((d / ".aidlc/cli").exists(), "dry run by default")
        sh("./aidlc eject --yes", d)
        self.assertFalse((d / ".aidlc/cli").exists())
        self.assertFalse((d / "aidlc").exists())
        self.assertTrue((d / ".aidlc/state/tasks").exists(), "task history kept")
        self.assertTrue((d / ".aidlc/EJECTED.md").exists())
        st = d / ".claude/settings.json"
        if st.exists():
            self.assertNotIn(".aidlc/policy/guard.py", st.read_text(), "guard hooks unwired so the tool keeps working")
        shutil.rmtree(d.parent, ignore_errors=True)

    # ---------------------------------------------------------------- symbols
    def test_84_symbol_level_impact_incremental(self):
        d = self.d
        sh("git switch -qc sym", d)
        (d / "src/calc/chain.py").write_text("from src.calc.ops import add\n\n\ndef c(x):\n    return add(x, 1)\n\n\ndef b(x):\n    return c(x) * 2\n\n\n"
                                             "def a(x):\n    return b(x) + 1\n\n\ndef unrelated():\n    return 0\n")
        (d / "tests/test_chain.py").write_text("from src.calc.chain import a\n\n\ndef test_a():\n    assert a(1) == 7\n")
        sh("git add -A && git commit -qm chain -n", d)
        sh("git switch -q main && git merge -q sym && git switch -q sym", d)
        p = d / "src/calc/chain.py"
        p.write_text(p.read_text().replace("return add(x, 1)", "return add(x, 2)"))
        r = json.loads(py(d, "import symbols, json; print(json.dumps(symbols.impact()))").stdout)
        self.assertEqual(r["changed"], ["src/calc/chain.py::c"])
        self.assertIn("src/calc/chain.py::b", r["callers"])
        self.assertIn("src/calc/chain.py::a", r["callers"])
        self.assertNotIn("src/calc/chain.py::unrelated", r["callers"])
        self.assertIn("tests/test_chain.py", r["tests"])
        r2 = json.loads(py(d, "import symbols, json; print(json.dumps(symbols.build()['stats']))").stdout)
        self.assertGreaterEqual(r2["reused"], r2["files"] - 1, "unchanged files are not re-parsed")
        imp = json.loads(py(d, "import impact, json; print(json.dumps(impact.assess(files=['src/calc/chain.py'], write=False)))").stdout)
        self.assertIn("src/calc/chain.py::a", imp["dimensions"]["symbol_callers"])
        sh("git checkout -q -- . && git switch -q main", d)

    # ---------------------------------------------------------------- workspaces + cross-repo
    def test_85_monorepo_affected_packages_and_xrepo(self):
        d = Path(tempfile.mkdtemp(prefix="aidlc-mono-")) / "r"
        shutil.copytree(self.d, d, symlinks=True)
        (d / "pnpm-workspace.yaml").write_text("packages:\n  - 'packages/*'\n")
        for name, deps in (("core", {}), ("web", {"@acme/core": "workspace:*"}), ("docs", {})):
            (d / f"packages/{name}").mkdir(parents=True)
            (d / f"packages/{name}/package.json").write_text(json.dumps({"name": f"@acme/{name}", "dependencies": deps, "scripts": {"test": "true"}}))
            (d / f"packages/{name}/index.js").write_text("module.exports = 1\n")
        sh("git add -A && git commit -qm mono -n && git switch -qc ch", d)
        (d / "packages/core/index.js").write_text("module.exports = 2\n")
        a = json.loads(py(d, "import workspace, json; print(json.dumps(workspace.affected()))").stdout)
        self.assertEqual(a["direct"], ["packages/core"])
        self.assertEqual(a["dependents"], ["packages/web"])
        self.assertNotIn("packages/docs", a["all"])
        # cross-repo: this repo provides the users API; a sibling consumes it
        sib = d.parent / "billing"
        sib.mkdir()
        (d / ".aidlc/workspace.json").write_text(json.dumps({"repos": [
            {"name": "this", "self": True, "provides": [{"id": "api:users", "files": ["openapi.yaml", "packages/core/**"]}]},
            {"name": "billing", "path": "../billing", "consumes": ["api:users"], "owners": ["@billing-team"], "contract_test": "true"},
            {"name": "mobile", "url": "https://github.com/acme/mobile", "consumes": ["api:users"]}]}))
        x = json.loads(py(d, "import workspace, json; print(json.dumps(workspace.xrepo_impact()))").stdout)
        self.assertEqual(x["changed_interfaces"], ["api:users"])
        self.assertEqual({h["repo"] for h in x["impacted_repos"]}, {"billing", "mobile"})
        r = sh("./aidlc xrepo test", d, check=False)
        self.assertIn("billing: pass", r.stdout)
        self.assertIn("mobile: manual", r.stdout)
        shutil.rmtree(d.parent, ignore_errors=True)

    # ---------------------------------------------------------------- OTel
    def test_86_otlp_export_incremental(self):
        d = self.d
        s = Server([(200, {}, "{}")] * 10)
        set_cfg(d, otel={"endpoint": s.url + "/v1/traces"})
        py(d, "import core; core.event('gate', 'fail', '', 'unit', duration_ms=1200)")
        r = sh("./aidlc otel export", d)
        self.assertIn("sent", r.stdout)
        body = json.loads(s.hits[-1]["body"])
        spans = body["resourceSpans"][0]["scopeSpans"][0]["spans"]
        self.assertTrue(any(sp["name"] == "gate:unit" and sp["status"]["code"] == 2 for sp in spans))
        self.assertEqual(len(spans[0]["traceId"]), 32)
        n = len(s.hits)
        self.assertIn("0 event(s)", sh("./aidlc otel export", d).stdout, "cursor: nothing re-sent")
        self.assertEqual(len(s.hits), n)
        set_cfg(d, otel={})
        s.close()

    # ---------------------------------------------------------------- adapters
    def test_87_repo_type_adapters_detected(self):
        d = Path(tempfile.mkdtemp(prefix="aidlc-types-")) / "r"
        shutil.copytree(self.d, d, symlinks=True)
        (d / "analysis.ipynb").write_text(json.dumps({"cells": [], "metadata": {}, "nbformat": 4, "nbformat_minor": 5}))
        (d / "dvc.yaml").write_text("stages: {}\n")
        (d / "mkdocs.yml").write_text("site_name: x\n")
        sh("git add -A && git commit -qm types -n", d)
        names = json.loads(py(d, "import ecosystems, json; print(json.dumps([e['name'] for e in ecosystems.detect()]))").stdout)
        for n in ("notebooks", "dvc-ml", "python"):
            self.assertIn(n, names)
        self.assertNotIn("docs-only", names, "a code repo with docs is not a docs-only repo (found on click/requests/fastapi)")
        got = json.loads(py(self.d, "import ecosystems, json; print(json.dumps([e['name'] for e in ecosystems.detect(['mkdocs.yml', 'docs/index.md', 'infra.tf'])]))").stdout)
        self.assertIn("docs-only", got)
        self.assertIn("iac-only", got)
        shutil.rmtree(d.parent, ignore_errors=True)

    # ---------------------------------------------------------------- A/B experiment (mechanics)
    def test_88_experiment_ab_mechanics(self):
        if not (KIT / "install.sh").exists():
            self.skipTest("installed copy")
        base = Path(tempfile.mkdtemp(prefix="aidlc-exp-src-"))
        repo = base / "proj"
        (repo / "src").mkdir(parents=True)
        (repo / "tests").mkdir()
        (repo / "src/__init__.py").write_text("")
        (repo / "tests/__init__.py").write_text("")
        (repo / "src/m.py").write_text("def double(x):\n    return x + x\n\n\ndef half(x):\n    return x * 2\n")
        (repo / "tests/test_m.py").write_text("from src.m import double, half\n\n\ndef test_double():\n    assert double(3) == 6\n\n\ndef test_half():\n    assert half(4) == 2\n")
        sh("git init -q -b main && git config user.email a@b.c && git config user.name a && git add -A && git commit -qm init", repo)
        # fake agent: fixes the bug only when it finds AGENTS.md (stands in for "follows repo guidance") — mechanics, not an effect size
        # (inline, not a file: the ns sandbox gives the agent a private /tmp, so a script under the host /tmp is invisible)
        code = ("import pathlib,subprocess,sys;sys.stdin.read();p=pathlib.Path('src/m.py');"
                "pathlib.Path('AGENTS.md').exists() and (p.write_text(p.read_text().replace('return x * 2','return x / 2')),"
                "subprocess.run('git add -A && git commit -qm fix-half -n',shell=True))")
        agent_cmd = "python3 -c " + __import__("shlex").quote(code)
        inst = base / "inst.jsonl"
        inst.write_text(json.dumps({"instance_id": "demo-1", "repo": str(repo), "base_commit": "", "problem_statement": "half() returns double the value\nhalf(4) should be 2",
                                    "test_cmd": "python3 -m pytest -q", "FAIL_TO_PASS": ["tests/test_m.py::test_half"], "PASS_TO_PASS": ["tests/test_m.py::test_double"]}) + "\n")
        r = sh(f"./aidlc experiment run --agent-cmd {__import__('shlex').quote(agent_cmd)} --instances {inst} --timeout 120 --kit {KIT} --keep", self.d, check=False)
        self.assertIn("control    0/1", r.stdout, r.stdout + r.stderr)
        self.assertIn("treatment  1/1", r.stdout, r.stdout + r.stderr)
        self.assertIn("insufficient data", r.stdout, "small samples never declare a winner")
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

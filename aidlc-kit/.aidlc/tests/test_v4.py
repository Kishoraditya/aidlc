"""v4: bug fixes found in the review and on a copy of the pilot, plus the harness features (plan depth, evaluator, task
boundary, MCP server, fast add-on, card, harness, outcomes). Each test drives the real CLI in a throwaway repo."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_framework import KIT, fill_task, make_repo, sh  # noqa: E402

CLI = KIT / ".aidlc" / "cli"
SCRIPTS = KIT / ".aidlc" / "scripts"


def py(d: Path, code: str, env: dict | None = None) -> subprocess.CompletedProcess:
    pre = "import sys; sys.path.insert(0, '.aidlc/cli'); sys.path.insert(0, '.aidlc/scripts')\n"
    return subprocess.run([sys.executable, "-c", pre + code], cwd=d, capture_output=True, text=True, env={**os.environ, **(env or {})})


def set_cfg(d: Path, **kw) -> None:
    p = d / ".aidlc/config.json"
    cfg = json.loads(p.read_text()) if p.exists() else {}
    cfg.update(kw)
    p.write_text(json.dumps(cfg, indent=2))


def good_task(d: Path, title: str, touches: str, verify_ok: str = "test -f src/calc/ops.py", risk: str = "S") -> str:
    sh(f"./aidlc task new --title '{title}' --touches '{touches}' --risk {risk}", d)
    tid = sorted(p.name for p in (d / ".aidlc/state/tasks").iterdir() if p.name.startswith("TASK-"))[-1]
    fill_task(d, tid, f"{title} for the team.", [(f"WHEN it runs THE calc SHALL work ({tid})", "happy", verify_ok),
                                                (f"IF input is bad THEN THE calc SHALL refuse it ({tid})", "failure", "grep -q def src/calc/ops.py")])
    return tid


class TestBugFixes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = make_repo()

    def test_b01_root_is_the_kit_folder_not_the_cwd(self):
        """B1: the CLI works from any folder and from a kit installed below the git top level."""
        d = self.d
        p = subprocess.run([sys.executable, str(d / ".aidlc/cli/aidlc.py"), "status"], cwd=tempfile.gettempdir(),
                           capture_output=True, text=True, env={**os.environ})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("AI-DLC", p.stdout)
        mono = Path(tempfile.mkdtemp(prefix="aidlc-mono-"))
        sh("git init -q -b main && git config user.email a@b.c && git config user.name a", mono)
        sub = mono / "services" / "api"
        sub.mkdir(parents=True)
        for rel in ("aidlc", ".aidlc"):
            src = d / rel
            (shutil.copytree if src.is_dir() else shutil.copy)(src, sub / rel, **({"ignore": shutil.ignore_patterns("state")} if src.is_dir() else {}))
        (sub / ".aidlc/state/tasks").mkdir(parents=True)
        r = sh("./aidlc status", sub, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((mono / ".aidlc").exists(), "nothing may be written at the git top level")

    def test_b02_template_contracts_never_pass_gate1(self):
        """B5: `- In: …`, an empty approach or test plan are refused by plan lint, plan --validate and approve plan."""
        d = make_repo()
        sh("./aidlc task new --title 'Add divide' --touches 'src/calc/div.py,tests/test_div.py'", d)
        acc = d / ".aidlc/state/tasks/TASK-0001/acceptance.json"
        acc.write_text(json.dumps({"criteria": [
            {"id": "AC-1", "ears": "WHEN div(6,3) runs THE calc SHALL return 2", "kind": "happy", "verify": "python3 -m pytest -q tests/test_div.py::test_div"},
            {"id": "AC-2", "ears": "IF b is 0 THEN THE calc SHALL raise", "kind": "failure", "verify": "python3 -m pytest -q tests/test_div.py::test_zero"}]}))
        r = sh("./aidlc plan lint", d, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Scope 'In:' is empty or still the template", r.stdout)
        self.assertNotEqual(sh("./aidlc plan --validate", d, check=False).returncode, 0)
        r = sh("./aidlc approve plan all --by human:dev --yes", d, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no empty templates", r.stdout + r.stderr)
        fill_task(d, "TASK-0001", "Users can divide.", [
            ("WHEN div(6,3) runs THE calc SHALL return 2", "happy", "python3 -m pytest -q tests/test_div.py::test_div"),
            ("IF b is 0 THEN THE calc SHALL raise ZeroDivisionError", "failure", "python3 -m pytest -q tests/test_div.py::test_zero")])
        self.assertEqual(sh("./aidlc plan lint", d, check=False).returncode, 0)
        sh("./aidlc approve plan all --by human:dev --yes", d)

    def test_b03_ceremony_scales_with_risk(self):
        """planq: M needs approach + steps + risks and targeted verify; the fast profile relaxes sections, never criteria."""
        d = make_repo()
        sh("./aidlc task new --title 'Rework the API layer' --touches 'src/api/x.py' --risk M", d)
        c = d / ".aidlc/state/tasks/TASK-0001/contract.md"
        c.write_text(c.read_text().replace("<What outcome, for whom, and why now.>", "A faster API.")
                     .replace("- In: …", "- In: the x endpoint").replace("- **Non-goals:** …", "- **Non-goals:** auth")
                     .replace("| AC-1 | unit | tests/… |", "| AC-1 | integration | tests/test_x.py |"))
        (c.parent / "acceptance.json").write_text(json.dumps({"criteria": [
            {"id": "AC-1", "ears": "WHEN x is called THE api SHALL answer", "kind": "happy", "verify": "python3 -m pytest -q"},
            {"id": "AC-2", "ears": "IF x fails THEN THE api SHALL log it", "kind": "failure", "verify": "python3 -m pytest -q"}]}))
        out = json.loads(sh("./aidlc plan lint TASK-0001 --json", d, check=False).stdout)[0]
        joined = " ".join(out["errors"])
        for want in ("Approach needs", "Steps", "Risks and rollback", "whole suite"):
            self.assertIn(want, joined)
        set_cfg(d, plan={"profile": "fast"})
        out = json.loads(sh("./aidlc plan lint TASK-0001 --json", d, check=False).stdout)[0]
        joined = " ".join(out["errors"])
        self.assertNotIn("Steps is empty", joined)
        self.assertIn("Approach needs", joined, "fast still needs an approach at M")

    def test_b04_definition_of_ready_fixed(self):
        """B2-B4: the goal check is real, XS counts as a risk class, dependencies are read from blocked_by."""
        d = make_repo()
        sh("./aidlc task new --title 'Tiny docs fix' --touches 'docs/a.md' --risk XS", d)
        sh("./aidlc task new --title 'Second docs page' --touches 'docs/b.md' --risk XS --blocked-by TASK-0001", d)
        r = py(d, "import collab, json; print(json.dumps(collab.dor('TASK-0002')['checks']))")
        checks = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertFalse(checks["goal stated"], "the template goal must not count as stated")
        self.assertTrue(checks["risk class set"], "XS is a risk class")
        self.assertFalse(checks["no unresolved dependency"], "blocked_by TASK-0001 (draft) is unresolved")

    def test_b05_kit_source_check_is_portable(self):
        """B6: a CRLF checkout, posix keys and tool caches do not make a kit 'modified' or 'unexpected'."""
        src = Path(tempfile.mkdtemp(prefix="aidlc-kitsrc-"))
        shutil.copytree(KIT, src / "kit", ignore=shutil.ignore_patterns("state", "__pycache__", ".git"))
        k = src / "kit"
        sh("./aidlc kit manifest", k)
        f = k / "AGENTS.md"
        f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n"))
        (k / ".ruff_cache").mkdir()
        (k / ".ruff_cache" / "x").write_text("cache")
        (k / ".DS_Store").write_text("")
        r = sh(f"./aidlc kit verify-source {k}", k, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m = json.loads((k / "KIT_MANIFEST.json").read_text())
        self.assertFalse(any("\\" in x for x in m["files"]))

    def test_b06_links_and_unicode_paths(self):
        """B8/B12: <…> links, URLs with parentheses and %20 paths are not 'broken'; non-ASCII paths are listed as-is."""
        d = self.d
        (d / "docs").mkdir(exist_ok=True)
        (d / "docs/pilot — notes.md").write_text("# n\n")
        (d / "docs/index.md").write_text("[a](<pilot — notes.md>) [w](https://en.wikipedia.org/wiki/Hinge_(app)) "
                                         "[s](pilot%20%E2%80%94%20notes.md) [bad](missing.md) `[x](nope.md)`\n")
        sh("git add -A && git commit -qm docs", d)
        r = py(d, "import core; print([f for f in core.tracked_files() if 'notes' in f])")
        self.assertIn("docs/pilot — notes.md", r.stdout)
        out = sh("./aidlc garden", d).stdout + (d / ".aidlc/state/garden.md").read_text()
        self.assertIn("missing.md", out)
        self.assertNotIn("Hinge", out)
        self.assertNotIn("nope.md", out)
        self.assertNotIn("pilot%20", out)

    def test_b07_playbook_plumbing_stays_out_of_product_context(self):
        """B10: kit-plumbing pitfalls go to 'How to work here' (at most 2), not to the product Playbook."""
        d = make_repo()
        tid = good_task(d, "Add subtract", "src/calc/ops.py")
        for t in ("Open PRs with gh api because GraphQL is blocked by the proxy", "Run ./aidlc sync after a shallow clone",
                  "Commits that change architecture must name the ADR-0001 in the commit message"):
            sh(f"./aidlc learn add '{t}' --section pitfalls", d)
        sh(f"./aidlc context {tid}", d)
        pkg = (d / f".aidlc/state/tasks/{tid}/context-package.md").read_text()
        self.assertIn("## How to work here", pkg)
        part = pkg.split("## How to work here")[1].split("\n## ")[0]
        self.assertLessEqual(part.count("[pitfalls]"), 2)
        self.assertNotIn("GraphQL", pkg.split("## How to work here")[0])


class TestHarness(unittest.TestCase):
    def test_h01_evaluator_vetoes_scope_creep(self):
        """Evaluator: a file outside touches is a blocker, so the pipeline sends the task back instead of to a human."""
        d = make_repo()
        tid = good_task(d, "Add subtract", "src/calc/ops.py,tests/test_ops.py")
        sh("git add -A && git commit -qm plan && ./aidlc approve plan all --by human:dev --yes && git add -A && git commit -qm g1", d)
        sh(f"./aidlc build-and-test next --task {tid}", d, env={"AIDLC_AGENT": "claude", "AIDLC_MODEL": "m"}, check=False)
        (d / "src/calc/ops.py").write_text((d / "src/calc/ops.py").read_text() + "\n\ndef sub(a, b):\n    return a - b\n")
        (d / "src/calc/util.py").write_text((d / "src/calc/util.py").read_text() + "\n# drive-by edit\n")
        sh(f"git add -A && git commit -qm 'feat: sub\n\nTask: {tid}'", d)
        r = sh(f"./aidlc build-and-test next --task {tid}", d, env={"AIDLC_AGENT": "claude", "AIDLC_MODEL": "m"}, check=False)
        ev = json.loads((d / f".aidlc/state/tasks/{tid}/evaluation.json").read_text())
        self.assertEqual(ev["verdict"], "block", r.stdout)
        self.assertTrue(any(f["rule"] == "scope" and "util.py" in f["detail"] for f in ev["deterministic"]))
        self.assertIn("evaluation blocked", r.stdout + r.stderr)
        self.assertEqual(py(d, f"import core; print(core.task_status('{tid}'))").stdout.strip(), "executing")

    def test_h02_model_panel_with_confidence_filter(self):
        """Evaluator: the reviewer model's findings are kept only above min_confidence; one lens per call."""
        d = make_repo()
        tid = good_task(d, "Add subtract", "src/calc/ops.py,tests/test_ops.py")
        fake = d / ".aidlc.local" / "fake.json"
        fake.parent.mkdir(exist_ok=True)
        reply = {"verdict": "changes", "findings": [{"severity": "major", "file": "src/calc/ops.py", "line": 3, "issue": "no rounding test", "confidence": 0.9},
                                                    {"severity": "major", "file": "x", "line": 1, "issue": "a guess", "confidence": 0.2}]}
        fake.write_text(json.dumps({"reviewer": json.dumps(reply)}))
        r = py(d, f"import evaluator, json; print(json.dumps(evaluator.model_panel('{tid}', [], ['src/calc/ops.py'], ['correctness'])))",
               env={"AIDLC_MODELS_FAKE": str(fake), "AIDLC_MODEL_REVIEWER": "ollama/test"})
        out = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertTrue(out["used"], r.stderr)
        self.assertEqual([f["detail"].split(" ", 1)[1] for f in out["findings"]], ["no rounding test"])
        self.assertEqual(out["verdicts"], {"correctness": "changes"})

    def test_h03_mcp_server_speaks_json_rpc_and_enforces_the_boundary(self):
        """MCP: initialize, tools/list (no approve tool), status, task card, and a refused read outside the boundary."""
        d = make_repo()
        tid = good_task(d, "Add subtract", "src/calc/ops.py,tests/test_ops.py")
        (d / "secret_area").mkdir()
        (d / "secret_area/notes.txt").write_text("unrelated")
        sh(f"git add -A && git commit -qm x && ./aidlc context {tid}", d)
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "aidlc_status", "arguments": {}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "aidlc_task_card", "arguments": {"task": tid}}},
                {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "aidlc_read", "arguments": {"task": tid, "path": "secret_area/notes.txt"}}},
                {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "aidlc_read", "arguments": {"task": tid, "path": "src/calc/ops.py"}}},
                {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "aidlc_check_write", "arguments": {"task": tid, "path": "src/calc/util.py"}}}]
        p = subprocess.run([sys.executable, ".aidlc/cli/aidlc.py", "mcp", "serve"], cwd=d,
                           input="\n".join(json.dumps(m) for m in msgs) + "\n", capture_output=True, text=True,
                           encoding="utf-8", timeout=120, env={**os.environ, "PYTHONUTF8": "1"})
        rep = {r["id"]: r for r in (json.loads(x) for x in p.stdout.splitlines() if x.strip())}
        self.assertEqual(set(rep), {1, 2, 3, 4, 5, 6, 7}, p.stdout + p.stderr)
        self.assertEqual(rep[1]["result"]["serverInfo"]["name"], "aidlc")
        names = [t["name"] for t in rep[2]["result"]["tools"]]
        self.assertIn("aidlc_next", names)
        self.assertFalse(any("approve" in n for n in names))
        self.assertIn("AI-DLC", rep[3]["result"]["content"][0]["text"])
        self.assertIn("## May write", rep[4]["result"]["content"][0]["text"])
        self.assertTrue(rep[5]["result"]["isError"])
        self.assertIn("outside the read boundary", rep[5]["result"]["content"][0]["text"])
        self.assertFalse(rep[6]["result"]["isError"])
        self.assertIn("def add", rep[6]["result"]["content"][0]["text"])
        self.assertTrue(rep[7]["result"]["isError"])

    def test_h04_fast_plan_from_a_model_with_lint_feedback(self):
        """Fast plan: a refused plan goes back to the planner once; the fixed plan is imported; small tasks pass Gate 1 by policy."""
        d = make_repo()
        bad = [{"key": "k1", "title": "Add divide", "risk": "S", "size": 1, "touches": ["src/calc/div.py"], "scope_in": [],
                "criteria": [{"ears": "WHEN div runs THE calc SHALL divide", "kind": "happy", "verify": "python3 -m pytest -q tests/test_div.py::test_div"}]}]
        good = [{"key": "k1", "title": "Add divide", "type": "feat", "risk": "S", "size": 1, "touches": ["src/calc/div.py", "tests/test_div.py"],
                 "goal": "Users can divide two numbers.", "scope_in": ["div(a, b) in src/calc/div.py"], "non_goals": ["big numbers"],
                 "approach": ["follow ops.py"], "test_plan": ["tests/test_div.py::test_div", "tests/test_div.py::test_zero"],
                 "criteria": [{"ears": "WHEN div(6,3) runs THE calc SHALL return 2", "kind": "happy", "verify": "python3 -m pytest -q tests/test_div.py::test_div"},
                              {"ears": "IF b is 0 THEN THE calc SHALL raise ZeroDivisionError", "kind": "failure", "verify": "python3 -m pytest -q tests/test_div.py::test_zero"}]}]
        fake = d / ".aidlc.local" / "fake.json"
        fake.parent.mkdir(exist_ok=True)
        fake.write_text(json.dumps({"planner": [json.dumps(bad), json.dumps(good)]}))
        set_cfg(d, plan={"auto_approve_classes": ["XS", "S"]})
        r = sh("./aidlc fast plan 'add a divide operation'", d, env={"AIDLC_MODELS_FAKE": str(fake), "AIDLC_MODEL_PLANNER": "ollama/test"}, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Gate 1 by policy", r.stdout)
        self.assertEqual(py(d, "import core; print(core.task_status('TASK-0001'))").stdout.strip(), "ready")
        ledger = (d / ".aidlc/state/ledger.jsonl").read_text()
        self.assertIn("policy:auto", ledger)

    def test_h05_fast_plan_from_file_and_risk_never_auto(self):
        """Fast plan --from: an L task is imported as a draft and waits for a human, even with auto-approval on."""
        d = make_repo()
        plan = [{"key": "a", "title": "Payment webhook", "risk": "L", "size": 2, "touches": ["src/pay/hook.py", "tests/test_hook.py"],
                 "goal": "Receive payment webhooks.", "scope_in": ["signature check"], "non_goals": ["refunds"],
                 "approach": ["verify HMAC", "idempotency key", "store event"], "steps": ["test", "code", "wire"],
                 "test_plan": ["tests/test_hook.py::test_sig"], "risks": ["replay"], "rollback": "disable the route",
                 "criteria": [{"ears": f"WHEN a signed event arrives THE hook SHALL store it ({i})", "kind": "happy" if i else "failure",
                               "verify": f"python3 -m pytest -q tests/test_hook.py::test_{i}"} for i in range(4)]}]
        (d / "plan.json").write_text(json.dumps(plan))
        set_cfg(d, plan={"auto_approve_classes": ["XS", "S", "M", "L"]})
        sh("./aidlc fast plan --from plan.json", d, check=False)
        self.assertEqual(py(d, "import core; print(core.task_status('TASK-0001'))").stdout.strip(), "draft")

    def test_h06_card_harness_outcomes_and_wiring(self):
        """card, harness agents/decisions/setup, outcomes --json and models check all run; setup writes the local layer only."""
        d = make_repo()
        tid = good_task(d, "Add subtract", "src/calc/ops.py,tests/test_ops.py")
        card = sh(f"./aidlc card {tid} --write", d).stdout
        for want in ("## Done when", "## May write", "src/calc/ops.py", "## Rules"):
            self.assertIn(want, card)
        self.assertTrue((d / f".aidlc/state/tasks/{tid}/card.md").exists())
        self.assertIn("micro", sh("./aidlc harness agents", d).stdout)
        self.assertIn("implement", sh("./aidlc harness decisions", d).stdout)
        sh("./aidlc harness setup --builder claude --reviewer codex", d)
        loc = json.loads((d / ".aidlc.local/config.json").read_text())
        self.assertEqual(loc["default_agent"], "claude")
        self.assertIn("reviewer", loc["agents"]["codex"]["roles"])
        out = json.loads(sh("./aidlc outcomes --json", d).stdout)
        self.assertIn("drift", out)
        self.assertEqual(sh("./aidlc models check", d, check=False).returncode, 0)

    def test_h07_batches_take_m_never_r(self):
        """Autonomy: balanced batches up to M; the fast preset takes L; R never batches."""
        d = make_repo()
        r = py(d, "import autonomy as a; p=a.policy(); print([a.fast_eligible({'risk_class': x}, p)[0] for x in ['S','M','L','R']])")
        self.assertEqual(r.stdout.strip(), "[True, True, False, False]")
        r = py(d, "import autonomy as a; p=a.policy({'autonomy': {'preset': 'fast'}}); print([a.fast_eligible({'risk_class': x}, p)[0] for x in ['M','L','R']])")
        self.assertEqual(r.stdout.strip(), "[True, True, False]")

    def test_h08_guard_blocks_reads_outside_the_boundary(self):
        """Guard hook: in a task session, Read outside the boundary is refused (exit 2); inside it is allowed."""
        d = make_repo()
        tid = good_task(d, "Add subtract", "src/calc/ops.py,tests/test_ops.py")
        (d / "elsewhere").mkdir()
        (d / "elsewhere/x.md").write_text("x")
        sh(f"git add -A && git commit -qm x && ./aidlc context {tid}", d)
        env = {**os.environ, "AIDLC_TASK": tid, "AIDLC_AGENT": "claude"}
        env.pop("AIDLC_SESSION_TOKEN", None)

        def hook(path):
            return subprocess.run([sys.executable, ".aidlc/policy/guard.py"], cwd=d, env=env, capture_output=True, text=True,
                                  input=json.dumps({"tool_name": "Read", "tool_input": {"file_path": str(d / path)}}))
        self.assertEqual(hook("src/calc/ops.py").returncode, 0, hook("src/calc/ops.py").stderr)
        r = hook("elsewhere/x.md")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("read boundary", r.stderr)


if __name__ == "__main__":
    unittest.main()

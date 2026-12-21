"""Self-tests for v3.3 human leverage: PR-review approvals (CODEOWNERS), notifications, resilience, PR size,
comprehension check, Definition of Ready, team-lead queue, trust, behaviour drift and policy tests."""
from __future__ import annotations

import http.server
import json
import os
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_framework import fill_task, make_repo, sh  # noqa: E402
from test_integrity import py  # noqa: E402


class Server:
    """Tiny scripted HTTP server: responses is a list of (status, headers, body); records every request."""

    def __init__(self, responses):
        self.responses, self.hits = list(responses), []
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def _do(self):
                n = int(self.headers.get("Content-Length") or 0)
                outer.hits.append({"path": self.path, "body": self.rfile.read(n).decode() if n else ""})
                st, hd, body = outer.responses.pop(0) if outer.responses else (200, {}, "{}")
                raw = body.encode()
                self.send_response(st)
                for k, v in hd.items():
                    self.send_header(k, v)
                if "Content-Length" not in hd:
                    self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            do_GET = do_POST = _do

            def log_message(self, *a):
                pass
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()


def set_cfg(d: Path, **kv):
    p = d / ".aidlc/config.json"
    c = json.loads(p.read_text())
    c.update(kv)
    p.write_text(json.dumps(c, indent=2))


def synth_history(d: Path, n: int, agent: str, first_pass: list[bool]):
    """n synthetic finished tasks built by `agent`, with the given first-pass verification outcomes."""
    code = f"""
        import statelock, core, json
        fp = {first_pass!r}
        for i in range({n}):
            tid = f"TASK-9{{i:03d}}"
            dd = core.TASKS / tid; dd.mkdir(parents=True, exist_ok=True)
            (dd / "contract.md").write_text(f"---\\nid: {{tid}}\\ntitle: synth\\nstatus: done\\nowner: {agent}\\nrisk_class: S\\ntouches: [x]\\n---\\n")
            p = dd / "state.jsonl"
            seq = [("ready","claimed"),("claimed","executing"),("executing","implemented"),("implemented","verifying")]
            seq += [("verifying","verified")] if fp[i] else [("verifying","failed"),("failed","executing"),("executing","implemented"),("implemented","verifying"),("verifying","verified")]
            for a, b in seq:
                statelock.append_record(p, {{"ts": f"2026-01-01T00:{{i % 60:02d}}:00Z", "from": a, "to": b, "by": "{agent}", "reason": ""}})
    """
    py(d, code)


class TestCollab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = d = make_repo()
        sh("./aidlc task new --title 'Hardening' --touches 'src/calc/ops.py,tests/test_ops.py' --risk L", d, check=False)
        fill_task(d, "TASK-0001", "ops hardened.", [("WHEN add is called THE calc SHALL add", "happy", "true"),
                                                      ("IF input is bad THEN THE calc SHALL raise", "failure", "true")])
        sh("git add -A && git commit -qm plan -n", d)

    # ---------------------------------------------------------------- resilience
    def test_70_resilience_retry_after_credentials_circuit_partial(self):
        d = self.d
        s = Server([(429, {"Retry-After": "0"}, "slow down"), (200, {}, '{"ok": true}')])
        r = py(d, f"import resilience, json; print(json.dumps(resilience.http('GET', '{s.url}/a', retries=2, sleep=lambda x: None)))")
        self.assertIn('"ok": true', r.stdout)
        self.assertEqual(len(s.hits), 2, "retried once after 429 + Retry-After")
        s.responses = [(401, {}, "Bad credentials")]
        r = py(d, f"""
            import resilience
            try:
                resilience.http('GET', '{s.url}/b', retries=3, sleep=lambda x: None)
            except resilience.CredentialExpired as e:
                print('CRED', e.kind)
        """)
        self.assertIn("CRED credential_expired", r.stdout)
        self.assertEqual(len(s.hits), 3, "401 is never retried")
        s.responses = [(200, {"Content-Length": "100"}, '{"partial": ')]
        r = py(d, f"""
            import resilience
            try:
                resilience.http('GET', '{s.url}/c', retries=0, sleep=lambda x: None)
            except resilience.ExternalError as e:
                print('PARTIAL', e.kind)
        """, check=False)
        self.assertIn("PARTIAL", r.stdout)
        s.responses = [(503, {}, "down")] * 10
        r = py(d, f"""
            import resilience
            for i in range(3):
                try:
                    resilience.http('GET', '{s.url}/d', retries=1, sleep=lambda x: None)
                except resilience.CircuitOpen as e:
                    print('OPEN'); break
                except resilience.ExternalError:
                    print('FAIL')
        """)
        self.assertIn("OPEN", r.stdout, "after 5 failures the breaker opens and stops hitting the host")
        hits_before = len(s.hits)
        py(d, f"""
            import resilience
            try:
                resilience.http('GET', '{s.url}/e', retries=0)
            except resilience.CircuitOpen:
                pass
        """)
        self.assertEqual(len(s.hits), hits_before, "open circuit short-circuits without a request")
        (d / ".aidlc.local/circuits.json").unlink()
        s.close()

    # ---------------------------------------------------------------- notifications
    def test_71_notifications_on_awaiting_approval_are_redacted(self):
        d = self.d
        s = Server([(200, {}, "ok")] * 5)
        set_cfg(d, notifications=[{"type": "slack", "url": s.url + "/hook", "events": ["blocked", "awaiting_approval"]}])
        canary = "tok" + os.urandom(8).hex() + "Zz"
        py(d, f"""
            import core, time
            core.transition('TASK-0001', 'blocked', 'claude', 'waiting on creds {canary}', force=True)
            time.sleep(1.5)
        """, env={"MY_API_TOKEN": canary})
        self.assertTrue(s.hits, "slack webhook called")
        body = json.loads(s.hits[0]["body"])
        self.assertIn("TASK-0001", body["text"])
        self.assertNotIn(canary, s.hits[0]["body"], "notifications are redacted")
        self.assertIn("TASK-0001", (d / ".aidlc/state/notifications.jsonl").read_text())
        py(d, "import core; core.transition('TASK-0001', 'draft', 'human:dev', 'reset', force=True)")
        set_cfg(d, notifications=[])
        s.close()

    # ---------------------------------------------------------------- PR size, comprehension, DoR
    def test_72_pr_size_cap_and_split_plan(self):
        d = self.d
        sh("git switch -qc big", d)
        for mod in ("alpha", "beta", "gamma"):
            (d / f"src/{mod}").mkdir(exist_ok=True)
            (d / f"src/{mod}/m.py").write_text("\n".join(f"x{i} = {i}" for i in range(180)) + "\n")
        sh("git add -A && git commit -qm big -n", d)
        r = sh("./aidlc size", d, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("slice 2", r.stdout)
        need = py(d, "import collab; print(collab.comprehension_required('TASK-0001'))").stdout
        self.assertIn("True", need)
        bad = py(d, "import collab; print(collab.check_explanation('TASK-0001', 'looks good to me ship it'))").stdout
        self.assertIn("25 words", bad)
        vague = " ".join(["this change is fine and I reviewed it carefully with the team today"] * 3)
        self.assertIn("does not mention", py(d, f"import collab; print(collab.check_explanation('TASK-0001', {vague!r}))").stdout)
        good = ("The alpha beta and gamma modules add constant tables used by ops; risk is import time growth, "
                "verified by running the unit suite and checking ops add still rounds correctly in every case")
        self.assertIn("None", py(d, f"import collab; print(collab.check_explanation('TASK-0001', {good!r}))").stdout)
        sh("git switch -q main && git branch -qD big", d)

    def test_73_definition_of_ready_blocks_gate1(self):
        d = self.d
        sh("./aidlc task new --title 'Vague' --touches 'docs/x.md'", d)
        tid = sorted(p.name for p in (d / ".aidlc/state/tasks").iterdir() if p.name.startswith("TASK-0"))[-1]
        fill_task(d, tid, "something.", [("it works", "happy", "test -f docs/x.md"), ("handles errors", "failure", "grep -q x docs/x.md")])   # no EARS SHALL
        set_cfg(d, dor={"min_score": 100})
        r = sh(f"./aidlc dor {tid}", d, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("❌ EARS wording", r.stdout)
        r = sh("./aidlc approve plan all --by human:dev --yes", d, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Definition of Ready", r.stdout + r.stderr)
        fill_task(d, tid, "docs page exists.", [("WHEN docs build THE site SHALL include x", "happy", "test -f docs/x.md"),
                                                 ("IF the link is broken THEN THE build SHALL fail", "failure", "grep -q x docs/x.md")])
        self.assertEqual(sh(f"./aidlc dor {tid}", d, check=False).returncode, 0)
        set_cfg(d, dor={"min_score": 80})

    # ---------------------------------------------------------------- PR-review approvals
    def test_74_approval_from_pr_requires_codeowner_on_head(self):
        d = self.d
        (d / ".github").mkdir(exist_ok=True)
        (d / ".github/CODEOWNERS").write_text("* @lead\nsrc/calc/ @alice @carol\n")
        r = py(d, "import collab; print(collab.owners_for('src/calc/ops.py'), collab.owners_for('README.md'))")
        self.assertIn("['alice', 'carol'] ['lead']", r.stdout)
        head = sh("git rev-parse HEAD", d).stdout.strip()
        bin_dir = d / ".aidlc.local/bin"
        bin_dir.mkdir(parents=True, exist_ok=True)

        def fake(reviews):
            data = {"number": 7, "headRefOid": head, "author": {"login": "bot-claude"}, "files": [{"path": "src/calc/ops.py"}], "reviews": reviews}
            (bin_dir / "pr.json").write_text(json.dumps(data))
            if os.name == "nt":                  # Windows runs .cmd files, not shebang scripts
                (bin_dir / "gh.cmd").write_text(f'@echo off\r\ntype "{bin_dir / "pr.json"}"\r\n')
            else:
                (bin_dir / "gh").write_text(f"#!/bin/sh\ncat '{bin_dir / 'pr.json'}'\n")
                (bin_dir / "gh").chmod(0o755)
        env = {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
        code = """
            import collab, json, governance
            governance.approve = lambda *a, **k: print('APPROVED', a[1])
            print(json.dumps(collab.approve_from_pr('TASK-0001', '7')))
        """
        fake([{"author": {"login": "bob"}, "state": "APPROVED", "commit": {"oid": head}}])
        self.assertIn("no CODEOWNER approval", py(d, code, env=env).stdout)
        fake([{"author": {"login": "alice"}, "state": "APPROVED", "commit": {"oid": "0" * 40}}])
        self.assertIn("current head commit", py(d, code, env=env).stdout)
        fake([{"author": {"login": "renovate[bot]"}, "state": "APPROVED", "commit": {"oid": head}}])
        self.assertIn("no human approval", py(d, code, env=env).stdout)
        fake([{"author": {"login": "alice"}, "state": "APPROVED", "commit": {"oid": head}}])
        out = py(d, code, env=env).stdout
        self.assertIn("APPROVED human:alice", out)
        (d / ".github/CODEOWNERS").unlink()

    # ---------------------------------------------------------------- lead, trust, drift, policy
    def test_75_lead_trust_drift(self):
        d = self.d
        synth_history(d, 12, "claude", [True] * 12)
        tj = d / ".aidlc/policy/trust.json"
        tj.write_text(json.dumps({"agents": {"claude": {"max_autonomy": "L2"}}}))
        out = sh("./aidlc trust", d).stdout
        self.assertIn("L2 → L3", out)
        self.assertNotEqual(sh("./aidlc trust --apply --by human:dev", d, env={"AIDLC_AGENT": "claude"}, check=False).returncode, 0, "agents cannot raise their own trust")
        sh("./aidlc trust --apply --by human:dev", d)
        self.assertEqual(json.loads(tj.read_text())["agents"]["claude"]["max_autonomy"], "L3")
        self.assertIn("trust", (d / ".aidlc/state/ledger.jsonl").read_text())
        import shutil
        for p in (d / ".aidlc/state/tasks").glob("TASK-9*"):
            shutil.rmtree(p)
        synth_history(d, 20, "codex", [True] * 6 + [False] * 4 + [False] * 10)
        r = sh("./aidlc agents drift --window 10", d, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("first-pass rate dropped", r.stdout)
        out = sh("./aidlc trust", d).stdout
        self.assertIn("demote", out)
        for p in (d / ".aidlc/state/tasks").glob("TASK-9*"):
            shutil.rmtree(p)
        tj.unlink()
        py(d, "import core; core.transition('TASK-0001', 'awaiting_approval', 'claude', 'test', force=True)")
        q = sh("./aidlc lead", d).stdout
        self.assertIn("TASK-0001", q.splitlines()[1])
        self.assertIn("review + approve", q)
        py(d, "import core; core.transition('TASK-0001', 'draft', 'human:dev', 'reset', force=True)")

    def test_76_policy_tests_catch_gaps_conflicts_regressions(self):
        d = self.d
        self.assertEqual(sh("./aidlc policy test", d, check=False).returncode, 0, sh("./aidlc policy test", d, check=False).stdout)
        (d / ".aidlc/policy/tests").mkdir(exist_ok=True)
        (d / ".aidlc/policy/tests/team.json").write_text(json.dumps([
            {"tool": "Bash", "input": {"command": "npm publish --access public"}, "expect": "deny", "why": "team rule: humans publish"}]))
        r = sh("./aidlc policy test", d, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("npm publish", r.stdout)
        (d / ".aidlc/policy/tests/team.json").unlink()
        rules = d / ".aidlc/policy/guard-rules.json"
        orig = rules.read_text()
        j = json.loads(orig)
        j["allow_paths"].append(".env*")
        rules.write_text(json.dumps(j))
        r = sh("./aidlc policy test", d, check=False)
        self.assertIn("shadows deny_paths", r.stdout)
        self.assertIn("decision changed", r.stdout, "the snapshot catches the behaviour change (.env now readable)")
        rules.write_text(orig)


if __name__ == "__main__":
    unittest.main()

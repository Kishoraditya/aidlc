"""v4.1: first-user features and the bugs a guided dry run found. Each test drives the real CLI in a throwaway repo.

  B13  a task sent back by the evaluator is verified again on the next run (a resumed run kept "verify: done")
  B14  the drift report counts scope vetoes, sandbox violations, verification failures and halts (fields were misread)
  B15  a fresh install reports no "weakened tests" (the kit's own test files were counted as the project's)
  F1   aidlc try: the guided first run passes every step
  F2   hold-out acceptance tests: human-only, invisible to builders (boundary, guard, retrieval), run by the evaluator
  F3   the read boundary covers shell reads (cat, head, grep, sed, `< file`)
  F4   fast bisect finds the task that breaks a shared gate, and an interaction between two tasks
  F5   feedback and issue-report write local files with secrets, e-mails and the repo path removed
  F6   harness flags reports a flag that an installed agent CLI no longer accepts
  F7   commands: the lite view per role
  F8   get.sh installs from a release tarball (verified, nothing overwritten) — runs only in the aidlc repository
  B16  an installed Docker is not picked for agent runs unless an image is set, and containers cannot read the key
  B17  portability found by the OS × Python matrix: cp1252 consoles, macOS /private paths, a private HOME on every
       backend, "Z" timestamps on Python 3.9/3.10, and restoring a snapshot without tarfile's data filter
  B18  a headless build that fails before writing anything (an agent CLI that is not signed in) shows the agent's own
       last words, and the harness does not point to a findings file it never wrote
  B19  an agent cannot approve its own work from its harness's shell even when it leaves AIDLC_AGENT unset (the
       harness's own marker counts), and quoting or unsetting does not get the command past the guard
  B20  approval.source = pr: Gate 2 only from a CODEOWNER's GitHub review, never from a terminal
  B21  agents cannot edit the config that sets auto-approval (.aidlc/config.json, .aidlc.local/config.json)
  B22  `aidlc try` passes when started from an agent's terminal (the harness markers do not leak into its human step)
  B23  `aidlc audit` fails when approved code changes after approval (it agreed with `approval check` only by luck)
  B24  a build the evaluator blocks exits non-zero, so CI and scripts do not pass it quietly (checked in try step 4)
  B25  the PII scan does not read aidlc's own run ids (RUN-20261226-140501) as card numbers (1 in 10 failed the audit)
  F9   aidlc export: a task's whole context as files outside the repository, without hold-out tests, secrets or records
  F10  install profiles: solo leaves out team-only files and still passes try; regulated takes Gate 2 from PRs; the
       profile survives a reinstall; install.sh and the upgrader skip the same files
  F11  inception start --file PRD.md fills IDEA.md from the PRD's own sections and invents nothing
"""
from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_framework import fill_task, make_repo, sh  # noqa: E402
from test_v4 import good_task, py  # noqa: E402


def guard(d: Path, tool: str, tool_input: dict, tid: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "AIDLC_TASK": tid, "AIDLC_AGENT": "claude"}
    env.pop("AIDLC_SESSION_TOKEN", None)
    return subprocess.run([sys.executable, ".aidlc/policy/guard.py"], cwd=d, env=env, capture_output=True, text=True,
                          input=json.dumps({"tool_name": tool, "tool_input": tool_input}))


class TestFirstRun(unittest.TestCase):
    def test_f1_try_passes_every_step_and_b13_b14(self):
        """aidlc try --json: install, Gate 1 refusal, plan, scope veto, re-verification after the veto (B13), agent
        refused at approval, human approval; the drift report counts the scope veto (B14)."""
        d = make_repo()
        target = Path(tempfile.mkdtemp(prefix="aidlc-try-test-")) / "calc"
        r = sh(f"./aidlc try --json --dir {target}", d, check=False)
        out = json.loads(r.stdout[r.stdout.index("{"):])
        self.assertTrue(out["ok"], json.dumps(out["steps"], indent=1))
        self.assertEqual(len(out["steps"]), 7)
        self.assertIn("move the edit to its own task", out["steps"][3]["detail"])    # the veto's advice is not cut off
        dr = json.loads(py(target, "import outcomes, json; print(json.dumps(outcomes.drift()))").stdout.strip().splitlines()[-1])
        self.assertEqual(dr["scope veto (changed outside touches)"], 1)
        self.assertGreaterEqual(dr["pipeline halts"], 1)
        self.assertEqual(dr["weakened-test findings (this branch)"], 0)

    def test_b15_fresh_install_has_no_weakened_test_findings(self):
        d = make_repo()
        r = py(d, "import quality; print(len([f for f in quality.test_integrity()['findings'] if f['severity'] == 'block']))")
        self.assertEqual(r.stdout.strip(), "0", r.stderr)
        p = d / ".aidlc/tests/test_scale.py"                    # an edited kit file counts again
        p.write_text(p.read_text() + "\n@unittest.skip('x')\ndef test_extra():\n    assert True\n")
        r = py(d, "import quality; print(len([f for f in quality.test_integrity()['findings'] if f['severity'] == 'block']))")
        self.assertNotEqual(r.stdout.strip(), "0")

    def test_f7_commands_lite_view(self):
        d = make_repo()
        out = sh("./aidlc commands", d).stdout
        self.assertIn("approve plan all", out)
        self.assertIn("./aidlc card TASK", out)
        self.assertIn("aidlc try", out)
        self.assertIn("holdout add", sh("./aidlc commands --for reviewer", d).stdout)


class TestHoldout(unittest.TestCase):
    def test_f2_holdout_hidden_from_builders_and_run_by_the_evaluator(self):
        d = make_repo()
        tid = good_task(d, "Add subtract", "src/calc/ops.py,tests/test_ops.py")
        agent = {"AIDLC_AGENT": "claude", "AIDLC_MODEL": "m"}
        r = sh(f"./aidlc holdout add {tid} --ears 'WHEN sub(5,3) THE calc SHALL return 2' --verify 'test -f .aidlc/holdout/check.txt'",
               d, env=agent, check=False)
        self.assertNotEqual(r.returncode, 0, "an agent must not write hold-out criteria")
        sh(f"./aidlc holdout add {tid} --ears 'WHEN sub(5,3) THE calc SHALL return 2' --verify 'test -f .aidlc/holdout/check.txt'", d)
        self.assertIn("hidden from agents", sh(f"./aidlc holdout list {tid}", d, env=agent).stdout)
        self.assertIn("verify:", sh(f"./aidlc holdout list {tid}", d).stdout)
        sh(f"git add -A && git commit -qm x && ./aidlc context {tid}", d)
        r = py(d, f"import taskbound; print(taskbound.check_path('{tid}', '.aidlc/holdout/{tid}.json', 'read'))")
        self.assertIn("False", r.stdout)
        self.assertIn("hold-out", r.stdout)
        g = guard(d, "Read", {"file_path": str(d / f".aidlc/holdout/{tid}.json")}, tid)
        self.assertEqual(g.returncode, 2, g.stderr)
        g = guard(d, "Bash", {"command": f"cat .aidlc/holdout/{tid}.json"}, tid)
        self.assertEqual(g.returncode, 2, g.stderr)
        self.assertIn("hold-out", g.stderr)
        r = py(d, f"import taskbound; taskbound.expand('{tid}', '.aidlc/holdout/{tid}.json', 'I want to see it')")
        self.assertNotEqual(r.returncode, 0)
        f = json.loads(py(d, f"import evaluator, json; print(json.dumps(evaluator.deterministic('{tid}', [])))").stdout.strip().splitlines()[-1])
        hold = [x for x in f if x["rule"] == "holdout"]
        self.assertEqual(len(hold), 1, f)
        self.assertNotIn("test -f", hold[0]["detail"], "the command is never shown to the builder")
        (d / ".aidlc/holdout/check.txt").write_text("ok")
        f = json.loads(py(d, f"import evaluator, json; print(json.dumps(evaluator.deterministic('{tid}', [])))").stdout.strip().splitlines()[-1])
        self.assertFalse([x for x in f if x["rule"] == "holdout"], f)
        self.assertEqual(sh(f"./aidlc holdout run {tid}", d).returncode, 0)


class TestShellReads(unittest.TestCase):
    def test_f3_parser(self):
        d = make_repo()
        cases = {"cat src/a.py": ["src/a.py"], "grep -n foo src/a.py | head -5": ["src/a.py"], "sed -n 1,40p x.py && wc -l < y.py": ["x.py", "y.py"],
                 "head -n 20 tests/t.py": ["tests/t.py"], "cat $F": [], "X=1 cat a/b.md": ["a/b.md"], "grep -e pat -- a.py b.py": ["a.py", "b.py"],
                 "python3 -c 'print(1)'": []}
        r = py(d, "import taskbound, json; print(json.dumps({c: taskbound.shell_reads(c) for c in " + json.dumps(list(cases)) + "}))")
        self.assertEqual(json.loads(r.stdout.strip().splitlines()[-1]), cases)

    def test_f3_guard_blocks_shell_reads_outside_the_boundary(self):
        d = make_repo()
        tid = good_task(d, "Add subtract", "src/calc/ops.py,tests/test_ops.py")
        (d / "elsewhere").mkdir()
        (d / "elsewhere/x.md").write_text("x")
        sh(f"git add -A && git commit -qm x && ./aidlc context {tid}", d)
        self.assertEqual(guard(d, "Bash", {"command": "cat src/calc/ops.py | head -3"}, tid).returncode, 0)
        g = guard(d, "Bash", {"command": "grep -n x elsewhere/x.md"}, tid)
        self.assertEqual(g.returncode, 2, g.stderr)
        self.assertIn("shell read", g.stderr)
        p = d / ".aidlc/config.json"
        cfg = json.loads(p.read_text())
        cfg.setdefault("context", {})["enforce_reads"] = "warn"
        p.write_text(json.dumps(cfg))
        self.assertEqual(guard(d, "Bash", {"command": "cat elsewhere/x.md"}, tid).returncode, 0)


class TestBisect(unittest.TestCase):
    def _repo(self):
        d = Path(tempfile.mkdtemp(prefix="aidlc-bisect-test-"))
        (d / ".aidlc").mkdir()                             # core.ROOT is the folder that holds .aidlc
        sh("git init -q -b main && git config user.email d@example.com && git config user.name D", d)
        for i in range(1, 5):
            (d / f"f{i}.txt").write_text("ok\n")
        sh("git add -A && git commit -qm base && git switch -q -c batch", d)
        return d

    def _commit(self, d, tid, rel, body):
        (d / rel).write_text(body)
        sh(f"git add -A && git commit -qm 'work {tid}\n\nTask: {tid}'", d)

    def test_f4_finds_the_culprit_and_an_interaction(self):
        d = self._repo()
        self._commit(d, "TASK-0001", "f1.txt", "ok\nmore\n")
        self._commit(d, "TASK-0002", "f2.txt", "BROKEN\n")
        self._commit(d, "TASK-0003", "f3.txt", "ok\nfine\n")
        sh("git commit -qm 'chore(aidlc): state' --allow-empty", d)
        kit = Path(__file__).resolve().parents[1] / "cli"
        code = ("import sys; sys.path[:0] = [%r, %r]; import bisect_batch as b, json; "
                "print(json.dumps(b.bisect('main', 'batch', None, '! grep -q BROKEN f*.txt')))") % (str(kit), str(kit.parent / "scripts"))
        r = subprocess.run([sys.executable, "-c", code], cwd=d, capture_output=True, text=True, env={**os.environ, "AIDLC_ROOT": str(d)})
        out = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(out["culprits"], ["TASK-0002"], r.stdout + r.stderr)
        self.assertLessEqual(out["gate_runs"], 8)
        d = self._repo()                                   # f3 and f4 are fine alone, broken together
        self._commit(d, "TASK-0001", "f3.txt", "A\n")
        self._commit(d, "TASK-0002", "f4.txt", "B\n")
        code = code.replace("'! grep -q BROKEN f*.txt'", "'! (grep -q A f3.txt && grep -q B f4.txt)'")
        r = subprocess.run([sys.executable, "-c", code], cwd=d, capture_output=True, text=True, env={**os.environ, "AIDLC_ROOT": str(d)})
        out = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(out["culprits"], [], r.stdout + r.stderr)
        self.assertEqual(out["interactions"], [["TASK-0001", "TASK-0002"]])


class TestAgentFailure(unittest.TestCase):
    def test_b18_failed_agent_shows_its_output(self):
        d = make_repo()
        tid = good_task(d, "Add subtract", "src/calc/ops.py,tests/test_ops.py")
        (d / "fake_agent.py").write_text("import sys\nsys.stderr.write('Authentication error: not signed in, run login first\\n')\nsys.exit(1)\n")
        loc = d / ".aidlc.local/config.json"
        cfg = json.loads(loc.read_text()) if loc.exists() else {}
        cfg.update({"agents": {"fake": {"command": "python3 fake_agent.py", "roles": ["builder"], "timeout_s": 60,
                                        "registry_id": "claude"}}, "default_agent": "fake"})
        loc.parent.mkdir(exist_ok=True)
        loc.write_text(json.dumps(cfg))
        sh("git add -A && git commit -qm 'plan' && ./aidlc approve plan all --by human:lead", d)
        sh("git add -A && git commit -qm 'gate 1'", d, check=False)
        r = sh(f"./aidlc harness run --task {tid}", d, check=False)
        self.assertNotEqual(r.returncode, 0)
        out = r.stdout + r.stderr
        self.assertIn("not signed in", out)                                  # the agent's own words reach the human
        self.assertNotIn("feedback.md", out)                                 # no pointer to a file that was never written
        self.assertIn("not signed in", (d / f".aidlc/state/tasks/{tid}/log.md").read_text())


class TestApprovalStaysWithYou(unittest.TestCase):
    def test_b19_harness_shell_cannot_approve(self):
        d = make_repo()
        good_task(d, "Add subtract", "src/calc/ops.py,tests/test_ops.py")
        sh("git add -A && git commit -qm plan", d)
        for marker in ("CLAUDECODE", "GEMINI_CLI", "CODEX_SANDBOX"):
            r = sh("./aidlc approve plan all --by human:lead --yes", d, env={marker: "1"}, check=False)
            self.assertNotEqual(r.returncode, 0, marker)
            self.assertIn("human-only", r.stdout + r.stderr)
            self.assertIn(marker, r.stdout + r.stderr)
        for cmd in ('./aidlc "approve" plan all --by human:lead --yes', "./aidlc ap\\prove plan all",
                    "env -u CLAUDECODE ./aidlc status", "CLAUDECODE= ./aidlc status", "env -i bash -c true"):
            g = subprocess.run([sys.executable, ".aidlc/policy/guard.py", "cmd", cmd], cwd=d, capture_output=True, text=True)
            self.assertEqual(g.returncode, 2, cmd)
        ok = subprocess.run([sys.executable, ".aidlc/policy/guard.py", "cmd", "./aidlc status"], cwd=d, capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0)
        self.assertEqual(sh("./aidlc approve plan all --by human:lead --yes", d).returncode, 0)   # a plain human shell still can

    def test_b20_pr_only_approvals(self):
        d = make_repo()
        cfg = json.loads((d / ".aidlc/config.json").read_text())
        cfg.setdefault("approval", {})["source"] = "pr"
        (d / ".aidlc/config.json").write_text(json.dumps(cfg))
        r = sh("./aidlc approve TASK-0001 --by human:lead --yes", d, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--from-pr", r.stdout + r.stderr)

    def test_b21_agents_cannot_edit_auto_approval_config(self):
        d = make_repo()
        env = {k: v for k, v in os.environ.items() if not k.startswith("AIDLC_")} | {"CLAUDECODE": "1"}
        for path in (".aidlc/config.json", ".aidlc.local/config.json"):
            g = subprocess.run([sys.executable, ".aidlc/policy/guard.py"], cwd=d, env=env, capture_output=True, text=True,
                               input=json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(d / path), "content": "{}"}}))
            self.assertEqual(g.returncode, 2, path + g.stderr)
            self.assertIn("harness-protected", g.stderr)


class TestFirstRunInAgentShells(unittest.TestCase):
    def test_b22_b23_try_in_agent_shell_and_audit_sees_post_approval_edits(self):
        d = make_repo()
        target = Path(tempfile.mkdtemp(prefix="aidlc-try-agent-")) / "calc"
        r = sh(f"./aidlc try --json --dir {target}", d, env={"CLAUDECODE": "1", "CURSOR_AGENT": "1"}, check=False)
        out = json.loads(r.stdout[r.stdout.index("{"):])
        self.assertTrue(out["ok"], json.dumps(out["steps"], indent=1))
        self.assertEqual(sh("./aidlc audit", target, check=False).returncode, 0)
        ops = target / "src/calc/ops.py"
        ops.write_text(ops.read_text() + "\n# changed after approval\n")
        sh("git commit -qam 'edit after approval'", target)
        a = sh("./aidlc audit", target, check=False)
        self.assertNotEqual(a.returncode, 0)
        self.assertIn("changed after approval", a.stdout + a.stderr)


class TestRunIdsAreNotCards(unittest.TestCase):
    def test_b25_run_ids_are_not_cards(self):
        d = make_repo()
        def luhn(x):
            t = 0
            for i, c in enumerate(reversed([int(c) for c in x if c.isdigit()])):
                c = c * 2 - 9 if i % 2 and c * 2 > 9 else c * 2 if i % 2 else c
                t += c
            return t % 10 == 0
        ids = [f"RUN-20261226-1405{s:02d}" for s in range(60)]
        self.assertTrue(any(luhn(i[4:]) for i in ids))                  # some of them do pass the card checksum
        (d / ".aidlc/state/runs").mkdir(parents=True, exist_ok=True)
        (d / ".aidlc/state/runs/ids.json").write_text(json.dumps({"runs": ids}))
        sh("git add -A && git commit -qm 'runs'", d)
        out = py(d, "import governance, json; print(json.dumps(governance.scan('pii', ['.aidlc/state/runs/ids.json'])))").stdout
        self.assertEqual(json.loads(out.strip().splitlines()[-1]), [])
        (d / ".aidlc/state/runs/card.txt").write_text("card 4111 1111 1111 1111\n")
        out = py(d, "import governance, json; print(json.dumps(governance.scan('pii', ['.aidlc/state/runs/card.txt'])))").stdout
        self.assertEqual(json.loads(out.strip().splitlines()[-1])[0]["type"], "card")   # a real card is still found


class TestExport(unittest.TestCase):
    def test_f9_export_task_context(self):
        d = make_repo()
        tid = good_task(d, "Add subtract", "src/calc/ops.py,tests/test_ops.py")
        (d / ".env").write_text("API_KEY=do-not-export\n")
        out = Path(tempfile.mkdtemp(prefix="aidlc-export-")) / "x"
        r = sh(f"./aidlc export {tid} --out {out}", d)
        self.assertIn("RETURN.md", r.stdout)
        for name in ("CARD.md", "CONTEXT.md", "RETURN.md", "contract.md", "export.json"):
            self.assertTrue((out / name).exists(), name)
        self.assertTrue((out / "files/src/calc/ops.py").exists())
        listed = json.loads((out / "export.json").read_text())["files"]
        self.assertFalse(any(f.startswith((".env", ".aidlc/holdout", ".aidlc/state/ledger")) for f in listed), listed)
        self.assertIn(f"build-and-test next --task {tid}", (out / "RETURN.md").read_text())
        md = sh(f"./aidlc export {tid} --stdout", d).stdout
        self.assertIn("## File: src/calc/ops.py", md)
        self.assertNotIn("do-not-export", md)
        inside = sh(f"./aidlc export {tid} --out {d}/copy", d, check=False)
        self.assertNotEqual(inside.returncode, 0)                       # never a copy that could be committed


class TestSupport(unittest.TestCase):
    def test_f5_feedback_and_issue_report_are_scrubbed(self):
        d = make_repo()
        secret = "sk-" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4"
        env = {"OPENAI_API_KEY": secret}
        fb = d / ".aidlc.local/fb.md"
        sh(f"./aidlc feedback --out {fb}", d, env=env)
        text = fb.read_text()
        self.assertIn("## Where agents drifted", text)
        self.assertNotIn(str(d), text)
        ir = d / ".aidlc.local/ir.md"
        sh(f"./aidlc issue-report --out {ir} --cmd 'echo dev@example.com {secret} {d}/x; exit 3'", d, env=env)
        text = ir.read_text()
        self.assertIn("exit 3", text)
        self.assertNotIn(secret, text)
        self.assertNotIn("dev@example.com", text)
        self.assertNotIn(str(d), text)
        self.assertIn("## doctor", text)


class TestAdapterFlags(unittest.TestCase):
    def test_f6_flag_dropped_by_an_agent_cli_is_reported(self):
        d = make_repo()
        bindir = Path(tempfile.mkdtemp(prefix="aidlc-fakebin-"))
        if os.name == "nt":                      # Windows runs .cmd files, not shebang scripts
            (bindir / "codex.cmd").write_text("@echo off\r\necho Usage: codex exec [OPTIONS] [PROMPT]\r\necho   -m, --model ^<MODEL^>\r\n")
        else:
            fake = bindir / "codex"
            fake.write_text("#!/bin/sh\necho 'Usage: codex exec [OPTIONS] [PROMPT]'\necho '  -m, --model <MODEL>'\n")
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        env = {"PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}"}
        r = sh("./aidlc harness flags --json", d, env=env, check=False)
        rows = json.loads(r.stdout[r.stdout.index("["):])
        cx = next(x for x in rows if x["adapter"] == "codex")
        self.assertFalse(cx["ok"])
        self.assertIn("--sandbox", cx["missing"])
        self.assertNotEqual(r.returncode, 0)

    def test_b16_docker_not_auto_picked_and_secrets_masked(self):
        """Found on GitHub's runners: with Docker installed, auto mode ran every agent in python:3.12-slim (no git,
        no agent CLI, host paths missing) and the workdir mount exposed .aidlc.local/identity.key."""
        d = make_repo()
        r = py(d, textwrap.dedent("""
            import sandbox, json
            from pathlib import Path
            sandbox.backends = lambda refresh=False: ['docker', 'ns', 'rlimit']
            out = {'auto': sandbox.best_backend()}
            sandbox.settings_orig = sandbox.settings
            sandbox.settings = lambda: {**sandbox.settings_orig(), 'image': 'my/agent:1'}
            out['with_image'] = sandbox.best_backend()
            wd = Path('.').resolve()
            (wd / '.aidlc.local').mkdir(exist_ok=True)
            (wd / '.aidlc.local/identity.key').write_text('k')
            prof = sandbox.settings()['profiles']['S2']
            out['docker'] = sandbox.build_command('true', 'docker', prof, wd, {}, 'none')
            out['bwrap'] = sandbox.build_command('true', 'bwrap', prof, wd, {'HOME': '/tmp/h'}, 'none')
            print(json.dumps(out))
        """))
        out = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(out["auto"], "ns", r.stderr)
        self.assertEqual(out["with_image"], "docker")
        self.assertIn("/dev/null:/work/.aidlc.local/identity.key:ro", out["docker"])
        i = out["bwrap"].index("/dev/null")
        self.assertTrue(out["bwrap"][i + 1].endswith(".aidlc.local/identity.key"))



class TestPortability(unittest.TestCase):
    def test_b17_cp1252_console_does_not_crash(self):
        d = make_repo()
        env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
        env.pop("PYTHONUTF8", None)
        r = subprocess.run([sys.executable, ".aidlc/cli/aidlc.py", "doctor"], cwd=d, env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        self.assertNotIn("UnicodeEncodeError", r.stderr, r.stderr[-800:])
        self.assertIn("git repository", r.stdout)

    def test_b17_scrub_covers_macos_private_paths(self):
        d = make_repo()
        r = py(d, textwrap.dedent("""
            import support
            from pathlib import Path
            support.ROOT = Path('/private/var/folders/xy/T/repo')
            print(support.scrub('a /var/folders/xy/T/repo/x b /private/var/folders/xy/T/repo/y'))
        """))
        self.assertEqual(r.stdout.strip(), "a <repo>/x b <repo>/y", r.stderr)

    def test_b17_every_backend_gets_a_private_home(self):
        d = make_repo()
        r = py(d, textwrap.dedent("""
            import sandbox, json
            print(json.dumps(sandbox.run('echo "H=$HOME"', 'S2', timeout=10, backend='rlimit')))
        """))
        out = json.loads(r.stdout.strip().splitlines()[-1])["output"]
        home = out.split("H=", 1)[1].splitlines()[0].strip()
        self.assertTrue(home, out)
        self.assertNotEqual(home, os.path.expanduser("~"))

    def test_b17_z_timestamps_and_snapshot_restore_without_data_filter(self):
        d = make_repo()
        r = py(d, textwrap.dedent("""
            import tarfile, dr, extras, drift
            from datetime import datetime
            # what 3.9/3.10 do with a trailing Z: refuse it, so the code must convert before parsing
            src = open(extras.__file__).read() + open(drift.__file__).read()
            print('raw-Z-left' if 'fromisoformat(code_mod)' in src or 'fromisoformat(mod)' in src else 'ok')
            dr.snapshot()
        """))
        self.assertIn("ok", r.stdout, r.stderr)
        snap = r.stdout.split("snapshot ", 1)[1].split()[0]
        c = d / ".aidlc/config.json"
        orig = c.read_text()
        c.write_text("{}")
        r = py(d, f"import tarfile, dr\nif hasattr(tarfile, 'data_filter'): del tarfile.data_filter\ndr.restore({snap!r})")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(c.read_text(), orig)

class TestOneLineInstaller(unittest.TestCase):
    def test_f8_get_sh_installs_from_a_tarball(self):
        from test_framework import KIT
        get = KIT.parent / "get.sh"
        if not get.exists() or not (KIT / "install.sh").exists():
            self.skipTest("get.sh lives at the root of the aidlc repository, not in an installed kit")
        tmp = Path(tempfile.mkdtemp(prefix="aidlc-get-"))
        tar = tmp / "aidlc.tar.gz"
        sh(f"tar -czf aidlc.tar.gz --exclude=.git --exclude=__pycache__ -C {KIT.parent.as_posix()} aidlc-kit", tmp)
        repo = tmp / "repo"
        repo.mkdir()
        (repo / "README.md").write_text("# mine\n")
        sh("git init -q", repo)
        r = sh(f"bash {get} --dir {repo}", tmp, env={"AIDLC_TARBALL": tar.as_posix()})
        self.assertIn("verified", r.stdout)
        self.assertTrue((repo / "aidlc").exists() and (repo / ".aidlc/VERSION").exists())
        self.assertTrue((repo / "README.md").read_text().startswith("# mine"), "an existing file is never replaced")
        r = sh(f"bash {get} --dir {tmp / 'nope'}", tmp, env={"AIDLC_TARBALL": tar.as_posix()}, check=False)
        self.assertNotEqual(r.returncode, 0)


class TestInstallProfiles(unittest.TestCase):
    def _install(self, profile: str | None) -> Path:
        from test_framework import KIT
        if not (KIT / "install.sh").exists():
            self.skipTest("install profiles are tested from the kit source")
        d = Path(tempfile.mkdtemp(prefix=f"aidlc-prof-{profile or 'default'}-"))
        sh("git init -q", d)
        sh(f"bash {(KIT / 'install.sh').as_posix()} {'--profile ' + profile if profile else ''} .", d)
        return d

    def test_f10_solo_profile_is_smaller_and_still_works(self):
        d = self._install("solo")
        self.assertEqual((d / ".aidlc/kit/profile").read_text().strip(), "solo")
        for p in ("CONTRIBUTING.md", "CODE_OF_CONDUCT.md", ".github/CODEOWNERS", ".aidlc/enterprise", ".aidlc/tests"):
            self.assertFalse((d / p).exists(), f"solo leaves out {p}")
        for p in ("aidlc", "AGENTS.md", ".aidlc/cli/aidlc.py", ".aidlc/policy/guard.py", ".claude/settings.json"):
            self.assertTrue((d / p).exists(), f"solo keeps {p}")
        r = sh("./aidlc self-test", d, check=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("--profile team", r.stdout)
        sh("git add -A && git -c user.email=t@t -c user.name=t commit -qm init", d)
        r = sh("./aidlc try", d, check=False)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        self.assertIn("7/7", r.stdout)
        sh(f"bash .aidlc/kit/src/install.sh . ", d, check=False)          # a reinstall with no flag keeps the profile
        self.assertEqual((d / ".aidlc/kit/profile").read_text().strip(), "solo")

    def test_f10_regulated_profile_takes_gate2_from_prs(self):
        d = self._install("regulated")
        self.assertTrue((d / "CONTRIBUTING.md").exists())
        self.assertEqual(json.loads((d / ".aidlc/config.json").read_text())["approval"]["source"], "pr")
        sh("./aidlc init", d)                                           # init keeps the setting while adding gates
        cfg = json.loads((d / ".aidlc/config.json").read_text())
        self.assertEqual(cfg["approval"]["source"], "pr")
        self.assertTrue(cfg.get("gates"))

    def test_f10_default_is_team_and_bad_profile_refused(self):
        d = self._install(None)
        self.assertEqual((d / ".aidlc/kit/profile").read_text().strip(), "team")
        self.assertTrue((d / ".aidlc/tests").is_dir())
        from test_framework import KIT
        r = sh(f"bash {(KIT / 'install.sh').as_posix()} --profile tiny .", d, check=False)
        self.assertNotEqual(r.returncode, 0)

    def test_f10_installer_and_upgrader_skip_the_same_files(self):
        import re
        from test_framework import KIT
        if not (KIT / "install.sh").exists():
            self.skipTest("needs the kit source")
        m = re.search(r"SOLO_SKIP_RE='([^']+)'", (KIT / "install.sh").read_text())
        sys.path.insert(0, str(KIT / ".aidlc" / "cli"))
        import lifecycle
        self.assertEqual(m.group(1), lifecycle.PROFILE_SKIP["solo"])
        solo = {s for s, _ in lifecycle.kit_files(KIT, "solo")}
        team = {s for s, _ in lifecycle.kit_files(KIT, "team")}
        self.assertTrue(solo < team)
        self.assertNotIn("CONTRIBUTING.md", solo)


class TestPrdImport(unittest.TestCase):
    def test_f11_inception_start_from_a_prd(self):
        d = make_repo()
        prd = d / "docs-prd.md"
        prd.write_text("# Recipe app\n## Background\nCooks lose recipes in chats.\n## Target users\nFamilies.\n"
                       "## Goals\n- save from a link\n## Success metrics\n100 weekly families by March.\n")
        r = sh(f"./aidlc inception start --type consumer --file {prd.name}", d)
        self.assertIn("imported", r.stdout)
        idea = (d / "IDEA.md").read_text()
        self.assertIn("Cooks lose recipes in chats.", idea)
        self.assertIn("100 weekly families by March.", idea)
        self.assertIn("## Why now\n<fill:", idea, "a section the PRD does not cover stays a question")
        self.assertTrue((d / "inception/source-prd.md").exists())
        r = sh(f"./aidlc inception start --file {prd.name}", d, check=False)    # never overwrites IDEA.md
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()

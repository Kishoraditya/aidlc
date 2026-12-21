"""v3.5: fixes from the first pilot feedback (AIDLC-FEEDBACK.md, KIT-CHANGES.md) and the fast lane.

Each test drives the real CLI (or the real module) in a throwaway repository and asserts behaviour.
Feature ids per test are in cli/features.py COVERAGE (section 51)."""
from __future__ import annotations

import importlib
import json
import os
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_framework import AGENT, KIT, fill_task, make_repo, sh  # noqa: E402

CLI = KIT / ".aidlc" / "cli"
SCRIPTS = KIT / ".aidlc" / "scripts"


def py(d: Path, code: str, env: dict | None = None) -> subprocess.CompletedProcess:
    """Run python with the repo's own CLI modules importable, inside repo d."""
    pre = f"import sys; sys.path.insert(0, '.aidlc/cli'); sys.path.insert(0, '.aidlc/scripts')\n"
    return subprocess.run([sys.executable, "-c", pre + code], cwd=d, capture_output=True, text=True, env={**os.environ, **(env or {})})


def tasks(d: Path, specs: list[tuple[str, str, str]], extra: dict | None = None) -> None:
    """Create + fill + approve (Gate 1) tasks: (title, touches, verify-cmd)."""
    for i, (title, touches, verify) in enumerate(specs, 1):
        flags = (extra or {}).get(i, "")
        sh(f"./aidlc task new --title '{title}' --touches '{touches}' {flags}", d)
    have = sorted(p.name for p in (d / ".aidlc/state/tasks").iterdir() if p.name.startswith("TASK-"))
    for tid, (title, _t, verify) in zip(have[-len(specs):], specs):
        fill_task(d, tid, f"{title} so the team can use it.", [
            (f"WHEN it is built THE repo SHALL contain it ({tid})", "happy", verify),
            (f"IF it is missing THEN THE check SHALL fail ({tid})", "failure", f"test -n {tid}")])
    sh("git add -A && git commit -qm plan && ./aidlc approve plan all --by human:lead --yes && git add -A && git commit -qm gate1", d)


class TestPortability(unittest.TestCase):
    """KC-1..5, KC-10, P1–P5: Windows and mixed-OS teams."""

    def test_v01_bash_exe_skips_the_wsl_stub(self):
        """P1/KC-1: on Windows, never pick System32\\bash.exe (WSL launcher); prefer Git Bash; AIDLC_BASH wins."""
        sys.path.insert(0, str(SCRIPTS))
        import aidlc_lib as al
        importlib.reload(al)
        import tempfile
        tmp = Path(tempfile.mkdtemp())
        sys32, git = tmp / "Windows" / "System32", tmp / "Git" / "bin"
        for p in (sys32, git):
            p.mkdir(parents=True, exist_ok=True)
            (p / "bash.exe").write_text("")
        old = (al.WINDOWS, os.environ.get("PATH"), os.environ.pop("AIDLC_BASH", None))
        try:
            al.WINDOWS = True
            os.environ["PATH"] = os.pathsep.join([str(sys32), str(git)])
            got = al.bash_exe()
            self.assertEqual(Path(got), git / "bash.exe")
            os.environ["AIDLC_BASH"] = "/opt/custom/bash"
            self.assertEqual(al.bash_exe(), "/opt/custom/bash")
            os.environ.pop("AIDLC_BASH")
            al.SHELL = False
            self.assertEqual(al.sh("echo hi")[1:], ["-c", "echo hi"])
        finally:
            al.WINDOWS, al.SHELL = old[0], True
            os.environ["PATH"] = old[1] or ""
            if old[2]:
                os.environ["AIDLC_BASH"] = old[2]
        self.assertEqual(al.sh("echo hi"), "echo hi")

    def test_v02_text_io_is_utf8_and_lf(self):
        """P2/P5/KC-2/KC-4: the portable-IO shim makes every text open() UTF-8 with LF, without touching binary or explicit args."""
        d = make_repo()
        r = py(d, "import io, aidlc_lib as al\nseen=[]\norig=io.open\n"
                  "def spy(*a, **k):\n    seen.append((a[1] if len(a)>1 else k.get('mode','r'), a[3] if len(a)>3 else k.get('encoding'), a[5] if len(a)>5 else k.get('newline')))\n    return orig(*a, **k)\n"
                  "io.open = spy\nal.install_portable_io(force=True)\n"
                  "from pathlib import Path\nPath('x.txt').write_text('a→b\\n')\nopen('y.txt','w').write('z')\nopen('z.bin','wb').write(b'1')\n"
                  "open('w.txt','w',newline='\\r\\n').write('q')\nprint(seen)")
        self.assertEqual(r.returncode, 0, r.stderr)
        seen = eval(r.stdout.strip())
        self.assertIn(("w", "utf-8", "\n"), seen)
        self.assertTrue(any(m == "wb" and n is None for m, _e, n in seen))
        self.assertTrue(any(n == "\r\n" for _m, _e, n in seen))               # explicit newline respected
        self.assertEqual((d / "x.txt").read_bytes(), "a→b\n".encode())

    def test_v03_hashes_are_the_same_with_crlf(self):
        """P3/KC-3/KC-5/KC-10: policy hash, stage hash and framework lock ignore CRLF and use POSIX paths."""
        d = make_repo()
        base = py(d, "import core; print(core.policy_hash())").stdout.strip()
        agents = d / "AGENTS.md"
        agents.write_bytes(agents.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(py(d, "import core; print(core.policy_hash())").stdout.strip(), base)
        self.assertEqual(py(d, "import governance as g; print(g.integrity_diff())").stdout.strip(), "[]")   # AGENTS.md is locked
        lock = json.loads((d / ".aidlc/framework.lock").read_text())
        self.assertTrue(all("\\" not in k for k in lock["files"]))
        lock["files"] = {k.replace("/", "\\"): v for k, v in lock["files"].items()}           # a lock written on Windows < 3.5
        (d / ".aidlc/framework.lock").write_text(json.dumps(lock))
        self.assertEqual(py(d, "import governance as g; print(len(g.integrity_diff()))").stdout.strip(), "0")
        (d / "IDEA.md").write_text("# x\n\n## Problem\nA\n")
        h1 = py(d, "import inception_lib as l; print(l.stage_hash('intake'))").stdout.strip()
        (d / "IDEA.md").write_bytes(b"# x\r\n\r\n## Problem\r\nA\r\n")
        self.assertEqual(py(d, "import inception_lib as l; print(l.stage_hash('intake'))").stdout.strip(), h1)

    def test_v04_task_titles_with_any_character(self):
        """A2: task new with '/', '&', '|' in the title works (no sed); a failure leaves no half-made folder."""
        d = make_repo()
        out = sh("./aidlc task new --title 'Wire server/api & db | cache\\\\x' --touches 'server/api.py'", d).stdout
        tid = re.search(r"TASK-\d{4}", out).group(0)
        self.assertIn("title: Wire server/api & db | cache", (d / f".aidlc/state/tasks/{tid}/contract.md").read_text())
        self.assertIn("Created", sh(".aidlc/scripts/new-task.sh 'Fix a/b path parsing' fix 1 S", d).stdout)
        tpl = d / ".aidlc/templates/questions.md"
        tpl.rename(tpl.with_suffix(".bak"))
        p = sh("./aidlc task new --title 'Broken scaffold check' --touches x.py", d, check=False)
        self.assertNotEqual(p.returncode, 0)
        made = sorted(x.name for x in (d / ".aidlc/state/tasks").iterdir())
        self.assertEqual(len([m for m in made if m.startswith("TASK-")]), 2)            # nothing half-made left behind

    def test_v05_gitattributes_exec_bits_and_pre_push(self):
        """P3/P4/R1: LF in .gitattributes; exec bits in git's index; an agent cannot push to main, a human can."""
        d = make_repo()
        ga = (d / ".gitattributes").read_text()
        self.assertIn("* text=auto eol=lf", ga)
        self.assertIn(".aidlc/state/ledger.jsonl merge=aidlc-ledger", ga)
        sh("git update-index --chmod=-x aidlc && git commit -qm 'lose exec bit'", d)
        self.assertIn("aidlc", sh("./aidlc git-setup", d).stdout)
        self.assertTrue(sh("git ls-files -s aidlc", d).stdout.startswith("100755"))
        hook = d / ".git/hooks/pre-push"
        self.assertTrue(hook.exists())
        remote = Path(str(d) + "-remote.git")
        sh(f"git init -q --bare -b main {remote} && git remote add origin {remote}", d)
        p = sh("git push -q origin HEAD:main", d, env=AGENT, check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("may not push to 'main'", p.stderr)
        self.assertEqual(sh("git push -q origin HEAD:refs/heads/feat/x", d, env=AGENT, check=False).returncode, 0)
        self.assertEqual(sh("git push -q origin HEAD:main", d, check=False).returncode, 0)


class TestOwnGates(unittest.TestCase):
    """G1–G6, KC-6..8: the kit passes its own gates on a fresh install."""

    def test_v06_workflows_parse_pinned_no_expressions_in_run(self):
        """G1/G2: one run-or-uses per step, every action pinned to a 40-char SHA, no ${{ }} inside run scripts."""
        for wf in sorted((KIT / ".github/workflows").glob("*.yml")):
            text = wf.read_text()
            for m in re.finditer(r"uses:\s*([^\s#]+)", text):
                self.assertRegex(m.group(1), r"@[0-9a-f]{40}$", f"{wf.name}: {m.group(1)} not pinned")
            steps = re.split(r"\n\s{6}- ", text.split("steps:", 1)[1]) if "steps:" in text else []
            for block in re.split(r"\n\s{6}- (?=name:|uses:|run:)", text):
                self.assertLessEqual(len(re.findall(r"^\s+run:", block, re.M)) + block.startswith("run:"), 1, f"{wf.name}: two run: keys")
            for m in re.finditer(r"^(\s+)run: \|\n((?:\1  .*\n?)+)", text, re.M):
                self.assertNotIn("${{", m.group(2), f"{wf.name}: expression inside a run script")
            for m in re.finditer(r"^\s+run: (?!\|)(.+)$", text, re.M):
                self.assertNotIn("${{", m.group(1), f"{wf.name}: expression inside run")
            self.assertTrue(steps or "jobs:" in text)
        aidlc = (KIT / ".github/workflows/aidlc.yml").read_text()
        self.assertIn("python3 .aidlc/scripts/check-aidlc.py", aidlc)
        self.assertIn("github.event.repository.private == false", aidlc)              # G5: dependency review on public repos only
        self.assertRegex(aidlc, r"if: github.event_name == 'workflow_dispatch'\n\s+run: pip install pytest -q && ./aidlc self-test")

    def test_v07_fresh_install_passes_its_own_gates(self):
        """G-principle: right after install + init, the kit's own CI gates are green (the first pilot's were not)."""
        d = make_repo()
        for c in ("ledger verify", "kit verify", "extensions verify", "scan secrets --all", "scan pii --all", "audit", "arch check", "lint",
                  "policy test", "instructions --check", "data verify", "quality tests", "approval check"):
            p = sh(f"./aidlc {c}", d, check=False)
            self.assertEqual(p.returncode, 0, f"`aidlc {c}` fails on a fresh install:\n{p.stdout[-800:]}{p.stderr[-400:]}")
        fixtures = (KIT / ".aidlc/tests").read_text() if False else "".join(p.read_text() for p in (KIT / ".aidlc/tests").glob("*.py"))
        self.assertIsNone(re.search(r"AKIA[A-Z0-9]{16}|ghp_[A-Za-z0-9]{36}", fixtures))   # G3: fixtures built at runtime

    def test_v08_identity_and_pii(self):
        """KC-8/G4: the ledger records human:<name>, not an email; the PII scan ignores the signer field by schema."""
        d = make_repo()
        sh("git config user.email real.person@company.com && git config user.name 'Asha Rao'", d)
        sh("./aidlc pause && ./aidlc unpause --by human:asha --yes", d, check=False)
        self.assertEqual(py(d, "import core; print(core.human_identity())").stdout.strip(), "human:asha-rao")
        log = d / ".aidlc/state/logs/x.jsonl"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text('{"by": "someone@corp.com", "note": "ok"}\n{"note": "mail me at leak@corp.com"}\n')
        out = sh("./aidlc scan pii .aidlc/state/logs/x.jsonl", d, check=False).stdout
        self.assertIn("x.jsonl:2", out)
        self.assertNotIn("x.jsonl:1", out)

    def test_v09_governance_split_under_size_rule(self):
        """G6: no kit module over the kit's own 800-line rule."""
        big = {p.name: sum(1 for _ in p.open()) for p in CLI.glob("*.py")}
        self.assertFalse({k: v for k, v in big.items() if v > 800}, big)


class TestLedger(unittest.TestCase):
    def test_v10_union_fork_rebase_and_merge_driver(self):
        """S2/KC-9: a forked ledger is repaired by `ledger rebase`; with the driver, a real merge never forks it."""
        d = make_repo()
        sh("git switch -q -c side", d)
        py(d, "import integrity as i; i.ledger_append('note', 'side', {'n': 1}); i.ledger_append('note', 'side', {'n': 2})")
        sh("git add -A && git commit -qm side", d)
        sh("git switch -q main", d)
        py(d, "import integrity as i; i.ledger_append('approval', 'main', {'n': 3})")
        sh("git add -A && git commit -qm main", d)
        self.assertIn("ledger merge %O %A %B", sh("git config merge.aidlc-ledger.driver", d).stdout)
        sh("git merge -q --no-edit side", d)
        v = py(d, "import integrity as i; r=i.ledger_verify(quiet=True); print(r['ok'], r['entries'])").stdout.split()
        self.assertEqual(v[0], "True")
        rows = [json.loads(x) for x in (d / ".aidlc/state/ledger.jsonl").read_text().splitlines()]
        self.assertEqual(sum(1 for r in rows if r.get("subject") in {"side", "main"}), 3)
        self.assertTrue(all(r.get("rechained_from") for r in rows if r.get("subject") == "side"))
        self.assertFalse(rows[[r.get("subject") for r in rows].index("main")].get("rechained_from"))   # main's entry untouched
        # a union-merged (forked) ledger is repaired by `ledger rebase`
        txt = (d / ".aidlc/state/ledger.jsonl").read_text().splitlines()
        forked = txt[:-2] + [json.dumps({**json.loads(txt[-2]), "seq": 99})] if False else txt
        head = [json.loads(x) for x in txt]
        fork = dict(head[-1])
        fork["subject"], fork["prev"] = "fork", head[-2]["prev"]
        body = {k: v for k, v in fork.items() if k != "chk"}
        sys.path.insert(0, str(CLI))
        fork["chk"] = py(d, f"import integrity as i, json; b=json.loads({json.dumps(json.dumps(body))}); print(i.sha(b['prev'] + i.canonical(b))[:32])").stdout.strip()
        (d / ".aidlc/state/ledger.jsonl").write_text("\n".join(txt + [json.dumps(fork)]) + "\n")
        self.assertEqual(sh("./aidlc ledger verify", d, check=False).returncode, 1)
        out = sh("./aidlc ledger rebase --prefer none", d).stdout
        self.assertIn("re-chained", out)
        self.assertEqual(sh("./aidlc ledger verify", d).returncode, 0)


class TestFast(unittest.TestCase):
    def test_v11_waves_order_overlap_and_speedup(self):
        """Waves: dependencies go later, overlapping touches split, parallel_safe:false alone; serial vs parallel."""
        d = make_repo()
        tasks(d, [("Create the alpha parser", "src/a.py", "test -f src/a.py"), ("Build beta exporter tool", "src/b.py", "test -f src/b.py"),
                  ("Rename alpha internals", "src/a.py", "test -f src/a.py"), ("Wire gamma into CLI", "src/c.py", "test -f src/c.py")],
              {4: "--blocked-by TASK-0001"})
        w = json.loads(sh("./aidlc waves --json", d).stdout)
        ids = [[x["id"] for x in wave] for wave in w["waves"]]
        self.assertEqual(ids[0], ["TASK-0001", "TASK-0002"])
        self.assertIn(["TASK-0003"], ids)
        self.assertGreater(ids.index(["TASK-0004"]) if ["TASK-0004"] in ids else 99, 0)
        self.assertEqual(w["serial_mandates"], 4)
        self.assertLess(w["parallel_mandates"], 4)

    def test_v12_fast_batch_interactive_one_commit_one_pr_one_approval(self):
        """Fast lane: one branch, gates once, acceptance per task, one state commit, batch PR passes CI, one approval."""
        d = make_repo()
        tasks(d, [("Create the alpha parser", "src/calc/a.py,tests/test_a.py", "test -f src/calc/a.py"),
                  ("Build beta exporter tool", "src/calc/b.py,tests/test_b.py", "test -f src/calc/b.py"),
                  ("Rename alpha internals", "src/calc/a.py", "test -f src/calc/a.py")])
        p = sh("./aidlc fast --max 5", d, env=AGENT)
        bid = re.search(r"BATCH-\d{8}-[0-9a-f]{4}", p.stdout).group(0)
        self.assertIn("TASK-0003 (touches overlap with the batch", p.stdout)
        self.assertTrue((d / f".aidlc/state/batches/{bid}.md").exists())
        self.assertEqual(sh("git rev-parse --abbrev-ref HEAD", d).stdout.strip(), f"aidlc/{bid.lower()}")
        st = json.loads(sh("./aidlc board --json --no-html", d).stdout)
        inprog = [c["id"] for col in st["columns"] if col["id"] == "in_progress" for c in col["cards"]]
        self.assertEqual(sorted(inprog), ["TASK-0001", "TASK-0002"])
        (d / "src/calc/a.py").write_text("A = 1\n")
        (d / "src/calc/b.py").write_text("B = 1\n")
        sh("git add src && git commit -qm 'feat: a and b'", d)
        before = int(sh("git rev-list --count HEAD", d).stdout)
        out = sh("./aidlc fast", d, env=AGENT).stdout
        self.assertIn("gates ran once for the batch", out)
        self.assertEqual(int(sh("git rev-list --count HEAD", d).stdout) - before, 1)            # exactly one state commit
        self.assertIn(f"[{bid}]", sh("git log -1 --format=%s", d).stdout)
        for tid in ("TASK-0001", "TASK-0002"):
            ver = json.loads((d / f".aidlc/state/tasks/{tid}/verification.json").read_text())
            self.assertTrue(ver["verified"])
            self.assertEqual(ver["batch"], bid)
        v2 = json.loads((d / ".aidlc/state/tasks/TASK-0002/verification.json").read_text())
        self.assertTrue(all(g.get("shared_from") == "TASK-0001" for g in v2["gates"]))            # gates reused, not rerun
        body = sh(f"./aidlc pr body {bid}", d).stdout
        for s in ("Steps / tasks covered", "Files changed", "Test report", "TASK-0001", "TASK-0002"):
            self.assertIn(s, body)
        env = {"PR_TITLE": f"feat: two tasks [{bid}]", "PR_BODY": body, "HEAD_REF": f"aidlc/{bid.lower()}",
               "CHANGED_FILES": sh("git diff --name-only main", d).stdout}
        self.assertIn("checks passed for TASK-0001, TASK-0002", sh("python3 .aidlc/scripts/check-aidlc.py", d, env=env).stdout)
        p = sh(f"./aidlc approve {bid} --by human:lead --yes", d, env=AGENT, check=False)
        self.assertNotEqual(p.returncode, 0)                                                     # agents cannot approve
        sh(f"./aidlc approve {bid} --by human:lead --yes", d)
        self.assertIn("approved", sh("./aidlc fast status", d).stdout)
        self.assertEqual(json.loads((d / ".aidlc/state/tasks/TASK-0001/approval-binding.json").read_text())["by"], "human:lead")

    def test_v13_fast_eligibility_drop_and_failing_task(self):
        """L/R stay out of the fast lane (balanced, limit M since v4); a failing task blocks the batch until fixed or dropped."""
        d = make_repo()
        tasks(d, [("Create the alpha parser", "src/a.py", "test -f src/a.py"), ("Build beta exporter tool", "src/b.py", "test -f src/b.py"),
                  ("Risky payments refactor", "src/pay.py", "test -f src/pay.py")], {3: "--risk L"})
        p = sh("./aidlc fast", d, env=AGENT)
        self.assertIn("TASK-0003 (risk L is above the fast-lane limit M)", p.stdout)
        (d / "src").mkdir(exist_ok=True)
        (d / "src/a.py").write_text("A = 1\n")
        sh("git add src && git commit -qm a", d)
        out = sh("./aidlc fast", d, env=AGENT, check=False)
        self.assertEqual(out.returncode, 2)
        self.assertIn("❌ TASK-0002", out.stdout)
        self.assertIn("./aidlc fast drop TASK-0002", out.stdout)
        sh("./aidlc fast drop TASK-0002", d, env=AGENT)
        self.assertEqual(json.loads(sh("./aidlc board --json --no-html", d).stdout)["columns"][1]["cards"][0]["id"] if False else
                         py(d, "import core; print(core.task_status('TASK-0002'))").stdout.strip(), "ready")
        self.assertEqual(sh("./aidlc fast", d, env=AGENT).returncode, 0)                        # the rest of the batch goes through

    def test_v14_fast_headless_parallel_worktrees(self):
        """Headless: each task built in its own worktree at the same time, merged into the batch branch, then verified."""
        d = make_repo()
        names = ["alpha", "beta", "gamma"]
        titles = ["Create the alpha parser", "Build beta exporter tool", "Add gamma rate limiter"]
        tasks(d, [(t, f"src/calc/{n}.py", f"grep -q {n} src/calc/{n}.py") for n, t in zip(names, titles)])
        (d / "fake_agent.py").write_text("import os, pathlib, time\nt = os.environ['AIDLC_TASK']\nn = {'TASK-0001': 'alpha', 'TASK-0002': 'beta', "
                                         "'TASK-0003': 'gamma'}[t]\ntime.sleep(2)\npathlib.Path(f'src/calc/{n}.py').write_text(f'NAME = {n!r}\\n')\n")
        loc = d / ".aidlc.local/config.json"
        cfg = json.loads(loc.read_text()) if loc.exists() else {}
        cfg.update({"agents": {"fake": {"command": "python3 fake_agent.py", "roles": ["builder"], "timeout_s": 120, "registry_id": "claude"}},
                    "default_agent": "fake"})
        loc.parent.mkdir(exist_ok=True)
        loc.write_text(json.dumps(cfg))
        sh("git add -A && git commit -qm 'agent'", d)      # default policy: S runs at L2 (sandbox S2); L3 would need an egress proxy
        t0 = time.time()
        out = sh("./aidlc fast --run --parallel 3", d).stdout
        took = time.time() - t0
        self.assertEqual(out.count("built and merged"), 3, out)
        self.assertIn("3 task(s) verified", out)
        self.assertLess(took, 3 * 2 + 25)                       # parallel: not 3 × the agent time plus overhead
        log = sh("git log --format=%s", d).stdout
        self.assertEqual(log.count("(fast lane)"), 3)
        self.assertFalse((d / ".aidlc.local/worktrees").exists() and any((d / ".aidlc.local/worktrees").rglob("*.py")))

    def test_v15_failed_headless_build_is_not_reported_verified(self):
        """Regression: when every build fails, the batch says so (it once reported them verified)."""
        d = make_repo()
        tasks(d, [("Create the alpha parser", "src/calc/alpha.py", "test -f src/calc/alpha.py")])
        loc = d / ".aidlc.local/config.json"
        cfg = json.loads(loc.read_text()) if loc.exists() else {}
        cfg.update({"agents": {"fake": {"command": "python3 -c 'import sys; sys.exit(3)'", "roles": ["builder"], "timeout_s": 60,
                                        "registry_id": "claude"}}, "default_agent": "fake"})
        loc.parent.mkdir(exist_ok=True)
        loc.write_text(json.dumps(cfg))
        out = sh("./aidlc fast --run", d, check=False)
        self.assertNotEqual(out.returncode, 0)
        self.assertNotIn("verified, one state commit", out.stdout)
        self.assertIn("no task could be verified", out.stdout)


class TestAutonomy(unittest.TestCase):
    def test_v16_policy_presets_caps_and_human_only(self):
        """Autonomy per risk class: presets, lowest cap wins, L/R never auto-approved, R ≤ L2, agents cannot change it."""
        d = make_repo()
        out = sh("./aidlc autonomy", d).stdout
        self.assertRegex(out, r"S\s+L2\s+one task → one PR")
        self.assertRegex(out, r"R\s+L0\s+suggest only")
        self.assertNotEqual(sh("./aidlc autonomy preset fast --by human:lead --yes", d, env=AGENT, check=False).returncode, 0)
        out = sh("./aidlc autonomy preset fast --by human:lead --yes", d).stdout
        self.assertIn("preset 'fast'", out)
        self.assertRegex(out, r"XS\s+L4\s+autonomous loop within budget\s+yes\s+yes")         # XS auto-approved under 'fast'
        p = sh("./aidlc autonomy set --auto-approve S,L --by human:lead --yes", d, check=False)
        self.assertIn("cannot auto-approve L", p.stdout + p.stderr)
        p = sh("./aidlc autonomy set --risk R --level L3 --by human:lead --yes", d, check=False)
        self.assertIn("never runs above L2", p.stdout + p.stderr)
        sh("./aidlc autonomy set --max L2 --by human:lead --yes", d)
        sh("./aidlc task new --title 'Small doc fix' --touches docs/x.md --risk XS", d)
        out = sh("./aidlc autonomy explain TASK-0001", d).stdout
        self.assertIn("effective autonomy L2", out)
        self.assertRegex(out, r"→ repository cap\s+L2")
        sh("./aidlc autonomy task TASK-0001 --level L1 --by human:lead --yes", d)
        self.assertIn("fast lane: no (the contract asks for L1", sh("./aidlc autonomy explain TASK-0001", d).stdout)
        led = (d / ".aidlc/state/ledger.jsonl").read_text()
        self.assertGreaterEqual(led.count('"kind": "policy"'), 3)


class TestPipelineFixes(unittest.TestCase):
    def test_v17_ci_plan_mode_scoped_skips_dependabot(self):
        """C1/R3: plan-only PRs need no TASK id; scoped skips need a justification; Dependabot is skipped."""
        d = make_repo()
        sh("./aidlc task new --title 'Plan a thing' --touches src/x.py", d)
        fill_task(d, "TASK-0001", "Plan it.", [("WHEN x THE y SHALL z", "happy", "true"), ("IF a THEN THE b SHALL c", "failure", "true")])
        chk = lambda **e: sh("python3 .aidlc/scripts/check-aidlc.py", d, env={"PR_BODY": "## Steps / tasks covered\n- TASK-0001", **e}, check=False)  # noqa
        files = ".aidlc/state/tasks/TASK-0001/contract.md\n.aidlc/state/tasks/TASK-0001/acceptance.json"
        p = chk(PR_TITLE="plan: add TASK work", CHANGED_FILES=files, HEAD_REF="plan/x")
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("plan-only PR", p.stdout)
        fill_task(d, "TASK-0001", "Plan it.", [("WHEN x THE y SHALL z", "happy", "true")])
        self.assertIn("needs a happy and a failure criterion", chk(PR_TITLE="plan: x", CHANGED_FILES=files, HEAD_REF="plan/x").stdout)
        p = chk(PR_TITLE="fix: thing [aidlc-skip:test-report]", CHANGED_FILES="src/x.py", HEAD_REF="fix/TASK-0001")
        self.assertIn("Skip-justification", p.stdout)
        p = chk(PR_TITLE="fix: thing [aidlc-skip:everything]", CHANGED_FILES="src/x.py", HEAD_REF="fix/TASK-0001")
        self.assertIn("unknown skip scope", p.stdout)
        p = sh("python3 .aidlc/scripts/check-aidlc.py", d, env={"PR_TITLE": "Bump x", "PR_BODY": "", "HEAD_REF": "dependabot/pip/x",
                                                                  "CHANGED_FILES": "requirements.txt"}, check=False)
        self.assertEqual(p.returncode, 0)

    def test_v18_placeholders_cwd_rc5_and_network(self):
        """C2: quoting '<fill' is fine; C3: pytest exit 5 passes with a note; A3: gate cwd; A4: network = unavailable."""
        d = make_repo()
        sh("./aidlc task new --title 'Quote placeholders in docs' --touches 'docs/x.md'", d)
        fill_task(d, "TASK-0001", "Docs explain the '<fill' marker.", [
            ("WHEN docs mention '<fill THE linter SHALL accept it", "happy", "grep -q '<fill' README.md || true"),
            ("IF a template slot is left unfilled THEN THE plan SHALL be refused", "failure", "true")])
        self.assertTrue(py(d, "import governance as g, core; print(g._plan_ready(core.load_all_tasks()['TASK-0001']))").stdout.strip() == "True")
        fill_task(d, "TASK-0001", "x", [("WHEN <trigger> THE <system> SHALL <response>", "happy", "true"), ("IF x THEN THE y SHALL z", "failure", "true")])
        self.assertEqual(py(d, "import governance as g, core; print(g._plan_ready(core.load_all_tasks()['TASK-0001']))").stdout.strip(), "False")
        (d / "sub").mkdir()
        (d / "emptytests").mkdir()
        (d / "sub/marker.txt").write_text("here\n")
        r = py(d, "import verify as v, json\nfrom pathlib import Path\nprint(json.dumps([v.run_gate('TASK-0001', g, Path('.'), 0)['result'] for g in ["
                  "{'name':'cwd','cmd':'test -f marker.txt','cwd':'sub'},"
                  "{'name':'notests','cmd':'python3 -m pytest -q emptytests -p no:cacheprovider'},"
                  "{'name':'net','cmd':'python3 -c \"import sys; print(\\'curl: (6) Could not resolve host: semgrep.dev\\'); sys.exit(2)\"'}]]))")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout.strip().splitlines()[-1]), ["pass", "pass", "unavailable"])

    def test_v19_resume_gate_commits_sync_and_status_actions(self):
        """A1: a finished task's run is never resumed; S1: one state commit per task; A8: sync settles integrated;
        H7: status lists the actions that raise readiness; H5: the approval message carries the --explain template when needed."""
        d = make_repo()
        tasks(d, [("Add subtract operation", "src/calc/ops.py,tests/test_ops.py", "test -f src/calc/ops.py")])
        before = int(sh("git rev-list --count HEAD", d).stdout)
        sh("./aidlc build-and-test next", d, env=AGENT)
        (d / "src/calc/ops.py").write_text((d / "src/calc/ops.py").read_text() + "\n\ndef sub(a, b):\n    return a - b\n")
        sh("git add -A src && git commit -qm 'feat: sub' --no-verify", d)
        out = sh("./aidlc build-and-test next", d, env=AGENT).stdout
        self.assertIn("VERIFIED", out)
        state_commits = [l for l in sh(f"git log --format=%s -n {int(sh('git rev-list --count HEAD', d).stdout) - before}", d).stdout.splitlines()
                         if l.startswith("chore(aidlc)")]
        self.assertEqual(len(state_commits), 1, state_commits)
        runs = list((d / ".aidlc.local/runs").glob("RUN-*.json"))
        j = json.loads(runs[0].read_text())
        j["state"] = "halted"
        runs[0].write_text(json.dumps(j))
        sh("./aidlc approve TASK-0001 --by human:lead --yes --commit", d)
        p = sh("./aidlc build-and-test next", d, env=AGENT, check=False)
        self.assertNotIn("resuming own in-flight task TASK-0001", p.stdout)
        self.assertEqual(json.loads(runs[0].read_text())["state"], "complete")
        br = sh("git rev-parse --abbrev-ref HEAD", d).stdout.strip()
        sh("git add -A && git commit -qm 'state' --no-verify || true", d)
        sh(f"git switch -q main && git merge -q --no-ff --no-edit {br}", d)
        out = sh("./aidlc sync", d).stdout
        self.assertIn("TASK-0001 done", out)
        self.assertNotIn("violation", sh("./aidlc sync", d).stdout)
        sh("./aidlc task new --title 'Another small thing' --touches src/y.py", d)
        self.assertRegex(sh("./aidlc status", d).stdout, r"↑ \+\d+")

    def test_v20_approval_guards_commit_and_binding_survives_main(self):
        """H4/A10: empty or stale approvals are refused with a pull hint and no ledger entry; A6: --commit;
        S3: merging main (unrelated files) keeps the approval; a policy change does not."""
        d = make_repo()
        led0 = (d / ".aidlc/state/ledger.jsonl").read_text() if (d / ".aidlc/state/ledger.jsonl").exists() else ""
        p = sh("./aidlc approve plan all --by human:lead --yes", d, check=False)
        self.assertIn("no draft tasks match", p.stdout + p.stderr)
        self.assertEqual((d / ".aidlc/state/ledger.jsonl").read_text() if (d / ".aidlc/state/ledger.jsonl").exists() else "", led0)
        remote = Path(str(d) + "-r.git")
        sh(f"git init -q --bare -b main {remote} && git remote add origin {remote} && git push -q origin main && git branch -u origin/main", d)
        other = Path(str(d) + "-clone")
        sh(f"git clone -q {remote} {other} && cd {other} && git config user.email o@x.y && git config user.name O && "
           "echo x > NOTE.md && git add NOTE.md && git commit -qm note && git push -q origin main", d)
        sh("git fetch -q", d)
        p = sh("./aidlc approve TASK-0099 --by human:lead --yes", d, check=False)
        self.assertIn("behind origin/main", p.stdout + p.stderr)
        sh("git pull -q --no-rebase", d)
        tasks(d, [("Add subtract operation", "src/calc/ops.py", "test -f src/calc/ops.py")])
        sh("./aidlc build-and-test next", d, env=AGENT)
        (d / "src/calc/ops.py").write_text((d / "src/calc/ops.py").read_text() + "\n# sub\n")
        sh("git add -A src && git commit -qm 'feat: sub' --no-verify", d)
        sh("./aidlc build-and-test next", d, env=AGENT)
        sh("./aidlc approve TASK-0001 --by human:lead --yes --commit", d)
        self.assertIn("approval of TASK-0001", sh("git log -1 --format=%s", d).stdout)
        br = sh("git rev-parse --abbrev-ref HEAD", d).stdout.strip()
        sh(f"cd {other} && echo y > OTHER.md && git add OTHER.md && git commit -qm other && git push -q origin main", d)
        sh(f"git fetch -q && git merge -q --no-edit origin/main", d)
        ok = py(d, "import integrity as i; print(i.check_approval('TASK-0001'))").stdout
        self.assertIn("(True", ok)
        self.assertIn("base moved", ok)
        (d / "AGENTS.md").write_text((d / "AGENTS.md").read_text() + "\nnew rule\n")
        self.assertIn("(False", py(d, "import integrity as i; print(i.check_approval('TASK-0001'))").stdout)
        self.assertEqual(br, sh("git rev-parse --abbrev-ref HEAD", d).stdout.strip())


class TestHumans(unittest.TestCase):
    def test_v21_report_status_backlog_and_board(self):
        """H1/H2/H3: STATUS.md + status.html + generated backlog; the board's draft column matches `status`."""
        d = make_repo()
        tasks(d, [("Create the alpha parser", "src/a.py", "test -f src/a.py")])
        sh("./aidlc task new --title 'Still a draft task' --touches src/z.py", d)
        sh("./aidlc task block TASK-0001 --reason 'waiting for <b>legal</b> sign-off'", d, check=False)
        sh("./aidlc report", d)
        md = (d / "STATUS.md").read_text()
        for s in ("# Status:", "## Blocked and waiting on a decision", "waiting for <b>legal</b>", "## Plan", "Autonomy:"):
            self.assertIn(s, md)
        page = (d / ".aidlc.local/visuals/status.html").read_text()
        self.assertNotIn("<b>legal</b>", page)
        self.assertIn("&lt;b&gt;legal&lt;/b&gt;", page)
        bl = (d / ".aidlc/state/backlog.md").read_text()
        self.assertIn("Generated", bl)
        self.assertNotIn("Fill project-context.md", bl)
        cols = {c["id"]: len(c["cards"]) for c in json.loads(sh("./aidlc board --json --no-html", d).stdout)["columns"]}
        self.assertEqual(cols["draft"], 1)
        self.assertEqual(cols["ready"], 0)

    def test_v22_adr_commands_and_audit_link(self):
        """A5/A9: adr new (any title), human-only accept recorded in the ledger, adr link satisfies the audit."""
        d = make_repo()
        out = sh("./aidlc adr new 'Use server/api & queue'", d).stdout
        aid = re.search(r"ADR-\d{4}", out).group(0)
        self.assertNotEqual(sh(f"./aidlc adr accept {aid} --by human:lead --yes", d, env=AGENT, check=False).returncode, 0)
        sh(f"./aidlc adr accept {aid} --by human:lead --yes", d)
        self.assertIn("accepted", sh("./aidlc adr list", d).stdout)
        self.assertIn('"kind": "adr"', (d / ".aidlc/state/ledger.jsonl").read_text())
        sh("git add -A && git commit -qm 'decisions' --no-verify", d)
        arch = d / ".aidlc/state/architecture.md"
        arch.write_text(arch.read_text() + "\nchange\n")
        sh("git add .aidlc/state/architecture.md && git commit -qm 'architecture tweak' --no-verify", d)
        audit = lambda: sh("./aidlc audit", d, check=False).stdout  # noqa: E731
        self.assertRegex(audit(), r"❌[^\n]*architecture changes reference an ADR")
        sha = sh("git rev-parse HEAD", d).stdout.strip()
        sh(f"./aidlc adr link {sha} {aid} --by human:lead --yes", d)
        self.assertNotRegex(audit(), r"❌[^\n]*architecture changes reference an ADR")

    def test_v23_kit_patch_log_reuses_and_session_defaults(self):
        """Missing #4: kit patches recorded + exported; #5: reuses licences checked at plan --validate; H6: session defaults."""
        d = make_repo()
        f = d / ".aidlc/cli/report.py"
        f.write_text(f.read_text() + "\n# local fix\n")
        self.assertNotEqual(sh("./aidlc kit patch add short", d, check=False).returncode, 0)
        sh("./aidlc kit patch add 'report crashed on Windows paths, so normalise them' --title 'Windows paths in report'", d)
        self.assertIn("KC-1", sh("./aidlc kit patch list", d).stdout)
        sh("./aidlc kit patch export", d)
        exp = (d / ".aidlc.local/KIT-CHANGES.md").read_text()
        self.assertIn("+# local fix", exp)
        self.assertIn("Windows paths in report", exp)
        sh("./aidlc task new --title 'Encrypt chat storage' --touches src/db.py", d)
        fill_task(d, "TASK-0001", "Chats are encrypted at rest.", [("WHEN a chat is saved THE app SHALL encrypt it", "happy", "true"),
                                                                    ("IF the key is missing THEN THE app SHALL refuse", "failure", "true")])
        c = d / ".aidlc/state/tasks/TASK-0001/contract.md"
        c.write_text(re.sub(r"^reuses:.*$", "reuses: [sqlcipher@4.6 (BSD-3-Clause), mongo-thing@1.0 (SSPL-1.0), badentry]", c.read_text(), flags=re.M))
        out = sh("./aidlc plan --validate", d, check=False).stdout
        self.assertIn("mongo-thing under SSPL-1.0 (copyleft)", out)
        self.assertIn("'badentry' must look like name@version", out)
        self.assertNotIn("sqlcipher", out)
        loc = d / ".aidlc.local/config.json"
        cfg = json.loads(loc.read_text()) if loc.exists() else {}
        cfg["session"] = {"model": "claude-opus-5-5", "role": "builder"}
        loc.write_text(json.dumps(cfg))
        r = subprocess.run(["python3", "-c", "import sys; sys.path.insert(0,'.aidlc/cli'); import core, os; core.apply_session_defaults(); "
                                            "print(os.environ.get('AIDLC_MODEL'), os.environ.get('AIDLC_ROLE'))"],
                           cwd=d, capture_output=True, text=True, env={**os.environ, "AIDLC_AGENT": "claude", "AIDLC_MODEL": ""})
        self.assertEqual(r.stdout.split(), ["claude-opus-5-5", "builder"])


class TestUpgrade(unittest.TestCase):
    def test_v24_upgrade_reaches_every_kit_file_and_keeps_edits(self):
        """Upgrades now cover workflows and pointer files (not only .aidlc/): untouched kit files are updated, files the
        project edited get a *.aidlc-new beside them, and the install record follows."""
        import shutil
        import tempfile
        from test_framework import kit_source
        d = make_repo()
        new = Path(tempfile.mkdtemp()) / "kit"
        shutil.copytree(kit_source(), new, ignore=shutil.ignore_patterns(".git", "__pycache__", ".aidlc.local"))
        sys.path.insert(0, str(CLI))
        py(new, "import integrity; from pathlib import Path; integrity.record_history(Path('.'))")      # this release, as shipped
        (d / ".aidlc/kit/installed.json").unlink()                                       # like a repo installed before v3.5
        (new / ".github/workflows/aidlc-agent.yml").write_text((new / ".github/workflows/aidlc-agent.yml").read_text() + "# v-next\n")
        (new / "CLAUDE.md").write_text((new / "CLAUDE.md").read_text() + "\nkit v-next line\n")
        v = (new / ".aidlc/VERSION").read_text().strip().split(".")
        (new / ".aidlc/VERSION").write_text(f"{v[0]}.{v[1]}.{int(v[2]) + 1}\n")
        (new / "KIT_MANIFEST.json").unlink(missing_ok=True)
        sh(f"./aidlc kit manifest {new}", d)
        (d / "CLAUDE.md").write_text((d / "CLAUDE.md").read_text() + "\nour own project rule\n")
        sh("git add -A && git commit -qm 'our edit'", d)
        out = sh(f"./aidlc upgrade --from {new}", d).stdout
        self.assertIn("# v-next", (d / ".github/workflows/aidlc-agent.yml").read_text())      # untouched kit file: updated
        self.assertIn("our own project rule", (d / "CLAUDE.md").read_text())                   # edited file: kept
        self.assertIn("kit v-next line", (d / "CLAUDE.md.aidlc-new").read_text())               # … with the new version beside it
        inst = json.loads((d / ".aidlc/kit/installed.json").read_text())["files"]
        self.assertIn(".github/workflows/aidlc-agent.yml", inst)
        self.assertTrue(out)


if __name__ == "__main__":
    unittest.main()

"""tryout.py: `aidlc try`, a ten-minute guided run of one governed change in a throwaway sample repository (v4.1).

Why: a first user decides in minutes whether a tool is worth learning. Before v4.1 the first run was clone, install,
init, then reading docs to find out what a "governed change" even looks like. `aidlc try` shows the whole loop on a
bundled sample (a tiny calculator with tests), without a model, an API key, network access or any change to your repo:

    ./aidlc try                 narrated run in a temp folder, deleted afterwards
    ./aidlc try --keep          keep the sample repo so you can poke at it (path printed at the end)
    ./aidlc try --dir PATH      build the sample in PATH (must not exist)
    ./aidlc try --pause         wait for Enter between steps (for a screen recording or a live demo)
    ./aidlc try --json          machine-readable step results (used by the self-test)

What it shows, in order (each step runs the real CLI; nothing is simulated except the builder, which is a script):
  1. install.sh into a fresh repo, never overwriting a file, then `init`
  2. a task created from a request, and Gate 1 refusing the template plan (no empty plans)
  3. the plan written properly, linted and approved by a human (Gate 1)
  4. a builder implements the change; a drive-by edit outside the task's `touches` is added on purpose
  5. `build-and-test` verifies, then the evaluator vetoes the out-of-scope edit before any human sees it
  6. the drive-by edit is removed; verification and evaluation pass; the task waits for a human
  7. an agent tries to approve and is refused; a human approves (Gate 2), bound to the diff and fresh evidence
  8. the task card and the outcomes report

The human steps run as `human:try-demo` inside the sample only. Your own repository, config and ledger are untouched.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from core import ROOT, say
from aidlc_lib import SHELL, sh as portable  # bash on Windows, never cmd.exe

def _tail(p, n: int = 1500) -> str:
    """The end of a failed step's output, so a report shows why (found on Windows CI, where only the status showed)."""
    return "\n--- output (end) ---\n" + ((p.stdout or "") + (p.stderr or ""))[-n:]


AGENT_ENV = {"AIDLC_AGENT": "claude", "AIDLC_MODEL": "try-demo-model"}
HUMAN = "human:try-demo"

SAMPLE = {
    "src/__init__.py": "",
    "src/calc/__init__.py": "",
    "src/calc/util.py": "def rnd(x):\n    return round(x, 2)\n",
    "src/calc/ops.py": "from src.calc import util\n\n\ndef add(a, b):\n    return util.rnd(a + b)\n",
    "tests/__init__.py": "",
    "tests/test_ops.py": "import unittest\n\nfrom src.calc.ops import add\n\n\nclass TestAdd(unittest.TestCase):\n"
                         "    def test_add(self):\n        self.assertEqual(add(1, 2), 3)\n",
    "README.md": "# calc\n\nA tiny sample used by `aidlc try`.\n",
    "pyproject.toml": '[project]\nname = "calc"\nversion = "0.1.0"\n',
}

FEATURE_CODE = ("\n\ndef divide(a, b):\n    if b == 0:\n        raise ZeroDivisionError('cannot divide by zero')\n"
                "    return util.rnd(a / b)\n")
FEATURE_TEST = ("\n\nclass TestDivide(unittest.TestCase):\n    def test_divide(self):\n        from src.calc.ops import divide\n"
                "        self.assertEqual(divide(6, 3), 2)\n\n    def test_divide_by_zero(self):\n"
                "        from src.calc.ops import divide\n        with self.assertRaises(ZeroDivisionError):\n"
                "            divide(1, 0)\n")

PLAN = {
    "<What outcome, for whom, and why now.>": "Users of the calculator can divide two numbers and get a clear error for zero.",
    "## Scope\n- In: …\n- **Non-goals:** …\n":
        "## Scope\n- In: a `divide(a, b)` function in src/calc/ops.py with unit tests\n- **Non-goals:** changes to util.py or other operations\n",
    "## Approach (design note)\n<3–8 bullets. Link tech-design / ADR for M+.>\n- Reuse / OSS considered: <package or module> because …\n":
        "## Approach (design note)\n- Add divide next to add in ops.py and round through util.rnd\n"
        "- Raise ZeroDivisionError with a readable message when b is 0\n"
        "- Reuse / OSS considered: stdlib only, because the change is one function\n",
    "| AC-1 | unit | tests/… |": "| AC-1 | unit | python3 -m unittest tests.test_ops.TestDivide.test_divide |\n"
                                "| AC-2 | unit | python3 -m unittest tests.test_ops.TestDivide.test_divide_by_zero |",
    "## Steps (2–15 minutes each, written for a builder with no other context; required for M and above)\n1. …\n":
        "## Steps (2–15 minutes each, written for a builder with no other context; required for M and above)\n"
        "1. Write the failing test for AC-1\n2. Implement divide\n3. Add the zero-division test and the error\n",
    "- Risk: … → Mitigation: …\n- Rollback: revert PR / feature flag `…`": "- Risk: float rounding surprises → Mitigation: round with util.rnd\n- Rollback: revert the PR",
}
CRITERIA = [
    {"id": "AC-1", "ears": "WHEN divide(6, 3) is called THE calculator SHALL return 2", "kind": "happy",
     "verify": "python3 -m unittest tests.test_ops.TestDivide.test_divide", "passes": False},
    {"id": "AC-2", "ears": "IF b is 0 THEN THE calculator SHALL raise ZeroDivisionError", "kind": "failure",
     "verify": "python3 -m unittest tests.test_ops.TestDivide.test_divide_by_zero", "passes": False},
]


def kit_source() -> Path | None:
    """The kit tree to install from: this kit if it still has install.sh, or one rebuilt from what install.sh recorded
    (.aidlc/kit/installed-files.tsv + .aidlc/kit/src/), so `try` installs exactly what a user's install would."""
    if (ROOT / "install.sh").exists() and (ROOT / "KIT_MANIFEST.json").exists():
        return ROOT
    tsv = ROOT / ".aidlc" / "kit" / "installed-files.tsv"
    if not tsv.exists():
        return None
    stage = Path(tempfile.mkdtemp(prefix="aidlc-try-kit-")) / "aidlc-kit"
    for line in tsv.read_text().splitlines():
        src, _, dst = line.partition("\t")
        f = ROOT / (".aidlc/templates/CHANGELOG.project.md" if dst == "CHANGELOG.md" else dst)
        if src and f.is_file():
            (stage / src).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, stage / src)
    for f in (ROOT / ".aidlc" / "kit" / "src").iterdir():
        shutil.copy2(f, stage / f.name)
    return stage


class Run:
    def __init__(self, d: Path, pause: bool, quiet: bool):
        self.d, self.pause, self.quiet, self.steps, self.n = d, pause, quiet, [], 0

    def sh(self, cmd: str, agent: bool = False, check: bool = True) -> subprocess.CompletedProcess:
        from core import AGENT_ENV_MARKERS     # the demo plays both roles in a throwaway repo, so it starts from a clean
        env = {k: v for k, v in os.environ.items()  # shell even inside Claude Code, Cursor, Codex or Gemini CLI
               if not k.startswith(("AIDLC_AGENT", "AIDLC_TASK", "AIDLC_ROLE", "AIDLC_SESSION", "AIDLC_ROOT", "AIDLC_MODEL"))
               and k not in AGENT_ENV_MARKERS}
        env.update({"GIT_AUTHOR_NAME": "Try Demo", "GIT_AUTHOR_EMAIL": "try@example.invalid", "GIT_COMMITTER_NAME": "Try Demo",
                    "GIT_COMMITTER_EMAIL": "try@example.invalid", "AIDLC_NO_UPDATE_CHECK": "1"})
        if agent:
            env.update(AGENT_ENV)
        p = subprocess.run(portable(cmd), shell=SHELL, cwd=self.d, capture_output=True, text=True, env=env)
        if check and p.returncode != 0:
            raise RuntimeError(f"step failed: $ {cmd}\n{p.stdout[-1500:]}\n{p.stderr[-1500:]}")
        return p

    def step(self, title: str, why: str, cmd_shown: str, ok: bool, detail: str = "") -> None:
        self.n += 1
        self.steps.append({"n": self.n, "title": title, "ok": ok, "detail": detail})
        if self.quiet:
            return
        say(f"\n{'─' * 78}\n[{self.n}] {title}\n    why: {why}\n    $ {cmd_shown}")
        for ln in (detail or "").strip().splitlines()[:8]:
            say(f"    │ {ln}")
        say(f"    {'✅' if ok else '❌'} {'as expected' if ok else 'NOT as expected'}")
        if self.pause:
            try:
                input("    (Enter to continue) ")
            except EOFError:
                pass


def _grep(text: str, *needles: str) -> str:
    keep = [ln for ln in text.splitlines() if any(n.lower() in ln.lower() for n in needles)]
    return "\n".join(keep[:6]) or text.strip().splitlines()[-1:][0] if text.strip() else ""


def run_try(d: Path, pause: bool = False, quiet: bool = False) -> Run:
    src = kit_source()
    if not src:
        raise RuntimeError("cannot find a kit to install from (no install.sh here and no .aidlc/kit/installed-files.tsv)")
    r = Run(d, pause, quiet)
    d.mkdir(parents=True)
    for rel, body in SAMPLE.items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(body)
    r.sh("git init -q -b main && git add -A && git commit -qm 'init: sample calculator'")
    inst = r.sh(f"bash '{src / 'install.sh'}' .")
    r.sh("git add -A && git commit -qm 'chore: install aidlc'")
    r.sh("./aidlc init --quick")
    cfg_p = d / ".aidlc/config.json"
    cfg = json.loads(cfg_p.read_text())
    for g in cfg.get("gates", []):        # the sample needs no pytest: stdlib unittest only
        if g.get("name") == "unit":
            g["cmd"] = "python3 -m unittest discover -s tests -t ."
    cfg_p.write_text(json.dumps(cfg, indent=2) + "\n")
    r.sh("git add -A && git commit -qm 'chore: aidlc init'")
    r.step("Install into a repo and initialise", "install.sh never overwrites your files; init detects the repo and sets gates",
           "bash aidlc-kit/install.sh . && ./aidlc init", "installed" in inst.stdout, _grep(inst.stdout, "installed", "verified"))

    r.sh("./aidlc task new --title 'Add divide to the calculator' --touches 'src/calc/ops.py,tests/test_ops.py' --risk S")
    tid = sorted(p.name for p in (d / ".aidlc/state/tasks").iterdir() if p.name.startswith("TASK-"))[-1]
    lint = r.sh("./aidlc plan lint", check=False)
    r.step("Gate 1 refuses an empty plan", "a template plan is the main reason agents drift; aidlc refuses it in code, not in advice",
           f"./aidlc task new --title 'Add divide…' --touches … && ./aidlc plan lint", lint.returncode != 0,
           _grep(lint.stdout + lint.stderr, "empty", "template", "error", "❌"))

    c = d / ".aidlc/state/tasks" / tid / "contract.md"
    text = c.read_text()
    for old, new in PLAN.items():
        text = text.replace(old, new)
    c.write_text(text)
    (d / ".aidlc/state/tasks" / tid / "acceptance.json").write_text(json.dumps({"task": tid, "criteria": CRITERIA}, indent=2))
    lint = r.sh("./aidlc plan lint", check=False)
    r.sh("git add -A && git commit -qm 'plan: add divide'")
    agent_appr = r.sh(f"./aidlc approve plan all --by {HUMAN} --yes", agent=True, check=False)
    appr = r.sh(f"./aidlc approve plan all --by {HUMAN} --yes", check=False)
    r.sh("git add -A && git commit -qm 'gate 1: plan approved' --allow-empty")
    r.step("Write the plan properly; a human approves it (Gate 1)",
           "scope, approach, steps and one targeted test per criterion; agents cannot approve their own plan",
           f"./aidlc plan lint && ./aidlc approve plan all --by {HUMAN}",
           lint.returncode == 0 and agent_appr.returncode != 0 and appr.returncode == 0,
           f"plan lint: {'passes' if lint.returncode == 0 else 'fails'}\n"
           f"agent approving: {'refused' if agent_appr.returncode else 'ALLOWED (unexpected)'}\n"
           f"human approving: {'recorded in the ledger' if appr.returncode == 0 else 'failed'}")

    r.sh(f"./aidlc build-and-test next --task {tid}", agent=True, check=False)
    ops, tst = d / "src/calc/ops.py", d / "tests/test_ops.py"
    ops.write_text(ops.read_text() + FEATURE_CODE)
    tst.write_text(tst.read_text() + FEATURE_TEST)
    util = d / "src/calc/util.py"
    util_orig = util.read_text()
    util.write_text(util_orig + "\n\n# drive-by: a builder 'tidied' a file it was not asked to touch\n")
    r.sh(f"git add -A && git commit -qm 'feat: divide [{tid}]\n\nTask: {tid}\nAgent: claude'")
    b1 = r.sh(f"./aidlc build-and-test next --task {tid}", agent=True, check=False)
    ev = json.loads((d / ".aidlc/state/tasks" / tid / "evaluation.json").read_text()) if (d / ".aidlc/state/tasks" / tid / "evaluation.json").exists() else {}
    vetoed = ev.get("verdict") == "block" and any(f.get("rule") == "scope" for f in ev.get("deterministic", []))
    r.step("The builder adds a drive-by edit; the evaluator vetoes it before a human looks",
           "changed files must stay inside the task's touches; review load drops when scope creep never reaches you",
           f"./aidlc build-and-test next --task {tid}", vetoed and b1.returncode != 0,
           ("\n".join(f"{f['rule']}: {f['detail']}" for f in ev.get("deterministic", []) if f.get("severity", "block") == "block")[:600]
            or _grep(b1.stdout, "evaluat", "scope")) + ("" if vetoed else _tail(b1)))

    util.write_text(util_orig)          # the builder rewrites its own commit without the drive-by edit
    r.sh(f"git add -A && git commit -q --amend -m 'feat: divide [{tid}]\n\nTask: {tid}\nAgent: claude'")
    b2 = r.sh(f"./aidlc build-and-test next --task {tid}", agent=True, check=False)
    st = r.sh(f"python3 -c \"import sys; sys.path.insert(0, '.aidlc/cli'); import core; print(core.task_status('{tid}'))\"").stdout.strip()
    r.step("Fix the scope; verification and evaluation pass; the task waits for a human",
           "each criterion's own test runs fresh; gates run once; the evaluator re-checks scope and test integrity",
           f"./aidlc build-and-test next --task {tid}", st == "awaiting_approval",
           f"status: {st}\n" + _grep(b2.stdout, "VERIFIED", "evaluation", "awaiting") + ("" if st == "awaiting_approval" else _tail(b2)))

    a1 = r.sh(f"./aidlc approve {tid} --by {HUMAN} --yes", agent=True, check=False)
    a2 = r.sh(f"./aidlc approve {tid} --by {HUMAN} --reason 'reviewed the divide diff' --yes", check=False)
    r.step("An agent cannot approve; a human approves the change (Gate 2)",
           "the approval is bound to the diff hash, the criteria, fresh verification and the policy hash",
           f"./aidlc approve {tid} --by {HUMAN}", a1.returncode != 0 and a2.returncode == 0,
           f"agent approving: {'refused' if a1.returncode else 'ALLOWED (unexpected)'}\n"
           f"human approving: {'recorded' if a2.returncode == 0 else 'failed: ' + (a2.stdout + a2.stderr)[-300:]}")

    card = r.sh(f"./aidlc card {tid}", check=False)
    oc = r.sh("./aidlc outcomes", check=False)
    r.step("What a builder reads, and what you measure", "a builder needs one page; a lead needs the numbers",
           f"./aidlc card {tid} && ./aidlc outcomes", card.returncode == 0 and oc.returncode == 0,
           "\n".join(card.stdout.strip().splitlines()[:3]) + "\n" + _grep(oc.stdout, "scope veto", "medians"))
    return r


def run(a) -> int:
    keep = bool(getattr(a, "keep", False) or getattr(a, "dir", None))
    d = Path(a.dir).resolve() if getattr(a, "dir", None) else Path(tempfile.mkdtemp(prefix="aidlc-try-")) / "calc"
    if d.exists():
        say(f"❌ {d} already exists: pick a new folder")
        return 2
    quiet = bool(getattr(a, "json", False))
    if not quiet:
        say("aidlc try: one governed change on a sample calculator, in a throwaway repo. No model, key or network needed.\n"
            f"Sample repo: {d}")
    t0 = time.time()
    try:
        r = run_try(d, pause=bool(getattr(a, "pause", False)), quiet=quiet)
    except RuntimeError as e:
        say(f"❌ {e}\nPlease report this with ./aidlc issue-report (it removes secrets) — the sample is kept at {d}")
        return 1
    ok = all(s["ok"] for s in r.steps)
    secs = round(time.time() - t0)
    if quiet:
        print(json.dumps({"ok": ok, "seconds": secs, "dir": str(d) if keep else None, "steps": r.steps}, indent=1))
    else:
        say(f"\n{'─' * 78}\n{'✅' if ok else '❌'} {sum(s['ok'] for s in r.steps)}/{len(r.steps)} steps as expected in {secs}s.")
        say("Next: install into your own repo (docs/getting-started.md), then ./aidlc init and ./aidlc"
            if ok else "Something differed from what the docs promise: ./aidlc issue-report, then open an issue.")
        if keep:
            say(f"Sample kept at {d}  (cd there and try ./aidlc status, ./aidlc report, ./aidlc audit)")
    if not keep:
        shutil.rmtree(d.parent if d.parent.name.startswith("aidlc-try-") else d, ignore_errors=True)
    return 0 if ok else 1

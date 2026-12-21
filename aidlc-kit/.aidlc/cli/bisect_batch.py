"""bisect_batch.py: find the task that broke a batch, and take only that one out (v4.1).

Why: a batch runs the repository gates once (that is what makes it fast). When a shared gate such as the whole
unit suite fails, every task in the batch looks guilty and the usual answer was to drop tasks by hand until it went
green. Merge queues solve this by bisecting (Gas Town's "Refinery", Bors, GitHub merge queue). aidlc now does too:

    ./aidlc fast bisect [--gate NAME] [--drop]       on the open batch
    ./aidlc fast bisect --base REF --head REF --task T1 --task T2 … --gate-cmd "<cmd>"   (any branch, for scripts)

How: each task's commits are found by their `Task:` trailer. For a subset of tasks, a throwaway worktree is made at
the batch's merge base and only those tasks' commits are cherry-picked onto it, in their original order; the failing
gate runs there. The set is split in halves recursively until each culprit is a single task (or a pair that only
fails together, reported as an interaction). With `--drop`, the culprit's commits are reverted on the batch branch
(one revert commit per task, never a history rewrite) and the task goes back to the queue with `fast drop`.
Nothing is approved, merged or pushed. Cost: about 2·k·log2(n) gate runs for k culprits in n tasks.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from core import ROOT, event, git, load_config, say
from aidlc_lib import SHELL, sh as portable

TRAILER_RX = re.compile(r"^Task:\s*(.+)$", re.M)


def task_commits(base: str, head: str) -> tuple[dict[str, list[str]], list[str]]:
    """task id → its commits (oldest first) between base and head; plus commits that name no single task."""
    log = git("log", "--reverse", "--format=%H%x00%B%x1e", f"{base}..{head}") or ""
    per: dict[str, list[str]] = {}
    shared: list[str] = []
    for rec in log.split("\x1e"):
        if not rec.strip():
            continue
        sha, _, body = rec.strip().partition("\x00")
        m = TRAILER_RX.search(body)
        ids = [x.strip() for x in m.group(1).split(",")] if m else []
        ids = [x for x in ids if re.fullmatch(r"TASK-\d+", x)]
        if len(ids) == 1:
            per.setdefault(ids[0], []).append(sha)
        else:
            shared.append(sha)           # state commits, batch commits and untagged work
    return per, shared


def _order(base: str, head: str) -> list[str]:
    return (git("rev-list", "--reverse", f"{base}..{head}") or "").split()


class Tester:
    """Runs one gate on base + a subset of tasks' commits, in a throwaway worktree; results are cached per subset."""

    def __init__(self, base: str, head: str, per: dict[str, list[str]], gate_cmd: str, timeout: int = 1800):
        self.base, self.per, self.cmd, self.timeout = base, per, gate_cmd, timeout
        self.order = {c: i for i, c in enumerate(_order(base, head))}
        self.cache: dict[frozenset, bool] = {}
        self.runs = 0

    def passes(self, subset: list[str]) -> bool:
        key = frozenset(subset)
        if key in self.cache:
            return self.cache[key]
        wt = Path(tempfile.mkdtemp(prefix="aidlc-bisect-")) / "wt"
        ok = False
        try:
            r = subprocess.run(["git", "worktree", "add", "-q", "--detach", str(wt), self.base], cwd=ROOT, capture_output=True, text=True)
            if r.returncode != 0:
                raise RuntimeError(f"git worktree add failed: {r.stderr.strip()[:200]}")
            commits = sorted({c for t in subset for c in self.per.get(t, [])}, key=lambda c: self.order.get(c, 0))
            for c in commits:
                cp = subprocess.run(["git", "-c", "user.name=aidlc-bisect", "-c", "user.email=bisect@aidlc.invalid",
                                     "cherry-pick", "--allow-empty", "--keep-redundant-commits", "-x", c],
                                    cwd=wt, capture_output=True, text=True)
                if cp.returncode != 0:          # a subset that cannot even apply counts as failing
                    subprocess.run(["git", "cherry-pick", "--abort"], cwd=wt, capture_output=True)
                    self.cache[key] = False
                    return False
            self.runs += 1
            try:
                p = subprocess.run(portable(self.cmd), shell=SHELL, cwd=wt, capture_output=True, text=True, timeout=self.timeout)
                ok = p.returncode == 0
            except subprocess.TimeoutExpired:
                ok = False
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=ROOT, capture_output=True)
            shutil.rmtree(wt.parent, ignore_errors=True)
        self.cache[key] = ok
        return ok


def find_culprits(t: Tester, tasks: list[str], context: list[str] | None = None) -> tuple[list[str], list[list[str]]]:
    """Culprit tasks (each fails the gate alone, given `context`) and interactions (a group that fails only together)."""
    context = context or []
    if t.passes(context + tasks):
        return [], []
    if len(tasks) == 1:
        return tasks, []
    mid = len(tasks) // 2
    left, right = tasks[:mid], tasks[mid:]
    c1, i1 = find_culprits(t, left, context)
    c2, i2 = find_culprits(t, right, context)
    if c1 or c2 or i1 or i2:
        return c1 + c2, i1 + i2
    return [], [tasks]                   # each half passes alone but the whole fails: an interaction


def bisect(base: str, head: str, tasks: list[str] | None, gate_cmd: str) -> dict:
    per, shared = task_commits(base, head)
    tasks = [x for x in (tasks or sorted(per)) if x in per]
    t = Tester(base, head, per, gate_cmd)
    if t.passes(tasks):
        return {"ok": True, "culprits": [], "interactions": [], "gate_runs": t.runs, "tasks": tasks,
                "note": "the gate passes on the tasks' own commits: the failure is elsewhere (shared or state commits, or flaky)"}
    if not t.passes([]):
        return {"ok": False, "culprits": [], "interactions": [], "gate_runs": t.runs, "tasks": tasks,
                "note": "the gate already fails on the merge base: no task in the batch caused it"}
    c, i = find_culprits(t, tasks)
    return {"ok": False, "culprits": c, "interactions": i, "gate_runs": t.runs, "tasks": tasks, "shared_commits": len(shared)}


def revert_task(tid: str, commits: list[str]) -> bool:
    """Revert a task's commits on the current branch in one commit (newest first). Never rewrites history."""
    for c in reversed(commits):
        r = subprocess.run(["git", "revert", "--no-commit", c], cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            subprocess.run(["git", "revert", "--abort"], cwd=ROOT, capture_output=True)
            return False
    r = subprocess.run(["git", "commit", "-q", "-m", f"revert: take {tid} out of the batch (aidlc fast bisect)\n\nTask: {tid}\nRole: orchestrator"],
                       cwd=ROOT, capture_output=True, text=True)
    return r.returncode == 0


def _gate_cmd(name: str | None) -> tuple[str, str]:
    gates = [g for g in load_config().get("gates", []) if g.get("required")]
    if name:
        g = next((g for g in gates if g["name"] == name), None)
        if not g:
            raise SystemExit(f"❌ no required gate named {name}: {', '.join(x['name'] for x in gates)}")
        return g["name"], g["cmd"]
    unit = next((g for g in gates if g["name"] == "unit"), None) or (gates[0] if gates else None)
    if not unit:
        raise SystemExit("❌ no gates configured: pass --gate-cmd")
    return unit["name"], unit["cmd"]


def run(a) -> int:
    import fast
    if getattr(a, "base", None) and getattr(a, "head", None):
        base, head, tasks = a.base, a.head, list(a.tasks or [])
        name, cmd = ("custom", a.gate_cmd) if a.gate_cmd else _gate_cmd(getattr(a, "gate", None))
        b = None
    else:
        b = fast.open_batch()
        if not b:
            raise SystemExit("❌ no open batch (or pass --base, --head and --gate-cmd)")
        head = b["branch"]
        base = git("merge-base", load_config()["base_branch"], head).strip()
        tasks = list(b["tasks"])
        name, cmd = ("custom", a.gate_cmd) if getattr(a, "gate_cmd", None) else _gate_cmd(getattr(a, "gate", None))
    say(f"bisecting {len(tasks)} task(s) on gate '{name}' ({cmd}) from {base[:10]}")
    res = bisect(base, head, tasks, cmd)
    event("fast", "ok" if res["ok"] else "fail", "", "batch-bisect", culprits=res["culprits"], gate=name, runs=res["gate_runs"])
    if getattr(a, "json", False):
        print(json.dumps(res, indent=1))
    else:
        if res.get("note"):
            say(f"  {res['note']}")
        for c in res["culprits"]:
            say(f"  ❌ {c} fails '{name}' on its own")
        for grp in res["interactions"]:
            say(f"  ⚠️  {', '.join(grp)} pass alone but fail together (an interaction: review them as one)")
        say(f"  {res['gate_runs']} gate run(s)")
    if getattr(a, "drop", False) and res["culprits"] and b:
        per, _ = task_commits(base, head)
        for c in res["culprits"]:
            if revert_task(c, per.get(c, [])):
                fast.drop(c)
            else:
                say(f"  ⚠️  could not revert {c} cleanly: resolve by hand, then ./aidlc fast drop {c}")
        say("  Next: ./aidlc fast   (verify the rest of the batch again)")
    return 0 if res["ok"] else 1

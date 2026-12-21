"""fast.py: the fast lane. Small, independent tasks are claimed, built, verified, reviewed and approved TOGETHER.

Why: in the first pilot the process around a small task cost more than the task (15-step pipeline, ~6 state commits,
one PR and one review per task). Tasks that do not depend on each other and do not touch the same files can be
done in parallel and reviewed as one change, without dropping a single control.

    ./aidlc waves [--json]                 the remaining plan as waves: each wave = tasks that can run side by side
    ./aidlc fast [--max N] [--task T ...] [--dry-run]
                                           claim the next wave of fast-lane tasks as ONE batch on ONE branch, build each
                                           task's context package; then implement them (in parallel if you can)
    ./aidlc fast                           (again) verify the batch: repository gates ONCE for the batch, acceptance per
                                           task, then request one approval and commit state ONCE
    ./aidlc fast --run --parallel 3        headless: the configured agent builds each task in its own git worktree,
                                           3 at a time; results are merged into the batch branch, then verified
    ./aidlc fast status | drop TASK | abort
    ./aidlc fast bisect [--gate unit] [--drop]   which task broke the batch's shared gate (bisect_batch.py, v4.1)
    ./aidlc approve BATCH-… --by human:<name>      approves every task of the batch (each still bound to its evidence)
    ./aidlc pr body BATCH-… · ./aidlc pr open BATCH-…

What stays the same per task: Gate 1 (only `ready` tasks), dependencies, budgets, capabilities, blast-radius caps,
autonomy caps, context packages, acceptance criteria, evidence, the ledger, and human approval (Gate 2).
What is shared per batch: the branch, the repository-wide gates (lint/types/tests run once), the state commit,
the PR, and the review. Eligibility (``./aidlc autonomy``): risk ≤ fast.max_risk (default S), not in an
independent-review class, not L0/L1; L/M/R work keeps the full pipeline (`./aidlc build-and-test next`).
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

from core import (LOCAL, ROOT, STATE, TASKS, TransitionError, event, git, load_all_tasks, load_config, now, overlay_branches,
                  read_json, say, set_frontmatter, task_status, transition, write_json)

BATCHES = STATE / "batches"
DONE = {"integrated", "done", "dropped"}
OPEN = {"building", "verifying"}


# ------------------------------------------------------------------------------------------- batch records
def load_batch(bid: str) -> dict | None:
    return read_json(BATCHES / f"{bid}.json", None)


def save_batch(b: dict) -> None:
    write_json(BATCHES / f"{b['id']}.json", b)


def set_status(bid: str, status: str) -> None:
    b = load_batch(bid)
    if b:
        b["status"], b["updated"] = status, now()
        save_batch(b)


def me() -> str:
    import pipeline as pl
    return pl.me()


def open_batch() -> dict | None:
    """This executor's unfinished batch, if any."""
    for p in sorted(BATCHES.glob("BATCH-*.json")) if BATCHES.exists() else []:
        b = read_json(p, {}) or {}
        if b.get("status") in OPEN and b.get("owner") == me():
            return b
    return None


# ------------------------------------------------------------------------------------------- waves
def plan_waves(tasks: dict | None = None) -> list[list[dict]]:
    """Order the unfinished plan into waves. A task's wave is one after its latest unfinished dependency; tasks of the
    same wave never touch the same files (overlapping ones move to a later sub-wave) and a parallel_safe:false task
    stands alone. Every task of a wave can be built at the same time."""
    import ready as rmod
    tasks = tasks if tasks is not None else overlay_branches(load_all_tasks())
    todo = {tid: t for tid, t in tasks.items() if t["status"] not in DONE}
    depth: dict[str, int] = {}

    def lv(tid: str, seen: frozenset) -> int:
        if tid in depth:
            return depth[tid]
        if tid in seen:
            return 0                                   # a cycle: ready.py --check reports it
        deps = [d for d in todo[tid].get("blocked_by") or [] if d in todo]
        depth[tid] = 1 + max((lv(d, seen | {tid}) for d in deps), default=0)
        return depth[tid]

    for tid in todo:
        lv(tid, frozenset())
    order = {"R": 0, "L": 1, "M": 2, "S": 3, "XS": 4}
    waves: list[list[dict]] = []
    for level in sorted(set(depth.values())):
        group = sorted((todo[t] for t in todo if depth[t] == level), key=lambda t: (order.get(str(t.get("risk_class")), 5), t["id"]))
        subs: list[list[dict]] = []
        for t in group:
            alone = t.get("parallel_safe", True) in (False, "false")
            for s in subs:
                if not alone and not any(x.get("parallel_safe", True) in (False, "false") for x in s) and \
                        not any(rmod.overlaps(t.get("touches") or [], x.get("touches") or []) for x in s):
                    s.append(t)
                    break
            else:
                subs.append([t])
        waves += subs
    return waves


def waves_cmd(as_json: bool = False) -> int:
    import autonomy
    w = plan_waves()
    p = autonomy.policy()
    size = lambda t: int(t.get("size_mandates") or 1)  # noqa: E731
    serial = sum(size(t) for wave in w for t in wave)
    parallel = sum(max(size(t) for t in wave) for wave in w)
    data = {"waves": [[{"id": t["id"], "title": t.get("title"), "status": t["status"], "risk": t.get("risk_class"), "size": size(t),
                        "fast_lane": autonomy.fast_eligible(t, p)[0]} for t in wave] for wave in w],
            "serial_mandates": serial, "parallel_mandates": parallel}
    if as_json:
        say(json.dumps(data, indent=2))
        return 0
    if not w:
        say("Nothing left to plan: every task is done (or there are no tasks yet: ./aidlc inception / ./aidlc plan)")
        return 0
    for i, wave in enumerate(data["waves"], 1):
        say(f"Wave {i} · {len(wave)} task(s) side by side · longest {max(x['size'] for x in wave)} mandate(s)")
        for x in wave:
            say(f"   {x['id']}  {str(x['title'])[:58]:<58} {x['status']:<18} risk {x['risk'] or '-':<2} size {x['size']}"
                f"{'  ⚡ fast lane' if x['fast_lane'] else ''}")
    say(f"\nOne at a time: {serial} mandate(s). Wave by wave: {parallel} mandate(s)"
        + (f" (≈{serial / parallel:.1f}× faster with enough agents)" if parallel else ""))
    say("Next: ./aidlc fast   (claims the next ready wave of ⚡ tasks as one batch)")
    return 0


# ------------------------------------------------------------------------------------------- batching
def select(max_n: int | None = None, only: list[str] | None = None) -> tuple[list[dict], list[str]]:
    """Ready, fast-lane-eligible tasks that can share a batch (no overlapping touches, no duplicate branches)."""
    import autonomy
    import pipeline as pl
    import ready as rmod
    p = autonomy.policy()
    limit = max(1, int(max_n or p["fast"].get("max_batch") or 6))
    tasks = overlay_branches(load_all_tasks())
    cands = rmod.ready(tasks)
    if only:
        miss = [t for t in only if t not in {c["id"] for c in cands}]
        if miss:
            raise SystemExit(f"❌ not ready (or blocked by a dependency / an active task on the same files): {', '.join(miss)}")
        cands = [c for c in cands if c["id"] in only]
    chosen, skipped = [], []
    for t in sorted(cands, key=lambda t: (t["id"])):
        ok, why = autonomy.fast_eligible(t, p)
        if not ok:
            skipped.append(f"{t['id']} ({why})")
            continue
        if [b for b in pl.duplicate_branches(t["id"]) if b]:
            skipped.append(f"{t['id']} (a branch already exists)")
            continue
        alone = t.get("parallel_safe", True) in (False, "false")
        if alone and chosen:
            skipped.append(f"{t['id']} (parallel_safe: false → its own batch)")
            continue
        if any(rmod.overlaps(t.get("touches") or [], c.get("touches") or []) for c in chosen):
            skipped.append(f"{t['id']} (touches overlap with the batch → next batch)")
            continue
        budget = float(p["fast"].get("max_mandates") or 0)          # v4: batch sized to review capacity (Google, Stripe)
        used = sum(float(c.get("size_mandates") or 1) for c in chosen)
        if budget and chosen and used + float(t.get("size_mandates") or 1) > budget:
            skipped.append(f"{t['id']} (review budget {budget:g} mandates reached → next batch)")
            continue
        chosen.append(t)
        if alone or len(chosen) >= limit:
            break
    return chosen, skipped


def _brief(b: dict) -> str:
    tasks = load_all_tasks()
    lines = [f"# {b['id']}: {len(b['tasks'])} task(s), one branch `{b['branch']}`", "",
             "These tasks do not depend on each other and touch different files. Do them in any order, or at the same",
             "time (sub-agents / worktrees) if your harness can. For each: read ONLY its context package, write failing",
             "tests first, implement, stay inside its `touches`, commit with trailers (Task/Agent/Model/Role).",
             "Never edit acceptance criteria, never delete tests, never push to the base branch, never approve.", ""]
    for tid in b["tasks"]:
        t = tasks[tid]
        acc = read_json(TASKS / tid / "acceptance.json", {}) or {}
        lines += [f"## {tid}: {t.get('title')}", f"- context package: `.aidlc/state/tasks/{tid}/context-package.md`",
                  f"- touches: {', '.join(t.get('touches') or []) or '-'} · risk {t.get('risk_class')} · size {t.get('size_mandates')}"
                  + (f" · reuses {', '.join(map(str, t['reuses']))}" if t.get("reuses") else "")]
        lines += [f"- {c.get('id')} ({c.get('kind')}): {c.get('ears')}  → `{c.get('verify')}`" for c in acc.get("criteria", [])]
        lines.append("")
    lines += ["When every task is implemented and committed, run `./aidlc fast` again: it verifies the batch, requests one",
              "approval and commits the state once. Stuck on one task? `./aidlc fast drop TASK-…` returns it to the queue."]
    return "\n".join(lines) + "\n"


def start(max_n: int | None, only: list[str] | None, dry_run: bool, headless: bool, parallel: int) -> int:
    import pipeline as pl
    import statelock
    chosen, skipped = select(max_n, only)
    for s in skipped[:12]:
        say(f"   · skipped {s}")
    if not chosen:
        say("No fast-lane task is ready. `./aidlc waves` shows the plan; L/M/R work goes through ./aidlc build-and-test next")
        return 2
    say(f"⚡ batch of {len(chosen)}: {', '.join(t['id'] for t in chosen)}")
    if dry_run:
        return 0
    cfg = load_config()
    bid = f"BATCH-{time.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4]}"
    cur = git("rev-parse", "--abbrev-ref", "HEAD")
    branch = cur
    if cur in {cfg["base_branch"], "master", "HEAD", ""}:
        branch = f"aidlc/{bid.lower()}"
        git("switch", "-c", branch, check=True)
    b = {"id": bid, "tasks": [], "branch": branch, "owner": me(), "created": now(), "status": "building", "headless": headless,
         "agents": {}, "dropped": []}
    for t in chosen:
        tid = t["id"]
        try:
            statelock.acquire(tid, me())
        except RuntimeError as e:
            say(f"   · skipped {tid} ({e})")
            continue
        try:
            transition(tid, "claimed", me(), f"fast lane {bid}")
            set_frontmatter(t["_dir"] / "contract.md", owner=me(), branch=branch, batch=bid)
            ctx = {"task": tid, "run_id": bid, "headless": headless, "branch": branch}
            pl.s_dependencies(ctx)
            pl.s_context(ctx)
            pl.s_select_agent(ctx)
            transition(tid, "executing", me(), f"fast lane {bid}: context ready, executing")
        except (pl.Halt, TransitionError, RuntimeError) as e:
            say(f"   · {tid} left out: {e}")
            st = task_status(tid)
            if st in {"claimed", "context_ready", "executing"}:
                transition(tid, "ready", me(), f"left out of {bid}: {e}")
                set_frontmatter(t["_dir"] / "contract.md", owner="unassigned", batch="")
            statelock.release(tid, me())
            continue
        b["tasks"].append(tid)
        b["agents"][tid] = {"agent": ctx.get("agent"), "cmd": ctx.get("agent_cmd"), "timeout": ctx.get("agent_timeout"),
                            "profile": ctx.get("sandbox_profile"), "autonomy": ctx.get("autonomy")}
    if not b["tasks"]:
        say("❌ no task could join the batch")
        return 2
    save_batch(b)
    (BATCHES / f"{bid}.md").write_text(_brief(b))
    event("fast", "ok", "", "batch-start", batch=bid, tasks=b["tasks"])
    if headless:
        build_parallel(b, max(1, parallel))
        return finish(load_batch(bid))
    say(f"\n▶ {bid} on branch {branch}. Brief: .aidlc/state/batches/{bid}.md\n")
    say(_brief(b))
    return 0


def _commit_batch(b: dict, msg: str) -> None:
    paths = [f".aidlc/state/tasks/{t}" for t in b["tasks"] + b.get("dropped", [])] + \
            [f".aidlc/state/batches/{b['id']}.json", f".aidlc/state/batches/{b['id']}.md", ".aidlc/state/approvals.jsonl",
             ".aidlc/state/ledger.jsonl", ".aidlc/state/flaky.json"]
    git("add", "--", *[p for p in paths if (ROOT / p).exists()])
    if git("diff", "--cached", "--name-only"):
        subprocess.run(["git", "commit", "-q", "-m", f"chore(aidlc): {msg} [{b['id']}]\n\nTask: {', '.join(b['tasks'])}\n"
                                                     f"Agent: {me()}\nRole: orchestrator"], cwd=ROOT, capture_output=True)


def finish(b: dict) -> int:
    """Verify every task of the batch (gates once), request approval, commit state once."""
    import pipeline as pl
    import statelock
    import verify as vmod
    tasks = load_all_tasks()
    live = [t for t in b["tasks"] if t in tasks and tasks[t]["status"] not in {"dropped"}]
    b["status"] = "verifying"
    save_batch(b)
    for tid in live:
        if task_status(tid) == "executing":
            transition(tid, "implemented", me(), f"implemented ({b['id']})")
        if task_status(tid) == "implemented":
            transition(tid, "verifying", me(), f"batch verification ({b['id']})")
    scope = sorted({g for tid in live for g in tasks[tid].get("touches") or []})
    cache: dict = {}
    failed = {}
    t0 = time.time()
    for tid in live:
        if task_status(tid) != "verifying":
            continue
        risk = str(tasks[tid].get("risk_class") or "S")
        mode = "worktree" if risk in (load_config().get("verify") or {}).get("worktree_required_for", []) else "in-place"
        rec = vmod.verify(tid, mode=mode, gate_cache=cache, scope_touches=scope, batch=b["id"])
        if rec["verified"]:
            transition(tid, "verified", me(), f"verified in {b['id']}")
            try:                                        # v4: independent evaluation per task before the human review
                msg = pl.s_approval({"task": tid, "branch": b["branch"]})
            except pl.Halt as h:
                failed[tid] = [f"evaluation: {h}"[:200]]
                say(f"   ⛔ {tid}: {h}")
                continue
            say(f"   ✅ {tid} verified · {msg.splitlines()[0]}")
        else:
            failing = [g["name"] for g in rec["gates"] if g["required"] and g["result"] in {"fail", "not_configured", "unavailable"}] + \
                      [a["id"] for a in rec["acceptance"] if a["result"] != "pass"]
            failed[tid] = failing or rec["reasons"]
            transition(tid, "executing", me(), "verification failed: " + "; ".join(rec["reasons"]))
            say(f"   ❌ {tid}: {', '.join(failed[tid])} (see .aidlc/state/tasks/{tid}/test-report.md)")
    gates_run = len([k for k in cache if k != "_first"])
    if gates_run:
        say(f"   gates ran once for the batch ({gates_run} gate(s)), acceptance per task · {time.time() - t0:.0f}s")
    stuck = {t: task_status(t) for t in live if task_status(t) not in {"awaiting_approval", "approved"} and t not in failed}
    for tid, st in stuck.items():
        say(f"   ⛔ {tid} is {st}: not verified (see its log; `./aidlc fast drop {tid}` takes it out of the batch)")
    if not any(task_status(t) in {"awaiting_approval", "approved"} for t in live) and not failed:
        b["status"] = "blocked"
        save_batch(b)
        say(f"\n❌ {b['id']}: no task could be verified")
        return 2
    if stuck:
        failed.update({t: [st] for t, st in stuck.items()})
    if failed:
        b["status"] = "building"
        save_batch(b)
        say(f"\nFix the failing task(s), commit, then run `./aidlc fast` again. Or `./aidlc fast drop {next(iter(failed))}` to take one out.")
        return 2
    for tid in live:
        statelock.release(tid, me())
    b["status"], b["verified_at"] = "awaiting_approval", now()
    save_batch(b)
    _commit_batch(b, f"batch verified, awaiting approval ({len(live)} task(s))")
    event("fast", "ok", "", "batch-verified", batch=b["id"], tasks=live)
    say(f"\n✅ {b['id']}: {len(live)} task(s) verified, one state commit on {b['branch']}.")
    say(f"   Next: push, then `./aidlc pr open {b['id']}` (or `./aidlc pr body {b['id']}` for the PR text).")
    say(f"   Human: review the one PR, then `./aidlc approve {b['id']} --by human:<you>`")
    return 0


def drop(tid: str) -> int:
    import statelock
    b = open_batch()
    if not b or tid not in b["tasks"]:
        raise SystemExit(f"❌ {tid} is not in your open batch")
    st = task_status(tid)
    if st in {"verifying"}:
        transition(tid, "executing", me(), "dropped from batch")
    if task_status(tid) in {"claimed", "context_ready", "executing"}:
        transition(tid, "ready", me(), f"dropped from {b['id']}: back to the queue")
    set_frontmatter(TASKS / tid / "contract.md", owner="unassigned", batch="")
    statelock.release(tid, me())
    b["tasks"].remove(tid)
    b["dropped"].append(tid)
    save_batch(b)
    say(f"✅ {tid} returned to the queue; {b['id']} continues with {', '.join(b['tasks']) or 'nothing (run ./aidlc fast abort)'}")
    return 0


def abort() -> int:
    b = open_batch()
    if not b:
        raise SystemExit("❌ no open batch")
    for tid in list(b["tasks"]):
        drop(tid)
    b = load_batch(b["id"])
    b["status"] = "aborted"
    save_batch(b)
    say(f"✅ {b['id']} aborted; tasks returned to the queue (code already committed stays on {b['branch']})")
    return 0


def status() -> int:
    bs = [read_json(p, {}) for p in sorted(BATCHES.glob("BATCH-*.json"))] if BATCHES.exists() else []
    if not bs:
        say("No batches yet. `./aidlc waves` shows what can run together; `./aidlc fast` starts one.")
        return 0
    for b in bs[-10:]:
        sts = {t: (task_status(t) if (TASKS / t).exists() else "?") for t in b.get("tasks", [])}
        say(f"{b['id']} · {b.get('status')} · {b.get('branch')} · {b.get('owner')} · " + ", ".join(f"{t}={s}" for t, s in sts.items()))
    return 0


# ------------------------------------------------------------------------------------------- headless parallel
def worker(tid: str) -> int:
    """Runs inside a task worktree (cwd): the configured agent builds one task, then its code is committed."""
    import pipeline as pl
    import sandbox
    import capabilities as caps
    cmd = os.environ.get("AIDLC_FAST_CMD")
    if not cmd:
        raise SystemExit("❌ worker needs AIDLC_FAST_CMD")
    prof = os.environ.get("AIDLC_FAST_PROFILE") or "S2"
    capf = caps.effective(caps.read(tid) or {})
    r = sandbox.run(cmd, prof, task=tid, workdir=ROOT, timeout=int(os.environ.get("AIDLC_FAST_TIMEOUT") or 1800),
                    credentials=sandbox.settings()["agent_credentials"] + capf["credentials"]["allowed"],
                    network=sandbox.settings()["profiles"][prof]["agent_network"], allowed_writes=capf["repository"]["write"],
                    input_text=pl._prompt({"task": tid}))
    subprocess.run(["git", "add", "-A", "--", ".", ":(exclude).aidlc/state", ":(exclude).aidlc.local"], cwd=ROOT, capture_output=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT).returncode:
        subprocess.run(["git", "commit", "-q", "-m", f"feat: {tid} (fast lane)\n\nTask: {tid}\nAgent: {os.environ.get('AIDLC_AGENT', 'agent')}\nRole: builder"],
                       cwd=ROOT, capture_output=True)
    print(json.dumps({"task": tid, "rc": r["rc"], "exit_state": r.get("exit_state"), "tail": (r.get("output") or "")[-400:]}))
    return 0 if r["rc"] == 0 else 1


def build_parallel(b: dict, n: int) -> None:
    """Each task in its own worktree branch, n at a time; successful ones are merged into the batch branch."""
    import identity
    base_wt = LOCAL / "worktrees" / b["id"]
    base_wt.mkdir(parents=True, exist_ok=True)
    jobs = {}
    for tid in b["tasks"]:
        ag = b["agents"].get(tid) or {}
        if not ag.get("cmd"):
            raise SystemExit(f"❌ no headless agent configured for {tid} (.aidlc.local/config.json agents.*.command)")
        wt, br = base_wt / tid, f"{b['branch']}--{tid}"
        git("worktree", "add", "-b", br, str(wt), "HEAD", check=True)
        shutil.copytree(TASKS / tid, wt / ".aidlc" / "state" / "tasks" / tid, dirs_exist_ok=True)   # its package, caps, contract
        env = {**os.environ, "AIDLC_ROOT": str(wt), "AIDLC_AGENT": str(ag.get("agent") or "agent"), "AIDLC_TASK": tid, "AIDLC_ROLE": "builder",
               "AIDLC_FAST_CMD": ag["cmd"], "AIDLC_FAST_PROFILE": str(ag.get("profile") or "S2"),
               "AIDLC_FAST_TIMEOUT": str(ag.get("timeout") or 1800), "AIDLC_NO_UTF8_REEXEC": "1",
               "AIDLC_SESSION_TOKEN": identity.issue(str(ag.get("agent") or "agent"), tid, "builder", int(ag.get("timeout") or 1800) + 600)}
        jobs[tid] = (wt, br, env)
    say(f"   building {len(jobs)} task(s), {n} at a time, each in its own worktree")

    def run_one(tid):
        wt, br, env = jobs[tid]
        p = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "aidlc.py"), "fast", "worker", tid], cwd=wt, env=env,
                           capture_output=True, text=True, timeout=int(env["AIDLC_FAST_TIMEOUT"]) + 120)
        return tid, p.returncode, (p.stdout + p.stderr)[-600:]

    with cf.ThreadPoolExecutor(max_workers=n) as ex:
        results = list(ex.map(run_one, list(jobs)))
    for tid, rc, out in results:
        wt, br, _ = jobs[tid]
        if rc != 0:
            say(f"   ❌ {tid}: the agent did not finish (rc {rc}): {out.strip().splitlines()[-1] if out.strip() else ''}")
            transition(tid, "blocked", me(), f"headless build failed in {b['id']} (rc {rc})")
        else:
            m = subprocess.run(["git", "merge", "--no-ff", "--no-edit", "-m", f"merge {tid} into {b['id']}", br], cwd=ROOT, capture_output=True, text=True)
            if m.returncode:
                subprocess.run(["git", "merge", "--abort"], cwd=ROOT, capture_output=True)
                say(f"   ❌ {tid}: its changes conflict with the batch; returned to the queue to run on its own")
                transition(tid, "ready", me(), f"merge conflict inside {b['id']}")
                set_frontmatter(TASKS / tid / "contract.md", owner="unassigned", batch="")
                b["tasks"].remove(tid)
                b["dropped"].append(tid)
            else:
                say(f"   ✅ {tid}: built and merged into {b['branch']}")
        git("worktree", "remove", "--force", str(wt))
        git("branch", "-D", br)
    save_batch(b)


def run(a) -> int:
    if a.cmd == "waves":
        return waves_cmd(a.json)
    act = a.action or "next"
    if act in {"on", "off", "plan", "go"}:          # v4 fast add-on (fastmode.py)
        import fastmode
        return fastmode.run(a)
    if act == "bisect":                             # v4.1: find the task that broke the batch's shared gate
        import bisect_batch
        return bisect_batch.run(a)
    if act == "worker":
        return worker(a.arg or os.environ.get("AIDLC_TASK", ""))
    if act == "status":
        return status()
    if act == "drop":
        return drop(a.arg or "")
    if act == "abort":
        return abort()
    b = open_batch()
    if b:
        if a.run and b.get("headless") and any(task_status(t) == "executing" for t in b["tasks"]):
            build_parallel(b, max(1, a.parallel))
        return finish(load_batch(b["id"]))
    return start(a.max, a.tasks, a.dry_run, a.run, a.parallel)

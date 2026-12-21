#!/usr/bin/env python3
"""check-aidlc.py: CI guard that enforces the AI-DLC traceability chain on a PR.

Checks (fail = exit 1):
  1. PR title or branch references a TASK-#### id.
  2. ``.aidlc/state/tasks/TASK-####/contract.md`` exists, with size_mandates <= 3.
  3. ``test-report.md`` exists and is filled (no unfilled ``<sha>`` placeholder, has a result).
  4. PR body contains the mandatory sections (steps covered, files changed, test report).
  5. Any change under ``.aidlc/process/`` declares ``doc-change: A|C|X|R`` in the PR body;
     X/R also requires a touched ADR.
  6. ``acceptance.json`` (if present): every criterion ``passes: true``, and no criterion was
     removed or reworded versus the base branch (agents may only flip ``passes``).
  7. Task graph is valid (no cycles / unknown deps), via ready.py --check.
  8. Optional (``AIDLC_REQUIRE_TRAILERS=1``): every PR commit carries ``Task:`` and ``Agent:`` trailers.

Inputs come from environment variables (set by the GitHub workflow):
  PR_TITLE, PR_BODY, HEAD_REF, CHANGED_FILES (newline-separated), BASE_REF (e.g. main)

Usage (locally):
  PR_TITLE="feat(x): y [TASK-0001]" PR_BODY="$(cat body.md)" CHANGED_FILES="$(git diff --name-only main)" \
    python3 .aidlc/scripts/check-aidlc.py

Modes (v3.5):
  * batch PR: ``BATCH-…`` in the title or branch (from ``aidlc fast``) checks every task in that batch.
  * plan-only PR: when every changed file is planning or state (task folders, decisions, inception/, IDEA.md,
    approvals, ledger, batches, STATUS.md), no TASK id or test report is needed. The graph is still checked, and each
    changed task needs a happy + failure criterion with a verify command. (Feedback C1.)
  * Dependabot branches (``dependabot/…``) are skipped automatically.
  * scoped skips: ``[aidlc-skip:test-report]``, ``[aidlc-skip:sections]``, ``[aidlc-skip:trailers]``,
    ``[aidlc-skip:doc-change]`` skip one check; ``[aidlc-skip]`` skips all. Every skip needs a
    ``Skip-justification: <why>`` line (≥ 20 characters) in the PR body. (Feedback R3.)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TASK_RE = re.compile(r"TASK-\d{4}")
BATCH_RE = re.compile(r"BATCH-[0-9]{8}-[0-9a-f]{4}")
SCOPES = {"test-report", "sections", "trailers", "doc-change"}
PLAN_PATHS = (".aidlc/state/tasks/", ".aidlc/state/decisions/", ".aidlc/state/batches/", "inception/", "IDEA.md",
              ".aidlc/state/approvals.jsonl", ".aidlc/state/ledger.jsonl", ".aidlc/state/backlog.md", "STATUS.md")
REQUIRED_SECTIONS = ("Steps / tasks covered", "Files changed", "Test report")


def fail(errors: list[str]) -> None:
    """Print all errors and exit non-zero."""
    print("❌ AI-DLC check failed:")
    for e in errors:
        print(f"   - {e}")
    print("See AGENTS.md and .aidlc/process/05-git-pr-policy.md")
    sys.exit(1)


def _git(*args: str) -> tuple[int, str]:
    """Run git at the repo root; return (returncode, stdout)."""
    p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return p.returncode, p.stdout


def check_acceptance(tid: str, acc: Path) -> list[str]:
    """All criteria must pass, and none may be removed/reworded compared with the base branch."""
    errs: list[str] = []
    try:
        head = json.loads(acc.read_text())
    except json.JSONDecodeError:
        return [f"{tid}: acceptance.json is not valid JSON"]
    crit = {c["id"]: c for c in head.get("criteria", [])}
    failing = [cid for cid, c in crit.items() if not c.get("passes")]
    if failing:
        errs.append(f"{tid}: acceptance criteria not passing: {', '.join(failing)} (run ready.py --verify {tid})")
    base = os.environ.get("BASE_REF")
    if base:
        rc, old = _git("show", f"origin/{base}:./{acc.relative_to(ROOT).as_posix()}")
        if rc == 0 and old.strip():
            for c in json.loads(old).get("criteria", []):
                new = crit.get(c["id"])
                if new is None:
                    errs.append(f"{tid}: criterion {c['id']} was removed (needs human + contract change)")
                elif new.get("ears") != c.get("ears") or new.get("verify") != c.get("verify"):
                    errs.append(f"{tid}: criterion {c['id']} was reworded (agents may only flip 'passes')")
    return errs


def check_graph() -> list[str]:
    """Delegate graph validation to ready.py --check."""
    p = subprocess.run([sys.executable, str(ROOT / ".aidlc/scripts/ready.py"), "--check"],
                       cwd=ROOT, capture_output=True, text=True)
    return [] if p.returncode == 0 else [f"task graph: {line}" for line in p.stdout.splitlines() if line.strip()]


def check_trailers() -> list[str]:
    """Every commit in the PR range must carry Task: and Agent: trailers (agent provenance)."""
    base = os.environ.get("BASE_REF", "main")
    rc, out = _git("log", "--format=%H%x00%B%x1e", f"origin/{base}..HEAD")
    if rc != 0:
        return []
    errs = []
    for entry in filter(str.strip, out.split("\x1e")):
        sha, _, body = entry.strip().partition("\x00")
        if not re.search(r"^Task:\s*TASK-\d{4}", body, re.M) or not re.search(r"^Agent:\s*\S+", body, re.M):
            errs.append(f"commit {sha[:8]} lacks 'Task:'/'Agent:' trailers")
    return errs


def _skips(title: str, body: str) -> tuple[set[str], list[str]]:
    """Requested skips and the problems with them (unknown scope, no justification)."""
    asked = set(re.findall(r"\[aidlc-skip(?::([a-z-]+))?\]", title))
    scopes = {s or "all" for s in asked}
    errs = [f"unknown skip scope '{s}' (allowed: {', '.join(sorted(SCOPES))}, or [aidlc-skip])" for s in scopes - SCOPES - {"all"}]
    m = re.search(r"^Skip-justification:\s*(.+)$", body, re.M | re.I)
    if scopes and (not m or len(m.group(1).strip()) < 20):
        errs.append("a skip needs a 'Skip-justification: <why>' line of at least 20 characters in the PR body")
    return scopes & (SCOPES | {"all"}), errs


def is_plan_only(changed: list[str]) -> bool:
    return bool(changed) and all(f.startswith(PLAN_PATHS) for f in changed)


def check_plan(changed: list[str]) -> list[str]:
    """Plan-only PR: changed tasks are well-formed; the graph is valid."""
    errs = []
    for tid in sorted({m.group(0) for f in changed for m in [TASK_RE.search(f)] if m and f.startswith(".aidlc/state/tasks/")}):
        acc = ROOT / ".aidlc" / "state" / "tasks" / tid / "acceptance.json"
        if not acc.exists():
            continue                                  # a removed task folder
        try:
            crit = json.loads(acc.read_text()).get("criteria", [])
        except json.JSONDecodeError:
            errs.append(f"{tid}: acceptance.json is not valid JSON")
            continue
        kinds = {c.get("kind") for c in crit}
        if crit and not {"happy", "failure"} <= kinds:
            errs.append(f"{tid}: needs a happy and a failure criterion")
        errs += [f"{tid}: criterion {c.get('id')} has no verify command" for c in crit if not str(c.get("verify") or "").strip()]
    return errs + check_graph()


def batch_tasks(text: str) -> tuple[list[str], list[str]]:
    """Task ids of every BATCH-… referenced (from .aidlc/state/batches/<id>.json)."""
    ids, errs = [], []
    for b in sorted(set(BATCH_RE.findall(text))):
        f = ROOT / ".aidlc" / "state" / "batches" / f"{b}.json"
        if not f.exists():
            errs.append(f"{b}: no .aidlc/state/batches/{b}.json")
            continue
        ids += json.loads(f.read_text()).get("tasks", [])
    return ids, errs


def main() -> None:
    """Run all checks against the PR metadata from the environment."""
    title = os.environ.get("PR_TITLE", "")
    body = os.environ.get("PR_BODY", "")
    ref = os.environ.get("HEAD_REF", "")
    changed = [f for f in os.environ.get("CHANGED_FILES", "").splitlines() if f.strip()]

    if ref.startswith("dependabot/"):
        print("✅ Dependabot PR: AI-DLC traceability not required (dependency checks still run).")
        return
    skips, errors = _skips(title, body)
    if "all" in skips:
        if errors:
            fail(errors)
        print("⚠️  [aidlc-skip]: all AI-DLC traceability checks bypassed. Justification is in the PR body.")
        return
    for s in sorted(skips):
        print(f"⚠️  [aidlc-skip:{s}]: this one check is skipped (justified in the PR body)")

    if is_plan_only(changed) and not TASK_RE.search(title) and not BATCH_RE.search(f"{title} {ref}"):
        errors += check_plan(changed)
        if "sections" not in skips and "steps / tasks covered" not in body.lower():
            errors.append("PR body missing section: 'Steps / tasks covered'")
        if errors:
            fail(errors)
        print(f"✅ AI-DLC plan-only PR checks passed ({len(changed)} planning/state file(s))")
        return

    bids, berr = batch_tasks(f"{title} {ref}")
    errors += berr
    ids = sorted(set(TASK_RE.findall(f"{title} {ref}")) | set(bids))
    if not ids:
        errors.append("No TASK-#### or BATCH-… in PR title or branch name (a PR that only changes plans/state needs neither).")

    for tid in ids:
        tdir = ROOT / ".aidlc" / "state" / "tasks" / tid
        contract = tdir / "contract.md"
        report = tdir / "test-report.md"
        if not contract.exists():
            errors.append(f"{tid}: missing {contract.relative_to(ROOT)}")
        else:
            m = re.search(r"^size_mandates:\s*(\d+)", contract.read_text(), re.M)
            if m and int(m.group(1)) > 3:
                errors.append(f"{tid}: size_mandates > 3, so split the task.")
        if "test-report" in skips:
            pass
        elif not report.exists():
            errors.append(f"{tid}: missing test-report.md")
        else:
            txt = report.read_text()
            result = re.search(r"\*\*Result:\*\*\s*(.+)", txt)
            filled = result and ("PASS" in result.group(1)) != ("FAIL" in result.group(1))
            if "<sha>" in txt or not filled:
                errors.append(f"{tid}: test-report.md is not filled in (commit sha + single PASS/FAIL result).")
            elif "FAIL" in result.group(1):
                errors.append(f"{tid}: test report result is FAIL.")

        acc = tdir / "acceptance.json"
        if acc.exists():
            errors += check_acceptance(tid, acc)

    errors += check_graph()
    if os.environ.get("AIDLC_REQUIRE_TRAILERS") == "1" and "trailers" not in skips:
        errors += check_trailers()

    for section in REQUIRED_SECTIONS if "sections" not in skips else ():
        if section.lower() not in body.lower():
            errors.append(f"PR body missing section: '{section}' (./aidlc pr body {ids[0] if ids else 'TASK-####'} writes one)")

    if any(f.startswith(".aidlc/process/") for f in changed) and "doc-change" not in skips:
        m = re.search(r"doc-change:\s*([ACXR])", body)
        if not m:
            errors.append("Process docs changed: declare 'doc-change: A|C|X|R' in the PR body.")
        elif m.group(1) in "XR" and not any("/decisions/ADR-" in f for f in changed):
            errors.append("Doc change class X/R requires an ADR in the same PR.")

    if errors:
        fail(errors)
    print(f"✅ AI-DLC checks passed for {', '.join(ids) or 'PR'}")


if __name__ == "__main__":
    main()

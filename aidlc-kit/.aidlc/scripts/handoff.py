#!/usr/bin/env python3
"""handoff.py: write or accept a handoff capsule for switching sessions, agents or LLMs (process/15).

Usage:
  handoff.py write  TASK-0004 --from claude-code [--to codex] [--summary "..."] [--next "cmd1" --next "cmd2"]
  handoff.py accept TASK-0004 --by codex --summary "goal; state; next step; risks"
  handoff.py show   TASK-0004

`write` pre-fills git sha/branch and AC status from acceptance.json, keeping any text fields already in the file.
`accept` records the receiver's read-back and checks that HEAD matches the capsule's sha (warns on mismatch, exit 3).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from aidlc_lib import event_path, LOGS, TASKS, append_jsonl, git, now  # noqa: E402


def _paths(tid: str):
    """Return (task_dir, capsule_path) or exit if the task doesn't exist."""
    d = TASKS / tid
    if not d.exists():
        sys.exit(f"❌ unknown task {tid}")
    return d, d / "handoff.json"


def write(a) -> None:
    """Create or refresh the capsule with mechanical facts; preserve human/agent-written fields."""
    d, cap = _paths(a.task)
    data = json.loads(cap.read_text()) if cap.exists() else {}
    acc = d / "acceptance.json"
    criteria = json.loads(acc.read_text()).get("criteria", []) if acc.exists() else []
    data.update({"task": a.task, "from": a.sender, "to": a.to or data.get("to", "any"), "ts": now(),
                 "branch": git("rev-parse", "--abbrev-ref", "HEAD"), "git_sha": git("rev-parse", "HEAD"),
                 "acceptance": {c["id"]: bool(c.get("passes")) for c in criteria}, "read_back": None})
    if a.summary:
        data["state_summary"] = a.summary
    if a.next:
        data["next_steps"] = a.next
    for k in ("done", "open_questions", "decisions", "assumptions", "gotchas", "context_delta"):
        data.setdefault(k, [])
    data.setdefault("state_summary", "<fill: one line>")
    data.setdefault("next_steps", ["<fill: exact next command>"])
    data.setdefault("tests", {"command": "make test", "status": "<pass|fail|failing-known>"})
    cap.write_text(json.dumps(data, indent=2) + "\n")
    append_jsonl(event_path(a.task), {"ts": now(), "agent": a.sender, "role": "builder", "task": a.task,
                                          "event": "handoff", "name": "write", "status": "ok", "attrs": {"to": data["to"]}})
    todo = [k for k in ("state_summary", "next_steps") if "<fill" in json.dumps(data[k])]
    print(f"✅ wrote {cap}" + (f"  ⚠️ still to fill: {', '.join(todo)}" if todo else ""))


def accept(a) -> None:
    """Record the read-back; verify the working tree is at the capsule's commit."""
    _d, cap = _paths(a.task)
    if not cap.exists():
        sys.exit("❌ no handoff.json for this task")
    data = json.loads(cap.read_text())
    head = git("rev-parse", "HEAD")
    sha_match = bool(head) and head == data.get("git_sha")
    data["read_back"] = {"by": a.by, "ts": now(), "summary": a.summary, "sha_match": sha_match}
    cap.write_text(json.dumps(data, indent=2) + "\n")
    append_jsonl(event_path(a.task), {"ts": now(), "agent": a.by, "role": "builder", "task": a.task,
                                          "event": "handoff", "name": "accept", "status": "ok" if sha_match else "fail",
                                          "attrs": {"from": data.get("from"), "sha_match": sha_match}})
    print(json.dumps({k: data.get(k) for k in ("state_summary", "next_steps", "open_questions", "gotchas", "context_delta")}, indent=2))
    if not sha_match:
        print(f"⚠️ HEAD {head[:8] or '?'} != capsule {str(data.get('git_sha'))[:8]}: check out the capsule's branch/commit or ask before continuing.")
        sys.exit(3)
    print("✅ read-back recorded. Acquire the lock and continue.")


def show(a) -> None:
    """Pretty-print the capsule."""
    _d, cap = _paths(a.task)
    print(cap.read_text() if cap.exists() else "(no handoff.json)")


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write")
    w.add_argument("task")
    w.add_argument("--from", dest="sender", required=True)
    w.add_argument("--to")
    w.add_argument("--summary")
    w.add_argument("--next", action="append")
    c = sub.add_parser("accept")
    c.add_argument("task")
    c.add_argument("--by", required=True)
    c.add_argument("--summary", required=True)
    s = sub.add_parser("show")
    s.add_argument("task")
    a = ap.parse_args()
    {"write": write, "accept": accept, "show": show}[a.cmd](a)


if __name__ == "__main__":
    main()

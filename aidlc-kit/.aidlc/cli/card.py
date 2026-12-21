"""card.py: the task card, one page that is all a builder needs (v4 learnability).

Why: the kit has 41 process docs, 15 skills and 400+ features. A builder agent does not need to learn the kit;
it needs its task: what to build, where it may write, how "done" is checked, and the three commands that move
the task on. Everything else is the harness's job. (Superpowers writes plans "for a builder with zero context";
GSD keeps the main context small; Amp hands off to a fresh, goal-scoped thread instead of compacting.)

    ./aidlc card TASK [--write]     print the card (and save it as the task's card.md)

The card is also served by the MCP server (resource aidlc://task/<id>/card, tool aidlc_task_card) and is what
the harness sends to a headless builder in place of a long prompt.
"""
from __future__ import annotations

import re

from core import load_all_tasks, load_config, read_json, say, task_dir

RULES = [
    "Write only inside **May write**. Need another file? Stop and say why (the plan changes first; a human approves).",
    "Read the context package first; read more only with a reason: `./aidlc retrieval expand TASK PATH --reason \"…\"`.",
    "Tests first. Never weaken, skip or delete a test to pass a check.",
    "Never approve, merge, push to the base branch, or edit `.aidlc/` policy, CLI or ledger files.",
    "Unsure about scope or a requirement? Write the question in the task's questions.md and pick other work.",
]


def card(tid: str) -> str:
    import planq
    tasks = load_all_tasks()
    t = tasks[tid]
    d = task_dir(tid)
    parts = planq.contract_parts((d / "contract.md").read_text(errors="replace"))
    acc = (read_json(d / "acceptance.json", {}) or {}).get("criteria", [])
    b = read_json(d / "boundary.json", {}) or {}
    cfg = load_config()
    lines = [f"# {tid}: {t.get('title')}", "",
             f"risk {t.get('risk_class')} · size {t.get('size_mandates')} · status {t['status']} · base `{cfg['base_branch']}`", ""]

    def sec(title: str, items: list[str], numbered: bool = False) -> None:
        if not items:
            return
        lines.append(f"## {title}")
        for i, x in enumerate(items, 1):
            x = re.sub(r"^\s*(?:[-*]|\d+\.)\s*", "", x)
            lines.append(f"{i}. {x}" if numbered else f"- {x}")
        lines.append("")

    sec("Goal", parts["goal"][:2])
    sec("In scope", parts["scope_in"])
    sec("Not in scope", parts["non_goals"])
    sec("Approach", parts["approach"])
    sec("Steps", parts["steps"], numbered=True)
    if acc:
        lines.append("## Done when (each command must exit 0)")
        for c in acc:
            lines.append(f"- **{c.get('id')}** ({c.get('kind')}) {c.get('ears')}  \n  `{c.get('verify')}`")
        lines.append("")
    deps = [f"{x} ({tasks.get(x, {}).get('status', '?')}): {tasks.get(x, {}).get('title', '')}" for x in t.get("blocked_by") or []]
    sec("Builds on", deps)
    write = b.get("write") or t["touches"]
    lines += ["## May write", ", ".join(f"`{x}`" for x in write) or "(nothing: touches is empty, ask for a plan change)", ""]
    if b.get("read"):
        lines += ["## May read without asking", ", ".join(f"`{x}`" for x in b["read"][:25]) + (" …" if len(b["read"]) > 25 else ""), ""]
    lines += ["## Context", f"`.aidlc/state/tasks/{tid}/context-package.md` (built for this task; start there)", "",
              "## Commands", "```", f"./aidlc build-and-test next --task {tid}     # after implementing: verify + request review",
              f"./aidlc retrieval task {tid}                # more relevant files, with reasons",
              f"./aidlc handoff {tid}                       # stopping before done", "```", "",
              "## Rules", *[f"{i}. {r.replace('TASK', tid)}" for i, r in enumerate(RULES, 1)], ""]
    return "\n".join(lines)


def run(args) -> int:
    text = card(args.id)
    if getattr(args, "write", False):
        (task_dir(args.id) / "card.md").write_text(text, encoding="utf-8")
    say(text)
    return 0

"""aidlc export: one task's whole context, as files you can take to another folder or paste into another tool.

    ./aidlc export TASK-0007                       → .aidlc.local/export/TASK-0007/
    ./aidlc export TASK-0007 --out ../scratch      → any folder outside this repository
    ./aidlc export TASK-0007 --stdout              → one Markdown document on stdout (to paste into a chat)

What goes in (all of it already inside the task's boundary): the task card, the contract, the acceptance criteria,
the context package, the files the task may change (`touches`), the files the context package lists, and RETURN.md,
which says how to bring the work back so the gates still run. What stays out: hold-out tests, secret files, the
ledger and approvals, and anything outside the task's boundary. The export is a copy for reading and editing
elsewhere; the governed record stays in this repository, and the work only counts once it is committed back here and
`./aidlc build-and-test next` verifies it.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from core import AIDLC, LOCAL, ROOT, load_all_tasks, now, say

KEEP_OUT = (".aidlc/state/ledger.jsonl", ".aidlc/state/approvals.jsonl", ".aidlc/holdout/")


def _allowed(rel: str) -> bool:
    rel = rel.replace("\\", "/")
    if any(rel == k or rel.startswith(k) for k in KEEP_OUT):
        return False
    try:
        import holdout
        if holdout.is_holdout(rel):
            return False
    except Exception:
        pass
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("aidlc_guard", AIDLC / "policy" / "guard.py")
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        if guard.check_path(rel):
            return False
    except Exception:
        return False          # a broken guard must not let secrets out
    return True


def collect(tid: str) -> dict:
    """Build the export: documents to write and repository files to copy."""
    tasks = load_all_tasks()
    if tid not in tasks:
        raise SystemExit(f"❌ no task {tid}")
    t = tasks[tid]
    tdir: Path = t["_dir"]
    import card as cardmod
    import context as cx
    pkg = cx.build_package(tid, write=False)
    docs = {"CARD.md": cardmod.card(tid), "CONTEXT.md": cx.render(pkg)}
    for name in ("contract.md", "acceptance.json"):
        if (tdir / name).exists():
            docs[name] = (tdir / name).read_text(encoding="utf-8")
    want = list(t["touches"]) + [s for s in pkg.get("on_demand", []) if "/" in s or "." in s]
    want += [i["source"] for i in pkg["items"] if i.get("kind") == "file" and i.get("inline")]
    files, skipped = [], []
    for rel in dict.fromkeys(want):
        p = ROOT / rel
        if not p.is_file():
            continue
        (files if _allowed(rel) else skipped).append(rel)
    docs["RETURN.md"] = _return_doc(tid, t, files)
    return {"task": tid, "title": t.get("title", ""), "docs": docs, "files": files, "skipped": skipped,
            "tokens": pkg.get("used_tokens"), "built": now()}


def _return_doc(tid: str, t: dict, files: list[str]) -> str:
    return "\n".join([
        f"# Bringing {tid} back", "",
        "This folder is a copy. The gates, the evaluator, the ledger and your approval all live in the repository it came from.", "",
        "1. Change only the files under `files/` that the task may touch:",
        *(f"   - `{f}`" for f in t["touches"]),
        "2. Copy your changed files back to the same paths in the repository.",
        f"3. Commit there with the task in the message: `git commit -m \"feat: ... [{tid}]\"`.",
        f"4. Run `./aidlc build-and-test next --task {tid}` in the repository. It verifies every criterion fresh and runs "
        "the evaluator, so nothing done here is trusted until it passes there.", "",
        "Files outside the task's touches are here for reading only; an edit to them will be vetoed.",
    ]) + "\n"


def write(exp: dict, out: Path) -> Path:
    out = out.resolve()
    if out == ROOT or ROOT in out.parents and not str(out).startswith(str(LOCAL.resolve())):
        raise SystemExit("❌ --out must be outside this repository (or under .aidlc.local/), so the copy is never committed")
    if out.exists():
        shutil.rmtree(out / "files", ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    for name, text in exp["docs"].items():
        (out / name).write_text(text, encoding="utf-8")
    for rel in exp["files"]:
        dst = out / "files" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dst)
    (out / "export.json").write_text(json.dumps({k: exp[k] for k in ("task", "title", "files", "skipped", "tokens", "built")},
                                                indent=1) + "\n", encoding="utf-8")
    return out


def as_markdown(exp: dict) -> str:
    parts = [f"# {exp['task']} {exp['title']}: full context", ""]
    for name in ("CARD.md", "CONTEXT.md", "contract.md", "acceptance.json"):
        if name in exp["docs"]:
            parts += [f"<!-- {name} -->", exp["docs"][name].rstrip(), ""]
    for rel in exp["files"]:
        lang = Path(rel).suffix.lstrip(".")
        parts += [f"## File: {rel}", f"```{lang}", (ROOT / rel).read_text(encoding="utf-8", errors="replace").rstrip(), "```", ""]
    parts += [exp["docs"]["RETURN.md"]]
    return "\n".join(parts)


def run(a) -> int:
    exp = collect(a.id)
    if a.stdout:
        sys.stdout.write(as_markdown(exp))
        return 0
    out = write(exp, Path(a.out) if a.out else LOCAL / "export" / a.id)
    say(f"✅ {a.id}: {len(exp['docs'])} documents and {len(exp['files'])} files → {out}")
    if exp["skipped"]:
        say(f"   left out (secrets, hold-out tests or records): {', '.join(exp['skipped'][:8])}")
    say(f"   Work there, then read {out / 'RETURN.md'} to bring the change back so the gates run.")
    return 0

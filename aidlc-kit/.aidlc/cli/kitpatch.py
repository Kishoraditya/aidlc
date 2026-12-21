"""kitpatch.py: record local changes to the kit itself, so they can be sent upstream (pilot feedback, "missing" #4).

    ./aidlc kit patch add "why this change was needed" [--title T]   record every kit file that differs from the lock:
                                                                      the reason, the files and the diff → KC-<n>
    ./aidlc kit patch list                                            the recorded patches
    ./aidlc kit patch export [--out FILE]                             one markdown file to send to the kit's maintainers

Patches live in .aidlc.local/kit-patches/ (developer-local, not committed: the diff may hold project details; read it
before sending). After recording, a human runs ./aidlc lock so the integrity baseline matches the patched kit.
"""
from __future__ import annotations

import json
import subprocess

from core import AIDLC, LOCAL, ROOT, VERSION, git, now, redact, say

DIR = LOCAL / "kit-patches"


def _changed() -> list[str]:
    import governance as gv
    return gv.integrity_diff()


def _diff(files: list[str]) -> str:
    base = git("log", "-1", "--format=%H", "--", ".aidlc/framework.lock") or "HEAD"
    p = subprocess.run(["git", "diff", base, "--", *files], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    untracked = [f for f in files if not git("ls-files", "--", f)]
    extra = "".join(f"\n--- /dev/null\n+++ b/{f}\n(new file, {(ROOT / f).stat().st_size if (ROOT / f).exists() else 0} bytes)\n" for f in untracked)
    return p.stdout + extra


def add(reason: str, title: str = "") -> int:
    if len(reason.strip()) < 15:
        raise SystemExit("❌ give the reason (at least 15 characters): what broke, and why this change fixes it")
    files = _changed()
    if not files:
        say("Nothing to record: every kit file matches .aidlc/framework.lock")
        return 0
    DIR.mkdir(parents=True, exist_ok=True)
    n = len(list(DIR.glob("KC-*.json"))) + 1
    rec = {"id": f"KC-{n}", "ts": now(), "kit_version": VERSION, "title": title or reason.split(".")[0][:80], "reason": redact(reason),
           "files": files, "by": git("config", "user.name") or "unknown"}
    (DIR / f"KC-{n}.json").write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    (DIR / f"KC-{n}.diff").write_text(redact(_diff(files)), encoding="utf-8")
    say(f"✅ KC-{n} recorded: {len(files)} file(s). Next (human): ./aidlc lock · send later with ./aidlc kit patch export")
    return 0


def list_() -> list[dict]:
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(DIR.glob("KC-*.json"), key=lambda p: int(p.stem[3:]))] if DIR.exists() else []
    for r in recs:
        say(f"  {r['id']:<6} {r['ts'][:10]} {r['title']} ({len(r['files'])} file(s))")
    if not recs:
        say("No kit patches recorded (./aidlc kit patch add \"why\")")
    return recs


def export(out: str | None = None) -> int:
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(DIR.glob("KC-*.json"), key=lambda p: int(p.stem[3:]))] if DIR.exists() else []
    if not recs:
        raise SystemExit("❌ no kit patches recorded")
    lines = [f"# Changes made to the AI-DLC kit ({recs[0]['kit_version']}) in {ROOT.name}", "",
             "Exported by `./aidlc kit patch export`. Read it before sending: diffs can contain project details.", ""]
    for r in recs:
        lines += [f"## {r['id']}: {r['title']}", f"- When: {r['ts']} · by {r['by']} · kit {r['kit_version']}", f"- Why: {r['reason']}",
                  f"- Files: {', '.join(r['files'])}", "", "```diff", (DIR / f"{r['id']}.diff").read_text(encoding="utf-8").rstrip(), "```", ""]
    target = ROOT / (out or ".aidlc.local/KIT-CHANGES.md")
    target.write_text("\n".join(lines), encoding="utf-8")
    say(f"✅ {target.relative_to(ROOT).as_posix()}: {len(recs)} patch(es)")
    return 0


def run(args: list[str], title: str = "", out: str | None = None) -> int:
    sub = args[0] if args else "list"
    if sub == "add":
        return add(" ".join(args[1:]), title)
    if sub == "list":
        list_()
        return 0
    if sub == "export":
        return export(out)
    raise SystemExit("usage: aidlc kit patch add \"why\" | list | export [--out FILE]")

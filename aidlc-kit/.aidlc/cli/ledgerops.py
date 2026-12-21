"""ledgerops.py: keep the hash-chained ledger linear across git branches (feedback S2 / KC-9).

A union merge of ``ledger.jsonl`` keeps both branches' new entries, chained to the same parent with duplicate
sequence numbers, so ``ledger verify`` fails. Two tools fix that without losing a single record:

    ./aidlc ledger merge %O %A %B      git merge driver (set up by ``aidlc init``): the default branch's entries stay
                                       byte-for-byte; the other side's new entries are re-chained after them
    ./aidlc ledger rebase [--prefer REF]   repair a ledger that was already forked (e.g. by a union merge or a web
                                       merge): entries found in REF's ledger (default: origin/main) stay as they
                                       are, every other entry is re-chained after them, in time order

A re-chained entry keeps its kind, subject, author, time, payload and payload hash; it gets a new ``seq``,
``prev`` and ``chk``, and records ``rechained_from`` (its old chk) so the history stays auditable. A signature
cannot survive re-chaining (it signed the old chk); it is kept as ``orig_sig`` and the entry reports unsigned.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from core import ROOT, git, say
from integrity import LEDGER, canonical, sha


def _parse(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(r, dict) and r.get("chk"):
            out.append(r)
    return out


def _valid_prefix(entries: list[dict]) -> list[dict]:
    """The entries that chain correctly from genesis, in order (stop at the first break)."""
    prev, keep = "genesis", []
    for r in entries:
        want = sha(r.get("prev", "") + canonical({k: v for k, v in r.items() if k not in {"chk", "sig"}}))[:32]
        if r.get("prev") != prev or r.get("chk") != want:
            break
        keep.append(r)
        prev = r["chk"]
    return keep


def rechain(kept: list[dict], extra: list[dict]) -> list[dict]:
    """kept stays verbatim; extra entries (not already in kept) are appended, re-chained, oldest first."""
    have = {r["chk"] for r in kept}
    out = list(kept)
    prev = out[-1]["chk"] if out else "genesis"
    seq = int(out[-1].get("seq", len(out))) if out else 0
    seen = set()
    for r in sorted((r for r in extra if r["chk"] not in have), key=lambda r: (str(r.get("ts", "")), int(r.get("seq", 0)))):
        if r["chk"] in seen:
            continue
        seen.add(r["chk"])
        body = {k: v for k, v in r.items() if k not in {"chk", "sig", "seq", "prev"}}
        if r.get("sig"):
            body["orig_sig"] = r["sig"]
        body.setdefault("rechained_from", r["chk"])
        seq += 1
        body = {"seq": seq, **body, "prev": prev}
        body["chk"] = sha(prev + canonical(body))[:32]
        out.append(body)
        prev = body["chk"]
    return out


def _write(path: Path, entries: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for r in entries:
            fh.write(json.dumps(r, default=str) + "\n")


def _default_branch() -> str:
    ref = git("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    return ref.split("/", 1)[1] if "/" in ref else "main"


def merge_driver(base: str, ours: str, theirs: str) -> int:
    """git merge driver: write the merged ledger to `ours`. Exit 0 = merged cleanly."""
    o = _parse(Path(ours).read_text(encoding="utf-8") if Path(ours).exists() else "")
    t = _parse(Path(theirs).read_text(encoding="utf-8") if Path(theirs).exists() else "")
    head = git("rev-parse", "--abbrev-ref", "HEAD")
    on_default = head in {_default_branch(), "main", "master"}
    keep, other = (o, t) if on_default else (t, o)        # the default branch's history is never rewritten
    keep = _valid_prefix(keep) or keep
    merged = rechain(keep, [r for r in o + t if r not in keep])
    _write(Path(ours), merged)
    return 0


def rebase(prefer: str | None = "origin/main", path: Path = LEDGER) -> dict:
    """Repair a forked ledger in place. Returns {kept, rechained, entries}."""
    cur = _parse(path.read_text(encoding="utf-8") if path.exists() else "")
    ref_entries = []
    if prefer:
        rel = path.relative_to(ROOT).as_posix()
        p = subprocess.run(["git", "show", f"{prefer}:./{rel}"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        ref_entries = _valid_prefix(_parse(p.stdout)) if p.returncode == 0 else []
    if ref_entries:
        keep = ref_entries
    else:
        keep = _valid_prefix(cur)
    merged = rechain(keep, cur)
    _write(path, merged)
    return {"kept": len(keep), "rechained": len(merged) - len(keep), "entries": len(merged), "prefer": prefer if ref_entries else None}


def setup_merge_driver() -> bool:
    """Register the driver in this clone's git config (what `aidlc init` and `aidlc doctor --fix` call)."""
    import sys
    cmd = f'"{sys.executable}" .aidlc/cli/aidlc.py ledger merge %O %A %B'
    ok = subprocess.run(["git", "config", "merge.aidlc-ledger.driver", cmd], cwd=ROOT).returncode == 0
    subprocess.run(["git", "config", "merge.aidlc-ledger.name", "AI-DLC ledger re-chain"], cwd=ROOT)
    return ok


def run(a) -> int:
    if a.action == "merge":
        if len(a.files or []) != 3:
            raise SystemExit("usage: aidlc ledger merge %O %A %B (git merge driver)")
        return merge_driver(*a.files)
    if a.action == "rebase":
        prefer = None if a.prefer in {"", "none"} else (a.prefer or "origin/main")
        r = rebase(prefer)
        import integrity
        ok = integrity.ledger_verify(quiet=True)["ok"]
        say(f"{'✅' if ok else '❌'} ledger rebased: {r['kept']} entries kept as they were"
            f"{' (from ' + r['prefer'] + ')' if r['prefer'] else ''}, {r['rechained']} re-chained after them, {r['entries']} in all")
        return 0 if ok else 1
    raise SystemExit("unknown ledger action")

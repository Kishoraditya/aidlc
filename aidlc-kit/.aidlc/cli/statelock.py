"""statelock.py: atomic, race-safe task state. Locks, leases and a hash-chained transition journal.

* ``task_lock(T)``: an exclusive OS file lock (fcntl, or msvcrt on Windows) around every read-modify-write of a
  task, so two agents on one machine can never both claim the same task or interleave a transition.
* **Leases** (``.aidlc.local/leases/T.json``, created with O_EXCL): a claim holds a lease with an owner, an expiry
  and heartbeats. A lease that expires (dead agent, killed laptop) can be taken over; a live one cannot.
  The pipeline renews it on every step; ``aidlc lease renew T`` does it by hand.
* **Journal integrity**: each ``state.jsonl`` line carries ``seq`` and ``chk`` = sha256(previous chk + record).
  A removed, edited or reordered line breaks the chain. History is written *before* the front-matter
  (intent first), so an interrupted transition is detectable: front-matter ≠ last history entry.
  ``verify_journal`` reports ``ok``, ``partial`` (safe to roll forward) or ``ambiguous`` (needs a human).

Cross-machine coordination still happens through git (claims are committed on the task branch); leases make
one machine race-safe and let any machine reclaim abandoned work after expiry.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCKS = ROOT / ".aidlc.local" / "locks"
LEASES = ROOT / ".aidlc.local" / "leases"
DEFAULT_TTL = 1800


@contextlib.contextmanager
def task_lock(tid: str, timeout: float = 30.0):
    """Exclusive lock for one task (blocks up to ``timeout`` seconds)."""
    LOCKS.mkdir(parents=True, exist_ok=True)
    fh = open(LOCKS / f"{tid}.lock", "a+")
    t0 = time.time()
    try:
        while True:
            try:
                if os.name == "nt":  # pragma: no cover - Windows
                    import msvcrt
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.time() - t0 > timeout:
                    raise TimeoutError(f"could not lock {tid} within {timeout}s (another agent holds it)")
                time.sleep(0.05)
        yield
    finally:
        try:
            if os.name == "nt":  # pragma: no cover
                import msvcrt
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        finally:
            fh.close()


# ------------------------------------------------------------------------------------------------ leases
def _lease_path(tid: str) -> Path:
    return LEASES / f"{tid}.json"


def lease(tid: str) -> dict | None:
    try:
        return json.loads(_lease_path(tid).read_text())
    except (OSError, json.JSONDecodeError):
        return None


def lease_live(rec: dict | None) -> bool:
    return bool(rec) and float(rec.get("expires", 0)) > time.time()


def acquire(tid: str, owner: str, ttl: int = DEFAULT_TTL) -> dict:
    """Race-safe claim: exactly one live owner. Raises RuntimeError if someone else holds a live lease."""
    LEASES.mkdir(parents=True, exist_ok=True)
    with task_lock(tid):
        cur = lease(tid)
        if lease_live(cur) and cur.get("owner") != owner:
            raise RuntimeError(f"{tid} is leased by {cur['owner']} until {datetime.fromtimestamp(cur['expires'], tz=timezone.utc):%H:%M:%SZ}")
        if cur and not lease_live(cur):
            _lease_path(tid).unlink(missing_ok=True)          # stale owner: expired lease is reclaimed
        rec = {"task": tid, "owner": owner, "acquired": time.time(), "expires": time.time() + ttl, "ttl": ttl,
               "heartbeats": 0, "pid": os.getpid(), "host": os.uname().nodename if hasattr(os, "uname") else "",
               "previous_owner": (cur or {}).get("owner") if cur and cur.get("owner") != owner else None}
        if cur and cur.get("owner") == owner:
            rec["acquired"] = cur.get("acquired", rec["acquired"])
            _write(tid, rec)
            return rec
        fd = os.open(_lease_path(tid), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        with os.fdopen(fd, "w") as fh:
            fh.write(json.dumps(rec))
        return rec


def _write(tid: str, rec: dict) -> None:
    sys_path = str(ROOT / ".aidlc" / "scripts")
    import sys
    if sys_path not in sys.path:
        sys.path.insert(0, sys_path)
    from aidlc_lib import atomic_write
    atomic_write(_lease_path(tid), json.dumps(rec))


def renew(tid: str, owner: str, ttl: int | None = None) -> dict:
    """Heartbeat: extend the lease. Fails if the lease was lost to someone else."""
    with task_lock(tid):
        cur = lease(tid)
        if not cur or cur.get("owner") != owner:
            raise RuntimeError(f"{tid}: lease not held by {owner} (held by {(cur or {}).get('owner')})")
        cur["expires"] = time.time() + (ttl or int(cur.get("ttl", DEFAULT_TTL)))
        cur["heartbeats"] = int(cur.get("heartbeats", 0)) + 1
        _write(tid, cur)
        return cur


def release(tid: str, owner: str | None = None) -> None:
    with task_lock(tid):
        cur = lease(tid)
        if cur and (owner is None or cur.get("owner") == owner):
            _lease_path(tid).unlink(missing_ok=True)


# ------------------------------------------------------------------------------------------------ journal
def chain(prev_chk: str, rec: dict) -> str:
    body = json.dumps({k: v for k, v in rec.items() if k != "chk"}, sort_keys=True)
    return hashlib.sha256((prev_chk + body).encode()).hexdigest()[:24]


def last_chk(path: Path) -> tuple[int, str]:
    seq, chk = 0, "genesis"
    if path.exists():
        for line in path.read_text(errors="replace").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            seq = int(r.get("seq", seq + 1))
            chk = r.get("chk", chk)
    return seq, chk


def append_record(path: Path, rec: dict) -> dict:
    """Append a chained record with fsync (caller holds the task lock)."""
    seq, prev = last_chk(path)
    rec = {**rec, "seq": seq + 1}
    rec["chk"] = chain(prev, rec)
    with path.open("a") as fh:
        fh.write(json.dumps(rec) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    return rec


def verify_journal(path: Path, frontmatter_status: str | None = None) -> dict:
    """Check the chain and the front-matter/journal agreement.

    state: ok | partial (front-matter lags the journal: roll forward) | broken (chain tampered or
    lines lost: needs a human) | legacy (written before v3.3, unchained) | empty
    """
    if not path.exists():
        return {"state": "empty", "problems": []}
    prev, problems, last_to, chained = "genesis", [], None, 0
    lines = [l for l in path.read_text(errors="replace").splitlines() if l.strip()]
    for i, line in enumerate(lines, 1):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            problems.append(f"line {i}: not JSON")
            continue
        if "chk" in r:
            chained += 1
            if r["chk"] != chain(prev, r):
                problems.append(f"line {i}: hash chain broken (edited, removed or reordered history)")
            prev = r["chk"]
        last_to = r.get("to", last_to)
    if problems:
        return {"state": "broken", "problems": problems, "last": last_to}
    if frontmatter_status and last_to and frontmatter_status != last_to:
        return {"state": "partial", "problems": [f"front-matter says {frontmatter_status}, journal says {last_to}"], "last": last_to}
    return {"state": "ok" if chained else "legacy", "problems": [], "last": last_to}

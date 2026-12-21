"""testdata.py: reproducible, safe test data. Make realistic scenarios reproducible without exposing real data.

    aidlc data list                          registered fixtures with provenance, version (sha) and classification
    aidlc data register PATH --kind synthetic|anonymized|handmade [--source S] [--generator CMD]
    aidlc data synth --schema schema.sql [--rows 25] [--seed 7] [--out fixtures/seed.sql]   deterministic synthetic rows
    aidlc data anonymize IN.csv --out OUT.csv [--columns a,b]   deterministic pseudonyms (HMAC, local salt)
    aidlc data verify                        hashes match, no PII/secrets in fixtures, nothing unregistered, no prod data
    aidlc data reset [--task T] [--yes]      reset the task's test database (refuses production-looking targets)

Registry: ``.aidlc/data/fixtures.json`` (Layer 1; content stays where it is, the registry records sha, size,
classification, generator, source *description* and version history). ``production`` is never an accepted
kind. Per-task isolation uses the env lifecycle variables (``AIDLC_DB=app_<task>``).
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import os
import random
import re
from datetime import date, timedelta
from pathlib import Path

from core import AIDLC, LOCAL, ROOT, event, now, project_files, read_json, say, sha256_file, write_json

REG = AIDLC / "data" / "fixtures.json"
FIXTURE_DIRS = re.compile(r"(^|/)(fixtures?|seeds?|testdata|test_data|__fixtures__|sample[-_]?data)(/|$)")
PII_COLS = re.compile(r"(?i)^(e?mail|email_address|phone|mobile|tel|first_?name|last_?name|full_?name|name|address|street|city|zip|postcode|"
                      r"ssn|aadhaar|pan|passport|dob|birth_?date|ip(_address)?|card(_number)?|iban|account(_number)?|username|user_?name)$")
FIRST = ["Asha", "Ravi", "Mei", "Lukas", "Amara", "Diego", "Noor", "Kenji", "Zara", "Ola", "Ines", "Tariq"]
LAST = ["Iyer", "Kowalski", "Okafor", "Silva", "Haddad", "Tanaka", "Murphy", "Novak", "Rossi", "Khan"]


def _reg() -> dict:
    return read_json(REG, None) or {"_doc": "Test-data registry (process/33). Never register production data.", "fixtures": {}}


def register(path: str, kind: str, source: str = "", generator: str = "", quiet: bool = False) -> dict:
    """Record a fixture's provenance and version."""
    if kind not in {"synthetic", "anonymized", "handmade"}:
        raise SystemExit("❌ --kind must be synthetic | anonymized | handmade (production data is never allowed)")
    p = (ROOT / path)
    if not p.exists():
        raise SystemExit(f"❌ {path} not found")
    rel = p.resolve().relative_to(ROOT.resolve()).as_posix()
    r = _reg()
    cur = r["fixtures"].get(rel, {"history": []})
    digest = sha256_file(p)
    if cur.get("sha256") and cur["sha256"] != digest:
        cur["history"].append({"sha256": cur["sha256"], "ts": cur.get("ts")})
    cur.update({"kind": kind, "sha256": digest, "bytes": p.stat().st_size, "ts": now(), "source": source, "generator": generator,
                "version": len(cur["history"]) + 1})
    r["fixtures"][rel] = cur
    write_json(REG, r)
    event("data", "ok", "", "register", path=rel, kind=kind)
    if not quiet:
        say(f"✅ registered {rel} ({kind}, v{cur['version']})")
    return cur


def _val(col: str, typ: str, i: int, rnd: random.Random):
    c, t = col.lower(), typ.lower()
    if "email" in c:
        return f"user{i}@example.test"
    if c in {"first_name", "firstname"}:
        return rnd.choice(FIRST)
    if c in {"last_name", "lastname"}:
        return rnd.choice(LAST)
    if "name" in c:
        return f"{rnd.choice(FIRST)} {rnd.choice(LAST)}"
    if "phone" in c or "mobile" in c:
        return f"+1-555-01{rnd.randint(10, 99)}"
    if "uuid" in t or c.endswith("uuid") or (c == "id" and "char" in t):
        return f"{rnd.getrandbits(32):08x}-0000-4000-8000-{rnd.getrandbits(48):012x}"
    if t.startswith(("int", "serial", "bigint", "smallint")):
        return i if c == "id" else rnd.randint(1, 25) if c.endswith("_id") else rnd.randint(1, 1000)
    if t.startswith(("bool",)):
        return rnd.choice([True, False])
    if t.startswith(("numeric", "decimal", "float", "double", "real", "money")):
        return round(rnd.uniform(1, 500), 2)
    if t.startswith("date"):
        return (date(2024, 1, 1) + timedelta(days=rnd.randint(0, 600))).isoformat()
    if t.startswith(("timestamp", "datetime")):
        return f"{(date(2024, 1, 1) + timedelta(days=rnd.randint(0, 600))).isoformat()}T{rnd.randint(0, 23):02d}:{rnd.randint(0, 59):02d}:00Z"
    if t.startswith("json"):
        return "{}"
    return f"{col}_{i}"


def synth(schema: str, rows: int = 25, seed: int = 7, out: str | None = None) -> Path:
    """Deterministic synthetic INSERTs (or CSV per table) from CREATE TABLE statements."""
    txt = (ROOT / schema).read_text()
    rnd = random.Random(seed)
    tables = re.findall(r"(?is)create\s+table\s+(?:if\s+not\s+exists\s+)?[`\"]?(\w+)[`\"]?\s*\((.*?)\);", txt)
    if not tables:
        raise SystemExit(f"❌ no CREATE TABLE statements in {schema}")
    outp = ROOT / (out or f"fixtures/{Path(schema).stem}.seed.sql")
    outp.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"-- synthetic data generated by `aidlc data synth --schema {schema} --rows {rows} --seed {seed}`: no real data"]
    for table, body in tables:
        cols = []
        for line in body.split(","):
            m = re.match(r"\s*[`\"]?(\w+)[`\"]?\s+(\w+)", line)
            if m and m.group(1).lower() not in {"primary", "foreign", "unique", "constraint", "check", "key", "index"}:
                cols.append((m.group(1), m.group(2)))
        for i in range(1, rows + 1):
            vals = []
            for c, t in cols:
                v = _val(c, t, i, rnd)
                vals.append("NULL" if v is None else str(v).upper() if isinstance(v, bool) else str(v) if isinstance(v, (int, float)) else "'" + str(v).replace("'", "''") + "'")
            lines.append(f"INSERT INTO {table} ({', '.join(c for c, _ in cols)}) VALUES ({', '.join(vals)});")
    outp.write_text("\n".join(lines) + "\n")
    register(outp.relative_to(ROOT).as_posix(), "synthetic", source=f"schema {schema}", generator=f"aidlc data synth --schema {schema} --rows {rows} --seed {seed}", quiet=True)
    say(f"✅ {len(tables)} table(s) × {rows} rows → {outp.relative_to(ROOT).as_posix()} (deterministic, seed {seed})")
    return outp


def _salt() -> bytes:
    p = LOCAL / "data-salt"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(os.urandom(32))
    return p.read_bytes()


def _pseudo(col: str, value: str) -> str:
    if not value:
        return value
    h = hmac.new(_salt(), f"{col}:{value}".encode(), hashlib.sha256).hexdigest()
    c = col.lower()
    if "mail" in c:
        return f"user_{h[:10]}@example.test"
    if "phone" in c or "mobile" in c or c == "tel":
        return f"+1-555-{int(h[:6], 16) % 10000:04d}"
    if "name" in c:
        return f"{FIRST[int(h[:2], 16) % len(FIRST)]} {LAST[int(h[2:4], 16) % len(LAST)]}"
    if c in {"dob", "birth_date", "birthdate"}:
        return f"19{70 + int(h[:2], 16) % 30}-01-01"
    if "ip" in c:
        return f"10.{int(h[:2], 16)}.{int(h[2:4], 16)}.{int(h[4:6], 16)}"
    return f"anon_{h[:12]}"


def anonymize(src: str, out: str, columns: str = "") -> Path:
    """CSV → pseudonymised CSV (consistent per value, so joins still work). Only the derived file is registered."""
    import governance as gv
    rows = list(csv.DictReader(io.StringIO((ROOT / src).read_text(errors="replace"))))
    if not rows:
        raise SystemExit(f"❌ {src} has no rows")
    cols = [c.strip() for c in columns.split(",") if c.strip()] or [c for c in rows[0] if PII_COLS.match(c)]
    for c in rows[0]:
        if c not in cols and any(re.search(rx, str(r[c] or "")) for r in rows[:50] for name, rx in gv.PII_RX.items() if name != "card"):
            cols.append(c)
    outp = ROOT / out
    outp.parent.mkdir(parents=True, exist_ok=True)
    with outp.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: (_pseudo(k, v) if k in cols else v) for k, v in r.items()})
    src_sha = hashlib.sha256((ROOT / src).read_bytes()).hexdigest()[:16]
    register(out, "anonymized", source=f"derived from a file with sha {src_sha} (original not stored)", generator=f"aidlc data anonymize --columns {','.join(cols)}", quiet=True)
    say(f"✅ anonymized {len(rows)} rows, columns {', '.join(cols) or '(none detected)'} → {out}")
    if (ROOT / src).resolve().is_relative_to(ROOT.resolve()) and not str(src).startswith(".aidlc.local"):
        say(f"⚠️  delete or move the original {src} out of the repository: raw personal data must not be committed")
    return outp


def verify() -> int:
    """Integrity + safety of all fixtures."""
    import governance as gv
    r = _reg()
    problems = []
    for rel, meta in r["fixtures"].items():
        p = ROOT / rel
        if not p.exists():
            problems.append(f"missing: {rel}")
            continue
        if sha256_file(p) != meta["sha256"]:
            problems.append(f"changed without re-registering: {rel} (run ./aidlc data register {rel} --kind {meta['kind']})")
    candidates = [f for f in project_files() if FIXTURE_DIRS.search(f) and re.search(r"\.(sql|csv|json|ya?ml|jsonl|ndjson|xml)$", f)]
    for f in candidates:
        if f not in r["fixtures"]:
            problems.append(f"unregistered fixture: {f} (register it with its provenance)")
    pii = gv.scan("pii", candidates) + gv.scan("secrets", candidates)
    for x in pii:
        line = ((ROOT / x["file"]).read_text(errors="replace").splitlines() + [""])[int(x["line"]) - 1]
        hits = re.findall(gv.PII_RX[x["type"]], line) if x["type"] in gv.PII_RX else [line]
        fictional = all(re.search(r"(example\.(test|com|org)$|555[- ]?\d)", str(h)) for h in hits)   # reserved test domains / 555 numbers
        if not fictional:
            problems.append(f"{x['type']} in fixture {x['file']}:{x['line']}")
    for f in candidates:
        txt = (ROOT / f).read_text(errors="replace")[:200000]
        if re.search(r"(?i)\b(prod(uction)?[_-]?(dump|export|backup)|pg_dump.*prod)\b", txt + f):
            problems.append(f"looks like a production export: {f}")
    for p in problems:
        say(f"  ❌ {p}")
    say(f"{'✅' if not problems else '❌'} {len(r['fixtures'])} registered fixture(s), {len(candidates)} fixture file(s) checked")
    return 1 if problems else 0


def cli(a) -> int:
    if a.action == "list":
        for rel, m in _reg()["fixtures"].items():
            say(f"  {m['kind']:<10} v{m['version']} {rel}  sha {m['sha256'][:10]}  {m.get('source', '')[:50]}")
        return 0
    if a.action == "register":
        register(a.path, a.kind, a.source, a.generator)
        return 0
    if a.action == "synth":
        synth(a.schema or a.path, a.rows, a.seed, a.out)
        return 0
    if a.action == "anonymize":
        if not a.out:
            raise SystemExit("❌ --out required")
        anonymize(a.path, a.out, a.columns)
        return 0
    if a.action == "verify":
        return verify()
    import envlife
    cfg = read_json(AIDLC / "config" / "environment.json", {}) or {}
    cmds = (cfg.get("lifecycle") or {}).get("reset_data") or (cfg.get("lifecycle") or {}).get("reset") or []
    if not cmds:
        say("❌ no reset commands: add lifecycle.reset_data in .aidlc/config/environment.json")
        return 1
    target = " ".join(os.environ.get(v, "") for v in ("DATABASE_URL", "PGHOST", "MYSQL_HOST", "MONGODB_URI", "REDIS_URL"))
    if envlife.PROD_MARKERS.search(target):
        say("❌ refusing to reset: a database variable points at a production-looking host")
        return 2
    if not a.yes:
        say("reset deletes the task's test data. Re-run with --yes to confirm.")
        return 2
    return envlife._print(envlife._run_stage("reset-data", cmds, a.task))

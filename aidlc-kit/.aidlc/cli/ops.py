"""ops.py: production feedback loop. Read-only by default, investigation first, changes only through tasks.

    aidlc ops ingest FILE [--source sentry|datadog|generic|log|feedback]   alerts / errors / logs / customer feedback
    aidlc ops list                    open incidents with correlation to releases and tasks
    aidlc ops triage [--tasks]        regressions + suspected changes; --tasks drafts investigation tasks (role ops,
                                      read-only capabilities, production:read only) for a human to approve
    aidlc ops postmortem INC-ID       prefilled, blameless post-mortem; lessons can be added to the playbook

Ingested data is redacted and summarised into ``.aidlc/state/ops/incidents.jsonl`` (Layer 1); raw input goes to
the Layer-2 evidence store. Correlation: first-seen time vs release tags and the tasks merged between the
previous tag and that time. A signature first seen right after a release is flagged as a likely regression.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from core import ROOT, STATE, artifact_store, event, git, new_task, now, read_json, redact, say, set_frontmatter, sha256_file, write_json

OPS = STATE / "ops"
INC = OPS / "incidents.jsonl"


def _ts(v) -> str:
    if v is None:
        return now()
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v / 1000 if v > 1e11 else v, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    s = str(v)
    m = re.match(r"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})", s)
    return f"{m.group(1)}T{m.group(2)}Z" if m else now()


def _signature(text: str) -> str:
    """Stable fingerprint: the governance error signature for stack-like text, else the normalised title."""
    import governance as gv
    import hashlib
    sig = gv.error_signature(text) if re.search(r"(?i)error|exception|traceback|panic|fatal", text) else ""
    if not sig or sig.startswith("da39a3ee"):
        norm = re.sub(r"\b[0-9a-f]{8,}\b|\d+", "N", text.lower()).strip()
        sig = hashlib.sha1(norm.encode()).hexdigest()[:12]
    return sig


def parse(text: str, source: str = "auto") -> list[dict]:
    """Normalise alerts/errors/logs/feedback into events {ts, service, severity, kind, title, signature, count, release}."""
    out = []
    data = None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        lines = [l for l in text.splitlines() if l.strip()]
        if all(l.strip().startswith("{") for l in lines[:5]) and lines:
            data = [json.loads(l) for l in lines if l.strip().startswith("{")]
    if data is None:                                     # plain log lines
        groups: dict[str, dict] = {}
        for line in text.splitlines():
            if re.search(r"\b(ERROR|CRITICAL|FATAL|Exception|Traceback|panic:)\b", line):
                sig = _signature(line)
                g = groups.setdefault(sig, {"ts": _ts(line), "service": "unknown", "severity": "error", "kind": "error",
                                            "title": redact(line.strip())[:160], "signature": sig, "count": 0, "release": None})
                g["count"] += 1
        return list(groups.values())
    items = data if isinstance(data, list) else data.get("issues") or data.get("events") or data.get("alerts") or [data]
    for it in items:
        if not isinstance(it, dict):
            continue
        if source == "sentry" or "culprit" in it or "firstSeen" in it:
            out.append({"ts": _ts(it.get("firstSeen") or it.get("dateCreated")), "last": _ts(it.get("lastSeen")), "service": (it.get("project") or {}).get("slug", "unknown") if isinstance(it.get("project"), dict) else str(it.get("project", "unknown")),
                        "severity": it.get("level", "error"), "kind": "performance" if re.search(r"(?i)latency|p9[59]|slow|timeout|duration", str(it.get("title"))) else "error", "title": redact(str(it.get("title", "")))[:160],
                        "signature": _signature(f"{it.get('title')} {it.get('culprit')}"), "count": int(it.get("count") or 1), "release": (it.get("firstRelease") or {}).get("version") if isinstance(it.get("firstRelease"), dict) else it.get("release")})
        elif source == "datadog" or "alert_type" in it or "date_happened" in it:
            tags = it.get("tags") or []
            svc = next((t.split(":", 1)[1] for t in tags if str(t).startswith("service:")), "unknown")
            title = str(it.get("title", ""))
            out.append({"ts": _ts(it.get("date_happened")), "service": svc, "severity": it.get("alert_type", "error"),
                        "kind": "performance" if re.search(r"(?i)latency|p9[59]|slow|duration|cpu|memory", title) else "alert",
                        "title": redact(title)[:160], "signature": _signature(title), "count": 1, "release": next((t.split(":", 1)[1] for t in tags if str(t).startswith("version:")), None)})
        elif source == "feedback" or it.get("kind") == "feedback" or "rating" in it:
            txt = str(it.get("text") or it.get("message") or "")
            out.append({"ts": _ts(it.get("ts") or it.get("created_at")), "service": it.get("service", "product"), "severity": "info",
                        "kind": "feedback", "title": redact(txt)[:160], "signature": _signature(" ".join(sorted(set(re.findall(r"[a-z]{5,}", txt.lower())))[:6])),
                        "count": 1, "release": it.get("release"), "rating": it.get("rating")})
        else:
            title = str(it.get("title") or it.get("message") or it.get("msg") or "")
            out.append({"ts": _ts(it.get("ts") or it.get("timestamp") or it.get("time")), "service": it.get("service", "unknown"),
                        "severity": str(it.get("severity") or it.get("level") or "error").lower(),
                        "kind": it.get("kind") or ("performance" if re.search(r"(?i)latency|p9[59]|slow|timeout", title) else "error"),
                        "title": redact(title)[:160], "signature": it.get("fingerprint") or _signature(title), "count": int(it.get("count") or 1),
                        "release": it.get("release")})
    return out


def _releases() -> list[tuple[str, str]]:
    """(tag, iso date) oldest first."""
    rows = git("for-each-ref", "--sort=creatordate", "--format=%(refname:short)|%(creatordate:iso-strict)", "refs/tags").splitlines()
    out = []
    for r in rows:
        if "|" in r:
            tag, d = r.split("|", 1)
            out.append((tag, d[:19].replace(" ", "T") + "Z" if "+" not in d[:19] else d[:19] + "Z"))
    return out


def correlate(ev: dict) -> dict:
    """Attach the release deployed before first-seen and the tasks merged in that release."""
    rels = _releases()
    before = [r for r in rels if r[1] <= ev["ts"]]
    rel = ev.get("release") or (before[-1][0] if before else None)
    tasks = []
    if rel:
        idx = [r[0] for r in rels].index(rel) if rel in [r[0] for r in rels] else -1
        prev = rels[idx - 1][0] if idx > 0 else None
        rng = f"{prev}..{rel}" if prev else rel
        tasks = sorted({m for c in git("log", "--format=%B", rng).split("\n") for m in re.findall(r"TASK-\d{4,}", c)})
    return {**ev, "suspected_release": rel, "suspected_tasks": tasks}


def ingest(path: str, source: str = "auto") -> list[dict]:
    p = Path(path)
    text = p.read_text(errors="replace")
    store = artifact_store() / "ops"
    store.mkdir(parents=True, exist_ok=True)
    raw = store / f"{sha256_file(p)[:16]}-{p.name}"
    raw.write_text(redact(text))
    evs = [correlate(e) for e in parse(text, source)]
    known = {json.loads(l)["signature"] for l in INC.read_text().splitlines() if l.strip()} if INC.exists() else set()
    OPS.mkdir(parents=True, exist_ok=True)
    added = 0
    with INC.open("a") as fh:
        for e in evs:
            e["id"] = f"INC-{e['signature'][:8]}"
            e["new_signature"] = e["signature"] not in known
            e["regression"] = bool(e["new_signature"] and e.get("suspected_release") and e["kind"] in {"error", "alert", "performance"})
            e["raw"] = f"artifact://{ROOT.name}/ops/{raw.name}"
            e["status"] = "open"
            e["ingested"] = now()
            fh.write(json.dumps(e) + "\n")
            known.add(e["signature"])
            added += 1
    event("ops", "ok", "", "ingest", events=added, source=source)
    say(f"✅ ingested {added} event(s) from {p.name} ({sum(e['regression'] for e in evs)} likely regression(s))")
    return evs


def incidents() -> list[dict]:
    rows = [json.loads(l) for l in INC.read_text().splitlines() if l.strip()] if INC.exists() else []
    merged: dict[str, dict] = {}
    for r in rows:
        if r.get("update"):
            if r["id"] in merged:
                merged[r["id"]].update({k: r[k] for k in ("status", "task") if r.get(k)})
            continue
        m = merged.setdefault(r["id"], {**r, "count": 0})
        m["count"] += int(r.get("count") or 1)
        m["regression"] = m["regression"] or r.get("regression")
        m["status"] = r.get("status", m["status"])
        m["task"] = r.get("task") or m.get("task")
    return sorted(merged.values(), key=lambda x: (not x["regression"], -x["count"]))


def triage(make_tasks: bool = False) -> list[str]:
    made = []
    for inc in incidents():
        if inc["status"] != "open":
            continue
        say(f"  {'🔴 REGRESSION' if inc['regression'] else '•'} {inc['id']} [{inc['kind']}/{inc['severity']}] ×{inc['count']} {inc['service']}: {inc['title'][:80]}"
            + (f"\n      suspected: release {inc['suspected_release']} · tasks {', '.join(inc['suspected_tasks']) or '-'}" if inc.get("suspected_release") else ""))
        if make_tasks and not inc.get("task") and (inc["kind"] != "feedback" or inc["count"] >= 3):
            tid = new_task(f"Investigate {inc['id']}: {inc['title'][:50]}", "fix", 1, "M",
                           goal=f"Find the root cause of {inc['id']} ({inc['kind']}, {inc['service']}) and propose a fix with a regression test",
                           criteria=[{"ears": f"WHEN the investigation completes THE task SHALL record the root cause of {inc['id']} in log.md and a reproduction test",
                                      "verify": f"grep -q 'ROOT CAUSE' .aidlc/state/tasks/{{TID}}/log.md"},
                                     {"ears": "IF a fix is proposed THEN THE regression test SHALL fail before and pass after it", "kind": "failure",
                                      "verify": "true"}],
                           front={"role": "ops", "autonomy": "L1", "related": inc.get("suspected_tasks") or []},
                           notes=f"{inc['id']} · first seen {inc['ts']} · ×{inc['count']} · release {inc.get('suspected_release')}\n\n{inc['title']}\n\nRaw: {inc['raw']}")
            acc = STATE / "tasks" / tid / "acceptance.json"
            acc.write_text(acc.read_text().replace("{TID}", tid))
            with INC.open("a") as fh:
                fh.write(json.dumps({"id": inc["id"], "update": True, "task": tid, "status": "investigating", "ts": now()}) + "\n")
            made.append(tid)
    if make_tasks:
        say(f"✅ {len(made)} investigation task(s) drafted with role ops (read-only, production:read). Gate 1 approval required.")
    return made


def postmortem(inc_id: str) -> Path:
    inc = next((i for i in incidents() if i["id"] == inc_id), None)
    if not inc:
        raise SystemExit(f"❌ unknown incident {inc_id}")
    p = STATE / "postmortems" / f"{inc_id}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"""# Post-mortem {inc_id} (blameless)

- **What happened:** {inc['title']}
- **Service:** {inc['service']} · **Severity:** {inc['severity']} · **Occurrences:** {inc['count']}
- **First seen:** {inc['ts']} · **Suspected release:** {inc.get('suspected_release') or '-'} · **Suspected tasks:** {', '.join(inc.get('suspected_tasks') or []) or '-'}
- **Investigation task:** {inc.get('task') or '-'} · **Raw evidence:** {inc['raw']}

## Timeline
- {inc['ts']} first seen
- <detection, escalation, mitigation, resolution>

## Root cause (Five Whys)
1. <why>

## What went well / what went wrong
- <...>

## Why verification did not catch it
- <missing test / gate / environment difference / data shape>

## Actions (each becomes a task)
- [ ] Regression test reproducing {inc_id}
- [ ] <gate, alert or runbook change>

## Lessons for the playbook
- <one line each; add with `./aidlc learn add "..." --section pitfalls --source {inc_id}`>
""")
    say(f"✅ post-mortem draft → {p.relative_to(ROOT).as_posix()}")
    return p


def cli(action: str, arg: str | None, source: str, tasks: bool) -> int:
    if action == "ingest":
        if not arg:
            raise SystemExit("usage: aidlc ops ingest FILE [--source sentry|datadog|generic|log|feedback]")
        ingest(arg, source)
    elif action == "list":
        for i in incidents():
            say(f"  {i['status']:<13} {i['id']} {'REGRESSION ' if i['regression'] else ''}{i['kind']} ×{i['count']} {i['title'][:70]}")
    elif action == "triage":
        triage(tasks)
    else:
        if not arg:
            raise SystemExit("usage: aidlc ops postmortem INC-xxxxxxxx")
        postmortem(arg)
    return 0

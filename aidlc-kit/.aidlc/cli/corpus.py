"""Real-repository corpus (v3.3): measure onboarding accuracy on repositories the kit did not write.

For each repo in a corpus file (JSON list), the runner copies a local checkout (or clones a URL), installs the kit,
runs ``aidlc init --quick`` and compares what the harness *detected* against hand-written ground truth:

  {"name": "click", "repo": "/path/or/url", "expect": {"ecosystems": ["python"], "unit_cmd_contains": "pytest",
   "languages": ["python"], "ci": "github-actions", "min_endpoints": 0, "has_tests": true}}

Metrics per repo: ecosystem precision/recall, unit-gate correctness, CI provider, test discovery, readiness score,
blockers, install time, init time, symbol-index time, and whether anything crashed. The summary is the honest
"does onboarding work on real code" number the bench (synthetic repos) cannot give.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from core import ROOT, STATE, now, say, write_json
from aidlc_lib import SHELL, sh as _psh  # noqa: E402  (portable shell: bash on Windows, never cmd.exe)


def _sh(cmd: str, cwd: Path, timeout: int = 600) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(_psh(cmd), shell=SHELL, cwd=cwd, capture_output=True, text=True, timeout=timeout,
                              env={**__import__("os").environ, "AIDLC_SKIP_VERIFY": "1", "AIDLC_NO_NOTIFY": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    except subprocess.TimeoutExpired as e:
        return subprocess.CompletedProcess(cmd, 124, e.stdout or "", "timeout")


def run_one(entry: dict, kit: Path) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix=f"aidlc-corpus-{entry['name']}-"))
    d = tmp / entry["name"]
    rec = {"name": entry["name"], "ts": now(), "crashed": False}
    try:
        src = Path(entry["repo"]).expanduser()
        if src.exists():
            shutil.copytree(src, d, symlinks=True)
        else:
            r = _sh(f"git clone -q --depth 1 {entry['repo']} {d}", tmp, 300)
            if r.returncode:
                raise RuntimeError(r.stderr[-200:])
        _sh("git config user.email corpus@example.com && git config user.name corpus", d)
        t0 = time.time()
        r = _sh(f"bash {kit / 'install.sh'} .", d)
        rec["install_s"] = round(time.time() - t0, 2)
        if r.returncode:
            raise RuntimeError("install: " + (r.stdout + r.stderr)[-300:])
        _sh("git add -A && git commit -qm 'chore: aidlc' -n", d)
        t0 = time.time()
        r = _sh("./aidlc init --quick", d, 900)
        rec["init_s"] = round(time.time() - t0, 2)
        rec["init_rc"] = r.returncode
        if "Traceback" in r.stdout + r.stderr:
            rec["crashed"] = True
            rec["trace"] = (r.stdout + r.stderr)[-800:]
        cfg = json.loads((d / ".aidlc/config.json").read_text()) if (d / ".aidlc/config.json").exists() else {}
        gates = {g["name"]: g["cmd"] for g in cfg.get("gates", [])}
        q = ("import sys, json; sys.path.insert(0, '.aidlc/cli'); import ecosystems, intel, readiness, symbols, time;"
             "m = intel.build(quiet=True); t0 = time.time(); s = symbols.build()['stats'];"
             "rd = readiness.collect() if hasattr(readiness, 'collect') else [];"
             "print(json.dumps({'eco': [e['name'] for e in ecosystems.detect()], 'langs': list(m.get('languages', {})),"
             "'ci': (m.get('ci') or {}).get('provider'), 'endpoints': (m.get('api') or {}).get('count', 0),"
             "'tests': (m.get('tests') or {}).get('files', 0), 'sym_s': round(time.time() - t0, 2), 'sym_files': s['files'], 'sym_errors': len(s['errors'])}))")
        r = _sh(f"python3 -c \"{q}\"", d, 900)
        det = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {"error": (r.stdout + r.stderr)[-400:]}
        rec["detected"] = det
        rec["gates"] = gates
        r = _sh("./aidlc readiness", d, 600)
        import re
        m = re.search(r"readiness:\s*(\d+)%", r.stdout) or re.search(r"(\d+)/100", r.stdout)
        rec["readiness"] = int(m.group(1)) if m else None
        rec["blockers"] = len(re.findall(r"(?m)^\s*⛔|critical blocker", r.stdout))
        exp = entry.get("expect", {})
        checks = {}
        if "ecosystems" in exp and "eco" in det:
            want, got = set(exp["ecosystems"]), set(det["eco"])
            checks["ecosystem_recall"] = round(len(want & got) / len(want), 2) if want else 1.0
            checks["ecosystem_precision"] = round(len(want & got) / len(got), 2) if got else 0.0
        if "unit_cmd_any" in exp or "unit_cmd_contains" in exp:
            want = exp.get("unit_cmd_any") or [exp["unit_cmd_contains"]]
            checks["unit_gate_correct"] = any(w in (gates.get("unit") or "") for w in want)
        if "ci" in exp:
            checks["ci_detected"] = det.get("ci") == exp["ci"]
        if "has_tests" in exp:
            checks["tests_found"] = (det.get("tests", 0) > 0) == exp["has_tests"]
        if "min_endpoints" in exp:
            checks["endpoints_found"] = det.get("endpoints", 0) >= exp["min_endpoints"]
        rec["checks"] = checks
        rec["score"] = round(sum(float(v) for v in checks.values()) / len(checks), 2) if checks else None
    except Exception as e:  # noqa: BLE001 - a repo that breaks onboarding is a result
        rec["crashed"], rec["error"] = True, f"{type(e).__name__}: {e}"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return rec


def run(corpus_file: str, kit: str | None = None) -> dict:
    kit_p = Path(kit).resolve() if kit else ROOT
    if not (kit_p / "install.sh").exists():
        raise SystemExit("❌ pass --kit <kit source dir with install.sh>")
    entries = json.loads(Path(corpus_file).read_text())
    rows = [run_one(e, kit_p) for e in entries]
    scored = [r["score"] for r in rows if r.get("score") is not None]
    out = {"ts": now(), "repos": len(rows), "crashed": sum(1 for r in rows if r["crashed"]),
           "mean_onboarding_score": round(sum(scored) / len(scored), 3) if scored else None, "rows": rows}
    write_json(STATE / "corpus.json", out)
    return out


def cli(a) -> int:
    r = run(a.corpus, a.kit)
    for x in r["rows"]:
        c = x.get("checks", {})
        bad = [k for k, v in c.items() if v is False or (isinstance(v, float) and v < 1)]
        say(f"  {'💥' if x['crashed'] else '✅' if not bad else '⚠️ '} {x['name']:<12} score {x.get('score')}  readiness {x.get('readiness')}  "
            f"init {x.get('init_s')}s  eco {x.get('detected', {}).get('eco')}  unit `{(x.get('gates') or {}).get('unit')}`"
            + (f"  misses: {', '.join(bad)}" if bad else "") + (f"  {x.get('error', '')[:120]}" if x.get("error") else ""))
    say(f"corpus: {r['repos']} repos, {r['crashed']} crashed, mean onboarding score {r['mean_onboarding_score']} → .aidlc/state/corpus.json")
    return 1 if r["crashed"] else 0

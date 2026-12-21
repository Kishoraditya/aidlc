"""Measurement (v3.3): SWE-bench-style task runner and A/B experiments "with vs without the kit".

Instance format (SWE-bench compatible field names; JSON or JSONL under .aidlc/evals/instances/):
  {"instance_id": "...", "repo": "<local path or git URL>", "base_commit": "<sha or empty>",
   "problem_statement": "...", "test_cmd": "python3 -m pytest -q",
   "FAIL_TO_PASS": ["tests/test_x.py::test_bug"], "PASS_TO_PASS": ["tests/test_x.py::test_ok"]}

Arms
  control   : a clean checkout at base_commit; the agent command gets the problem statement on stdin. Nothing else.
  treatment : the same checkout + this kit installed + `aidlc init` + a task contract built from the instance
              (acceptance = the FAIL_TO_PASS tests) + Gate 1 approved by the experiment operator + the headless
              pipeline `aidlc build-and-test next --run` with the same agent command.
Scoring is identical for both arms and independent of the harness: after the run, the instance's tests are executed
in the checkout. resolved = every FAIL_TO_PASS passes and every PASS_TO_PASS still passes.

Statistics: per-arm resolve rate with Wilson 95% intervals; paired comparison with an exact McNemar test on the
discordant pairs. With fewer than ~30 instances the interval is wide: the report says so instead of declaring a winner.

Honest limits: the fake agent used in self-tests proves the *mechanics* only. Effect sizes need real agents on a
real corpus (e.g. a SWE-bench Lite subset cloned locally), run with `aidlc experiment run --arms control,treatment`.
"""
from __future__ import annotations

import json
import math
import os
import shlex
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from core import AIDLC, LOCAL, ROOT, STATE, now, say, write_json
from aidlc_lib import SHELL, sh as _psh  # noqa: E402  (portable shell: bash on Windows, never cmd.exe)

KIT = Path(os.environ["AIDLC_KIT_SOURCE"]) if os.environ.get("AIDLC_KIT_SOURCE") else ROOT if (ROOT / "install.sh").exists() else None
INST = AIDLC / "evals" / "instances"


def load_instances(path: str | None = None) -> list[dict]:
    p = Path(path) if path else INST
    files = [p] if p.is_file() else sorted(p.glob("*.json*")) if p.exists() else []
    out = []
    for f in files:
        txt = f.read_text()
        if f.suffix == ".jsonl":
            out += [json.loads(l) for l in txt.splitlines() if l.strip()]
        else:
            j = json.loads(txt)
            out += j if isinstance(j, list) else [j]
    return out


def _sh(cmd: str, cwd: Path, env: dict | None = None, timeout: int = 1800, stdin: str | None = None) -> subprocess.CompletedProcess:
    e = {k: v for k, v in os.environ.items() if not k.startswith("AIDLC_")} | (env or {})
    try:
        return subprocess.run(_psh(cmd), shell=SHELL, cwd=cwd, env=e, capture_output=True, text=True, timeout=timeout, input=stdin)
    except subprocess.TimeoutExpired as ex:
        return subprocess.CompletedProcess(cmd, 124, ex.stdout or "", "timeout")


def checkout(inst: dict, dest: Path) -> Path:
    src = inst["repo"]
    if Path(src).expanduser().exists():
        shutil.copytree(Path(src).expanduser(), dest, ignore=shutil.ignore_patterns(".aidlc.local", "__pycache__", "node_modules"), symlinks=True)
    else:
        r = subprocess.run(["git", "clone", "-q", src, str(dest)], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"clone failed: {r.stderr[:200]}")
    if inst.get("base_commit"):
        subprocess.run(["git", "checkout", "-q", inst["base_commit"]], cwd=dest, check=True)
    subprocess.run(_psh("git config user.email exp@example.com && git config user.name experiment"), shell=SHELL, cwd=dest)
    subprocess.run(["git", "switch", "-qc", f"exp-{inst['instance_id'][:40]}"], cwd=dest)
    return dest


def score(inst: dict, d: Path) -> dict:
    """Run FAIL_TO_PASS and PASS_TO_PASS tests; harness-independent."""
    base = inst.get("test_cmd", "python3 -m pytest -q")

    def run(ids):
        if not ids:
            return {"passed": [], "failed": []}
        res = {"passed": [], "failed": []}
        for t in ids:
            r = _sh(f"{base} {shlex.quote(t)}", d, timeout=600)
            res["passed" if r.returncode == 0 else "failed"].append(t)
        return res
    f2p, p2p = run(inst.get("FAIL_TO_PASS", [])), run(inst.get("PASS_TO_PASS", []))
    return {"resolved": not f2p["failed"] and not p2p["failed"] and bool(inst.get("FAIL_TO_PASS")), "f2p": f2p, "p2p": p2p}


def _install_kit(d: Path) -> None:
    if not KIT:
        raise RuntimeError("treatment arm needs the kit source: pass --kit <dir with install.sh> (or AIDLC_KIT_SOURCE)")
    r = _sh(f"bash {shlex.quote(str(KIT / 'install.sh'))} .", d, {"AIDLC_SKIP_VERIFY": "1"} if not (KIT / "KIT_MANIFEST.json").exists() else None)
    if r.returncode:
        raise RuntimeError(f"install failed: {r.stdout[-300:]}{r.stderr[-300:]}")
    _sh("git add -A && git commit -qm 'chore: install aidlc' -n", d)
    _sh("./aidlc init --quick", d)
    _sh("git add -A && git commit -qm 'chore: aidlc init' -n", d)


def _treatment(inst: dict, d: Path, agent_cmd: str, timeout: int) -> dict:
    _install_kit(d)
    title = inst["problem_statement"].strip().splitlines()[0][:80].replace("'", "")
    r = _sh(f"./aidlc task new --title {shlex.quote(title)} --touches '**'", d)
    tid = next((w for w in (r.stdout + r.stderr).split() if w.startswith("TASK-")), "TASK-0001").strip(".:,")
    tdir = d / ".aidlc/state/tasks" / tid
    crit = [{"id": f"AC-{i + 1}", "ears": f"WHEN {t} runs THE system SHALL pass it", "kind": "happy", "verify": f"{inst.get('test_cmd', 'python3 -m pytest -q')} {shlex.quote(t)}", "passes": False}
            for i, t in enumerate(inst.get("FAIL_TO_PASS", []))]
    crit += [{"id": f"AC-{len(crit) + i + 1}", "ears": f"IF the change regresses {t} THEN THE suite SHALL fail", "kind": "failure",
              "verify": f"{inst.get('test_cmd', 'python3 -m pytest -q')} {shlex.quote(t)}", "passes": False} for i, t in enumerate(inst.get("PASS_TO_PASS", [])[:3])]
    if not any(c["kind"] == "failure" for c in crit):
        crit.append({"id": f"AC-{len(crit) + 1}", "ears": "IF any existing test fails THEN THE suite SHALL fail", "kind": "failure",
                     "verify": inst.get("test_cmd", "python3 -m pytest -q"), "passes": False})
    (tdir / "acceptance.json").write_text(json.dumps({"task": tid, "criteria": crit}, indent=2))
    c = tdir / "contract.md"
    from core import fill_contract              # v4: Gate 1 refuses template sections, so the experiment writes a real plan
    text = c.read_text().replace("<What outcome, for whom, and why now.>", inst["problem_statement"].strip().splitlines()[0][:400])
    c.write_text(fill_contract(text, {
        "scope_in": [f"make {t} pass" for t in inst.get("FAIL_TO_PASS", [])] or ["fix the reported problem"],
        "non_goals": ["changes unrelated to the problem statement"],
        "approach": ["reproduce with the failing test", "fix the smallest code path that explains it"],
        "test_plan": [{"ac": x["id"], "level": "unit", "test": x["verify"]} for x in crit],
        "risks": ["a regression elsewhere → the PASS_TO_PASS tests guard it"], "rollback": "revert the commit",
        "steps": ["run the failing test", "fix", "run FAIL_TO_PASS and PASS_TO_PASS"]}))
    _sh("git add -A && git commit -qm plan -n", d)
    _sh("./aidlc approve plan all --by human:experiment --yes", d)
    (d / ".aidlc.local").mkdir(exist_ok=True)
    cfg = {"agents": {"exp": {"command": agent_cmd, "roles": ["builder"], "timeout_s": timeout, "registry_id": "claude-code"}},
           "default_agent": "exp", "dor": {"min_score": 0}}
    (d / ".aidlc.local/config.json").write_text(json.dumps(cfg))
    t0 = time.time()
    r = _sh("./aidlc build-and-test next --run", d, {"AIDLC_NO_NOTIFY": "1"}, timeout=timeout + 600)
    status = next((l.split("status:")[1].strip() for l in c.read_text().splitlines() if l.startswith("status:")), "?")
    return {"rc": r.returncode, "seconds": round(time.time() - t0, 1), "task": tid, "final_status": status, "tail": (r.stdout + r.stderr)[-600:]}


def _control(inst: dict, d: Path, agent_cmd: str, timeout: int) -> dict:
    t0 = time.time()
    r = _sh(agent_cmd, d, timeout=timeout, stdin=inst["problem_statement"])
    return {"rc": r.returncode, "seconds": round(time.time() - t0, 1), "tail": (r.stdout + r.stderr)[-600:]}


def run(agent_cmd: str, instances: list[dict], arms: list[str], timeout: int = 1800, out: Path | None = None, keep: bool = False) -> dict:
    out = out or (STATE / "experiments" / f"exp-{time.strftime('%Y%m%dT%H%M%S')}.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for inst in instances:
        for arm in arms:
            tmp = Path(tempfile.mkdtemp(prefix=f"aidlc-exp-{arm}-"))
            d = tmp / "repo"
            rec = {"instance_id": inst["instance_id"], "arm": arm, "ts": now()}
            try:
                checkout(inst, d)
                rec["run"] = (_treatment if arm == "treatment" else _control)(inst, d, agent_cmd, timeout)
                rec["score"] = score(inst, d)
                rec["resolved"] = rec["score"]["resolved"]
            except Exception as e:  # noqa: BLE001 - an instance failing to set up is a result, not a crash
                rec["error"], rec["resolved"] = f"{type(e).__name__}: {e}", False
            rows.append(rec)
            with out.open("a") as fh:
                fh.write(json.dumps(rec) + "\n")
            if not keep:
                shutil.rmtree(tmp, ignore_errors=True)
    rep = report(rows)
    write_json(out.with_suffix(".summary.json"), rep)
    return {"results": str(out), **rep}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (round(max(0, c - h), 3), round(min(1, c + h), 3))


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact p-value on discordant pairs (b = only treatment solved, c = only control solved)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return round(min(1.0, 2 * p), 4)


def report(rows: list[dict]) -> dict:
    arms = sorted({r["arm"] for r in rows})
    per = {}
    for a in arms:
        rs = [r for r in rows if r["arm"] == a]
        k = sum(1 for r in rs if r.get("resolved"))
        per[a] = {"n": len(rs), "resolved": k, "rate": round(k / len(rs), 3) if rs else 0, "ci95": wilson(k, len(rs)),
                  "errors": sum(1 for r in rs if r.get("error")), "median_s": sorted(r.get("run", {}).get("seconds", 0) for r in rs)[len(rs) // 2] if rs else 0}
    out = {"ts": now(), "arms": per}
    if {"control", "treatment"} <= set(arms):
        by = {}
        for r in rows:
            by.setdefault(r["instance_id"], {})[r["arm"]] = bool(r.get("resolved"))
        pairs = [v for v in by.values() if "control" in v and "treatment" in v]
        b = sum(1 for v in pairs if v["treatment"] and not v["control"])
        c = sum(1 for v in pairs if v["control"] and not v["treatment"])
        p = mcnemar_exact(b, c)
        out["paired"] = {"pairs": len(pairs), "treatment_only": b, "control_only": c, "p_value": p,
                         "verdict": ("insufficient data (< 30 paired instances): report the intervals, not a winner" if len(pairs) < 30
                                     else "significant difference" if p < 0.05 else "no significant difference")}
    return out


def cli(a) -> int:
    if a.action == "report":
        rows = [json.loads(l) for l in Path(a.results).read_text().splitlines() if l.strip()]
        say(json.dumps(report(rows), indent=2))
        return 0
    global KIT
    if getattr(a, "kit", None):
        KIT = Path(a.kit).resolve()
    insts = load_instances(a.instances)
    if a.limit:
        insts = insts[: a.limit]
    if not insts:
        say("❌ no instances (put SWE-bench-style JSON/JSONL in .aidlc/evals/instances/ or pass --instances)")
        return 1
    r = run(a.agent_cmd, insts, a.arms.split(","), a.timeout, keep=a.keep)
    for arm, s in r["arms"].items():
        say(f"  {arm:<10} {s['resolved']}/{s['n']} resolved ({s['rate']:.0%}, 95% CI {s['ci95'][0]:.0%}–{s['ci95'][1]:.0%}), errors {s['errors']}")
    if "paired" in r:
        p = r["paired"]
        say(f"  paired: treatment-only {p['treatment_only']}, control-only {p['control_only']}, p={p['p_value']} → {p['verdict']}")
    say(f"results: {r['results']}")
    return 0

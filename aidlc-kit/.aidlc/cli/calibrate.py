"""calibrate.py: repository-specific policy. A payment system and an internal tool should not share settings.

    aidlc calibrate                    derive a profile + proposed policy → .aidlc/config/calibration.json
    aidlc calibrate --apply --by human:<name>   write the proposal into .aidlc/config.json (human-only)

Signals (all measured, none guessed): readiness score and blockers · test reliability (flaky tests, gate
fail rate in verification history) · build reliability (reproducibility check) · change frequency (commits
in 30 days) · architectural coupling (average fan-out, cycles) · agent success (verified completion rate,
false completion rate, bench pass rate) · risk profile (high-risk paths, regulated/payments/health/auth
keywords in enterprise context, integrations) → autonomy cap, independent review classes, mandatory
worktree verification, extra required gates, budget scale. Calibration only ever tightens automatically;
loosening requires the human ``--apply``.
"""
from __future__ import annotations

import json
import re

from core import AIDLC, ROOT, STATE, TASKS, git, is_agent_session, load_config, now, project_files, read_json, save_team_config, say, write_json

CAL = AIDLC / "config" / "calibration.json"
ORDER = ["L0", "L1", "L2", "L3", "L4"]


def profile() -> dict:
    """Measure the repository."""
    import analyze as an
    import bench
    import intel
    import readiness as rd
    files = project_files()
    g = an.module_graph(files)
    fan = [len(v) for v in g.values()] or [0]
    cycles = an.find_cycles(an.collapse(g))
    gate_runs = gate_fails = 0
    for v in TASKS.glob("*/verification.json") if TASKS.exists() else []:
        rec = read_json(v, {}) or {}
        for x in rec.get("gates", []):
            if x.get("required"):
                gate_runs += 1
                gate_fails += x.get("result") == "fail"
    flaky = len(read_json(STATE / "flaky.json", {}) or {})
    commits = len(git("log", "--since=30.days", "--format=%h").splitlines())
    rs = rd.score(rd.collect())
    m = bench.harness_metrics()
    model = intel.load()
    ent = " ".join(p.read_text(errors="replace") for p in (AIDLC / "enterprise").glob("*.md")) if (AIDLC / "enterprise").exists() else ""
    domain_text = (ent + " " + " ".join(model.get("integrations", {}).get("sdks", [])) + " " + " ".join(files[:4000])).lower()
    regulated = bool(re.search(r"\b(pci|hipaa|gdpr|dpdp|sox|rbi|sebi|fca|finra|iso 27001|soc ?2)\b", domain_text))
    payments = bool(re.search(r"payment|billing|stripe|razorpay|paypal|ledger|invoice|checkout", domain_text))
    health = bool(re.search(r"\b(patient|ehr|fhir|hl7|clinical|diagnos)", domain_text))
    auth = bool(re.search(r"(^|/)(auth|iam|identity|oauth|sso)(/|\b)", " ".join(files)))
    repro = read_json(STATE / "analysis" / "reproducibility.json", None)
    return {"ts": now(), "files": len(files), "readiness": rs["score"], "readiness_level": rs["level"], "critical_blockers": rs["critical_blockers"],
            "test_reliability": {"flaky_tests": flaky, "gate_runs": gate_runs, "gate_fail_rate": round(gate_fails / gate_runs, 2) if gate_runs else None},
            "build_reliability": {"reproducible": (repro or {}).get("ok")},
            "change_frequency_30d": commits,
            "coupling": {"avg_fan_out": round(sum(fan) / len(fan), 2), "max_fan_out": max(fan), "cycles": len(cycles)},
            "agent_success": {"verified_completion_rate": m["verified_completion_rate"], "false_completion_rate": m["false_completion_rate"],
                              "bench_pass_rate": m["bench_pass_rate"]},
            "risk": {"regulated": regulated, "payments": payments, "health": health, "auth": auth,
                     "high_risk_paths": len(model.get("security_boundaries", {}).get("high_risk_paths", []))}}


def propose(p: dict) -> dict:
    """Policy from the profile (deterministic rules, each with its reason)."""
    reasons = []
    cap = {1: "L0", 2: "L1", 3: "L2", 4: "L3", 5: "L4"}[p["readiness_level"]]
    reasons.append(f"readiness level {p['readiness_level']} → autonomy ≤ {cap}")

    def lower(to: str, why: str):
        nonlocal cap
        if ORDER.index(to) < ORDER.index(cap):
            cap = to
            reasons.append(why)
    tr = p["test_reliability"]
    if tr["flaky_tests"] > 2 or (tr["gate_fail_rate"] or 0) > 0.4:
        lower("L1", f"fragile tests (flaky {tr['flaky_tests']}, gate fail rate {tr['gate_fail_rate']}) → L1")
    if p["build_reliability"]["reproducible"] is False:
        lower("L1", "environment not reproducible → L1")
    if p["coupling"]["cycles"] > 3 or p["coupling"]["avg_fan_out"] > 8:
        lower("L2", f"high coupling (cycles {p['coupling']['cycles']}, avg fan-out {p['coupling']['avg_fan_out']}) → L2")
    if p["risk"]["payments"] or p["risk"]["health"] or p["risk"]["regulated"]:
        lower("L2", "payments/health/regulated domain → L2")
    vcr = p["agent_success"]["verified_completion_rate"]
    fcr = p["agent_success"]["false_completion_rate"]
    if fcr is not None and fcr > 30:
        lower("L1", f"agents often claim completion that fails verification ({fcr}%) → L1")
    review = ["L", "R"] + (["M"] if p["risk"]["payments"] or p["risk"]["regulated"] or p["risk"]["health"] else [])
    worktree = ["L", "R"] + (["M"] if (tr["gate_fail_rate"] or 0) > 0.2 else [])
    gates = []
    if p["risk"]["payments"] or p["risk"]["regulated"]:
        gates += ["contract", "migration", "sast"]
    if p["risk"]["auth"]:
        gates += ["sast"]
    scale = 0.5 if ORDER.index(cap) <= 1 else 1.0 if ORDER.index(cap) <= 3 else 1.25
    if vcr is not None and vcr >= 80 and (fcr or 0) < 10 and ORDER.index(cap) >= 3:
        reasons.append(f"agents succeed reliably here (verified {vcr}%, false {fcr}%) → keep {cap}")
    return {"autonomy": {"max": cap}, "approval": {"independent_review_classes": sorted(set(review))},
            "verify": {"worktree_required_for": sorted(set(worktree))}, "required_optional_gates": sorted(set(gates)),
            "budget_scale": scale, "reasons": reasons}


def cli(apply: bool, by: str) -> int:
    p = profile()
    prop = propose(p)
    cfg = load_config()
    current = {"autonomy.max": (cfg.get("autonomy") or {}).get("max", "L4"),
               "independent_review_classes": cfg["approval"]["independent_review_classes"]}
    write_json(CAL, {"profile": p, "proposal": prop, "current": current, "ts": now()})
    say(f"Calibration for {ROOT.name}")
    say(f"  readiness {p['readiness']}% (level {p['readiness_level']}) · commits/30d {p['change_frequency_30d']} · avg fan-out {p['coupling']['avg_fan_out']}"
        f" · cycles {p['coupling']['cycles']} · flaky {p['test_reliability']['flaky_tests']}")
    say(f"  risk: {', '.join(k for k, v in p['risk'].items() if v is True) or 'standard'}")
    say(f"  → autonomy ≤ {prop['autonomy']['max']} (now {current['autonomy.max']}) · independent review for {', '.join(prop['approval']['independent_review_classes'])}"
        f" · worktree verification for {', '.join(prop['verify']['worktree_required_for'])}"
        + (f" · require gates {', '.join(prop['required_optional_gates'])}" if prop["required_optional_gates"] else ""))
    for r in prop["reasons"]:
        say(f"     because {r}")
    if not apply:
        say(f"  Proposal saved to {CAL.relative_to(ROOT).as_posix()}. Apply (human): ./aidlc calibrate --apply --by human:<you>")
        return 0
    if is_agent_session() or not by.startswith("human:"):
        raise SystemExit("❌ applying calibration is human-only (--by human:<name>)")
    team = read_json(AIDLC / "config.json", {}) or {}
    team["autonomy"] = prop["autonomy"]
    team.setdefault("approval", cfg["approval"])["independent_review_classes"] = prop["approval"]["independent_review_classes"]
    team["verify"] = prop["verify"]
    for g in team.get("gates", []):
        if g["name"] in prop["required_optional_gates"]:
            g["required"] = True
    b = team.setdefault("budgets", {})
    b["scale_by_risk"] = {k: round(v * prop["budget_scale"], 2) for k, v in (cfg["budgets"].get("scale_by_risk") or {}).items()}
    team["calibrated"] = {"ts": now(), "by": by}
    save_team_config(team)
    say(f"✅ calibration applied by {by} (commit .aidlc/config.json in a PR)")
    return 0

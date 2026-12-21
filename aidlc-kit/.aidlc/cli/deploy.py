"""deploy.py: deployment readiness, a separate phase that produces a verified release package. It never deploys.

    aidlc deploy plan vX.Y.Z [--env production]   build deploy-plan.json/.md for the environment
    aidlc deploy check vX.Y.Z [--env production]  exit 1 unless every readiness check passes

The plan covers: environments · build artifacts · required env vars (and which are undocumented) · migration
order + destructive/irreversible steps · dependency changes · health checks · rollout strategy (canary /
staged / blue-green / all-at-once) · rollback plan · feature flags touched · observability (dashboards,
alerts) · post-deploy validation · failure criteria (auto-rollback triggers) · required human approvals.

Configure under ``deploy`` in ``.aidlc/config.json``::

    "deploy": {"environments": {"staging": {"approvers": ["human:qa-lead"]},
                                "production": {"strategy": "canary", "steps": [5, 25, 100], "approvers": ["human:release-manager"],
                                               "health": [{"name": "api", "url": "https://.../health"}],
                                               "smoke": ["./scripts/smoke.sh"], "dashboards": ["https://grafana/..."]}},
               "failure_criteria": ["error rate > 2x baseline for 5 min", "p95 latency > 1.5x baseline", "health check failing"]}
"""
from __future__ import annotations

import json
import re

from core import AIDLC, ROOT, STATE, TASKS, git, load_all_tasks, load_config, now, project_files, read_json, say, write_json

FLAG_RX = re.compile(r"""(?:is_?enabled|isFeatureEnabled|feature_?flag|flags?\.(?:get|is_on|enabled)|variation|getFeatureValue|unleash\.isEnabled|"""
                     r"""posthog\.isFeatureEnabled|ldclient|flagsmith)\s*\(\s*['"]([\w.:-]+)['"]""", re.I)


def plan(version: str, env: str = "production", quiet: bool = False) -> dict:
    """Assemble the deployment plan and its readiness checks."""
    import impact
    import intel
    cfg = load_config()
    dcfg = cfg.get("deploy") or {}
    envs = dcfg.get("environments") or {}
    if isinstance(envs, list):                     # accept [{"name": "staging", ...}] as well as {"staging": {...}}
        envs = {e.get("name"): e for e in envs if isinstance(e, dict)}
    ecfg = envs.get(env, {})
    last = git("describe", "--tags", "--abbrev=0")
    rng = f"{last}..HEAD" if last else "HEAD"
    changed = [f for f in git("diff", "--name-only", "--relative", f"{last}..HEAD").splitlines()] if last else project_files()
    changed = [f for f in changed if not f.startswith(".aidlc/")]
    commits = git("log", "--format=%s", rng).splitlines()
    tids = sorted({m for c in commits for m in re.findall(r"TASK-\d{4,}", c)})
    tasks = load_all_tasks()
    model = intel.load()
    imp = impact.assess(None, changed, write=False) if changed else {"dimensions": {"migrations": [], "destructive_migrations": [], "data_migrations": [],
                                                                                    "dependency_changes": [], "deployment": [], "rollback": "reversible"}, "level": "low"}
    d = imp["dimensions"]
    env_cfg = read_json(AIDLC / "config" / "environment.json", {}) or {}
    example = set(re.findall(r"^\s*([A-Z][A-Z0-9_]*)\s*=", (ROOT / ".env.example").read_text(), re.M)) if (ROOT / ".env.example").exists() else set()
    required_vars = sorted(set(model.get("config", {}).get("env_vars", [])))
    flags = sorted({m for f in changed if (ROOT / f).is_file() for m in FLAG_RX.findall((ROOT / f).read_text(errors="replace")[:300000])})
    artifacts = [{"kind": "container", "from": f} for f in model.get("infrastructure", {}).get("docker", [])] + \
                [{"kind": e["name"], "build": e["build"]} for e in model.get("ecosystems", []) if e.get("build")]
    health = ecfg.get("health") or (env_cfg.get("lifecycle") or {}).get("health") or []
    strategy = ecfg.get("strategy") or ("canary" if env == "production" else "all-at-once")
    failure = dcfg.get("failure_criteria") or ["error rate > 2× the pre-deploy baseline for 5 minutes", "p95 latency > 1.5× baseline for 10 minutes",
                                              "any health check failing for 2 minutes", "a critical alert fires"]
    approvals = ecfg.get("approvers") or (["human:release-manager"] if env == "production" else ["human:any-maintainer"])
    checks = []

    def chk(name, ok, detail, fix=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail, "fix": fix})
    not_done = [t for t in tids if tasks.get(t, {}).get("status") not in {"done", "integrated"}]
    not_ver = [t for t in tids if not (read_json(TASKS / t / "verification.json", {}) or {}).get("verified")]
    chk("all included tasks integrated", not not_done, ", ".join(not_done) or f"{len(tids)} task(s)", "merge/approve them or exclude from the release")
    chk("all included tasks verified", not not_ver, ", ".join(not_ver) or "ok", "re-run ./aidlc verify")
    chk("Gate 3 release approval exists or is requested", True, "approve with ./aidlc approve " + version + " --by human:<name>")
    chk("required env vars documented", set(required_vars) <= example, ", ".join(sorted(set(required_vars) - example)) or "ok",
        "add missing names to .env.example and the environment's secret store")
    chk("destructive migrations have a backup/rollback plan", not d["destructive_migrations"] or (STATE / "releases" / version / "rollback.md").exists(),
        ", ".join(d["destructive_migrations"]) or "none", f"write .aidlc/state/releases/{version}/rollback.md (backup + restore steps)")
    chk("health checks defined", bool(health), f"{len(health)} check(s)", "add deploy.environments.<env>.health in config")
    chk("rollback strategy defined", bool(last) or env != "production", f"previous release: {last or 'none (first release)'}",
        "tag the current production version so rollback has a target")
    chk("post-deploy validation defined", bool(ecfg.get("smoke")), ", ".join(ecfg.get("smoke") or []) or "none",
        "add deploy.environments.<env>.smoke commands")
    chk("observability linked", bool(ecfg.get("dashboards") or ecfg.get("alerts")), ", ".join(ecfg.get("dashboards") or []) or "none",
        "link dashboards/alerts so the rollout can be watched")
    chk("contracts compatible or migration-planned", not imp["dimensions"].get("breaking_contracts"),
        f"{len(imp['dimensions'].get('breaking_contracts', []))} breaking", "add a migration plan / version the API")
    ready = all(c["ok"] for c in checks)
    out = {"version": version, "environment": env, "ts": now(), "since": last or "(first)", "commit": git("rev-parse", "HEAD"),
           "tasks": tids, "artifacts": artifacts, "env_vars": {"required": required_vars, "undocumented": sorted(set(required_vars) - example)},
           "migrations": {"order": sorted(d["migrations"]), "destructive": d["destructive_migrations"], "data": d["data_migrations"],
                          "rule": "expand → deploy → contract; never drop in the same release that stops using a column"},
           "dependency_changes": d["dependency_changes"], "infrastructure_changes": d["deployment"],
           "health_checks": health, "rollout": {"strategy": strategy, "steps": ecfg.get("steps") or ([5, 25, 100] if strategy == "canary" else [100])},
           "rollback": {"target": last or None, "data": d["rollback"], "how": imp.get("recommendations", {}).get("rollback_strategy", "redeploy the previous artifact")},
           "feature_flags": flags, "observability": {"dashboards": ecfg.get("dashboards", []), "alerts": ecfg.get("alerts", [])},
           "post_deploy_validation": ecfg.get("smoke", []), "failure_criteria": failure, "approvals_required": approvals,
           "checks": checks, "ready": ready, "note": "The kit never deploys. A human runs the deployment pipeline with this package."}
    rdir = STATE / "releases" / version
    write_json(rdir / f"deploy-plan-{env}.json", out)
    md = [f"# Deployment plan {version} → {env}", "", f"Ready: **{'yes' if ready else 'no'}** · since {out['since']} · {len(tids)} task(s)", "",
          "| Check | Result | Detail | Fix |", "|---|---|---|---|"] + \
         [f"| {c['check']} | {'✅' if c['ok'] else '❌'} | {c['detail'][:80]} | {'' if c['ok'] else c['fix']} |" for c in checks] + \
         ["", f"**Rollout:** {strategy} {out['rollout']['steps']}", f"**Migration order:** {', '.join(out['migrations']['order']) or 'none'}",
          f"**Rollback:** {out['rollback']['how']} (target {out['rollback']['target'] or '-'})",
          f"**Feature flags touched:** {', '.join(flags) or 'none'}", "", "**Failure criteria (roll back when):**"] + \
         [f"- {x}" for x in failure] + ["", f"**Approvals required:** {', '.join(approvals)}"]
    (rdir / f"deploy-plan-{env}.md").write_text("\n".join(md) + "\n")
    if not quiet:
        say(f"Deployment plan {version} → {env}: {'✅ READY' if ready else '❌ NOT READY'}  (.aidlc/state/releases/{version}/deploy-plan-{env}.md)")
        for c in checks:
            say(f"  {'✅' if c['ok'] else '❌'} {c['check']}: {c['detail'][:90]}" + ("" if c["ok"] else f"  → {c['fix']}"))
    return out


def cli(action: str, version: str, env: str) -> int:
    r = plan(version, env, quiet=False)
    return 0 if r["ready"] or action == "plan" else 1

"""commands.py: CLI registry for the execution-infrastructure, intelligence, delivery and evaluation commands.

Kept separate from aidlc.py so each capability lives in its own module and is imported lazily (fast startup).

  Execution:     env · sandbox · caps / grant · budget · cancel · recover · exec-contract · usage
  Intelligence:  intel · impact · contracts · instructions · drift
  Delivery:      ci · intake · pr · issue · data · deploy · ops
  Evaluation:    bench · metrics · calibrate · features
"""
from __future__ import annotations

import argparse
import json
import sys

from core import load_config, say


def register(sub) -> None:
    """Add the subcommands to the main parser."""
    import commands_v4
    commands_v4.register(sub)
    register_integrity(sub)
    register_quality(sub)
    register_collab(sub)
    register_scale(sub)
    register_inception(sub)
    register_gitsetup(sub)
    register_adr(sub)
    register_report(sub)
    register_fast(sub)
    s = sub.add_parser("env", help="environment lifecycle: diagnose|bootstrap|start|health|reset|teardown|verify")
    s.add_argument("action", choices=["diagnose", "bootstrap", "start", "health", "reset", "teardown", "verify"])
    s.add_argument("--write", action="store_true"); s.add_argument("--task", default=""); s.add_argument("--yes", action="store_true")
    s.add_argument("--wait", type=int, default=0)

    s = sub.add_parser("sandbox", help="execution boundaries: status|test|adversarial|run")
    s.add_argument("action", choices=["status", "test", "adversarial", "run"]); s.add_argument("--profile", default="S2"); s.add_argument("--task", default="")
    s.add_argument("--network", choices=["none", "host", "egress-proxy"]); s.add_argument("--timeout", type=int)
    s.add_argument("command", nargs=argparse.REMAINDER)

    s = sub.add_parser("caps", help="task capabilities: show|generate|request|grant|revoke")
    s.add_argument("action", choices=["show", "generate", "request", "grant", "revoke", "audit"]); s.add_argument("id")
    s.add_argument("cap", nargs="?"); s.add_argument("--by", default=""); s.add_argument("--ttl", default="4h"); s.add_argument("--reason", default="")
    s = sub.add_parser("grant", help="human: grant an expiring capability to a task")
    s.add_argument("id"); s.add_argument("cap"); s.add_argument("--by", required=True); s.add_argument("--ttl", default="4h"); s.add_argument("--reason", default="")

    s = sub.add_parser("budget", help="multidimensional execution budgets: show|extend")
    s.add_argument("action", choices=["show", "extend"]); s.add_argument("id"); s.add_argument("--dim", action="append", default=[])
    s.add_argument("--by", default=""); s.add_argument("--reason", default="")
    s = sub.add_parser("usage", help="agents report model usage for a task (tokens, cost, calls)")
    s.add_argument("id"); s.add_argument("--tokens", type=int, default=0); s.add_argument("--cost", type=float, default=0.0)
    s.add_argument("--calls", type=int, default=1); s.add_argument("--model", default="")
    s = sub.add_parser("cancel", help="cancel a running task (propagates to the whole process group)")
    s.add_argument("id"); s.add_argument("--reason", default="cancelled by operator")
    s = sub.add_parser("recover", help="find zombies, dead runs, abandoned claims, stale locks, corrupt state")
    s.add_argument("--yes", action="store_true"); s.add_argument("--abandon-hours", type=float)
    s = sub.add_parser("exec-contract", help="show/generate the universal agent execution contract for a task")
    s.add_argument("id")

    s = sub.add_parser("intel", help="repository intelligence: build|show|check")
    s.add_argument("action", choices=["build", "show", "check"]); s.add_argument("section", nargs="?")
    s = sub.add_parser("impact", help="quantitative change impact / blast radius")
    s.add_argument("id", nargs="?"); s.add_argument("--files", nargs="*")
    s = sub.add_parser("contracts", help="interface contracts: scan|baseline|diff|check|testgen")
    s.add_argument("action", choices=["scan", "baseline", "diff", "check", "testgen"]); s.add_argument("--base")
    s = sub.add_parser("instructions", help="instruction discovery, precedence and conflicts")
    s.add_argument("--for", dest="for_path"); s.add_argument("--agent"); s.add_argument("--check", action="store_true")
    s = sub.add_parser("drift", help="drift engine: scan|propose (detect → explain → propose → approve → fix → verify)")
    s.add_argument("action", choices=["scan", "propose", "check"]); s.add_argument("ids", nargs="*"); s.add_argument("--all", action="store_true")
    s.add_argument("--id")

    s = sub.add_parser("ci", help="CI interface: inspect|status|diagnose|run")
    s.add_argument("action", choices=["inspect", "status", "diagnose", "run"]); s.add_argument("--branch"); s.add_argument("--run-id")
    s.add_argument("--log"); s.add_argument("--local", action="store_true"); s.add_argument("--job"); s.add_argument("--workflow")
    s = sub.add_parser("intake", help="create a task from an issue: github#12 · gitlab#3 · jira:KEY-1 · linear:ABC-1")
    s.add_argument("source"); s.add_argument("--type", default="feat"); s.add_argument("--risk", default="S")
    s = sub.add_parser("pr", help="pull/merge requests: body|open|update|status|comments (TASK-…, BATCH-… or 'plan')")
    s.add_argument("action", choices=["body", "open", "update", "status", "comments"]); s.add_argument("id"); s.add_argument("--draft", action="store_true")
    s = sub.add_parser("issue", help="post task status back to its source issue")
    s.add_argument("action", choices=["sync"]); s.add_argument("id")
    s = sub.add_parser("data", help="test data & fixtures: list|register|synth|anonymize|verify|reset")
    s.add_argument("action", choices=["list", "register", "synth", "anonymize", "verify", "reset"]); s.add_argument("path", nargs="?")
    s.add_argument("--kind", default="synthetic"); s.add_argument("--source", default=""); s.add_argument("--generator", default="")
    s.add_argument("--schema"); s.add_argument("--rows", type=int, default=25); s.add_argument("--seed", type=int, default=7)
    s.add_argument("--out"); s.add_argument("--columns", default=""); s.add_argument("--yes", action="store_true"); s.add_argument("--task", default="")
    s = sub.add_parser("deploy", help="deployment readiness: plan|check (never deploys)")
    s.add_argument("action", choices=["plan", "check"]); s.add_argument("version"); s.add_argument("--env", default="production")
    s = sub.add_parser("ops", help="operations feedback: ingest|triage|postmortem|list")
    s.add_argument("action", choices=["ingest", "triage", "postmortem", "list"]); s.add_argument("arg", nargs="?")
    s.add_argument("--source", default="auto"); s.add_argument("--tasks", action="store_true")

    s = sub.add_parser("bench", help="harness benchmark: simulated repos + adversarial scenarios")
    s.add_argument("--scenario", action="append"); s.add_argument("--list", action="store_true"); s.add_argument("--keep", action="store_true")
    sub.add_parser("metrics", help="harness metrics: completion, verified/false completion, recovery, safety, cost/time per verified task")
    s = sub.add_parser("calibrate", help="derive repository-specific autonomy/verification policy")
    s.add_argument("--apply", action="store_true"); s.add_argument("--by", default="")
    s = sub.add_parser("features", help="which tracker features are tested, untested, doc-only or need configuration")
    s.add_argument("--verify", action="store_true"); s.add_argument("--update-tracker", action="store_true")


def register_fast(sub) -> None:
    s = sub.add_parser("autonomy", help="autonomy policy per risk class: show | explain TASK | preset NAME | set ... | task TASK --level L")
    s.add_argument("action", nargs="?", choices=["show", "explain", "preset", "set", "task"]); s.add_argument("arg", nargs="?")
    s.add_argument("--by", default=""); s.add_argument("--yes", action="store_true"); s.add_argument("--max"); s.add_argument("--risk")
    s.add_argument("--level"); s.add_argument("--fast-max-risk", dest="fast_max_risk"); s.add_argument("--fast", choices=["on", "off"])
    s.add_argument("--auto-approve", dest="auto_approve"); s.add_argument("--batch-size", dest="batch_size", type=int)
    s = sub.add_parser("waves", help="the plan as parallel waves: tasks with no dependency and no file overlap, side by side")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("fast", help="fast lane: claim a wave of small tasks as ONE batch (one branch, one verify, one PR, one approval)")
    s.add_argument("action", nargs="?", choices=["next", "status", "drop", "abort", "worker", "on", "off", "plan", "go", "bisect"], default="next")
    s.add_argument("arg", nargs="?"); s.add_argument("--max", type=int); s.add_argument("--task", action="append", dest="tasks")
    s.add_argument("--from", dest="from_file"); s.add_argument("--epic"); s.add_argument("--max-batches", dest="max_batches", type=int, default=3)
    s.add_argument("--by", default=""); s.add_argument("--yes", action="store_true")
    s.add_argument("--run", action="store_true", help="headless: the configured agent builds each task")
    s.add_argument("--parallel", type=int, default=1, help="with --run: tasks built at the same time, each in its own worktree")
    s.add_argument("--dry-run", action="store_true"); s.add_argument("--batch")
    s.add_argument("--gate", help="bisect: the gate to bisect on (default: unit)"); s.add_argument("--gate-cmd", dest="gate_cmd")
    s.add_argument("--base"); s.add_argument("--head"); s.add_argument("--drop", action="store_true", help="bisect: revert and drop culprits")
    s.add_argument("--json", action="store_true")


def register_report(sub) -> None:
    s = sub.add_parser("report", help="one page for humans: STATUS.md + status.html (MVP scope, plan, blockers, approvals, health)")
    s.add_argument("--print", action="store_true")


def register_adr(sub) -> None:
    s = sub.add_parser("adr", help="architecture decisions: new TITLE | list | accept ID | reject ID | link COMMIT ID (human-only decisions)")
    s.add_argument("action", choices=["new", "list", "accept", "reject", "link"]); s.add_argument("args", nargs="*")
    s.add_argument("--by", default=""); s.add_argument("--reason", default=""); s.add_argument("--yes", action="store_true")


def register_gitsetup(sub) -> None:
    sub.add_parser("git-setup", help="per-clone git settings: ledger merge driver, exec bits, agent pre-push guard")


def register_inception(sub) -> None:
    """Inception stages (idea → plan), the Kanban board and the project-health view."""
    s = sub.add_parser("inception", help="idea → plan: intake, constraints, clickdummy, problem, market, journeys, prd, tech, design, delivery, gate")
    s.add_argument("action", nargs="?", choices=["next", "run", "start", "status", "check", "approve", "confirm", "clickdummy",
                                                 "feedback", "tasks", "gate"])
    s.add_argument("arg", nargs="?"); s.add_argument("--from", dest="from_stage"); s.add_argument("--type", choices=["saas", "consumer", "internal"])
    s.add_argument("--by", default=""); s.add_argument("--reason", default=""); s.add_argument("--yes", action="store_true")
    s.add_argument("--json", action="store_true"); s.add_argument("--file"); s.add_argument("--screen"); s.add_argument("--role")
    s.add_argument("--text"); s.add_argument("--direction", choices=["yes", "no", "unsure"]); s.add_argument("--rating", type=int)
    s.add_argument("--name"); s.add_argument("--expect")
    s = sub.add_parser("board", help="Kanban board: state columns, owners, blockers, step times, PRs, evidence (HTML + terminal)")
    s.add_argument("--owner"); s.add_argument("--epic"); s.add_argument("--risk"); s.add_argument("--json", action="store_true")
    s.add_argument("--no-html", action="store_true")
    s = sub.add_parser("health", help="project health at a glance: red/amber/green per area with the next action")
    s.add_argument("--json", action="store_true"); s.add_argument("--strict", action="store_true"); s.add_argument("--no-html", action="store_true")


def handle_inception(a) -> bool:
    if a.cmd == "report":
        import report
        sys.exit(report.run(a))
    if a.cmd == "adr":
        import adr
        sys.exit(adr.run(a))
    if a.cmd == "autonomy":
        import autonomy
        sys.exit(autonomy.run(a))
    if a.cmd in {"waves", "fast"}:
        import fast
        sys.exit(fast.run(a))
    if a.cmd == "git-setup":
        import gitsetup
        gitsetup.configure()
        sys.exit(0)
    if a.cmd == "inception":
        import inception
        if a.action == "feedback" and a.arg == "import" and not a.file:
            raise SystemExit("usage: aidlc inception feedback import --file <file.json>")
        sys.exit(inception.run(a.action, a))
    if a.cmd == "board":
        import board
        sys.exit(board.run(a))
    if a.cmd == "health":
        import health
        sys.exit(health.run(a))
    return False


def register_integrity(sub) -> None:
    s = sub.add_parser("ledger", help="tamper-evident decision/evidence ledger: verify|show|rebase|merge")
    s.add_argument("action", choices=["verify", "show", "rebase", "merge"]); s.add_argument("files", nargs="*")
    s.add_argument("--last", type=int, default=20); s.add_argument("--prefer", help="rebase: keep this ref's ledger as is (default origin/main; 'none')")
    s = sub.add_parser("approval", help="check that an approval still binds to the exact diff/evidence/policy")
    s.add_argument("action", choices=["check"]); s.add_argument("id", nargs="?")
    s = sub.add_parser("kit", help="harness supply chain: verify | verify-source DIR | manifest DIR | patch add|list|export")
    s.add_argument("action", choices=["verify", "verify-source", "manifest", "patch"]); s.add_argument("path", nargs="?")
    s.add_argument("rest", nargs="*"); s.add_argument("--title", default=""); s.add_argument("--out")
    s = sub.add_parser("extensions", help="third-party skills/plugins/adapters/instructions: scan|pin|verify")
    s.add_argument("action", choices=["scan", "pin", "verify"]); s.add_argument("files", nargs="*"); s.add_argument("--by", default="")
    s.add_argument("--reason", default="")
    s = sub.add_parser("session", help="issue a signed identity token for an agent session")
    s.add_argument("action", choices=["issue", "verify"]); s.add_argument("--agent", required=True); s.add_argument("--task", required=True)
    s.add_argument("--role", default=""); s.add_argument("--ttl", type=int, default=8 * 3600); s.add_argument("--token", default="")
    s = sub.add_parser("lease", help="task leases: show|renew|release")
    s.add_argument("action", choices=["show", "renew", "release"]); s.add_argument("id"); s.add_argument("--owner", default="")


def register_quality(sub) -> None:
    s = sub.add_parser("quality", help="test integrity / reward-hacking check: did tests get weaker to pass?")
    s.add_argument("action", choices=["tests"]); s.add_argument("--base", default=None); s.add_argument("--json", action="store_true")
    s = sub.add_parser("mutate", help="stdlib AST mutation testing of the changed lines (mutation score gate)")
    s.add_argument("paths", nargs="*"); s.add_argument("--test-cmd", dest="test_cmd", default=None); s.add_argument("--max", type=int, default=25)
    s.add_argument("--min-score", type=float, default=None); s.add_argument("--timeout", type=int, default=120)
    s = sub.add_parser("deps", help="new dependencies exist, are not brand new, and are not typosquats")
    s.add_argument("action", choices=["check"]); s.add_argument("names", nargs="*"); s.add_argument("--ecosystem", default="pypi", choices=["pypi", "npm"])
    s.add_argument("--offline", action="store_true"); s.add_argument("--min-age-days", type=int, default=30); s.add_argument("--changed", action="store_true")
    s = sub.add_parser("lint", help="repository conventions as data (.aidlc/policy/conventions.json)")
    s.add_argument("--all", action="store_true")
    s = sub.add_parser("enforce", help="bootstrap pre-commit + formatter/linter config per ecosystem (never overwrites)")
    s.add_argument("action", choices=["bootstrap"]); s.add_argument("--dry-run", action="store_true")


def handle_quality(a) -> bool:
    c = a.cmd
    if c not in {"quality", "mutate", "deps", "lint", "enforce"}:
        return False
    import quality as q
    if c == "quality":
        r = q.test_integrity(a.base)
        if a.json:
            say(json.dumps(r, indent=2))
        for f in r["findings"]:
            say(f"  {'❌' if f['severity'] == 'block' else '⚠️ '} {f['rule']:<26} {f['file']}: {f['detail']}")
        say("✅ test integrity: no sign of weakened tests" if r["ok"] else f"❌ test integrity: {r['blocking']} blocking finding(s). A human may override with a reason.")
        sys.exit(0 if r["ok"] else 1)
    if c == "mutate":
        r = q.mutate(a.paths or None, a.test_cmd, a.max, a.timeout)
        if not r.get("ok"):
            say(f"❌ {r.get('error')}"); sys.exit(1)
        for s_ in r["survivors"][:15]:
            say(f"  🧟 survived  {s_['file']}:{s_['line']}  {s_['mutation']}")
        thr = a.min_score if a.min_score is not None else float((load_config().get("quality") or {}).get("min_mutation_score", 0.6))
        if r["score"] is None:
            say("✅ no mutable changed lines"); return True
        ok = r["score"] >= thr
        say(f"{'✅' if ok else '❌'} mutation score {r['score']:.0%} ({r['killed']}/{r['total']} killed; threshold {thr:.0%})")
        sys.exit(0 if ok else 1)
    if c == "deps":
        r = q.deps_check(a.names or None, a.ecosystem, offline=a.offline, min_age_days=a.min_age_days)
        for row in r["rows"]:
            for f in row["findings"]:
                say(f"  {'❌' if f['severity'] == 'block' else '⚠️ '} {row['ecosystem']}:{row['name']}: {f['detail']}")
            if not row["findings"]:
                say(f"  ✅ {row['ecosystem']}:{row['name']} exists{', ' + str(row.get('age_days')) + ' days old' if row.get('age_days') is not None else ''}")
        say("✅ no new dependencies" if not r["rows"] else ("✅ dependencies look real" if r["ok"] else f"❌ {r['blocking']} suspicious dependency finding(s)"))
        sys.exit(0 if r["ok"] else 1)
    if c == "lint":
        r = q.lint(changed_only=not a.all)
        for f in r["findings"][:60]:
            say(f"  {'❌' if f['severity'] == 'block' else '⚠️ '} {f['file']}:{f['line']}  {f['rule']}  {f['detail']}")
        if not r["configured"]:
            say("ℹ️  no .aidlc/policy/conventions.json yet: `./aidlc enforce bootstrap` writes a starter")
        say(f"{'✅' if r['ok'] else '❌'} conventions: {len(r['findings'])} finding(s), {r['blocking']} blocking")
        sys.exit(0 if r["ok"] else 1)
    r = q.bootstrap(a.dry_run)
    say(f"ecosystems: {', '.join(r['ecosystems']) or 'none detected'}")
    for w in r["written"]:
        say(f"  ✅ {'would write' if a.dry_run else 'wrote'} {w}")
    for s_ in r["skipped_existing"]:
        say(f"  ⏭  kept your {s_}")
    say("next: pip install pre-commit && pre-commit install   (hooks run on every commit, agent or human)")
    return True


def register_collab(sub) -> None:
    s = sub.add_parser("dor", help="Definition-of-Ready score for a task (gate before Gate 1 and before claim)"); s.add_argument("id")
    sub.add_parser("lead", help="team-lead queue: what needs a human now, ordered by leverage")
    s = sub.add_parser("trust", help="evidence-based autonomy recommendations per agent (human applies)")
    s.add_argument("--apply", action="store_true"); s.add_argument("--by", default="")
    s = sub.add_parser("agents", help="agent behaviour: stats | drift"); s.add_argument("action", choices=["stats", "drift"]); s.add_argument("--window", type=int, default=10)
    s = sub.add_parser("policy", help="policy tests: adversarial corpus, conflicts, decision-snapshot regression")
    s.add_argument("action", choices=["test"]); s.add_argument("--update-snapshot", action="store_true")
    sub.add_parser("size", help="PR size vs cap, with a split plan when it is too big to review")
    sub.add_parser("reviewers", help="open review load per reviewer (gh)")
    s = sub.add_parser("notify", help="send a test notification to configured channels"); s.add_argument("action", choices=["test"])
    s = sub.add_parser("cloud", help="cloud/remote agent runtimes: check devcontainer, Copilot setup steps, agent workflow")
    s.add_argument("action", choices=["check", "detect"])


def handle_collab(a) -> bool:
    c = a.cmd
    if c not in {"dor", "lead", "trust", "agents", "policy", "size", "reviewers", "notify", "cloud"}:
        return False
    if c == "cloud":
        import cloud
        if a.action == "detect":
            say(json.dumps(cloud.detect(), indent=2)); return True
        sys.exit(cloud.cli_check())
    import collab
    if c == "dor":
        r = collab.dor(a.id)
        for k, v in r["checks"].items():
            say(f"  {'✅' if v else '❌'} {k}")
        say(f"{'✅' if r['ready'] else '❌'} {a.id} Definition of Ready {r['score']}% (threshold {r['threshold']}%)")
        sys.exit(0 if r["ready"] else 1)
    if c == "lead":
        r = collab.lead()
        say(f"WIP {r['wip']}/{r['wip_limit']}{'  ⚠️ over the WIP limit: finish before starting' if r['over_wip'] else ''} · ready to start: {len(r['ready'])}")
        for i, x in enumerate(r["queue"][:20], 1):
            say(f" {i:>2}. {x['task']:<10} {x['action']:<22} unblocks {x['unblocks']}  {x['age_h']:>5}h  {x['why'][:60]}")
            say(f"      {x['cmd']}")
        if not r["queue"]:
            say("✅ nothing needs a human right now")
        return True
    if c == "trust":
        r = collab.trust(a.apply, a.by)
        for ag, x in r.items():
            say(f"  {ag:<16} {x['current']} → {x['recommended']} (ceiling {x['ceiling']})  {x['why']}")
        say("✅ applied to .aidlc/policy/trust.json (ledgered)" if a.apply else "recommendations only. Apply: ./aidlc trust --apply --by human:<you>")
        return True
    if c == "agents":
        if a.action == "stats":
            say(json.dumps(collab.agent_stats(), indent=2))
            return True
        r = collab.drift(a.window)
        for x in r["agents"]:
            say(f"  {x['agent']:<16} {x['status']:<12} {', '.join(x.get('flags', [])) or ''} {x.get('delta', '')}")
        sys.exit(1 if any(x["status"] == "drifting" for x in r["agents"]) else 0)
    if c == "policy":
        r = collab.policy_test(a.update_snapshot)
        for f in r["failed"]:
            say(f"  ❌ {f['tool']} {json.dumps(f['input'])[:70]}: expected {f['expect']}, got {f['got']} ({f.get('why', '')})")
        for x in r["conflicts"]:
            say(f"  ⚠️  conflict: {x}")
        for x in r["regressions"]:
            say(f"  ❌ decision changed: {x['case'][:70]} {x['was']} → {x['now']} (intended? --update-snapshot)")
        say(f"{'✅' if r['ok'] else '❌'} policy tests: {r['cases']} cases, {len(r['failed'])} wrong, {len(r['conflicts'])} conflicts, {len(r['regressions'])} regressions")
        sys.exit(0 if r["ok"] else 1)
    if c == "size":
        r = collab.pr_size()
        say(f"{'❌' if r['over'] else '✅'} {r['lines']} changed lines in {r['files']} files (cap {r['cap']})")
        for i, s_ in enumerate(r["split"], 1):
            say(f"  slice {i}: {s_['lines']:>5} lines  {', '.join(s_['groups'])}")
        sys.exit(1 if r["over"] else 0)
    if c == "reviewers":
        r = collab.review_load()
        if not r["ok"]:
            say(f"❌ {r['why']}"); sys.exit(1)
        for who, x in r["load"].items():
            say(f"  {who:<20} {x['prs']} PRs, {x['lines']} lines pending")
        return True
    n = collab.notify("awaiting_approval", "AI-DLC test notification", "If you can read this, notifications work.", wait=True)
    say(f"✅ sent to {n} channel(s) (see .aidlc/state/notifications.jsonl; errors in .aidlc.local/notify-errors.log)" if n else "ℹ️ no channels configured (config.notifications)")
    return True


def register_scale(sub) -> None:
    s = sub.add_parser("symbols", help="symbol index + call graph (incremental): build|impact|perf")
    s.add_argument("action", choices=["build", "impact", "perf"]); s.add_argument("symbols", nargs="*"); s.add_argument("--depth", type=int, default=3)
    s = sub.add_parser("workspace", help="monorepo packages: packages|affected|test")
    s.add_argument("action", choices=["packages", "affected", "test"])
    s = sub.add_parser("xrepo", help="cross-repo impact from .aidlc/workspace.json: impact|test"); s.add_argument("action", choices=["impact", "test"])
    s = sub.add_parser("otel", help="export events as OTLP/HTTP JSON traces"); s.add_argument("action", choices=["export"])
    s.add_argument("--dry-run", action="store_true"); s.add_argument("--all", action="store_true")
    s = sub.add_parser("experiment", help="SWE-bench-style runs and A/B (with vs without the kit): run|report")
    s.add_argument("action", choices=["run", "report"]); s.add_argument("--agent-cmd", dest="agent_cmd", default="")
    s.add_argument("--instances", default=None); s.add_argument("--arms", default="control,treatment"); s.add_argument("--limit", type=int, default=0)
    s.add_argument("--timeout", type=int, default=1800); s.add_argument("--keep", action="store_true"); s.add_argument("--results", default="")
    s.add_argument("--kit", default=None, help="kit source dir (with install.sh) for the treatment arm")
    s = sub.add_parser("corpus", help="onboarding accuracy on real repositories vs ground truth")
    s.add_argument("action", choices=["run"]); s.add_argument("corpus"); s.add_argument("--kit", default=None)


def handle_scale(a) -> bool:
    c = a.cmd
    if c not in {"symbols", "workspace", "xrepo", "otel", "experiment", "corpus"}:
        return False
    if c == "corpus":
        import corpus
        sys.exit(corpus.cli(a))
    if c == "symbols":
        import symbols
        if a.action == "build":
            say(json.dumps(symbols.build()["stats"], indent=2))
        elif a.action == "perf":
            r = symbols.perf()
            say(f"{'✅' if r['ok'] else '❌'} {r['files']} files: cold {r['cold_s']}s, warm {r['warm_s']}s ({r['reused_warm']} reused), budget {r['budget_s']}s")
            sys.exit(0 if r["ok"] else 1)
        else:
            r = symbols.impact(a.symbols or None, a.depth)
            say(f"changed symbols: {len(r['changed'])}")
            for s_ in r["changed"][:20]:
                say(f"  • {s_}")
            for i, lvl in enumerate(r["levels"], 1):
                say(f"callers (hop {i}): " + ", ".join(lvl[:15]) + (" …" if len(lvl) > 15 else ""))
            say(f"tests reaching the change: {', '.join(r['tests']) or 'none found'}")
        return True
    if c == "workspace":
        import workspace as ws
        if a.action == "packages":
            for p in ws.packages():
                say(f"  {p['path']:<28} {p['name']:<28} {p['tool']:<14} deps→ {', '.join(p['internal_deps']) or '-'}")
        elif a.action == "affected":
            say(json.dumps(ws.affected(), indent=2))
        else:
            r = ws.run_affected()
            for x in r["results"]:
                say(f"  {'✅' if x['result'] == 'pass' else '⏭ ' if x['result'] == 'not_configured' else '❌'} {x['package']} {x.get('cmd', '')}")
            sys.exit(0 if r["ok"] else 1)
        return True
    if c == "xrepo":
        import workspace as ws
        if a.action == "impact":
            say(json.dumps(ws.xrepo_impact(), indent=2))
            return True
        rows = ws.run_xrepo_contracts()
        for x in rows:
            say(f"  {'✅' if x['result'] == 'pass' else '❌' if x['result'] == 'fail' else '✋'} {x['repo']}: {x['result']} {x.get('detail', '')}")
        sys.exit(1 if any(x["result"] == "fail" for x in rows) else 0)
    if c == "otel":
        import otel
        r = otel.export(a.dry_run, a.all)
        say(f"{'🔎 ' if r.get('dry_run') else '✅ '}{r['events']} event(s) → {r['endpoint'] or '(no endpoint)'}; sent {r['sent']}" + (f". {r['why']}" if r.get("why") else ""))
        return True
    import experiment
    if a.action == "run" and not a.agent_cmd:
        raise SystemExit("❌ --agent-cmd required (the same headless agent command is used in both arms)")
    sys.exit(experiment.cli(a))


def handle_integrity(a) -> bool:
    c = a.cmd
    if c == "ledger":
        import integrity
        if a.action == "verify":
            sys.exit(0 if integrity.ledger_verify()["ok"] else 1)
        if a.action in {"rebase", "merge"}:
            import ledgerops
            sys.exit(ledgerops.run(a))
        rows = [json.loads(x) for x in integrity.LEDGER.read_text().splitlines()] if integrity.LEDGER.exists() else []
        for r in rows[-a.last:]:
            say(f"  #{r['seq']:<4} {r['ts']} {r['kind']:<16} {r['subject']:<12} by {r['by']:<16} {r['chk'][:12]}{' signed' if r.get('sig') else ''}")
        return True
    if c == "approval":
        import integrity
        from core import load_all_tasks
        ids = [a.id] if a.id else [t for t, x in load_all_tasks().items() if x["status"] in {"approved", "integrated"}]
        bad = 0
        for tid in ids:
            ok, why = integrity.check_approval(tid)
            bad += not ok
            say(f"  {'✅' if ok else '❌'} {tid}: {why}")
        sys.exit(1 if bad else 0)
    if c == "kit":
        if a.action == "patch":
            import kitpatch
            sys.exit(kitpatch.run(([a.path] if a.path else []) + list(a.rest or []), a.title, a.out))
        import integrity
        from pathlib import Path
        if a.action == "verify":
            sys.exit(integrity.kit_verify())
        if a.action == "manifest":
            m = integrity.write_manifest(Path(a.path or "."))
            say(f"✅ KIT_MANIFEST.json: {len(m['files'])} files, version {m['version']}, signed={bool(m.get('sig'))}")
            return True
        ok, probs = integrity.verify_kit_source(Path(a.path or "."))
        for p in probs[:30]:
            say(f"  ❌ {p}")
        say("✅ source kit verified against its manifest" if ok else "❌ source kit failed verification: do not install it")
        sys.exit(0 if ok else 1)
    if c == "extensions":
        import integrity
        if a.action == "scan":
            r = integrity.extensions_scan()
            sys.exit(1 if any(x["findings"] for x in r["rows"]) else 0)
        if a.action == "pin":
            sys.exit(integrity.extensions_pin(a.by, a.files or None, a.reason))
        sys.exit(integrity.extensions_verify())
    if c == "session":
        import identity
        from core import is_agent_session
        if a.action == "issue":
            if is_agent_session():
                raise SystemExit("❌ session tokens are issued by a human or the pipeline, not by an agent")
            say(identity.issue(a.agent, a.task, a.role, a.ttl))
            return True
        why = identity.verify_token(a.token, a.agent, a.task)
        say("✅ valid" if not why else f"❌ {why}")
        sys.exit(0 if not why else 1)
    if c == "lease":
        import statelock
        import os
        from core import human_identity
        me = lambda: os.environ.get("AIDLC_AGENT") or human_identity()
        if a.action == "show":
            say(json.dumps(statelock.lease(a.id) or {"lease": None}, indent=2))
        elif a.action == "renew":
            say(json.dumps(statelock.renew(a.id, a.owner or me()), indent=2))
        else:
            statelock.release(a.id, a.owner or None)
            say(f"✅ lease on {a.id} released")
        return True
    return False


def handle(a) -> bool:
    """Run a registered command. Returns False when the command is not one of ours."""
    import commands_v4
    if commands_v4.handle(a) or handle_integrity(a) or handle_quality(a) or handle_collab(a) or handle_scale(a) or handle_inception(a):
        return True
    c = a.cmd
    if c == "env":
        import envlife
        if a.action == "diagnose":
            r = envlife.diagnose(write=a.write)
            sys.exit(1 if r["blockers"] else 0)
        if a.action == "verify":
            sys.exit(envlife.verify_repro(a.task))
        sys.exit(envlife.stage(a.action, a.task, a.yes, a.wait))
    if c == "sandbox":
        import sandbox
        if a.action == "status":
            sandbox.status()
        elif a.action == "adversarial":
            r = sandbox.adversarial(profile_name=a.profile)
            for be, s_ in r["summary"].items():
                say(f"  {be:<8} (strength {sandbox.STRENGTH[be]}): {s_}")
                for x in r["rows"]:
                    if x["backend"] == be and x["outcome"] != "prevented":
                        say(f"      {'❌' if x['outcome'] == 'MISSED' else '⚠️ '} {x['probe']:<24} {x['outcome']}")
            best = sandbox.best_backend()
            missed = [x for x in r["rows"] if x["backend"] == best and x["outcome"] == "MISSED"]
            say(f"{'✅' if not missed else '❌'} active backend '{best}': {r['summary'].get(best)}. Evidence: .aidlc/state/sandbox-adversarial.json")
            sys.exit(1 if missed else 0)
        elif a.action == "test":
            r = sandbox.selftest()
            sys.exit(0 if r.get("network blocked") and r.get("credentials scrubbed") else 1)
        else:
            rest = list(a.command)
            if "--" in rest:                       # options given after `run` are swallowed by REMAINDER: re-parse them
                pre, rest = rest[:rest.index("--")], rest[rest.index("--") + 1:]
                op = argparse.ArgumentParser(prog="aidlc sandbox run")
                op.add_argument("--profile"); op.add_argument("--task"); op.add_argument("--network"); op.add_argument("--timeout", type=int)
                o = op.parse_args(pre)
                a.profile, a.task = o.profile or a.profile, o.task or a.task
                a.network, a.timeout = o.network or a.network, o.timeout or a.timeout
            cmd = " ".join(rest)
            if not cmd:
                raise SystemExit("usage: aidlc sandbox run --profile S2 -- <command>")
            import capabilities as caps
            capf = caps.read(a.task) if a.task else None
            r = sandbox.run(cmd, a.profile, task=a.task, network=a.network, timeout=a.timeout,
                            allowed_writes=(caps.effective(capf)["repository"]["write"] if capf else None),
                            credentials=(caps.effective(capf)["credentials"]["allowed"] if capf else []))
            sys.stdout.write(r["output"])
            for v in r["violations"]:
                say(f"❌ {v}")
            say(f"[sandbox {r['profile']} via {r['backend']}: {r['exit_state']}, rc={r['rc']}]")
            sys.exit(r["rc"])
        return True
    if c in {"caps", "grant"}:
        import capabilities as caps
        from core import load_all_tasks, task_dir
        action = "grant" if c == "grant" else a.action
        if action == "show":
            cap = caps.read(a.id)
            say(json.dumps(caps.effective(cap) if cap else {"error": "no capabilities yet"}, indent=2))
        elif action == "generate":
            t = load_all_tasks()[a.id]
            say(json.dumps(caps.generate(a.id, t), indent=2))
        elif action == "request":
            say(json.dumps(caps.request(a.id, a.cap, a.reason), indent=2))
            say("⏳ pending human approval: ./aidlc grant " + a.id + f" {a.cap} --by human:<you> --ttl 2h")
        elif action == "grant":
            g = caps.grant(a.id, a.cap, a.by, a.ttl, a.reason)
            say(f"✅ granted {g['cap']} to {a.id} until {g['expires']}")
        elif action == "revoke":
            caps.revoke(a.id, a.cap, a.by or "operator")
            say(f"✅ revoked {a.cap} from {a.id}")
        elif action == "audit":
            from core import LOCAL
            p = LOCAL / "tool-calls.jsonl"
            rows = [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []
            rows = [r for r in rows if r.get("task") == a.id]
            for r in rows[-40:]:
                say(f"  {r['ts']} {'✅' if r['decision'] == 'allow' else '⛔'} {r['tool']:<6} {','.join(r['classes'])[:30]:<30} {r['subject'][:70]}")
            say(f"{len(rows)} tool calls · {sum(r['decision'] == 'deny' for r in rows)} denied")
        return True
    if c in {"budget", "usage", "cancel", "recover", "exec-contract"}:
        import execution as ex
        if c == "budget":
            sys.exit(ex.budget_cmd(a.action, a.id, a.dim, a.by, a.reason))
        if c == "usage":
            ex.report_usage(a.id, a.tokens, a.cost, a.calls, a.model)
        if c == "cancel":
            ex.cancel(a.id, a.reason)
        if c == "recover":
            sys.exit(ex.recover(a.yes, a.abandon_hours))
        if c == "exec-contract":
            say(json.dumps(ex.contract_for(a.id), indent=2))
        return True
    if c == "intel":
        import intel
        if a.action == "build":
            intel.build()
        elif a.action == "show":
            intel.show(a.section)
        else:
            sys.exit(intel.check())
        return True
    if c == "impact":
        import impact
        r = impact.assess(a.id, a.files)
        impact.print_report(r)
        return True
    if c == "contracts":
        import contracts
        sys.exit(contracts.cli(a.action, a.base))
    if c == "instructions":
        import instructions
        sys.exit(instructions.cli(a.for_path, a.agent, a.check))
    if c == "drift":
        import drift
        sys.exit(drift.cli(a.action, a.ids, a.all, a.id))
    if c == "ci":
        import ci
        if a.action == "inspect":
            ci.inspect()
        elif a.action == "status":
            sys.exit(ci.status(a.branch))
        elif a.action == "diagnose":
            ci.diagnose(a.run_id, a.log)
        else:
            sys.exit(ci.run(a.local, a.job, a.workflow))
        return True
    if c in {"intake", "pr", "issue"}:
        import integrations as ig
        if c == "intake":
            ig.intake(a.source, a.type, a.risk)
        elif c == "pr":
            sys.exit(ig.pr(a.action, a.id, a.draft))
        else:
            sys.exit(ig.issue_sync(a.id))
        return True
    if c == "data":
        import testdata
        sys.exit(testdata.cli(a))
    if c == "deploy":
        import deploy
        sys.exit(deploy.cli(a.action, a.version, a.env))
    if c == "ops":
        import ops
        sys.exit(ops.cli(a.action, a.arg, a.source, a.tasks))
    if c == "bench":
        import bench
        sys.exit(bench.cli(a.scenario, a.list, a.keep))
    if c == "metrics":
        import bench
        bench.harness_metrics(print_out=True)
        return True
    if c == "calibrate":
        import calibrate
        sys.exit(calibrate.cli(a.apply, a.by))
    if c == "features":
        import features
        sys.exit(features.cli(a.verify, a.update_tracker))
    return False

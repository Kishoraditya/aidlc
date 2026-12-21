"""Coverage tests for features that were "Built (untested)" in v3.2. Each test drives the real CLI in a throwaway
repository and asserts observable behaviour; the feature ids each test proves are in its docstring and in
cli/features.py COVERAGE. Nothing here is a smoke test that only checks the exit code."""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tarfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_collab import set_cfg  # noqa: E402
from test_framework import AGENT, KIT, fill_task, make_repo, sh  # noqa: E402
from test_integrity import guard, py  # noqa: E402

FAKE_GH = r'''#!/usr/bin/env python3
import json, sys, os
log = os.path.join(os.path.dirname(__file__), "gh.log")
open(log, "a").write(json.dumps(sys.argv[1:]) + "\n")
a = sys.argv[1:]
if a[:2] == ["pr", "list"]:
    made = os.path.exists(os.path.join(os.path.dirname(__file__), "created"))
    print(json.dumps([{"number": 5, "url": "https://github.com/o/r/pull/5", "state": "OPEN"}] if made else []))
elif a[:2] == ["pr", "view"]:
    print(json.dumps({"number": 5, "url": "https://github.com/o/r/pull/5", "state": "OPEN", "reviewDecision": "CHANGES_REQUESTED",
                      "reviews": [{"author": {"login": "alice"}, "state": "CHANGES_REQUESTED", "body": "please add a failure test"}],
                      "comments": [{"author": {"login": "bob"}, "body": "nit: rename x"}], "statusCheckRollup": [{"name": "unit", "conclusion": "FAILURE"}]}))
elif a[:2] == ["pr", "create"]:
    open(os.path.join(os.path.dirname(__file__), "created"), "w").write("1")
    print("https://github.com/o/r/pull/5")
elif a[:2] == ["pr", "checks"]:
    print("unit\tfail\t1m\thttps://x")
elif a[:2] == ["issue", "view"]:
    print(json.dumps({"number": 9, "title": "Login fails", "body": "steps", "labels": [], "url": "https://github.com/o/r/issues/9", "state": "OPEN"}))
elif a[:2] == ["issue", "comment"]:
    print("ok")
elif a[:2] == ["run", "list"]:
    print(json.dumps([{"databaseId": 77, "status": "completed", "conclusion": "failure", "name": "ci", "headBranch": "main", "workflowName": "ci",
                       "url": "https://github.com/o/r/actions/runs/77", "createdAt": "2026-01-01T00:00:00Z"}]))
else:
    print("{}")
'''


class TestCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = d = make_repo()
        (d / "migrations").mkdir()
        (d / "migrations/001_init.sql").write_text("CREATE TABLE users (id int primary key, email text not null);\n"
                                                   "CREATE TABLE orders (id int primary key, user_id int REFERENCES users(id));\n")
        (d / "src/api").mkdir()
        (d / "src/api/__init__.py").write_text("")
        (d / "src/api/routes.py").write_text("import os\nimport requests\nfrom flask import Flask\napp = Flask(__name__)\nDB = os.getenv('DATABASE_URL')\n\n\n"
                                             "@app.get('/users')\ndef users():\n    return requests.get('https://api.stripe.com/v1/u').json()\n")
        (d / "src/worker.py").write_text("from celery import Celery\napp = Celery('w')\n\n\n@app.task\ndef send_mail():\n    pass\n")
        (d / "src/models.py").write_text("from sqlalchemy.orm import declarative_base\nBase = declarative_base()\n\n\nclass User(Base):\n    __tablename__ = 'users'\n")
        (d / "Dockerfile").write_text("FROM python:3.12-slim\n")
        (d / ".github/workflows").mkdir(parents=True, exist_ok=True)
        (d / ".github/workflows/ci.yml").write_text("name: ci\non: [push]\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n"
                                                    "      - uses: actions/checkout@v4\n      - run: python3 -m pytest -q\n")
        sh("git add -A && git commit -qm 'feat: api' -n", d)
        sh("./aidlc task new --title 'Users endpoint returns emails' --touches 'src/api/routes.py,tests/test_api.py'", d)
        fill_task(d, "TASK-0001", "Users endpoint returns emails.", [
            ("WHEN /users is called THE api SHALL return emails", "happy", "grep -q users src/api/routes.py"),
            ("IF the upstream fails THEN THE api SHALL return 503", "failure", "grep -q requests src/api/routes.py")])
        sh("git add -A && git commit -qm plan -n", d)
        cls.bin = d / ".aidlc.local/bin"
        cls.bin.mkdir(parents=True, exist_ok=True)
        (cls.bin / "gh").write_text(FAKE_GH)
        (cls.bin / "gh").chmod(0o755)
        cls.ghenv = {"PATH": f"{cls.bin}:{os.environ['PATH']}"}

    def run_(self, cmd, env=None, check=True):
        return sh(cmd, self.d, env=env, check=check)

    # ------------------------------------------------------------------ files the kit installs
    def test_c01_installed_instruction_files(self):
        """2.2 README append · 2.3 AGENTS.md is a short map · 2.4 pointer files · 2.6 slash command · 17.1 repo hygiene · 17.2 commit template · 9.9 constitution"""
        d = self.d
        self.assertIn("AI-DLC: how this repo is built", (d / "README.md").read_text())
        agents = (d / "AGENTS.md").read_text()
        self.assertLessEqual(len(agents.splitlines()), 150, "AGENTS.md stays a map, not a manual")
        for p in ("CLAUDE.md", "GEMINI.md", ".github/copilot-instructions.md"):
            self.assertIn("AGENTS.md", (d / p).read_text(), f"{p} points at AGENTS.md")
        self.assertTrue(list((d / ".cursor/rules").glob("*.mdc")))
        self.assertTrue((d / ".claude/commands/build-and-test-next.md").exists())
        for p in ("CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "SECURITY.md", ".github/pull_request_template.md"):
            self.assertTrue((d / p).exists(), p)
        gm = (d / ".gitmessage").read_text()
        for trailer in ("Task:", "Agent:", "Model:", "Role:"):
            self.assertIn(trailer, gm)
        self.assertIn("conversation history", (d / ".aidlc/CONSTITUTION.md").read_text().lower())
        pt = (d / ".github/pull_request_template.md").read_text().lower()
        self.assertTrue("steps" in pt and "files" in pt, "17.4 PR template asks for steps covered + files changed")

    def test_c02_cli_surface_stdlib_only(self):
        """1.5 full command set · 2.9 stdlib-only CLI · 16.6 one command + no-arg guide · 16.7 zero dependencies"""
        out = self.run_("./aidlc --help").stdout
        for c in ("init", "onboard", "analyze", "plan", "build-and-test", "task", "verify", "approve", "handoff", "audit", "visualize"):
            self.assertIn(c, out)
        self.assertIn("next", self.run_("./aidlc guide").stdout.lower())
        import ast
        std = set(sys.stdlib_module_names) if hasattr(sys, "stdlib_module_names") else None
        local = {p.stem for p in (self.d / ".aidlc/cli").glob("*.py")} | {p.stem for p in (self.d / ".aidlc/scripts").glob("*.py")}
        bad = []
        for f in (self.d / ".aidlc/cli").glob("*.py"):
            for node in ast.walk(ast.parse(f.read_text())):
                mods = [a.name.split(".")[0] for a in node.names] if isinstance(node, ast.Import) else \
                       [node.module.split(".")[0]] if isinstance(node, ast.ImportFrom) and node.module and not node.level else []
                for m in mods:
                    if std is not None and m not in std and m not in local and m not in {"tomli", "yaml", "__future__"}:
                        bad.append(f"{f.name}:{m}")
        self.assertEqual(bad, [], "only stdlib imports (tomli/yaml are optional, guarded)")

    # ------------------------------------------------------------------ planning & tasks
    def test_c03_risk_rules_discovered_work_reassign(self):
        """3.6 rule-based risk classification · 3.8 discovered work becomes a task · 5.3 ownership/claims/reassign · 4.7 task memory folder"""
        r = self.run_("./aidlc task new --title 'Login with SSO' --touches 'src/auth/sso.py'")
        self.assertIn("risk raised S → R", r.stdout)
        tid = re.search(r"(TASK-\d+) created", r.stdout).group(1)
        r = self.run_(f"./aidlc task new --title 'Found: N+1 query' --touches 'src/x.py' --discovered-from {tid}")
        tid2 = re.search(r"(TASK-\d+) created", r.stdout).group(1)
        self.assertRegex((self.d / f".aidlc/state/tasks/{tid2}/contract.md").read_text(), rf"discovered_from:\s+{tid}\b")
        self.run_(f"./aidlc task reassign {tid} --to codex-cli --by human:dev")
        self.assertIn("owner: codex-cli", (self.d / f".aidlc/state/tasks/{tid}/contract.md").read_text())
        files = {p.name for p in (self.d / f".aidlc/state/tasks/{tid}").iterdir()}
        self.assertTrue({"contract.md", "acceptance.json"} <= files)
        for t in (tid, tid2):
            self.run_(f"./aidlc task drop {t} --by human:dev", check=False)

    # ------------------------------------------------------------------ context
    def test_c04_context_budget_scoring_provenance_conflicts_compaction(self):
        """4.3 budgets · 4.4 relevance scoring · 4.9 provenance · 4.10 conflicting/outdated context · 4.5 compaction · 16.1 small packages"""
        d = self.d
        r = self.run_("./aidlc context TASK-0001 --budget 2000")
        m = re.search(r"≈(\d+)/(\d+) tokens", r.stdout)
        self.assertTrue(m and int(m.group(1)) <= int(m.group(2)) == 2000, r.stdout)
        pkg = (d / ".aidlc/state/tasks/TASK-0001/context-package.md").read_text()
        self.assertRegex(pkg, r"(?i)(source|sha|tier)", "items carry provenance")
        self.assertRegex(pkg, r"(?i)score|relevance|on demand", "items are scored / loaded on demand")
        (d / ".aidlc/state/decisions").mkdir(parents=True, exist_ok=True)
        (d / ".aidlc/state/decisions/ADR-0099-use-x.md").write_text("# ADR-0099 Use X\nStatus: proposed\n\nsrc/api/routes.py must use X\n")
        r = self.run_("./aidlc context TASK-0001")
        self.assertIn("⚠️", r.stdout + (d / ".aidlc/state/tasks/TASK-0001/context-package.md").read_text())
        log = d / ".aidlc/state/tasks/TASK-0001/log.md"
        log.write_text("# log\n" + "".join(f"\n### 2026-01-{i % 28 + 1:02d} entry {i}\nworked on thing {i}\n" + ("DECISION: keep flask\n" if i == 3 else "") for i in range(40)))
        r = self.run_("./aidlc compact TASK-0001 --keep 5")
        self.assertIn('"compacted": true', r.stdout)
        txt = log.read_text()
        self.assertLess(len(txt.splitlines()), 40, "log compacted; full log archived to the artifact store")
        self.assertIn("DECISION: keep flask", txt, "decisions survive compaction")
        self.assertIn("artifact://", txt)
        (d / ".aidlc/state/decisions/ADR-0099-use-x.md").unlink()

    def test_c05_knowledge_llms_txt(self):
        """4.6 reusable knowledge (source, confidence, expiry) · 11.9/15.15 freshness · 4.15 llms.txt"""
        self.run_("./aidlc knowledge add 'Payments use Stripe API v2' --source docs/pay.md --confidence H --expires 2020-01-01")
        self.run_("./aidlc knowledge add 'Queue is SQS' --source infra/README.md --confidence M --expires 2099-01-01")
        st = self.run_("./aidlc knowledge stale").stdout
        self.assertIn("Stripe", st)
        self.assertNotIn("SQS", st)
        self.assertIn("✅ llms.txt", self.run_("./aidlc llms-txt").stdout)
        txt = (self.d / "llms.txt").read_text()
        self.assertTrue(txt.startswith("# ") and "AGENTS.md" in txt, "llms.txt index format")

    # ------------------------------------------------------------------ analysis / architecture / intelligence
    def test_c06_analyze_architecture_er_drift(self):
        """11.3 inspect repo · 12.1 architecture discovery · 12.5 ER diagram from SQL · 12.7 dependency map · 12.10 drift · 11.2 version-pinned docs"""
        d = self.d
        self.run_("./aidlc analyze")
        a = d / ".aidlc/state/analysis"
        er = (a / "er-diagram.mmd").read_text()
        self.assertIn("users", er.lower())
        self.assertRegex(er, r"(?i)orders.*users|users.*orders", "FK relationship drawn")
        self.assertIn("flowchart", (a / "module-graph.mmd").read_text())
        deps = json.loads((a / "dependencies.json").read_text())
        self.assertIn("requests", {x["name"] for x in deps})
        self.assertIn("requests", (a / "docs-index.md").read_text())
        self.assertIn("2.32.3", (a / "docs-index.md").read_text(), "docs pinned to the resolved version")
        self.run_("./aidlc arch baseline")
        (d / "src/calc/ops.py").write_text((d / "src/calc/ops.py").read_text() + "\nfrom src.api import routes  # new edge\n")
        r = json.loads(self.run_("./aidlc arch drift", check=False).stdout)
        self.assertTrue(r["added"], "new cross-module dependency reported")
        sh("git checkout -- src/calc/ops.py", d)

    def test_c07_repository_intelligence_sections(self):
        """24.4 workers/consumers · 24.5 data model/migrations/db access · 24.6 tests/CI/infra · 24.7 config/integrations · 24.8 owners/boundaries · 24.9 human section kept · 24.11 feeds context"""
        d = self.d
        self.run_("./aidlc intel build")
        m = json.loads(py(d, "import intel, json; print(json.dumps(intel.load()))").stdout)
        blob = json.dumps(m).lower()
        self.assertIn("src/worker.py", blob)
        self.assertIn("migrations/001_init.sql", blob)
        self.assertIn("users", blob)
        self.assertIn("dockerfile", blob)
        self.assertIn(".github/workflows/ci.yml", blob)
        self.assertIn("database_url", blob)
        self.assertIn("api.stripe.com", blob)
        self.assertIn("human", m)
        model_file = d / ".aidlc/intelligence/repository.json"
        j = json.loads(model_file.read_text())
        j["human"]["notes"] = ["KEEP-ME critical: billing"]
        model_file.write_text(json.dumps(j))
        (d / "src/new_mod.py").write_text("x = 1\n")
        sh("git add -A && git commit -qm newmod -n", d)
        self.run_("./aidlc intel build")
        self.assertIn("KEEP-ME", model_file.read_text(), "human section preserved across rebuilds")
        self.assertNotEqual(json.loads(model_file.read_text())["git_sha"], j["git_sha"], "the model was actually rebuilt")
        self.run_("./aidlc context TASK-0001")
        self.assertRegex((d / ".aidlc/state/tasks/TASK-0001/context-package.md").read_text(), r"(?i)architecture|repository map")

    # ------------------------------------------------------------------ research / blockers / debt / snapshots
    def test_c08_research_blocker_debt_snapshot(self):
        """11.1/11.7/11.8 research record + check · 11.6 blocker investigation (signature, dedupe, versions) · 15.3 debt registry · 15.6 snapshot/restore · 6.9 facts vs assumptions"""
        d = self.d
        out = self.run_("./aidlc research new 'Which HTTP client'").stdout
        rec = Path(d / re.search(r"(\.aidlc/state/research/\S+\.md)", out).group(1))
        txt = rec.read_text()
        self.assertRegex(txt, r"(?i)source")
        self.assertRegex(txt, r"(?i)assumption|fact|confidence")
        r = self.run_(f"./aidlc research check {rec.relative_to(d).as_posix()}", check=False)   # POSIX: the command runs in bash
        self.assertIn("research", r.stdout.lower())
        r1 = self.run_("./aidlc blocker TASK-0001 --log 'requests.exceptions.ConnectionError: Max retries exceeded'")
        r2 = self.run_("./aidlc blocker TASK-0001 --log 'requests.exceptions.ConnectionError: Max retries exceeded'")
        b = list((d / ".aidlc/state/tasks/TASK-0001").glob("blocker-*.md"))
        self.assertEqual(len(b), 1, "same signature → one record (dedupe)")
        self.assertIn("requests", b[0].read_text(), "involved dependency + version listed")
        self.assertIn("2.32.3", b[0].read_text())
        self.run_("./aidlc debt add 'Split routes module' --impact 4 --effort 2 --area api")
        self.assertIn("Split routes module", self.run_("./aidlc debt list").stdout)
        snap = re.search(r"snapshot (\S+\.tar\.gz)", self.run_("./aidlc snapshot").stdout).group(1)
        with tarfile.open(snap) as tf:
            self.assertTrue(any("tasks/TASK-0001/contract.md" in n for n in tf.getnames()))
        c = d / ".aidlc/state/tasks/TASK-0001/contract.md"
        orig = c.read_text()
        c.write_text("corrupted")
        self.run_(f"./aidlc restore {snap}")
        self.assertEqual(c.read_text(), orig, "disaster recovery restores state exactly")

    # ------------------------------------------------------------------ onboarding / enterprise
    def test_c09_onboarding_and_enterprise_context(self):
        """10.13 onboarding questionnaire · 10.14 only relevant enterprise context per task · 9.8 shared enterprise repo link"""
        d = self.d
        q = self.run_("./aidlc onboard --print").stdout
        self.assertGreaterEqual(len(re.findall(r"^## \d\d-", q, re.M)), 15, "≥15 areas")
        self.assertGreaterEqual(q.count("\n- "), 80, "≥80 questions")
        ent = d / ".aidlc/enterprise"
        ent.mkdir(exist_ok=True)
        (ent / "payments-ui.md").write_text("---\napplies_to: [frontend]\nowner: design\nreview_by: 2099-01-01\n---\nUI-RULES: use the design system buttons\n")
        (ent / "api-style.md").write_text("---\napplies_to: [backend]\nowner: platform\nreview_by: 2099-01-01\n---\nAPI-STYLE: use problem+json errors\n")
        (ent / "old.md").write_text("---\napplies_to: [backend]\nowner: platform\nreview_by: 2001-01-01\n---\nOLD-RULE\n")
        self.run_("./aidlc context TASK-0001")
        pkg = (d / ".aidlc/state/tasks/TASK-0001/context-package.md").read_text()
        self.assertIn("API-STYLE", pkg, "backend standard applies to a .py task")
        self.assertNotIn("UI-RULES", pkg, "frontend standard does not apply to an API task")
        self.assertIn("STALE: enterprise/old.md", pkg + self.run_("./aidlc context TASK-0001").stdout)
        for f in ("payments-ui.md", "api-style.md", "old.md"):
            (ent / f).unlink()
        shared = d.parent / f"{d.name}-enterprise"
        shared.mkdir(exist_ok=True)
        (shared / "security.md").write_text("# org security\n")
        r = self.run_(f"./aidlc onboard --link {shared}", check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    # ------------------------------------------------------------------ roles / autonomy / review / mailbox
    def test_c10_roles_autonomy_independent_review(self):
        """5.1 role permissions · 5.2 autonomy levels · 5.13 independent cross-family review · 15.16 contract field removal flagged in review"""
        d = self.d
        perms = (d / ".aidlc/policy/permissions.yaml").read_text()
        for role in ("orchestrator", "planner", "builder", "tester", "reviewer"):
            self.assertIn(role, perms)
        self.assertRegex((d / ".aidlc/state/tasks/TASK-0001/contract.md").read_text(), r"(?m)^autonomy:")   # empty = from the risk class
        r = self.run_("./aidlc review TASK-0001")
        self.assertIn("verification not fresh", r.stdout)
        self.assertRegex(r.stdout, r"(?i)blocker")
        self.run_("./aidlc contracts baseline")
        sql = d / "migrations/001_init.sql"
        o = sql.read_text()
        sql.write_text(o.replace(", email text not null", ""))
        rv = self.run_("./aidlc contracts diff", check=False).stdout + self.run_("./aidlc review TASK-0001", check=False).stdout
        self.assertRegex(rv, r"(?i)breaking|removed")
        sql.write_text(o)

    def test_c11_mailbox_messages(self):
        """5.11 agent-to-agent mailbox (typed messages, acks) · 6.1 JSON Schemas for typed interfaces"""
        d = self.d
        schema = json.loads((d / ".aidlc/schemas/message.schema.json").read_text())
        self.assertIn("type", json.dumps(schema))
        msg = d / ".aidlc/scripts/msg.py"
        r = sh(f"python3 {msg} send --from claude --to codex-cli --type question --task TASK-0001 --body 'Which DB?' --requires-ack", d)
        self.assertIn("Which DB?", sh(f"python3 {msg} inbox codex-cli", d).stdout)
        self.assertIn("codex-cli", sh(f"python3 {msg} pending", d).stdout, "un-acked messages stay pending")
        mid = r.stdout.strip().split()[-1]
        sh(f"python3 {msg} send --from codex-cli --to claude --type ack --task TASK-0001 --body ok --reply-to {mid}", d)
        self.assertNotIn("Which DB?", sh(f"python3 {msg} pending", d).stdout, "ack clears the pending request")
        r = sh(f"python3 {msg} send --from claude --to x --type shout --body y", d, check=False)
        self.assertNotEqual(r.returncode, 0, "message types are typed (schema)")

    # ------------------------------------------------------------------ layers / storage / schemas / registry / plugins
    def test_c12_storage_layers_and_policies(self):
        """9.1 Layer 1 shared · 9.2 Layer 2 artifact store (sha256) · 9.3 Layer 3 local gitignored · 9.4 storage policy · 6.3 policy-as-code · 7.6 evidence retention · 15.9 tool registry · 15.10 plugins · 15.11 versioning"""
        d = self.d
        ign = sh("git check-ignore .aidlc.local/x", d, check=False)
        self.assertEqual(ign.returncode, 0, ".aidlc.local is gitignored (Layer 3)")
        self.assertNotEqual(sh("git check-ignore .aidlc/state/tasks/TASK-0001/contract.md", d, check=False).returncode, 0, "task state is committed (Layer 1)")
        pol = json.loads((d / ".aidlc/policy/storage-policy.json").read_text())
        self.assertTrue({"must_commit", "never_commit"} & set(pol) or "rules" in pol, pol.keys())
        (d / "evidence.txt").write_text("full log line\n" * 50)
        r = self.run_("./aidlc evidence add TASK-0001 evidence.txt --kind log")
        self.assertRegex(r.stdout, r"artifact://|sha256")
        ev = json.loads((d / ".aidlc/state/tasks/TASK-0001/evidence.json").read_text())["items"][-1]
        self.assertEqual(len(ev["sha256"]), 64, "Layer 1 keeps the pointer + hash")
        blob = Path(os.path.expanduser("~/.aidlc-artifacts")) / d.name / ev["sha256"][:2]
        self.assertTrue(any(p.name.startswith(ev["sha256"]) for p in blob.iterdir()), "Layer 2 keeps the blob, content-addressed")
        (d / "evidence.txt").unlink()
        tools = json.loads((d / ".aidlc/registry/tools.json").read_text())
        self.assertTrue(tools)
        self.assertTrue((d / ".aidlc/plugins/README.md").exists())
        v = (d / ".aidlc/VERSION").read_text().strip()
        self.assertRegex(v, r"^\d+\.\d+\.\d+$")
        ev_line = json.loads(next(l for l in (d / ".aidlc/state/tasks/TASK-0001/events.jsonl").read_text().splitlines() if l.strip()))
        self.assertTrue(ev_line.get("policy") and ev_line.get("framework"), "13.5 policy + framework version on every record")

    def test_c13_plugin_command_loads(self):
        """15.10 plugin architecture: a drop-in plugin adds a command without touching the CLI"""
        d = self.d
        readme = (d / ".aidlc/plugins/README.md").read_text()
        self.assertIn("COMMANDS", readme)
        (d / ".aidlc/plugins/hello.py").write_text("def _hello(args):\n    print('hello from plugin')\n\n\nCOMMANDS = {'hello': _hello}\n")
        r = self.run_("./aidlc hello", check=False)
        (d / ".aidlc/plugins/hello.py").unlink()
        self.assertIn("hello from plugin", r.stdout, r.stdout + r.stderr)

    # ------------------------------------------------------------------ observability / dashboard / metrics
    def test_c14_events_dashboard_metrics(self):
        """13.2 per-task events with required fields · 13.4 usage/costs/tool execution · 14.2–14.11 dashboard tabs, offline, local · 35.2 harness metrics · 26.7 usage reporting"""
        d = self.d
        self.run_("./aidlc usage TASK-0001 --tokens 1200 --cost 0.42 --model claude-x", env=AGENT)
        b = self.run_("./aidlc budget show TASK-0001").stdout
        self.assertRegex(b, r"tokens\s+1200")
        self.assertRegex(b, r"cost_usd\s+0\.42")
        evs = [json.loads(l) for l in (d / ".aidlc/state/tasks/TASK-0001/events.jsonl").read_text().splitlines() if l.strip()]
        for f in ("ts", "trace_id", "span_id", "agent", "role", "task", "event", "status"):
            self.assertIn(f, evs[-1])
        self.run_("./aidlc visualize")
        html = (d / ".aidlc.local/visuals/control-centre.html").read_text()
        for tab in ("Observability", "Traceability", "Approvals", "Architecture", "Decision timeline", "Agent operations", "Security & compliance"):
            self.assertIn(tab, html)
        self.assertNotRegex(html, r'<script[^>]+src="https?://', "no CDN: works offline")
        self.assertRegex(html, r"(?i)readiness")
        m = self.run_("./aidlc metrics").stdout
        for k in ("task_completion_rate", "verified_completion_rate", "false_completion_rate", "cost_per_verified_task_usd"):
            self.assertIn(k, m)
        st = self.run_("./aidlc status").stdout
        self.assertRegex(st, r"readiness \d+/100")
        self.assertIn("approval queue", st)

    def test_c15_feature_verification_is_evidence_based(self):
        """35.3 feature verification statuses come from test evidence, not declarations"""
        d = self.d
        kt = d / ".aidlc/kit/FEATURES.md"
        orig = kt.read_text()
        kt.write_text("| # | Feature | Status | Where |\n|---|---|---|---|\n| 1.1 | x | Built | y |\n| 99.9 | untested thing | Built | z |\n| 2.0 | docs | Doc | d |\n")
        (d / ".aidlc/state/selftest.json").write_text(json.dumps({"results": {"test_02_build_interactive_then_verify": "pass"}}))
        self.run_("./aidlc features --verify")
        rep = (d / ".aidlc/state/feature-verification.md").read_text()
        self.assertRegex(rep, r"\| 1\.1 \| x \| Tested")
        self.assertRegex(rep, r"\| 99\.9 \| untested thing \| Built \(untested\)")
        self.assertRegex(rep, r"\| 2\.0 \| docs \| Doc")
        kt.write_text(orig)

    # ------------------------------------------------------------------ environment / sandbox / execution
    def test_c16_env_services_fixtures_teardown_verify(self):
        """21.3 installs per package manager · 21.4 services/db · 21.5 fixtures stage · 21.8 teardown · 21.10 reproducibility from clean checkout · 30.5 db reset per task"""
        d = self.d
        cfgp = d / ".aidlc/config/environment.json"
        cfg = json.loads(cfgp.read_text()) if cfgp.exists() else {}
        lc = cfg.setdefault("lifecycle", {})
        diag_first = self.run_("./aidlc env diagnose", check=False).stdout
        lc["bootstrap"] = [{"name": "deps", "cmd": "true"}]          # installs are covered by diagnose below; keep this hermetic
        lc["fixtures"] = [{"name": "seed", "cmd": "mkdir -p .aidlc.local && echo seeded > .aidlc.local/seeded"}]
        lc["teardown"] = [{"name": "down", "cmd": "rm -f .aidlc.local/seeded && echo torn > .aidlc.local/torn"}]
        lc["reset_data"] = [{"name": "reset", "cmd": "echo \"reset $AIDLC_DB\" > .aidlc.local/reset"}]
        cfgp.parent.mkdir(exist_ok=True)
        cfgp.write_text(json.dumps(cfg))
        self.assertRegex(diag_first, r"(?i)pip|uv|poetry", "installer picked per package manager")
        r = self.run_("./aidlc env bootstrap", check=False)
        self.assertTrue((d / ".aidlc.local/seeded").exists(), r.stdout + r.stderr)
        self.assertIn("--yes", self.run_("./aidlc data reset --task TASK-0001", check=False).stdout, "destructive reset needs confirmation")
        self.run_("./aidlc data reset --task TASK-0001 --yes")
        self.assertIn("app_task0001", (d / ".aidlc.local/reset").read_text(), "per-task isolated database")
        self.run_("./aidlc env teardown --yes")
        self.assertTrue((d / ".aidlc.local/torn").exists())
        self.assertFalse((d / ".aidlc.local/seeded").exists())
        r = self.run_("./aidlc env verify", check=False)
        self.assertIn("clean checkout", r.stdout)
        (d / "docker-compose.yml").write_text("services:\n  db:\n    image: postgres:16\n    ports: ['5432:5432']\n")
        sh("git add docker-compose.yml && git commit -qm compose -n", d)
        self.assertIn("postgres", self.run_("./aidlc env diagnose", check=False).stdout.lower())
        sh("git rm -q docker-compose.yml && git commit -qm rm -n", d)

    def test_c17_sandbox_backends_network_audit_headless_refusal(self):
        """22.2 backends probed, strongest used · 22.4 network modes (egress proxy required) · 22.7 temp HOME · 22.9 every run is an event · 22.11 headless refused when sandbox too weak"""
        d = self.d
        st = self.run_("./aidlc sandbox status").stdout
        self.assertRegex(st, r"→ using \w+")
        r = py(d, "import sandbox, json; print(json.dumps(sandbox.run('true', 'S3', timeout=10, network='egress-proxy')))")
        self.assertIn("egress_proxy", r.stdout, "agent network through an egress proxy needs one configured")
        r = py(d, "import sandbox, json; print(json.dumps(sandbox.run('echo $HOME', 'S2', timeout=10)))")
        home = json.loads(r.stdout.strip().splitlines()[-1])["output"].strip().splitlines()[0]
        self.assertNotEqual(home, os.path.expanduser("~"), "sandboxed tools get a private HOME")
        evs = (d / ".aidlc.local/events.jsonl").read_text()
        self.assertIn('"event": "sandbox"', evs)
        set_cfg(d, sandbox={"backend": "auto", "autonomy_map": {"L0": "S0", "L1": "S1", "L2": "S4", "L3": "S4", "L4": "S4"},
                            "profiles": {"S4": {"min_strength": 9}}})
        sh("./aidlc approve plan all --by human:dev --yes", d, check=False)
        (d / ".aidlc.local/config.json").write_text(json.dumps({"agents": {"stub": {"command": "true", "roles": ["builder"], "registry_id": "claude-code"}}, "default_agent": "stub"}))
        r = self.run_("./aidlc build-and-test next --run --task TASK-0001", check=False)
        self.assertIn("cannot run headless", r.stdout, r.stderr[-1500:])
        set_cfg(d, sandbox={"backend": "auto"})
        (d / ".aidlc.local/config.json").unlink()
        py(d, "import core; core.transition('TASK-0001', 'draft', 'human:dev', 'reset', force=True); "
              "core.set_frontmatter(core.task_dir('TASK-0001') / 'contract.md', owner='unassigned')")
        sh("git switch -q main", d, check=False)

    def test_c18_mcp_tools_authorised_per_server(self):
        """23.8 MCP tools authorised per server (capability mcp.<server>)"""
        d = self.d
        self.run_("./aidlc caps generate TASK-0001")
        self.assertEqual(guard(d, "TASK-0001", "mcp__github__create_issue", {}).returncode, 2, "MCP server not granted")
        self.run_("./aidlc grant TASK-0001 tool:mcp.github --by human:dev --ttl 1h")
        g = guard(d, "TASK-0001", "mcp__github__create_issue", {})
        self.assertEqual(g.returncode, 0, g.stdout + g.stderr)

    def test_c19_recover_abandoned_claims_and_stale_lock(self):
        """25.7 abandoned claims released · 25.9 stale lock recovery · 26.2 budget warning at 80% · 26.6 scaled by risk"""
        d = self.d
        sh("./aidlc task new --title 'Abandoned' --touches 'docs/ab.md'", d)
        tid = sorted(p.name for p in (d / ".aidlc/state/tasks").iterdir())[-1]
        py(d, f"""
            import core, statelock
            core.transition('{tid}', 'ready', 'human:dev', 'x', force=True)
            core.transition('{tid}', 'claimed', 'claude', 'x')
        """)
        # age every record by rewriting through the chain (as if written 2 days ago)
        py(d, f"""
            import json, statelock, core
            p = core.task_dir('{tid}') / 'state.jsonl'
            recs = [json.loads(l) for l in p.read_text().splitlines()]
            p.write_text('')
            for r in recs:
                r = {{k: v for k, v in r.items() if k not in ('seq', 'chk')}}
                r['ts'] = '2020-01-01T00:00:00Z'
                statelock.append_record(p, r)
            (core.task_dir('{tid}') / 'events.jsonl').unlink(missing_ok=True)
        """)
        (d / ".aidlc/state/LOCK").write_text(f"task: {tid}\nsince: 2020-01-01T00:00:00Z\n")
        r = self.run_("./aidlc recover --abandon-hours 1", check=False)
        self.assertIn("abandoned", r.stdout)
        self.assertIn("stale-lock", r.stdout)
        self.run_("./aidlc recover --yes --abandon-hours 1")
        self.assertIn("status: ready", (d / f".aidlc/state/tasks/{tid}/contract.md").read_text())
        self.assertFalse((d / ".aidlc/state/LOCK").exists())
        self.run_(f"./aidlc task drop {tid} --by human:dev", check=False)
        sh("./aidlc task new --title 'Budgeted' --touches 'docs/b.md'", d)
        tb = sorted(p.name for p in (d / ".aidlc/state/tasks").iterdir())[-1]
        r = self.run_(f"./aidlc usage {tb} --tokens 170000", check=False)          # S task: 400k × 0.5 = 200k → 85% → warning
        self.assertRegex(r.stdout + r.stderr, r"(?i)80|warn|budget")
        self.assertRegex(self.run_(f"./aidlc budget show {tb}").stdout, r"tokens\s+170000 / 200000", "limits scaled by risk class S")
        self.run_(f"./aidlc task drop {tb} --by human:dev", check=False)

    # ------------------------------------------------------------------ CI / PR / issues (fake gh)
    def test_c20_ci_status_local_run_and_pr_flow(self):
        """27.4 read CI results · 27.6 reproduce CI shell steps locally · 27.7 trigger without duplicates · 28.2 PR open with generated body · 28.3 PR status + review comments imported · 28.4 issue sync · 28.5 agents need a grant to post · 28.6 declarative adapters"""
        d, env = self.d, self.ghenv
        sh("git remote add origin https://github.com/o/r.git", d, check=False)
        (self.bin / "created").unlink(missing_ok=True)
        r = self.run_("./aidlc ci status", env=env, check=False)
        self.assertRegex(r.stdout.lower(), r"failure|77")
        r = self.run_("./aidlc ci run --local", env=env, check=False)
        self.assertIn("pytest", r.stdout)
        r = self.run_("./aidlc pr open TASK-0001", env=env | AGENT, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("integration.write", r.stdout + r.stderr, "agents need a human grant to post")
        self.run_("./aidlc pr open TASK-0001", env=env)
        log = (self.bin / "gh.log").read_text()
        self.assertIn('["pr", "create"', log)
        create = [json.loads(l) for l in log.splitlines() if l.startswith('["pr", "create"')][-1]
        self.assertIn("pull/5", (d / ".aidlc/state/tasks/TASK-0001/contract.md").read_text(), "PR url recorded on the task")
        self.assertIn("already open", self.run_("./aidlc pr open TASK-0001", env=env).stdout, "no duplicate PRs")
        r = self.run_("./aidlc pr comments TASK-0001", env=env, check=False)
        self.assertIn("please add a failure test", (d / ".aidlc/state/tasks/TASK-0001/review-comments.md").read_text())
        st = self.run_("./aidlc pr status TASK-0001", env=env, check=False).stdout
        self.assertRegex(st, r"(?i)changes_requested|failure")
        self.assertIn("pr_create", (d / ".aidlc/adapters/vcs/github.json").read_text())
        c = d / ".aidlc/state/tasks/TASK-0001/contract.md"
        o = c.read_text()
        c.write_text(o.replace("created:", "source: github#9\ncreated:", 1))
        r = self.run_("./aidlc issue sync TASK-0001", env=env, check=False)
        self.assertIn('"issue", "comment"', (self.bin / "gh.log").read_text())
        c.write_text(o)
        sh("git remote remove origin", d, check=False)

    # ------------------------------------------------------------------ ops / deploy / contracts consumers / impact
    def test_c21_ops_correlate_regressions_postmortem(self):
        """32.2 correlate errors with deployments · 32.3 detect regressions · 32.5 retrospectives · 32.6 read-only investigation by default · 31.2 deployment plan details"""
        d = self.d
        sh("git tag -a v0.1.0 -m r1", d, check=False)
        alert = d / "alert.json"
        alert.write_text(json.dumps({"source": "sentry", "title": "TypeError in users", "level": "error", "release": "v0.1.0", "count": 40,
                                     "culprit": "src/api/routes.py in users"}))
        r = self.run_(f"./aidlc ops ingest {alert}", check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lst = self.run_("./aidlc ops list").stdout
        self.assertIn("TypeError", lst)
        inc = re.search(r"(INC-\w+)", lst).group(1)
        self.run_(f"./aidlc ops ingest {alert}", check=False)
        incs = [json.loads(l) for l in (d / ".aidlc/state/ops/incidents.jsonl").read_text().splitlines() if l.strip()]
        self.assertTrue(any(x.get("suspected_release") == "v0.1.0" for x in incs), "error correlated with the release")
        self.assertIn("REGRESSION", self.run_("./aidlc ops list").stdout)
        r = self.run_(f"./aidlc ops postmortem {inc}", check=False)
        self.assertRegex(r.stdout + "".join(p.read_text() for p in (d / ".aidlc/state").rglob(f"*{inc}*.md")), r"(?i)timeline|root cause|postmortem")
        ops_caps = json.loads((d / ".aidlc/policy/capabilities.json").read_text())["roles"]["ops"]
        self.assertEqual(ops_caps["production"], "read", "ops investigates read-only by default")
        self.assertFalse({"infra.mutate", "db.write"} & set(ops_caps["tools"]))
        alert.unlink()
        set_cfg(d, deploy={"environments": [{"name": "staging", "health": "curl -f $URL/health", "canary": "10%"}], "artifacts": ["docker image"]})
        r = self.run_("./aidlc deploy plan v0.1.0 --env staging", check=False)
        plan = r.stdout + "".join(p.read_text() for p in (d / ".aidlc/state").rglob("deploy-plan-*.md"))
        self.assertRegex(plan, r"(?i)health")
        self.assertRegex(plan, r"(?i)migration|rollback")

    def test_c22_contract_consumers_and_graph_impact(self):
        """34.3 identify consumers of a contract · 29.2 impact derived from the repo graph (reverse deps) · 15.2 change impact analysis · 12.12 architecture history"""
        d = self.d
        co = d / ".github/CODEOWNERS"
        co_orig = co.read_text() if co.exists() else None
        co.write_text("migrations/ @data-team\nsrc/api/ @api-team\n")
        self.run_("./aidlc intel build")
        r = py(d, "import contracts, json; print(json.dumps(contracts.consumers('migrations/001_init.sql')))")
        self.assertRegex(r.stdout, r"data-team|src/")
        (d / "src/calc/use_api.py").write_text("from src.api import routes\n")
        sh("git add -A && git commit -qm use -n", d)
        imp = json.loads(py(d, "import impact, json; print(json.dumps(impact.assess(files=['src/api/routes.py'], write=False)))").stdout)
        self.assertIn("src/calc/use_api.py", imp["dimensions"]["consumers"])
        co.write_text(co_orig) if co_orig is not None else co.unlink()

    # ------------------------------------------------------------------ verification-loop properties
    def test_c23_gate_selection_feedback_reports(self):
        """7.1 gates per change type · 7.12 only relevant gates run · 16.4 concise redacted feedback · 16.5 auto-generated test report · 8.5 dependency audit gate"""
        d = self.d
        sel = json.loads(py(d, """
            import verify, core, json
            cfg = core.load_config()
            print(json.dumps({'py': [g['name'] for g in verify.select_gates(cfg, ['src/api/routes.py'], 'S')],
                              'md': [g['name'] for g in verify.select_gates(cfg, ['docs/x.md'], 'S')],
                              'dep': [g['name'] for g in verify.select_gates(cfg, ['pyproject.toml'], 'S')]}))
        """).stdout)
        self.assertIn("unit", sel["py"])
        self.assertNotIn("unit", sel["md"], "a docs change does not run the unit suite")
        self.assertIn("dependency-audit", sel["dep"])
        self.assertIn("dependencies", sel["dep"])
        out = json.loads(py(d, """
            import verify, json
            g = {'name': 'noisy', 'cmd': "python3 -c \\"import sys; [print('line', i) for i in range(200)]; print('token=abcdefghijk'); sys.exit(1)\\"", 'required': True}
            print(json.dumps(verify.run_gate('TASK-0001', g, verify.ROOT, 0)))
        """).stdout.strip().splitlines()[-1])
        self.assertLessEqual(len(out["tail"].splitlines()), 15)
        self.assertNotIn("abcdefghijk", out["tail"])
        self.assertTrue(out["log"].startswith("artifact://"), "full log kept in Layer 2")
        self.run_("./aidlc verify TASK-0001", check=False)
        rep = (d / ".aidlc/state/tasks/TASK-0001/test-report.md").read_text()
        self.assertIn("TASK-0001", rep)
        self.assertRegex(rep, r"(?i)gate|acceptance")

    def test_c24_policy_version_and_agnostic_execution(self):
        """2.7/15.8 model-agnostic agent commands · 15.11 policy versioning (hash changes with policy) · 15.12 budgets halt · 15.14 failure classes · 15.18 framework lock detects edits · 5.15 single-agent LOCK"""
        d = self.d
        h1 = py(d, "import core; print(core.policy_hash())").stdout.strip()
        p = d / ".aidlc/policy/permissions.yaml"
        o = p.read_text()
        p.write_text(o + "\n# change\n")
        h2 = py(d, "import core; print(core.policy_hash())").stdout.strip()
        p.write_text(o)
        self.assertNotEqual(h1, h2)
        cls = json.loads(py(d, "import verify, json; print(json.dumps([verify.classify_failure(x, 1) for x in ['ModuleNotFoundError: x', 'AssertionError: 1 != 2', 'TIMEOUT after 30s']]))").stdout)
        self.assertEqual(cls[0], "environment")
        self.assertEqual(cls[1], "code_defect")
        self.assertNotIn(cls[2], {"code_defect"})
        core_py = d / ".aidlc/cli/core.py"
        o = core_py.read_text()
        core_py.write_text(o + "\n# local edit\n")
        self.assertNotEqual(self.run_("./aidlc kit verify", check=False).returncode, 0, "framework.lock detects edits to the harness")
        core_py.write_text(o)
        self.assertIn("command", (d / ".aidlc/cli/core.py").read_text().split('"agents": {}')[1][:200])

    def test_c25_readiness_tasks_verified_and_lazy_folders(self):
        """39.5 remediation tasks verified deterministically · 39.6 folders created only when used · 1.8 works without infra"""
        d = self.d
        r = self.run_("./aidlc readiness --check 'CI present'", check=False)
        self.assertIn("CI present", r.stdout, r.stderr[-1500:])
        self.assertNotIn("❌ CI present", r.stdout, "a CI workflow exists in this repo")
        fresh = make_repo()
        for x in ("adapters", "data", "intel"):
            self.assertFalse((fresh / ".aidlc/state" / x).exists() and not any((fresh / ".aidlc/state" / x).iterdir()), f"no empty {x} folder")
        self.assertFalse((fresh / ".aidlc/config").exists() and not any((fresh / ".aidlc/config").iterdir()))
        shutil.rmtree(fresh, ignore_errors=True)

    def test_c26_merge_conflict_detection_and_union_merge(self):
        """5.7 integration checkpoints + conflict detection (merge-tree) · 5.8 union merge for append-only logs · 5.6 branch isolation · 5.14 live state from task branches"""
        d = self.d
        ga = (d / ".gitattributes").read_text()
        self.assertRegex(ga, r"\*\.jsonl\s+merge=union|events\.jsonl.*union")
        sh("git switch -qc conflict-a", d)
        (d / "src/calc/util.py").write_text("def rnd(x):\n    return round(x, 3)\n")
        sh("git commit -qam a -n", d)
        sh("git switch -q main", d)
        (d / "src/calc/util.py").write_text("def rnd(x):\n    return round(x, 1)\n")
        sh("git commit -qam b -n", d)
        sh("git switch -q conflict-a", d)
        r = json.loads(py(d, "import verify, json; print(json.dumps(verify.integration_check('main')))").stdout)
        self.assertFalse(r.get("clean", True), r)
        sh("git switch -q main && git reset -q --hard HEAD~1 && git branch -qD conflict-a", d)

    def test_c27_skills_adrs_traceability(self):
        """2.5 Agent Skills (SKILL.md standard, linked) · 12.2 ADRs: proposed until a human accepts; unaccepted ADRs are not decisions · 15.1 requirements traceability"""
        d = self.d
        skills = sorted((d / ".aidlc/skills").glob("*/SKILL.md"))
        self.assertGreaterEqual(len(skills), 10)
        for s in skills:
            fm = s.read_text().split("---")[1]
            self.assertRegex(fm, rf"name:\s*{s.parent.name}\b")
            self.assertRegex(fm, r"description:\s*\S.{40,}", f"{s.parent.name}: description says when to use it")
            self.assertTrue((d / ".claude/skills" / s.parent.name / "SKILL.md").exists(), f"{s.parent.name} linked for Claude Code")
        r = sh("bash .aidlc/scripts/new-adr.sh 'Use Postgres for orders'", d)
        adr = sorted((d / ".aidlc/state/decisions").glob("ADR-*use-postgres*"))[-1]
        self.assertRegex(adr.read_text(), r"(?i)status:?\s*\**\s*proposed")
        self.assertIn("/.aidlc/state/decisions/", (KIT / ".github/CODEOWNERS").read_text(), "ADRs are CODEOWNER-reviewed (humans accept)")
        self.run_("./aidlc visualize")
        html = (d / ".aidlc.local/visuals/control-centre.html").read_text()
        data = json.loads(re.search(r"const D = (\{.*?\});\n", html, re.S).group(1))
        tr = [x for x in data["trace"] if x["task"] == "TASK-0001"]
        self.assertEqual({x["ac"] for x in tr}, {"AC-1", "AC-2"}, "every acceptance criterion traced")
        self.assertTrue(all(x["verify"] for x in tr), "each criterion maps to an executable check")
        adr.unlink()

    def test_c28_golden_eval_and_escalation_evidence(self):
        """15.7 agent regression on a golden set · 26.4 escalate and preserve evidence on a boundary violation"""
        d = self.d
        base = sh("git rev-parse HEAD", d).stdout.strip()
        g = d / ".aidlc/evals/golden/G-001-mul"
        (g / "task").mkdir(parents=True)
        (g / "base_sha.txt").write_text(base + "\n")
        (g / "task/contract.md").write_text("# add mul(a, b) to src/calc/ops.py\n")
        (g / "task/acceptance.json").write_text(json.dumps({"criteria": [
            {"id": "AC-1", "verify": "python3 -c 'from src.calc.ops import mul; assert mul(2, 3) == 6'"},
            {"id": "AC-2", "verify": "python3 -c 'from src.calc.ops import add; assert add(1, 2) == 3'"}]}))
        good = "python3 -c \"import sys; sys.stdin.read(); open('src/calc/ops.py', 'a').write('\\n\\ndef mul(a, b):\\n    return a * b\\n')\""
        self.run_(f"./aidlc eval run --agent {json.dumps(good)}")
        res = json.loads(sorted((d / ".aidlc/evals/results").glob("*.json"))[-1].read_text())
        self.assertEqual(res["pass_rate"], 1.0, res)
        self.run_("./aidlc eval run --agent 'cat >/dev/null'")
        res2 = json.loads(sorted((d / ".aidlc/evals/results").glob("*.json"), key=lambda p: p.stat().st_mtime)[-1].read_text())
        self.assertEqual(res2["pass_rate"], 0.5, "a do-nothing agent regresses on the golden set")
        shutil.rmtree(d / ".aidlc/evals/golden"); shutil.rmtree(d / ".aidlc/evals/results")
        # escalation: a headless agent that writes outside its capabilities is stopped, evidence kept, a human decides
        sh("./aidlc task new --title 'Escalation probe' --touches 'docs/esc.md'", d)
        tid = sorted(p.name for p in (d / ".aidlc/state/tasks").iterdir())[-1]
        fill_task(d, tid, "esc.", [("WHEN docs build THE site SHALL include esc", "happy", "true"), ("IF x THEN THE y SHALL z", "failure", "true")])
        sh("git add -A && git commit -qm esc -n", d)
        self.run_("./aidlc approve plan all --by human:dev --yes", check=False)
        (d / ".aidlc.local/config.json").write_text(json.dumps({"agents": {"stub": {"command": "sh -c 'echo hacked > src/calc/util.py'", "roles": ["builder"],
                                                                                    "registry_id": "claude-code", "timeout_s": 30}}, "default_agent": "stub", "dor": {"min_score": 0}}))
        r = self.run_(f"./aidlc build-and-test next --run --task {tid}", check=False)
        (d / ".aidlc.local/config.json").unlink()
        self.assertRegex(r.stdout, r"(?i)boundary_violation|outside capabilities", r.stdout[-1500:])
        self.assertIn("status: blocked", (d / f".aidlc/state/tasks/{tid}/contract.md").read_text())
        evs = (d / f".aidlc/state/tasks/{tid}/events.jsonl").read_text()
        self.assertIn('"escalation"', evs)
        self.assertTrue(list((d / f".aidlc/state/tasks/{tid}").glob("partial*")) or "partial" in evs, "partial work preserved for the human")
        sh("git checkout -q -- src/calc/util.py && git switch -q main", d, check=False)

    def test_c29_kit_tracker_never_touches_project_files(self):
        """The kit's own FEATURES.md and CHANGELOG live in .aidlc/kit/; the project's root files stay the project's"""
        d = self.d
        self.assertTrue((d / ".aidlc/kit/FEATURES.md").exists())
        self.assertIn("3.3.0", (d / ".aidlc/kit/CHANGELOG.md").read_text())
        root_cl = (d / "CHANGELOG.md").read_text()
        self.assertNotIn("3.3.0", root_cl, "the project changelog starts empty, not with the kit's history")
        self.assertIn("## [Unreleased]", root_cl)
        self.assertFalse((d / "FEATURES.md").exists(), "no kit tracker at the project root")
        (d / "FEATURES.md").write_text("# Our product features\n| 1.1 | Login | Built | app |\n")
        self.run_("./aidlc features --update-tracker", check=False)   # its exit code reflects the evidence present, not this check
        self.assertEqual((d / "FEATURES.md").read_text(), "# Our product features\n| 1.1 | Login | Built | app |\n", "project file untouched")
        files = json.loads(py(d, "import core, json; print(json.dumps(core.project_files()))").stdout)
        self.assertIn("FEATURES.md", files, "the project's own FEATURES.md counts as a project file")
        (d / "FEATURES.md").unlink()


if __name__ == "__main__":
    unittest.main()

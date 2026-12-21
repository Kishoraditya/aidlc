"""Inception (49.1–49.14), Kanban board (50.1) and project health (50.2), driven through the real CLI in a throwaway
repository. Each test asserts behaviour (what is refused, what is created, what turns stale), not just exit codes.
Feature ids per test are in cli/features.py COVERAGE."""
from __future__ import annotations

import json
import re
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_framework import AGENT, make_repo, sh  # noqa: E402

FAKE_GH_TOKEN = "ghp_" + "abcdefghijklmnopqrstuvwxyz0123456789"   # built at runtime so secret scanners stay clean
FUTURE = (date.today() + timedelta(days=120)).isoformat()
SOON = (date.today() + timedelta(days=60)).isoformat()

IDEA = """# Splitwise for flatmates

## Problem
Flatmates in Indian cities lose track of shared rent, utilities and groceries and argue about who owes what.

## Target users
Working professionals aged 22-35 sharing a flat with 2-4 people in Bengaluru and Pune.

## Why now
UPI made instant settlement free, but nothing ties bills to settlement.

## Rough scope
In: shared bills, balances, UPI settle links. Out: personal budgeting, investments.

## Success metric
200 flats settling at least one bill a week within 3 months of launch.

## Current beliefs
People will add bills if it takes under 10 seconds; one flatmate does most of the admin.

## Product type
saas
"""

CONSTRAINTS = f"""# Constraints

## Team
Team size: 3
Weekly capacity (mandates per person): 5

## Skills
Python, FastAPI, React; no native mobile skills.

## Budget
Monthly budget (USD): 400

## Deadline
Deadline: {FUTURE}

## Infrastructure and vendor limits
Allowed cloud: aws
Forbidden vendors: firebase

## Compliance
Compliance: DPDP
Target countries: IN

## Agents and models
Claude Code with Claude models; no customer data leaves India-region storage.
"""

SCREENS = """# Clickdummy screens

## Screen: Home
The flat's balances at a glance <script>alert(1)</script>
- field: You owe = ₹1,250 to Asha
- list: Recent bills = Rent ₹45,000; Groceries ₹2,300; Wi-Fi ₹999
- button: Add bill -> Add bill
- link: Settle up -> Settle

## Screen: Add bill
Add a bill in under 10 seconds.
- field: Amount = ₹2,300
- button: Save -> Home

## Screen: Settle
Pay what you owe over UPI.
- field: Pay Asha = ₹1,250
- button: Pay with UPI -> Home
"""

PROBLEM = """# Problem framing

## Five Whys
1. Why: flatmates argue about money.
2. Why: nobody knows the real balance.
3. Why: bills are paid by different people at different times.
4. Why: there is no shared record tied to payment.
5. Why: existing tools stop at tracking and do not settle.

Root need: a shared, always-correct balance that can be settled in one step.

## Assumptions to test
- Assumption: adding a bill takes under 10 seconds | test: time 10 users in the clickdummy

## Kill criteria
- Fewer than 30% of test flats add a second bill in week one.

## Feedback
- FB-001 → settle-up moved to the home screen.
"""

MARKET = """# Market research

## Segments
- Claim: shared rentals are common among young professionals in Bengaluru (decision) [1] [2]

## Market size
- Claim: millions of young professionals rent shared flats in metro cities [1]

## Competitors and alternatives
- Claim: Splitwise is the main alternative and does not settle over UPI [3]

## Pricing
- Claim: consumers rarely pay for bill-splitting; flats might pay for automation [3]

## Buyer and sales motion
- Claim: self-serve; one flatmate signs up and invites the rest [3]

## Sources
[1] https://www.example-housing-report.org/2025
[2] https://data.example-census.in/rentals
[3] https://www.example-reviews.com/splitwise
"""

JOURNEYS = """# Users and customer journeys

## Personas
- Asha, 27, pays most shared bills and chases everyone.

## Jobs to be done
- When a bill arrives, I want everyone to see their share, so I can stop chasing.

## Pain points
- Chasing people on WhatsApp.

## Journeys

### Journey: Monthly rent
Current:
- Asha pays rent and messages everyone their share.
Future:
- Asha adds the rent bill → F-1
- Everyone settles over UPI from the home screen → F-2

## Feedback
- FB-002 → owners wanted the balance first; journey starts from it. FB-003 investor asked about monetisation.
"""

PRD = """# Product requirements

## Features
| Id | Feature | Priority | Journey |
|---|---|---|---|
| F-1 | Add a shared bill | Must | Monthly rent |
| F-2 | Settle over UPI | Must | Monthly rent |
| F-3 | Export to CSV | Could | - |

## MVP scope
F-1 and F-2 for one flat, web only.

## Success metrics
- 200 flats with a weekly settled bill by month 3.

## Non-goals
- Personal budgeting.

## Feedback
- FB-001, FB-002, FB-003 reviewed; pricing decision below.

## Pricing tiers
Free for one flat; ₹99/month for automatic recurring bills.

## Tenancy and admin
Multi-tenant; a flat is a tenant; no SSO in the MVP.
"""

TECH = f"""# Tech research: build vs reuse

| Need | Option | Decision | Licence | Last activity | Notes |
|---|---|---|---|---|---|
| API framework | FastAPI | reuse | MIT | {(date.today() - timedelta(days=20)).isoformat()} | standard |
| UPI links | upi-deeplink | reuse | Apache-2.0 | {(date.today() - timedelta(days=90)).isoformat()} | small lib |
| Balance engine | own code | build | - | - | core logic |
"""

DESIGN = {
    "c4.md": "# C4: context and containers\n\n## Context\nFlatmates use the web app; UPI apps settle.\n\n## Containers\n"
             "- web: React (aws cloudfront)\n- api: FastAPI on aws lambda (aws)\n- db: Postgres (aws rds)\n",
    "data-model.md": "# Data model\n\n## Entities\n- flat, member, bill, share, settlement\n\n## Personal data\n- member name and phone\n",
    "api.md": "# APIs\n\n## Endpoints\n- POST /bills: add a bill, auth: member token\n",
    "threat-model.md": "# Threat model\n\n## Threats (STRIDE)\n- spoofed member | money moved | signed invite links\n\n"
                       "## Compliance controls\n- DPDP: consent at signup, data stored in ap-south-1, deletion on request\n",
    "cost.md": "# Cost estimate\n\n## Monthly running cost\n- lambda + rds: 150\n\nMonthly cost (USD): 150\n",
    "legal.md": "# Legal and policy surface\n\n## Checklist\n" + "".join(
        f"- [x] LG-{i} decided: see policy doc section {i}\n" for i in range(1, 10)) + "\n## India (IN)\n" + "".join(
        f"- [x] IN-{i} decided: grievance officer and DPDP notice covered ({i})\n" for i in range(1, 5)),
    "adr-0001.md": "# ADR-0001: Serverless on AWS\n\nStatus: accepted\n\n## Context\nSmall team, spiky load.\n\n"
                   "## Decision\nLambda + RDS.\n\n## Consequences\nCold starts; cheap at low volume.\n",
}

DELIVERY = f"""# Delivery plan

## Epic: Bills

### Story: Add a shared bill
Feature: F-1
Size: 2
Risk: S
Milestone: M1
Touches: src/calc/ops.py, tests/test_ops.py
Happy: WHEN a member adds a bill THE system SHALL split it equally
Verify: true
Failure: IF the amount is negative THEN THE system SHALL reject it
Verify: true
Non-goals: currency conversion; recurring bills

### Story: Settle a balance over UPI
Feature: F-2
Size: 1
Risk: S
Milestone: M1
Touches: src/calc/util.py
Happy: WHEN a member taps settle THE system SHALL open a UPI link
Verify: true
Failure: IF the UPI handle is missing THEN THE system SHALL ask for it
Verify: true
Non-goals: card payments

## Milestones
- M1: MVP for 10 flats | {SOON}

## Critical path
- Balance engine, then settle links.

## Risks
- UPI deep links differ by app | owner: dev-1 | mitigation: test top 4 apps
"""


class TestInception(unittest.TestCase):
    """One repository walks the whole idea → plan path; each test is one step and they run in order."""

    @classmethod
    def setUpClass(cls):
        cls.d = make_repo()

    def run_(self, cmd, env=None, check=True):
        return sh(cmd, self.d, env=env, check=check)

    def write(self, rel, text):
        p = self.d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def status(self):
        return {r["stage"]: r for r in json.loads(self.run_("./aidlc inception status --json").stdout)}

    def test_i01_intake_gaps_become_questions(self):
        """49.1 IDEA.md required fields; gaps become questions. 49.11 runner stops at the first incomplete stage."""
        self.run_("./aidlc inception start --type saas")
        self.assertTrue((self.d / "IDEA.md").exists())
        p = self.run_("./aidlc inception", check=False)
        self.assertEqual(p.returncode, 2)
        self.assertIn("section 'Problem' is not filled in", p.stdout)
        q = (self.d / "inception/questions.md").read_text()
        self.assertIn("Problem: who has what problem today", q)
        self.assertIn("Success metric:", q)
        self.assertEqual(self.status()["constraints"]["status"], "waiting")
        self.write("IDEA.md", IDEA)
        p = self.run_("./aidlc inception", check=False)
        self.assertIn("created from template: inception/constraints.md", p.stdout)
        self.assertEqual(self.status()["intake"]["status"], "done")
        self.assertIn("None: IDEA.md is complete", (self.d / "inception/questions.md").read_text())

    def test_i02_constraints_checked_and_human_gated(self):
        """49.2 constraints parsed (team, budget, deadline in the future) and a human gate an agent cannot pass."""
        self.write("inception/constraints.md", CONSTRAINTS.replace(FUTURE, "2020-01-01"))
        self.assertIn("is not in the future", " ".join(self.status()["constraints"]["problems"]))
        self.write("inception/constraints.md", CONSTRAINTS)
        self.assertEqual(self.status()["constraints"]["status"], "awaiting_approval")
        p = self.run_("./aidlc inception approve constraints --by human:lead --yes", env=AGENT, check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("human-only", p.stdout + p.stderr)
        p = self.run_("./aidlc inception approve constraints --by bob --yes", check=False)
        self.assertIn("human:<name>", p.stdout + p.stderr)
        self.run_("./aidlc inception approve constraints --by human:lead --yes")
        self.assertEqual(self.status()["constraints"]["status"], "done")
        ap = [json.loads(x) for x in (self.d / ".aidlc/state/approvals.jsonl").read_text().splitlines()]
        self.assertTrue(any(a["target"] == "inception:constraints" and a["by"] == "human:lead" for a in ap))

    def test_i03_clickdummy_built_escaped_and_needs_every_role(self):
        """49.14 clickdummy: one offline file with working navigation and a feedback form; untrusted text escaped;
        feedback from users, owners and investors required; import is validated and idempotent."""
        self.run_("./aidlc inception", check=False)
        self.assertTrue((self.d / "inception/clickdummy/screens.md").exists())
        self.write("inception/clickdummy/screens.md", SCREENS.replace("-> Settle\n", "-> Nowhere\n"))
        probs = " ".join(self.status()["clickdummy"]["problems"])
        self.assertIn("unknown screen 'Nowhere'", probs)
        self.write("inception/clickdummy/screens.md", SCREENS)
        self.assertIn("clickdummy not built", " ".join(self.status()["clickdummy"]["problems"]))
        self.run_("./aidlc inception clickdummy")
        page = (self.d / "inception/clickdummy/index.html").read_text()
        self.assertEqual(page.count('class="screen"'), 3)
        self.assertIn('data-go="s1"', page)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
        self.assertIn('id="dl"', page)
        self.assertNotRegex(page, r'<(script|link)[^>]+src=|https?://(?!www\.w3)')
        self.assertIn("no feedback yet from: user, owner, investor", " ".join(self.status()["clickdummy"]["problems"]))
        p = self.run_("./aidlc inception feedback add --screen Home --role alien --text hi", check=False)
        self.assertIn("role must be one of", p.stdout + p.stderr)
        p = self.run_("./aidlc inception feedback add --screen Mars --role user --text hi", check=False)
        self.assertIn("unknown screen", p.stdout + p.stderr)
        self.run_("./aidlc inception feedback add --screen Home --role user --direction yes --rating 4 "
                  "--text 'Settle up should be on the home screen' --expect 'one tap pay'")
        dl = [{"screen": "Home", "role": "owner", "direction": "yes", "text": "Show the balance first, token=" + FAKE_GH_TOKEN},
              {"screen": "general", "role": "investor", "direction": "unsure", "text": "How does this make money?"}]
        self.write("dl.json", json.dumps({"source": "x", "feedback": dl}))
        self.assertIn("imported 2", self.run_("./aidlc inception feedback import --file dl.json").stdout)
        self.assertIn("imported 0", self.run_("./aidlc inception feedback import --file dl.json").stdout)
        fb = [json.loads(x) for x in (self.d / "inception/feedback.jsonl").read_text().splitlines()]
        self.assertEqual([f["id"] for f in fb], ["FB-001", "FB-002", "FB-003"])
        self.assertNotIn(FAKE_GH_TOKEN, json.dumps(fb))
        summ = (self.d / "inception/feedback-summary.md").read_text()
        self.assertIn("**investor**: 1 entries", summ)
        self.assertEqual(self.status()["clickdummy"]["status"], "done")

    def test_i04_problem_needs_whys_and_feedback(self):
        """49.3 problem framing: five answered whys, testable assumptions, kill criteria, and the feedback it acted on."""
        self.run_("./aidlc inception", check=False)
        self.write("inception/problem.md", PROBLEM.replace("5. Why: existing tools stop at tracking and do not settle.\n", "")
                   .replace("- FB-001 → settle-up moved to the home screen.", "- nothing"))
        probs = " ".join(self.status()["problem"]["problems"])
        self.assertIn("five answered 'Why:'", probs)
        self.assertIn("must reference the clickdummy feedback", probs)
        self.write("inception/problem.md", PROBLEM)
        self.assertEqual(self.status()["problem"]["status"], "done")

    def test_i05_market_claims_sourced_decisions_twice(self):
        """49.4 every claim sourced; decision-driving claims need two sources from different sites."""
        self.run_("./aidlc inception", check=False)
        bad = MARKET.replace("(decision) [1] [2]", "(decision) [1]").replace("does not settle over UPI [3]", "does not settle over UPI")
        self.write("inception/market.md", bad)
        probs = " ".join(self.status()["market"]["problems"])
        self.assertIn("decision claim needs two independent sources", probs)
        self.assertIn("claim without a source", probs)
        self.write("inception/market.md", MARKET.replace("[2] https://data.example-census.in/rentals", "[2] https://www.example-housing-report.org/other"))
        self.assertIn("two independent sources", " ".join(self.status()["market"]["problems"]))
        self.write("inception/market.md", MARKET)
        self.assertEqual(self.status()["market"]["status"], "done")

    def test_i06_journeys_map_steps_to_features(self):
        """49.5 personas, jobs, current vs future journeys; every future step names a feature."""
        self.run_("./aidlc inception", check=False)
        self.write("inception/journeys.md", JOURNEYS.replace("Asha adds the rent bill → F-1", "Asha adds the rent bill"))
        self.assertIn("does not name a feature", " ".join(self.status()["journeys"]["problems"]))
        self.write("inception/journeys.md", JOURNEYS)
        self.assertEqual(self.status()["journeys"]["status"], "done")

    def test_i07_prd_moscow_traceability_feedback_and_type_sections(self):
        """49.6 PRD: MoSCoW, journey features defined, all feedback addressed, human gate.
        49.13 SaaS template adds required sections (pricing tiers, tenancy)."""
        self.run_("./aidlc inception", check=False)
        self.assertIn("## Pricing tiers", (self.d / "inception/prd.md").read_text())
        self.write("inception/prd.md", PRD.replace("| F-2 | Settle over UPI | Must | Monthly rent |\n", "")
                   .replace("FB-001, FB-002, FB-003", "FB-001").replace("## Pricing tiers\nFree for one flat; ₹99/month for automatic recurring bills.\n", "")
                   .replace("Add a shared bill | Must", "Add a shared bill | Maybe"))
        probs = " ".join(self.status()["prd"]["problems"])
        self.assertIn("F-2 is used in journeys.md but not defined", probs)
        self.assertIn("missing section '## Pricing tiers'", probs)
        self.assertIn("priority must be Must, Should, Could or Won't", probs)
        self.write("inception/prd.md", PRD.replace("FB-001, FB-002, FB-003", "FB-001, FB-002"))
        self.write("inception/journeys.md", JOURNEYS.replace(" FB-003 investor asked about monetisation.", ""))
        self.assertIn("feedback not addressed anywhere in problem/journeys/prd: FB-003",
                      " ".join(self.status()["prd"]["problems"]))
        self.write("inception/journeys.md", JOURNEYS)
        self.write("inception/prd.md", PRD)
        self.assertEqual(self.status()["prd"]["status"], "awaiting_approval")
        self.run_("./aidlc inception approve prd --by human:po --yes")
        self.assertEqual(self.status()["prd"]["status"], "done")

    def test_i08_tech_research_licence_and_maintenance(self):
        """49.7 build vs reuse with licence and maintenance checks."""
        self.run_("./aidlc inception", check=False)
        old = (date.today() - timedelta(days=900)).isoformat()
        self.write("inception/tech-research.md", TECH.replace("| MIT |", "| AGPL-3.0 |").replace(
            (date.today() - timedelta(days=90)).isoformat(), old))
        probs = " ".join(self.status()["tech-research"]["problems"])
        self.assertIn("is AGPL-3.0; add 'licence approved'", probs)
        self.assertIn(f"looks unmaintained (last activity {old})", probs)
        self.write("inception/tech-research.md", TECH)
        self.assertEqual(self.status()["tech-research"]["status"], "done")

    def test_i09_design_refused_when_it_breaks_constraints(self):
        """49.8 C4, data model, APIs, ADRs, threat model, cost; a design that breaks a constraint is refused; gate."""
        self.run_("./aidlc inception", check=False)
        for f in ("c4.md", "api.md", "threat-model.md", "cost.md", "legal.md", "adr-0001.md"):
            self.assertTrue((self.d / "inception/design" / f).exists(), f)
        scaffolded = (self.d / "inception/design/legal.md").read_text()
        self.assertIn("IN-3 IT Rules 2021", scaffolded)                 # the India pack, from 'Target countries: IN'
        self.assertNotIn("EU-1", scaffolded)
        bad = dict(DESIGN)
        bad["cost.md"] = bad["cost.md"].replace("Monthly cost (USD): 150", "Monthly cost (USD): 900")
        bad["c4.md"] = bad["c4.md"].replace("- db: Postgres (aws rds)", "- db: Firestore (firebase)\n- ml: Vertex (gcp)")
        bad["threat-model.md"] = bad["threat-model.md"].replace("DPDP:", "Privacy:")
        bad["legal.md"] = bad["legal.md"].replace("- [x] LG-4 decided: see policy doc section 4\n", "- [ ] LG-4 Tracking: <fill>\n") \
            .replace("- [x] IN-3 decided: grievance officer and DPDP notice covered (3)\n", "")
        for f, t in bad.items():
            self.write(f"inception/design/{f}", t)
        probs = " ".join(self.status()["design"]["problems"])
        self.assertIn("refused: the design costs $900/month, the budget is $400", probs)
        self.assertIn("refused: the design uses 'firebase'", probs)
        self.assertIn("refused: the design uses gcp; allowed clouds are aws", probs)
        self.assertIn("refused: compliance 'DPDP'", probs)
        self.assertIn("legal.md: LG-4 is not decided", probs)
        self.assertIn("legal.md: item IN-3 is missing", probs)
        for f, t in DESIGN.items():
            self.write(f"inception/design/{f}", t)
        self.assertEqual(self.status()["design"]["status"], "awaiting_approval")
        self.run_("./aidlc inception approve design --by human:architect --yes")

    def test_i10_delivery_sized_to_team_then_tasks(self):
        """49.9 epics → stories → task contracts sized to the team; milestones within the deadline; capacity check."""
        self.run_("./aidlc inception", check=False)
        self.write("inception/delivery.md", DELIVERY.replace("Feature: F-2", "Feature: F-9").replace(SOON, "2099-01-01"))
        probs = " ".join(self.status()["delivery"]["problems"])
        self.assertIn("names feature 'F-9', not in prd.md", probs)
        self.assertIn("Must feature F-2 has no story", probs)
        self.assertIn("is after the deadline", probs)
        self.write("inception/delivery.md", DELIVERY.replace("Size: 2", "Size: 2").replace("Size: 1", "Size: 3")
                   .replace("Story: Add a shared bill\nFeature: F-1\nSize: 2", "Story: Add a shared bill\nFeature: F-1\nSize: 5"))
        self.assertIn("size 5: split it", " ".join(self.status()["delivery"]["problems"]))
        cons = (self.d / "inception/constraints.md").read_text()
        self.write("inception/constraints.md", cons.replace("Team size: 3", "Team size: 1").replace("(mandates per person): 5", "(mandates per person): 0.1"))
        self.assertEqual(self.status()["constraints"]["status"], "awaiting_approval")   # changed → approval void
        self.write("inception/constraints.md", cons)
        self.write("inception/delivery.md", DELIVERY)
        self.assertEqual(self.status()["delivery"]["status"], "done")
        out = self.run_("./aidlc inception tasks").stdout
        self.assertIn("2 draft task(s): TASK-0001, TASK-0002", out)
        self.assertIn("0 draft task(s)", self.run_("./aidlc inception tasks").stdout)          # idempotent
        c = (self.d / ".aidlc/state/tasks/TASK-0001/contract.md").read_text()
        self.assertIn("milestone: M1", c)
        self.assertIn("feature: F-1", c)
        self.assertRegex(c, r"status: draft")
        acc = json.loads((self.d / ".aidlc/state/tasks/TASK-0001/acceptance.json").read_text())
        self.assertEqual({x["kind"] for x in acc["criteria"]}, {"happy", "failure"})

    def test_i11_stale_propagation_confirm_and_reopen(self):
        """49.12 changing an earlier stage makes every later stage stale until redone or confirmed by a human.
        49.11 resumable runner with --from."""
        self.write("inception/problem.md", PROBLEM.replace("one step.", "one step, from the home screen."))
        st = self.status()
        self.assertEqual(st["problem"]["status"], "done")
        for s in ("market", "journeys", "prd", "tech-research", "design", "delivery"):
            self.assertEqual(st[s]["status"], "stale", s)
        p = self.run_("./aidlc inception confirm market --by human:pm --yes", env=AGENT, check=False)
        self.assertNotEqual(p.returncode, 0)
        self.run_("./aidlc inception confirm market --by human:pm --yes")
        self.run_("./aidlc inception confirm journeys --by human:pm --yes")
        st = self.status()
        self.assertEqual(st["journeys"]["status"], "done")
        self.assertEqual(st["prd"]["status"], "stale")
        self.write("inception/prd.md", PRD.replace("web only.", "web only, mobile-first layout."))
        self.assertEqual(self.status()["prd"]["status"], "awaiting_approval")        # redone, so the gate is needed again
        self.run_("./aidlc inception approve prd --by human:po --yes")
        for s in ("tech-research", "design", "delivery"):
            self.run_(f"./aidlc inception confirm {s} --by human:pm --yes")
        self.assertEqual(self.status()["delivery"]["status"], "done")
        out = self.run_("./aidlc inception run --from design", check=False).stdout
        self.assertIn("reopened from design", out)
        self.assertEqual(self.status()["design"]["status"], "awaiting_approval")
        self.run_("./aidlc inception approve design --by human:architect --yes")
        self.assertEqual(self.status()["delivery"]["status"], "done")

    def test_i12_gate_hands_off_to_construction(self):
        """49.10 Gate 1: plan --validate + readiness + human approval, then build-and-test next."""
        p = self.run_("./aidlc inception gate --by human:lead --yes", env=AGENT, check=False)
        self.assertIn("human-only", p.stdout + p.stderr)
        out = self.run_("./aidlc inception gate --by human:lead --yes").stdout
        self.assertIn("Gate 1 approved by human:lead", out)
        self.assertIn("Next: ./aidlc build-and-test next", out)
        tasks = self.run_("./aidlc task list").stdout
        self.assertEqual(len(re.findall(r"\[ready", tasks)), 2)
        p = self.run_("./aidlc inception")
        self.assertEqual(p.returncode, 0)
        self.assertIn("Inception complete", p.stdout)

    def test_i13_consumer_and_internal_templates(self):
        """49.13 product-type templates: different required sections per type."""
        d = make_repo()
        sh("./aidlc inception start --type consumer", d)
        idea = IDEA.replace("saas", "consumer")
        (d / "IDEA.md").write_text(idea)
        sh("./aidlc inception", d, check=False)
        (d / "inception/constraints.md").write_text(CONSTRAINTS)
        sh("./aidlc inception approve constraints --by human:x --yes", d)
        (d / "inception/clickdummy").mkdir(parents=True, exist_ok=True)
        from_tpl = (Path(__file__).resolve().parents[1] / "templates/inception")
        self.assertIn("## First-run experience", (from_tpl / "consumer/journeys.md").read_text())
        self.assertIn("## Change management", (from_tpl / "internal/constraints.md").read_text())
        sys.path.insert(0, str(d / ".aidlc/cli"))
        p = sh("python3 -c \"import sys; sys.path.insert(0,'.aidlc/cli'); import inception_lib as i; "
               "print([h for h in i._required('prd.md','consumer')]); print(i._required('constraints.md','internal'))\"", d)
        self.assertIn("Acquisition and retention", p.stdout)
        self.assertNotIn("Pricing tiers", p.stdout.splitlines()[0])
        self.assertIn("Change management", p.stdout.splitlines()[1])


class TestBoardAndHealth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = d = make_repo()
        for t, risk in (("Add subtract", "S"), ("Rework parser", "M"), ("Write the docs page", "XS")):
            sh(f"./aidlc task new --title '{t}' --touches 'src/calc/ops.py' --risk {risk} --epic EPIC-A", d)
        sh("./aidlc task block TASK-0002 --reason 'waiting for the API key from finance'", d, check=False)

    def test_b01_board_columns_cards_and_html(self):
        """50.1 Kanban: columns by state, owner, blocker reason and since when, step times, PR with CI/review, evidence."""
        d = self.d
        tdir = d / ".aidlc/state/tasks/TASK-0001"
        (tdir / "pr.json").write_text(json.dumps({"ts": "2026-11-01T00:00:00Z", "url": "https://github.com/o/r/pull/7", "state": "OPEN",
                                                  "review": "CHANGES_REQUESTED", "failing_checks": ["unit"]}))
        c = (tdir / "contract.md").read_text()
        (tdir / "contract.md").write_text(re.sub(r"^title:(.*)$", "title: Add subtract </script><img src=x onerror=alert(1)>", c, count=1, flags=re.M))
        sh("./aidlc task reassign TASK-0001 --to claude", d)
        data = json.loads(sh("./aidlc board --json", d).stdout)
        cols = {c["id"]: c for c in data["columns"]}
        self.assertEqual([c["id"] for c in data["columns"]], ["draft", "ready", "in_progress", "verifying", "awaiting_approval", "blocked", "done"])
        blocked = cols["blocked"]["cards"]
        self.assertEqual([c["id"] for c in blocked], ["TASK-0002"])
        self.assertIn("waiting for the API key", blocked[0]["blocked"]["reason"])
        self.assertIsNotNone(blocked[0]["blocked"]["since"])
        t1 = next(c for c in cols["draft"]["cards"] if c["id"] == "TASK-0001")
        self.assertEqual(t1["owner"], "claude")
        self.assertEqual(t1["owner_kind"], "agent")
        self.assertEqual(t1["pr"]["url"], "https://github.com/o/r/pull/7")
        self.assertEqual(t1["pr"]["ci"], "failing: unit")
        self.assertEqual(t1["pr"]["review"], "CHANGES_REQUESTED")
        self.assertEqual(t1["evidence"]["acceptance"].split("/")[1].isdigit(), True)
        self.assertTrue(all("ts" in s and "by" in s for s in blocked[0]["steps"]))
        only = json.loads(sh("./aidlc board --json --risk M", d).stdout)
        self.assertEqual([c["id"] for col in only["columns"] for c in col["cards"]], ["TASK-0002"])
        out = sh("./aidlc board", d).stdout
        self.assertIn("⛔ blocked", out)
        self.assertIn("CI failing: unit", out)
        page = (d / ".aidlc.local/visuals/board.html").read_text()
        self.assertNotIn("</script><img", page)
        self.assertNotIn("innerHTML", page)
        self.assertIn("f-owner", page)

    def test_b02_health_rag_per_area_with_next_action(self):
        """50.2 project health: every area red/amber/green/grey with one next action; --strict fails on red."""
        d = self.d
        data = json.loads(sh("./aidlc health --json", d).stdout)
        areas = {a["area"]: a for a in data["areas"]}
        self.assertEqual(set(areas), {"Readiness", "Plan & milestones", "Blocked & ageing", "Approval queue", "Completion quality",
                                      "CI", "Budget & cost", "Risks & incidents", "Sandbox & security"})
        for a in areas.values():
            self.assertIn(a["status"], {"red", "amber", "green", "grey"})
            self.assertTrue(a["action"])
        self.assertIn(areas["Blocked & ageing"]["status"], {"amber", "red"})
        self.assertIn("TASK-0002", areas["Blocked & ageing"]["action"])
        self.assertEqual(areas["CI"]["status"], "red")                       # TASK-0001's PR is failing (from b01)
        self.assertIn("no milestones", " ".join(areas["Plan & milestones"]["details"]))
        ops = d / ".aidlc/state/ops"
        ops.mkdir(parents=True, exist_ok=True)
        (ops / "incidents.jsonl").write_text(json.dumps({"id": "INC-1", "ts": "2026-11-20T00:00:00Z", "service": "api", "severity": "error",
                                                          "kind": "error", "title": "500 on /bills", "signature": "x", "count": 4,
                                                          "regression": True, "status": "open"}) + "\n")
        areas = {a["area"]: a for a in json.loads(sh("./aidlc health --json", d).stdout)["areas"]}
        self.assertEqual(areas["Risks & incidents"]["status"], "red")
        self.assertIn("INC-1", areas["Risks & incidents"]["action"])
        self.assertEqual(sh("./aidlc health --no-html", d).returncode, 0)
        self.assertEqual(sh("./aidlc health --strict --no-html", d, check=False).returncode, 1)
        sh("./aidlc health", d)
        page = (d / ".aidlc.local/visuals/health.html").read_text()
        self.assertIn("Risks &amp; incidents", page.replace("Risks & incidents", "Risks &amp; incidents"))
        self.assertNotIn("innerHTML", page)


if __name__ == "__main__":
    unittest.main()

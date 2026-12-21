"""Tests for scripts/sync_backlog.py. Run: python3 -m unittest discover -s scripts/tests -v"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import sync_backlog as sb  # noqa: E402

TASK = """---
id: BL-042
title: Do the thing
type: feature
size: M
risk: S
status: open
labels: [enhancement, help wanted]
needs: none
---

# BL-042: Do the thing

## Why
Because it matters.

## Scope
- **In:** this

## Acceptance criteria
- When X, it shall Y.
"""

REPO = "owner/repo"


def task(**overrides) -> sb.Task:
    t = sb.parse_task(TASK, "backlog/BL-042-do-the-thing.md")
    for key, value in overrides.items():
        setattr(t, key, value)
    return t


def issue_for(t: sb.Task, number: int = 7, state: str = "open", labels=None) -> dict:
    return {"number": number, "title": t.issue_title, "body": sb.issue_body(t, REPO), "state": state,
            "labels": [{"name": n} for n in (labels if labels is not None else t.issue_labels())]}


class ParseTask(unittest.TestCase):
    def test_reads_front_matter_and_sections(self):
        t = task()
        self.assertEqual((t.id, t.title, t.size, t.risk, t.status), ("BL-042", "Do the thing", "M", "S", "open"))
        self.assertEqual(t.labels, ["enhancement", "help wanted"])
        self.assertEqual(t.sections["Why"], "Because it matters.")
        self.assertIn("it shall Y", t.sections["Acceptance criteria"])

    def test_issue_labels_add_backlog_size_and_risk(self):
        self.assertEqual(task().issue_labels(), ["backlog", "enhancement", "help wanted", "size: M", "risk: S"])

    def test_rejects_missing_front_matter_and_bad_id(self):
        with self.assertRaises(ValueError):
            sb.parse_task("# no front matter\n", "x.md")
        with self.assertRaises(ValueError):
            sb.parse_task(TASK.replace("id: BL-042", "id: 42"), "x.md")

    def test_every_real_task_parses_and_uses_listed_labels(self):
        tasks = sb.load_tasks(ROOT)
        self.assertGreaterEqual(len(tasks), 18)
        listed = {lab["name"] for lab in sb.parse_labels((ROOT / ".github/labels.yml").read_text())}
        for t in tasks:
            missing = set(t.issue_labels()) - listed
            self.assertFalse(missing, f"{t.id} uses labels not in .github/labels.yml: {missing}")


class PlanIssue(unittest.TestCase):
    def test_creates_missing_issue(self):
        actions = sb.plan_issue(task(), None, REPO)
        self.assertEqual([a[0] for a in actions], ["create"])
        self.assertEqual(actions[0][1]["title"], "BL-042: Do the thing")
        self.assertIn("<!-- backlog-sync:BL-042 -->", actions[0][1]["body"])

    def test_done_task_without_issue_is_created_then_closed(self):
        self.assertEqual([a[0] for a in sb.plan_issue(task(status="done"), None, REPO)], ["create", "close"])

    def test_in_step_issue_needs_nothing(self):
        t = task()
        self.assertEqual(sb.plan_issue(t, issue_for(t), REPO), [])

    def test_done_closes_open_issue(self):
        t = task(status="done")
        self.assertEqual([a[0] for a in sb.plan_issue(t, issue_for(t), REPO)], ["close"])

    def test_never_reopens_closed_issue(self):
        t = task()
        actions = sb.plan_issue(t, issue_for(t, state="closed"), REPO)
        self.assertEqual([a[0] for a in actions], ["note"])

    def test_keeps_human_labels_and_swaps_old_size(self):
        t = task()
        old = issue_for(t, labels=["backlog", "enhancement", "help wanted", "size: L", "risk: S", "claimed-by-me"])
        (kind, patch), = sb.plan_issue(t, old, REPO)
        self.assertEqual(kind, "update")
        self.assertIn("claimed-by-me", patch["labels"])
        self.assertIn("size: M", patch["labels"])
        self.assertNotIn("size: L", patch["labels"])

    def test_title_change_updates_issue(self):
        t = task()
        old = issue_for(t)
        t.title = "Do the better thing"
        (kind, patch), = sb.plan_issue(t, old, REPO)
        self.assertEqual(set(patch), {"title"})


class FindIssue(unittest.TestCase):
    def test_marker_wins_over_title(self):
        t = task()
        issues = [{"number": 3, "title": "BL-042: someone else's", "body": ""},
                  {"number": 9, "title": "renamed", "body": sb.MARKER.format(id="BL-042")}]
        self.assertEqual(sb.find_issue("BL-042", issues)["number"], 9)

    def test_falls_back_to_oldest_title_match(self):
        issues = [{"number": 5, "title": "BL-042: Do the thing", "body": None},
                  {"number": 2, "title": "BL-042 claimed", "body": ""},
                  {"number": 1, "title": "BL-0421 other", "body": ""}]
        self.assertEqual(sb.find_issue("BL-042", issues)["number"], 2)
        self.assertIsNone(sb.find_issue("BL-043", issues))


class Labels(unittest.TestCase):
    def test_parses_real_file(self):
        labels = sb.parse_labels((ROOT / ".github/labels.yml").read_text())
        names = [lab["name"] for lab in labels]
        self.assertIn("size: M", names)
        self.assertEqual(len(names), len(set(names)))

    def test_rejects_bad_color(self):
        with self.assertRaises(ValueError):
            sb.parse_labels("- name: x\n  color: red\n")

    def test_plan_creates_and_updates_only_what_differs(self):
        wanted = sb.parse_labels('- name: bug\n  color: D73A4A\n  description: Broken\n'
                                 '- name: "size: S"\n  color: c2e0c6\n  description: Small\n'
                                 '- name: task\n  color: bfd4f2\n  description: Planned\n')
        existing = [{"name": "Bug", "color": "d73a4a", "description": "Old"},
                    {"name": "task", "color": "bfd4f2", "description": "Planned"}]
        plan = sb.plan_labels(wanted, existing)
        self.assertEqual([(k, lab["name"]) for k, lab in plan], [("update", "bug"), ("create", "size: S")])
        self.assertEqual(plan[0][1]["current_name"], "Bug")


if __name__ == "__main__":
    unittest.main()

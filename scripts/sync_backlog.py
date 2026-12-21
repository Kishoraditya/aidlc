#!/usr/bin/env python3
"""sync_backlog.py: keep GitHub labels and one issue per backlog task in step with the repository.

Why: the backlog lives in `backlog/BL-*.md`, where tasks are planned and reviewed in pull requests. The project board
on GitHub shows issues and pull requests, not files. This script gives every task file one issue, so planned work
appears on the board next to bug reports and pull requests, and closes the issue when the file says `status: done`.
The file stays the source of truth: never edit a synced issue's body by hand, edit the task file instead.

What it does:
  labels   creates or updates every label in `.github/labels.yml`. It never deletes a label.
  issues   for each task file: creates the issue `BL-0xx: <title>` if none exists (open or closed), keeps its title,
           body and backlog labels in step, and closes it as completed when `status: done`. It never reopens an
           issue and never removes a label a person added; it only swaps old `size:` and `risk:` labels.

Limits: the YAML in `.github/labels.yml` and in task front matter is a small fixed subset (see the parsers below),
because `scripts/` is stdlib only. It does not touch the project board itself: GitHub's built-in project workflows
add the issues to the board (docs/maintainers/project-board.md).

Usage (the workflow .github/workflows/backlog-sync.yml runs it on main):
  GITHUB_TOKEN=... python3 scripts/sync_backlog.py labels [--dry-run]
  GITHUB_TOKEN=... python3 scripts/sync_backlog.py issues [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REPO = "Kishoraditya/aidlc"
API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
MARKER = "<!-- backlog-sync:{id} -->"
TITLE_RE = re.compile(r"^(BL-\d{3})\b")
MANAGED_PREFIXES = ("size: ", "risk: ")


# --------------------------------------------------------------------------- parsing

@dataclass
class Task:
    """One backlog task file, read from its front matter and body."""

    id: str
    title: str
    type: str
    size: str
    risk: str
    status: str
    labels: list[str]
    needs: str
    path: str
    sections: dict[str, str] = field(default_factory=dict)

    @property
    def issue_title(self) -> str:
        return f"{self.id}: {self.title}"

    @property
    def done(self) -> bool:
        return self.status == "done"

    def issue_labels(self) -> list[str]:
        """Labels the issue should carry: the file's own, plus `backlog`, its size and its risk."""
        wanted = ["backlog", *self.labels]
        if self.size:
            wanted.append(f"size: {self.size}")
        if self.risk:
            wanted.append(f"risk: {self.risk}")
        seen: list[str] = []
        for name in wanted:
            if name not in seen:
                seen.append(name)
        return seen


def _scalar(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _list(value: str) -> list[str]:
    value = value.strip()
    if not (value.startswith("[") and value.endswith("]")):
        return [_scalar(value)] if value else []
    return [_scalar(part) for part in value[1:-1].split(",") if part.strip()]


def parse_task(text: str, path: str) -> Task:
    """Parse a task file: `key: value` front matter between `---` lines, then `## Heading` sections."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"{path}: no front matter")
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError(f"{path}: front matter is not closed") from exc
    meta: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise ValueError(f"{path}: cannot read front matter line {line!r}")
        meta[key.strip()] = value.strip()
    for required in ("id", "title", "status"):
        if not meta.get(required):
            raise ValueError(f"{path}: missing `{required}`")
    task_id = _scalar(meta["id"])
    if not re.fullmatch(r"BL-\d{3}", task_id):
        raise ValueError(f"{path}: id {task_id!r} is not BL-000 style")
    sections: dict[str, str] = {}
    current = None
    for line in lines[end + 1:]:
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = ""
        elif current is not None:
            sections[current] += line + "\n"
    return Task(
        id=task_id,
        title=_scalar(meta["title"]),
        type=_scalar(meta.get("type", "")),
        size=_scalar(meta.get("size", "")),
        risk=_scalar(meta.get("risk", "")),
        status=_scalar(meta["status"]),
        labels=_list(meta.get("labels", "")),
        needs=_scalar(meta.get("needs", "")),
        path=path,
        sections={k: v.strip() for k, v in sections.items()},
    )


def load_tasks(root: Path = ROOT) -> list[Task]:
    tasks = []
    for file in sorted((root / "backlog").glob("BL-*.md")):
        tasks.append(parse_task(file.read_text(encoding="utf-8"), file.relative_to(root).as_posix()))
    ids = [t.id for t in tasks]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        raise ValueError(f"duplicate task ids: {', '.join(dupes)}")
    return tasks


def parse_labels(text: str) -> list[dict[str, str]]:
    """Parse `.github/labels.yml`: a list of `- name:` items with `color:` and `description:` keys."""
    labels: list[dict[str, str]] = []
    for raw in text.splitlines():
        line = raw.split(" #", 1)[0].rstrip() if not raw.lstrip().startswith("#") else ""
        if not line.strip():
            continue
        stripped = line.strip()
        if stripped.startswith("- "):
            labels.append({})
            stripped = stripped[2:]
        elif not labels:
            raise ValueError(f"labels.yml: expected '- name:' before {raw!r}")
        key, sep, value = stripped.partition(":")
        if not sep:
            raise ValueError(f"labels.yml: cannot read {raw!r}")
        labels[-1][key.strip()] = _scalar(value)
    for item in labels:
        if not item.get("name") or not re.fullmatch(r"[0-9a-fA-F]{6}", item.get("color", "")):
            raise ValueError(f"labels.yml: each label needs a name and a 6-digit hex color: {item}")
        item["color"] = item["color"].lower()
        item.setdefault("description", "")
    return labels


# --------------------------------------------------------------------------- planning

def issue_body(task: Task, repo: str, branch: str = "main") -> str:
    """The synced issue body. It links back to the file, which holds the full task."""
    link = f"https://github.com/{repo}/blob/{branch}/{task.path}"
    rows = [("Type", task.type), ("Size", task.size), ("Risk", task.risk), ("Status", task.status),
            ("You need", task.needs)]
    table = "\n".join(f"| {k} | {v} |" for k, v in rows if v)
    parts = [
        MARKER.format(id=task.id),
        f"**Task file:** [{task.path}]({link}). It holds the scope, likely files and how to show it's done.",
        "",
        "| Field | Value |",
        "|---|---|",
        table,
    ]
    for heading in ("Why", "Acceptance criteria"):
        if task.sections.get(heading):
            parts += ["", f"### {heading}", task.sections[heading]]
    parts += [
        "",
        "---",
        "To take this task, comment here first. Pull requests name the task id; set `status: done` in the task "
        "file in the same pull request, and this issue closes when it merges.",
        "",
        "_This issue is kept in step with the task file by `scripts/sync_backlog.py`. Edit the file, not this "
        "body; comments and extra labels are kept._",
    ]
    return "\n".join(parts).strip() + "\n"


def find_issue(task_id: str, issues: list[dict]) -> dict | None:
    """The issue for a task: one carrying its marker first, else the oldest titled with its id."""
    marker = MARKER.format(id=task_id)
    by_marker = [i for i in issues if marker in (i.get("body") or "")]
    if by_marker:
        return min(by_marker, key=lambda i: i["number"])
    by_title = [i for i in issues if (m := TITLE_RE.match(i.get("title") or "")) and m.group(1) == task_id]
    return min(by_title, key=lambda i: i["number"]) if by_title else None


def plan_issue(task: Task, issue: dict | None, repo: str) -> list[tuple[str, dict]]:
    """Actions for one task: ("create", payload), ("update", payload), ("close", {}), ("note", {"text": ...})."""
    body = issue_body(task, repo)
    wanted = task.issue_labels()
    if issue is None:
        actions: list[tuple[str, dict]] = [("create", {"title": task.issue_title, "body": body, "labels": wanted})]
        if task.done:
            actions.append(("close", {}))
        return actions
    actions = []
    current = [lab["name"] if isinstance(lab, dict) else lab for lab in issue.get("labels", [])]
    kept = [n for n in current if not (n.startswith(MANAGED_PREFIXES) and n not in wanted)]
    labels = kept + [n for n in wanted if n not in kept]
    patch: dict = {}
    if issue.get("title") != task.issue_title:
        patch["title"] = task.issue_title
    if (issue.get("body") or "").replace("\r\n", "\n").strip() != body.strip():
        patch["body"] = body
    if sorted(labels) != sorted(current):
        patch["labels"] = labels
    if patch:
        actions.append(("update", patch))
    if task.done and issue.get("state") == "open":
        actions.append(("close", {}))
    elif not task.done and issue.get("state") == "closed":
        actions.append(("note", {"text": f"{task.id} is `{task.status}` in its file but issue "
                                         f"#{issue['number']} is closed; left closed (reopen it by hand if needed)"}))
    return actions


def plan_labels(wanted: list[dict[str, str]], existing: list[dict]) -> list[tuple[str, dict]]:
    by_name = {lab["name"].lower(): lab for lab in existing}
    actions = []
    for lab in wanted:
        have = by_name.get(lab["name"].lower())
        if have is None:
            actions.append(("create", lab))
        elif (have.get("color", "").lower(), have.get("description") or "") != (lab["color"], lab["description"]):
            actions.append(("update", {**lab, "current_name": have["name"]}))
    return actions


# --------------------------------------------------------------------------- GitHub

class GitHub:
    """A minimal REST client (stdlib only)."""

    def __init__(self, repo: str, token: str):
        self.repo = repo
        self.token = token

    def call(self, method: str, path: str, payload: dict | None = None):
        url = path if path.startswith("http") else f"{API}/repos/{self.repo}{path}"
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        req.add_header("User-Agent", "aidlc-backlog-sync")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:300]
            raise SystemExit(f"GitHub {method} {path} failed: HTTP {exc.code} {detail}") from exc
        return json.loads(raw) if raw else None

    def paged(self, path: str) -> list[dict]:
        out: list[dict] = []
        sep = "&" if "?" in path else "?"
        for page in range(1, 51):
            batch = self.call("GET", f"{path}{sep}per_page=100&page={page}")
            out.extend(batch)
            if len(batch) < 100:
                break
        return out


def run_labels(gh: GitHub, dry_run: bool) -> int:
    wanted = parse_labels((ROOT / ".github" / "labels.yml").read_text(encoding="utf-8"))
    actions = plan_labels(wanted, gh.paged("/labels"))
    for kind, lab in actions:
        print(f"{'would ' if dry_run else ''}{kind} label {lab['name']!r}")
        if dry_run:
            continue
        payload = {"name": lab["name"], "color": lab["color"], "description": lab["description"]}
        if kind == "create":
            gh.call("POST", "/labels", payload)
        else:
            from urllib.parse import quote
            gh.call("PATCH", f"/labels/{quote(lab['current_name'], safe='')}", {**payload, "new_name": lab["name"]})
    print(f"labels: {len(wanted)} listed, {len(actions)} to change")
    return 0


def run_issues(gh: GitHub, dry_run: bool) -> int:
    tasks = load_tasks()
    issues = [i for i in gh.paged("/issues?state=all") if "pull_request" not in i]
    changes = 0
    for task in tasks:
        issue = find_issue(task.id, issues)
        for kind, payload in plan_issue(task, issue, gh.repo):
            if kind == "note":
                print(f"note: {payload['text']}")
                continue
            changes += 1
            ref = f"#{issue['number']}" if issue else "(new)"
            print(f"{'would ' if dry_run else ''}{kind} {ref} {task.issue_title}"
                  + (f" [{', '.join(sorted(payload))}]" if kind == "update" else ""))
            if dry_run:
                continue
            if kind == "create":
                issue = gh.call("POST", "/issues", payload)
                issues.append(issue)
            elif kind == "update":
                issue = gh.call("PATCH", f"/issues/{issue['number']}", payload)
            elif kind == "close":
                gh.call("PATCH", f"/issues/{issue['number']}", {"state": "closed", "state_reason": "completed"})
    print(f"issues: {len(tasks)} tasks, {changes} changes{' planned' if dry_run else ''}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("what", choices=["labels", "issues"])
    parser.add_argument("--dry-run", action="store_true", help="print what would change; write nothing")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", DEFAULT_REPO))
    args = parser.parse_args(argv)
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token and not args.dry_run:
        print("GITHUB_TOKEN is not set (use --dry-run to only print the plan)", file=sys.stderr)
        return 2
    gh = GitHub(args.repo, token)
    return run_labels(gh, args.dry_run) if args.what == "labels" else run_issues(gh, args.dry_run)


if __name__ == "__main__":
    sys.exit(main())

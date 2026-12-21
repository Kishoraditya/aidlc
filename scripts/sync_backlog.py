#!/usr/bin/env python3
"""sync_backlog.py: keep the backlog task files, their GitHub issues and the labels in step, both ways.

Why: the backlog lives in `backlog/BL-*.md`, where tasks are planned and reviewed in pull requests. The project board
on GitHub shows issues and pull requests, not files. This script gives every task file one issue, so planned work
appears on the board next to bug reports and pull requests, and closes the issue when the file says `status: done`.
The file stays the source of truth: never edit a synced issue's body by hand, edit the task file instead.

What it does:
  labels   creates or updates every label in `.github/labels.yml`. It never deletes a label.
  issues   files -> issues. For each task file: creates the issue `BL-0xx: <title>` if none exists (open or closed),
           keeps its title, body and backlog labels in step, and closes it as completed when `status: done`. It
           never reopens an issue and never removes a label a person added; it only swaps old `size:` and `risk:`.
  files    issues -> files, written to the working tree only (the workflow puts them in a pull request for a person
           to merge). It sets `status:` from the board: an assignee means `claimed`, none means `open`, closed as
           completed means `done`, reopened means `open` again. A "Planned task" issue labelled `accepted` becomes a
           new task file with the next free id, in the same format, and that issue becomes the task's issue
           (`issue:` in the front matter). It also rebuilds the task table in `backlog/README.md`.

Limits: the YAML in `.github/labels.yml` and in task front matter is a small fixed subset (see the parsers below),
because `scripts/` is stdlib only. It does not touch the project board itself: GitHub's built-in project workflows
add the issues to the board (docs/maintainers/project-board.md).

Usage (the workflow .github/workflows/backlog-sync.yml runs it on main):
  GITHUB_TOKEN=... python3 scripts/sync_backlog.py labels [--dry-run]
  GITHUB_TOKEN=... python3 scripts/sync_backlog.py issues [--dry-run]
  python3 scripts/sync_backlog.py files [--dry-run]       (workflow: .github/workflows/backlog-from-board.yml)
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
    issue: int | None = None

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
        issue=int(_scalar(meta["issue"])) if _scalar(meta.get("issue", "")).isdigit() else None,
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


def find_issue(task_id: str, issues: list[dict], number: int | None = None) -> dict | None:
    """The issue for a task: the one its file names (`issue:`), then one carrying its marker, else the oldest titled
    with its id."""
    if number is not None:
        named = [i for i in issues if i.get("number") == number]
        if named:
            return named[0]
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


# --------------------------------------------------------------------------- issues -> files

NO_RESPONSE = "_No response_"
TYPE_LABELS = {"feature": ["enhancement"], "test": ["test-report"], "docs": ["docs"], "chore": []}
BEFORE_YOU_START = ("Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the "
                    "matching issue, or open\none titled `{id}: {title}`, so nobody duplicates the work.")


def file_status_from_issue(task: Task, issue: dict | None) -> str | None:
    """The status the board says the file should have, or None when the file is already right."""
    if issue is None:
        return None
    if issue.get("state") == "closed":
        if issue.get("state_reason") in (None, "completed") and task.status != "done":
            return "done"
        return None
    if task.status == "done":
        return "open"  # a person reopened a finished task's issue
    wanted = "claimed" if issue.get("assignees") else "open"
    return wanted if wanted != task.status else None


def set_front_matter(text: str, key: str, value: str) -> str:
    """Set `key: value` in a task file's front matter, adding the key before the closing `---` if it is missing."""
    lines = text.split("\n")
    end = lines.index("---", 1)
    for n in range(1, end):
        if lines[n].split(":", 1)[0].strip() == key:
            lines[n] = f"{key}: {value}"
            return "\n".join(lines)
    lines.insert(end, f"{key}: {value}")
    return "\n".join(lines)


def parse_form(body: str) -> dict[str, str]:
    """Read an issue-form body: `### Label` headings, each followed by its answer."""
    fields: dict[str, str] = {}
    current = None
    for line in (body or "").replace("\r\n", "\n").split("\n"):
        if line.startswith("### "):
            current = line[4:].strip()
            fields[current] = ""
        elif current is not None:
            fields[current] += line + "\n"
    return {k: ("" if v.strip() == NO_RESPONSE else v.strip()) for k, v in fields.items()}


def _form(fields: dict[str, str], prefix: str) -> str:
    for key, value in fields.items():
        if key.lower().startswith(prefix.lower()):
            return value
    return ""


def slugify(title: str, limit: int = 48) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug[:limit].strip("-") or "task"


def proposal_to_file(issue: dict, task_id: str) -> tuple[str, str]:
    """Turn an accepted "Planned task" issue into a task file in the backlog's own format."""
    fields = parse_form(issue.get("body") or "")
    title = re.sub(r"^(task|planned task)\s*:\s*", "", (issue.get("title") or "").strip(), flags=re.I) or "Untitled"
    kind = (_form(fields, "Type") or "feature").split()[0].lower()
    size = (_form(fields, "Size") or "M").split(":")[0].strip()
    risk = _form(fields, "Risk").strip()
    if risk not in ("XS", "S", "M", "L", "R"):
        risk = "M"  # unsure: agents take only XS and S, so a maintainer confirms first
    labels = TYPE_LABELS.get(kind, [])
    needs = _form(fields, "What someone needs") or "none"
    header = [
        "---",
        f"id: {task_id}",
        f"title: {title}",
        f"type: {kind}",
        f"size: {size}",
        f"risk: {risk}",
        "status: open",
        f"labels: [{', '.join(labels)}]",
        f"needs: {needs}",
        f"issue: {issue['number']}",
        "---",
        "",
        f"# {task_id}: {title}",
    ]
    sections = [
        ("Why", _form(fields, "Why")),
        ("Scope", _form(fields, "Scope")),
        ("Likely files", _form(fields, "Likely files") or "To be found."),
        ("Acceptance criteria", _form(fields, "Acceptance criteria")),
        ("How to show it's done", _form(fields, "How to show") or "A pull request that meets each criterion above."),
        ("Before you start", BEFORE_YOU_START.format(id=task_id, title=title)),
    ]
    body = "\n".join(header)
    for heading, text in sections:
        body += f"\n\n## {heading}\n{text.strip()}"
    return f"backlog/{task_id}-{slugify(title)}.md", body + "\n"


def render_table(tasks: list[Task]) -> str:
    rows = ["| Id | Task | Type | Size | Risk | You need |", "|---|---|---|---|---|---|"]
    for t in sorted(tasks, key=lambda x: x.id):
        name = t.path.rsplit("/", 1)[-1]
        title = t.title + (" (done)" if t.done else "")
        rows.append(f"| [{t.id}]({name}) | {title} | {t.type} | {t.size} | {t.risk} | {t.needs} |")
    return "\n".join(rows)


def update_readme(text: str, tasks: list[Task]) -> str:
    """Replace the table under `## Tasks` in backlog/README.md with one built from the task files."""
    lines = text.split("\n")
    start = lines.index("## Tasks")
    first = next(n for n in range(start + 1, len(lines)) if lines[n].startswith("|"))
    last = first
    while last + 1 < len(lines) and lines[last + 1].startswith("|"):
        last += 1
    return "\n".join(lines[:first] + render_table(tasks).split("\n") + lines[last + 1:])


def plan_files(tasks: list[Task], issues: list[dict], root: Path) -> dict[str, str]:
    """Every file under root that should change, as path -> new text."""
    changes: dict[str, str] = {}
    for task in tasks:
        status = file_status_from_issue(task, find_issue(task.id, issues, task.issue))
        if status:
            text = (root / task.path).read_text(encoding="utf-8")
            changes[task.path] = set_front_matter(text, "status", status)
    taken = {t.issue for t in tasks if t.issue}
    next_num = max([int(t.id[3:]) for t in tasks] or [0]) + 1
    accepted = [i for i in issues if i.get("state") == "open" and i["number"] not in taken
                and {"task", "accepted"} <= {lab["name"] if isinstance(lab, dict) else lab for lab in i.get("labels", [])}
                and not TITLE_RE.match(i.get("title") or "")]
    new_tasks = []
    for issue in sorted(accepted, key=lambda i: i["number"]):
        task_id = f"BL-{next_num:03d}"
        next_num += 1
        path, text = proposal_to_file(issue, task_id)
        changes[path] = text
        new_tasks.append(parse_task(text, path))
    current = []
    for task in tasks:
        current.append(parse_task(changes[task.path], task.path) if task.path in changes else task)
    readme = root / "backlog" / "README.md"
    if readme.exists():
        old = readme.read_text(encoding="utf-8")
        new = update_readme(old, current + new_tasks)
        if new != old:
            changes["backlog/README.md"] = new
    return changes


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
        issue = find_issue(task.id, issues, task.issue)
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


def run_files(gh: GitHub, dry_run: bool, root: Path = ROOT) -> int:
    tasks = load_tasks(root)
    issues = [i for i in gh.paged("/issues?state=all") if "pull_request" not in i]
    changes = plan_files(tasks, issues, root)
    for path, text in sorted(changes.items()):
        print(f"{'would write' if dry_run else 'wrote'} {path}")
        if not dry_run:
            (root / path).write_text(text, encoding="utf-8")
    print(f"files: {len(changes)} to change{' (dry run)' if dry_run else ''}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("what", choices=["labels", "issues", "files"])
    parser.add_argument("--dry-run", action="store_true", help="print what would change; write nothing")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", DEFAULT_REPO))
    args = parser.parse_args(argv)
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token and not args.dry_run and args.what != "files":
        print("GITHUB_TOKEN is not set (use --dry-run to only print the plan)", file=sys.stderr)
        return 2
    gh = GitHub(args.repo, token)
    runner = {"labels": run_labels, "issues": run_issues, "files": run_files}[args.what]
    return runner(gh, args.dry_run)


if __name__ == "__main__":
    sys.exit(main())

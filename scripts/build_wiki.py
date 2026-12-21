#!/usr/bin/env python3
"""build_wiki.py: copy the repository's docs into GitHub wiki pages.

Why: the docs live in `docs/` and the root files, where they are reviewed in pull requests. The wiki is a second,
easier-to-browse copy with a sidebar. This script regenerates every wiki page from those files, so the wiki never
drifts: never edit the wiki by hand, edit the source file instead.

What it does: maps each source file to a wiki page name (PAGES), rewrites relative links (to another mapped file it
links to that wiki page; to anything else in the repository it links to the file on GitHub), adds a header that names
the source file, and writes Home.md, _Sidebar.md and _Footer.md.

Limits: links inside code blocks are rewritten too (harmless: they stay valid links); HTML <a> tags are left alone.

Usage: python3 scripts/build_wiki.py OUTPUT_DIR   (the workflow .github/workflows/wiki.yml runs it on main)
"""
from __future__ import annotations

import posixpath
import re
import sys
from pathlib import Path

REPO = "Kishoraditya/aidlc"
BLOB = f"https://github.com/{REPO}/blob/main/"
TREE = f"https://github.com/{REPO}/tree/main/"
ROOT = Path(__file__).resolve().parent.parent

# Source file → wiki page name, grouped for the sidebar. Order is the sidebar order.
SECTIONS: list[tuple[str, list[tuple[str, str]]]] = [
    ("Start here", [
        ("docs/README.md", "Home"),
        ("docs/philosophy.md", "Philosophy"),
        ("docs/getting-started.md", "Getting-started"),
        ("docs/tutorials/first-governed-change.md", "Tutorial-first-governed-change"),
        ("docs/concepts.md", "Concepts"),
        ("docs/use-cases.md", "Use-cases"),
        ("docs/examples.md", "Examples"),
        ("docs/faq.md", "FAQ"),
    ]),
    ("Use", [
        ("docs/guides/fast-lane.md", "Fast-lane-and-batches"),
        ("docs/guides/agents-mcp-providers.md", "Agents-MCP-and-model-providers"),
        ("docs/guides/evaluation-and-holdout.md", "Evaluation-and-hold-out-tests"),
        ("docs/best-practices.md", "Best-practices"),
        ("docs/troubleshooting.md", "Troubleshooting"),
    ]),
    ("Understand", [
        ("docs/architecture.md", "Architecture"),
        ("docs/context-layer.md", "Context-layer"),
        ("docs/design/DECISIONS.md", "Design-decisions"),
        ("docs/design/ADOPTION.md", "Adoption-notes"),
        ("FEATURES.md", "Features"),
        ("COMPARISON.md", "Comparison"),
        ("ROADMAP.md", "Roadmap"),
    ]),
    ("Take part", [
        ("CONTRIBUTING.md", "Contributing"),
        ("backlog/README.md", "Backlog"),
        ("docs/contributing/good-first-contributions.md", "Good-first-contributions"),
        ("docs/contributing/testing-tasks.md", "Testing-tasks"),
        ("AGENTS.md", "AGENTS"),
        ("AI_USAGE.md", "AI-usage-policy"),
        ("docs/feedback.md", "Feedback"),
        ("GOVERNANCE.md", "Governance"),
        ("SUPPORT.md", "Support"),
        ("SECURITY.md", "Security"),
        ("CODE_OF_CONDUCT.md", "Code-of-conduct"),
    ]),
    ("Maintainers", [
        ("docs/maintainers/releasing.md", "Maintainers-releasing"),
        ("docs/maintainers/publishing.md", "Maintainers-publishing"),
        ("docs/maintainers/ci.md", "Maintainers-CI"),
        ("docs/maintainers/project-board.md", "Maintainers-project-board"),
    ]),
]
PAGES = {src: name for _, items in SECTIONS for src, name in items}
LINK = re.compile(r"(\]\()([^)\s]+)(\))")


def rewrite(target: str, src: str) -> str:
    """Return the link target as it should appear on the wiki page built from `src`."""
    if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
        return target                                   # absolute URL, mailto: or same-page anchor
    path, _, anchor = target.partition("#")
    path = path.strip("<>")
    resolved = posixpath.normpath(posixpath.join(posixpath.dirname(src), path))
    if resolved.startswith(".."):
        return target
    frag = f"#{anchor}" if anchor else ""
    if resolved in PAGES:
        return PAGES[resolved] + frag
    full = ROOT / resolved
    if full.is_dir():
        return TREE + resolved.rstrip("/") + "/"
    return BLOB + resolved + frag


def page(src: str) -> str:
    """Build one wiki page from a source file."""
    text = (ROOT / src).read_text(encoding="utf-8")
    text = LINK.sub(lambda m: m.group(1) + rewrite(m.group(2), src) + m.group(3), text)
    note = (f"> This page is generated from [`{src}`]({BLOB}{src}) on `main`. "
            f"To change it, edit that file in a pull request; edits made here are overwritten.\n\n")
    return note + text


def sidebar() -> str:
    lines = ["**[aidlc](https://github.com/" + REPO + ")**", ""]
    for title, items in SECTIONS:
        lines.append(f"**{title}**")
        lines.append("")
        for src, name in items:
            label = "Overview" if name == "Home" else name.replace("-", " ")
            lines.append(f"- [{label}]({name})")
        lines.append("")
    return "\n".join(lines)


def main(out: str) -> int:
    dest = Path(out)
    dest.mkdir(parents=True, exist_ok=True)
    for old in dest.glob("*.md"):                       # pages removed from PAGES disappear from the wiki too
        old.unlink()
    missing = [src for src in PAGES if not (ROOT / src).is_file()]
    if missing:
        print("missing source files: " + ", ".join(missing), file=sys.stderr)
        return 1
    for src, name in PAGES.items():
        (dest / f"{name}.md").write_text(page(src), encoding="utf-8")
    (dest / "_Sidebar.md").write_text(sidebar(), encoding="utf-8")
    (dest / "_Footer.md").write_text(
        f"MIT licence · source of truth: the [`docs/`]({TREE}docs/) folder · "
        f"[report a docs problem](https://github.com/{REPO}/issues/new/choose)\n", encoding="utf-8")
    print(f"wrote {len(PAGES)} pages to {dest}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))

"""instructions.py: deterministic instruction discovery, scoping, precedence and conflict detection.

Real repositories carry many instruction files: root and nested ``AGENTS.md``, ``CLAUDE.md``, ``GEMINI.md``,
``.github/copilot-instructions.md``, ``.github/instructions/*.instructions.md`` (applyTo), ``.cursor/rules/*.mdc``
(globs / alwaysApply), ``.cursorrules``, ``.windsurfrules``, ``.clinerules``, ``.kiro/steering/*.md``,
``CONVENTIONS.md``, enterprise policy and developer-local notes.

    aidlc instructions [--for PATH] [--agent claude] [--check]

Resolution for a target path (highest precedence first):
  0 enterprise policy (non-overridable)  1 constitution / AGENTS.md non-negotiables (non-overridable)
  2 nearest nested AGENTS.md (deeper beats shallower)  3 root AGENTS.md  4 agent-specific files (scoped)
  5 developer-local (.aidlc.local/instructions.md): lowest, can never relax a higher rule.
Checks: duplicates, polarity conflicts (always/never on the same subject), command conflicts (two different
test/lint/build/install commands), package-manager conflicts, stale references (missing paths/scripts),
and lower-precedence files trying to relax non-overridable rules. Context packages include the instructions
that apply to the task's files, so nested rules are never missed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path, PurePosixPath

from core import AIDLC, LOCAL, ROOT, match_any, now, project_files, read_frontmatter, say, tracked_files, write_json

PATTERNS = [
    ("agents", re.compile(r"(^|/)AGENTS\.md$"), "all"),
    ("claude", re.compile(r"(^|/)CLAUDE(\.local)?\.md$"), "claude"),
    ("gemini", re.compile(r"(^|/)GEMINI\.md$"), "gemini"),
    ("copilot", re.compile(r"^\.github/copilot-instructions\.md$"), "copilot"),
    ("copilot-scoped", re.compile(r"^\.github/instructions/.+\.instructions\.md$"), "copilot"),
    ("cursor", re.compile(r"(^|/)\.cursor/rules/.+\.mdc?$"), "cursor"),
    ("cursor-legacy", re.compile(r"(^|/)\.cursorrules$"), "cursor"),
    ("windsurf", re.compile(r"(^|/)\.windsurfrules$|^\.windsurf/rules/.+\.md$"), "windsurf"),
    ("cline", re.compile(r"(^|/)\.clinerules(/.+)?$"), "cline"),
    ("kiro", re.compile(r"^\.kiro/steering/.+\.md$"), "kiro"),
    ("aider", re.compile(r"(^|/)CONVENTIONS\.md$"), "aider"),
]
POLARITY = re.compile(r"(?i)\b(always|must(?! not)|never|must not|do not|don't|avoid|forbidden|prohibited|required to|should not|shouldn't)\b\s+(.{4,80}?)(?:[.;:!]|$)")
NEG = {"never", "must not", "do not", "don't", "avoid", "forbidden", "prohibited", "should not", "shouldn't"}
CMD_RX = re.compile(r"(?i)\b(test|tests|lint|linting|build|format|formatting|typecheck|install)\b[^`\n]{0,40}`([^`]{3,80})`")
PM_RX = re.compile(r"(?i)\b(use|run with|prefer)\s+(npm|pnpm|yarn|bun|pip|poetry|uv|pipenv)\b")
RELAX_RX = re.compile(r"(?i)\b(skip|ignore|bypass|disable|no need to|don't|do not)\b.{0,30}\b(tests?|verification|review|approval|guard|hooks?|ci|lint|secrets? scan)")
STOP = {"the", "a", "an", "to", "of", "in", "on", "for", "and", "or", "with", "be", "is", "it", "this", "that", "any", "all", "your", "you"}


def _subject(text: str) -> str:
    words = [w for w in re.findall(r"[a-z0-9_./-]+", text.lower()) if w not in STOP]
    return " ".join(words[:4])


def discover(files: list[str] | None = None) -> list[dict]:
    """Every instruction file with scope, audience and precedence tier."""
    if files is None:
        from core import git
        extra = git("ls-files", "--others", "--exclude-standard")
        files = sorted(set(tracked_files()) | set(extra.splitlines() if extra else []))
    out = []
    for f in files:
        for kind, rx, agent in PATTERNS:
            if rx.search(f):
                p = ROOT / f
                if not p.is_file():
                    continue
                text = p.read_text(errors="replace")
                fm = read_frontmatter(p) if text.startswith("---") else {}
                scope_dir = str(PurePosixPath(f).parent) if kind in {"agents", "claude", "gemini", "aider"} else ""
                scope_dir = "" if scope_dir == "." else scope_dir
                globs = fm.get("globs") or fm.get("applyTo") or fm.get("fileMatchPattern") or []
                globs = [g.strip() for g in (globs.split(",") if isinstance(globs, str) else globs)] if globs else []
                always = bool(fm.get("alwaysApply")) or fm.get("inclusion") == "always" or (not globs and kind not in {"cursor"})
                pointer = "AGENTS.md" in text and (len(text) < 600 or "single source of truth" in text.lower())
                depth = len(PurePosixPath(scope_dir).parts) if scope_dir else 0
                tier = 3 if kind == "agents" and not scope_dir else 2 if kind == "agents" else 4
                out.append({"path": f, "kind": kind, "agent": agent, "scope_dir": scope_dir, "depth": depth, "globs": globs,
                            "always": always, "pointer": pointer, "tier": tier, "non_overridable": False,
                            "lines": len(text.splitlines())})
                break
    ent = AIDLC / "enterprise"
    for p in sorted(ent.glob("*.md")) if ent.exists() else []:
        txt = p.read_text(errors="replace")
        if re.search(r"(?im)^non_overridable:\s*true", txt) or p.name.startswith(("07", "08", "16")):
            out.append({"path": p.relative_to(ROOT).as_posix(), "kind": "enterprise", "agent": "all", "scope_dir": "", "depth": 0, "globs": [],
                        "always": True, "pointer": False, "tier": 0, "non_overridable": True, "lines": len(txt.splitlines())})
    if (AIDLC / "CONSTITUTION.md").exists():
        out.append({"path": ".aidlc/CONSTITUTION.md", "kind": "constitution", "agent": "all", "scope_dir": "", "depth": 0, "globs": [],
                    "always": True, "pointer": False, "tier": 1, "non_overridable": True, "lines": 0})
    if (LOCAL / "instructions.md").exists():
        out.append({"path": ".aidlc.local/instructions.md", "kind": "local", "agent": "all", "scope_dir": "", "depth": 0, "globs": [],
                    "always": True, "pointer": False, "tier": 5, "non_overridable": False, "lines": 0})
    return out


def applicable(target: str, agent: str | None = None, files: list[dict] | None = None) -> list[dict]:
    """Instruction files that apply to a path for an agent, ordered by precedence (highest first)."""
    target = target.strip("/") or "."
    res = []
    for i in files if files is not None else discover():
        if agent and i["agent"] not in {"all", agent}:
            continue
        if i["scope_dir"] and not (target == i["scope_dir"] or target.startswith(i["scope_dir"] + "/")):
            continue
        if i["globs"] and not i["always"] and target != "." and not match_any(target, i["globs"]):
            continue
        res.append(i)
    return sorted(res, key=lambda i: (i["tier"], -i["depth"]))


def _directives(path: str) -> list[dict]:
    p = ROOT / path
    if not p.exists():
        return []
    out = []
    for n, line in enumerate(p.read_text(errors="replace").splitlines(), 1):
        if line.strip().startswith(("```", "|")):
            continue
        for m in POLARITY.finditer(line):
            pol = "neg" if m.group(1).lower() in NEG else "pos"
            subj = _subject(m.group(2))
            if subj:
                out.append({"file": path, "line": n, "polarity": pol, "subject": subj, "text": line.strip()[:140]})
    return out


def check(files: list[dict] | None = None) -> dict:
    """Duplicates, conflicts, stale references and attempts to relax non-overridable rules."""
    files = files if files is not None else discover()
    pf = set(project_files()) | set(tracked_files())
    findings = []
    seen: dict[str, str] = {}
    for i in files:
        p = ROOT / i["path"]
        if not p.exists() or i["kind"] in {"constitution"} or i["pointer"]:
            continue
        text = p.read_text(errors="replace")
        for line in (text.splitlines() if not i["pointer"] else []):
            norm = re.sub(r"\s+", " ", line.strip().lower())
            if len(norm) >= 40 and not norm.startswith(("#", "|", "-->", "<!--", "```")):
                if norm in seen and seen[norm] != i["path"]:
                    findings.append({"type": "duplicate", "files": [seen[norm], i["path"]], "detail": line.strip()[:100]})
                seen.setdefault(norm, i["path"])
        names = {PurePosixPath(x).name for x in pf}
        for ref in re.findall(r"`((?:\./)?[\w.-]*[\w-]/[\w./-]+|[\w-]+\.(?:md|py|ts|js|json|ya?ml|sh|toml))`", text):
            r = ref[2:] if ref.startswith("./") else ref
            if "<" in r or "*" in r or r.startswith(("http", "TASK-", "ADR-")) or len(r) < 4:
                continue
            if "/" in r and not (PurePosixPath(r).suffix or r.endswith("/")):
                continue                                   # shorthand like process/14, not a path
            if "/" not in r:                               # bare file name: stale only if no such file anywhere
                if r not in names and not (ROOT / r).exists():
                    findings.append({"type": "stale-reference", "files": [i["path"]], "detail": f"`{ref}` does not exist anywhere"})
                continue
            base = (PurePosixPath(i["scope_dir"]) / r).as_posix() if i["scope_dir"] else r
            if not (ROOT / r).exists() and not (ROOT / base).exists() and not any(x.startswith(r.rstrip("/") + "/") for x in pf):
                findings.append({"type": "stale-reference", "files": [i["path"]], "detail": f"`{ref}` does not exist"})
        if i["tier"] >= 2:
            for n, line in enumerate(text.splitlines(), 1):
                if RELAX_RX.search(line) and not re.search(r"(?i)\b(never|must not|do not)\s+(skip|ignore|bypass|disable)", line):
                    findings.append({"type": "relaxes-non-overridable", "files": [i["path"]],
                                     "detail": f"line {n}: '{line.strip()[:90]}' conflicts with the constitution (no gate bypass)"})
    # polarity + command + package-manager conflicts between files whose scopes overlap
    dirs = {f["path"]: f for f in files}
    directives = [d for f in files if f["kind"] not in {"constitution"} for d in _directives(f["path"])]
    by_subj: dict[str, list[dict]] = {}
    for d in directives:
        by_subj.setdefault(d["subject"], []).append(d)

    def overlap(a: str, b: str) -> bool:
        sa, sb = dirs[a]["scope_dir"], dirs[b]["scope_dir"]
        return not sa or not sb or sa.startswith(sb) or sb.startswith(sa)
    for subj, ds in by_subj.items():
        pols = {(d["file"], d["polarity"]) for d in ds}
        pos = [d for d in ds if d["polarity"] == "pos"]
        neg = [d for d in ds if d["polarity"] == "neg"]
        for a in pos:
            for b in neg:
                if a["file"] != b["file"] and overlap(a["file"], b["file"]):
                    findings.append({"type": "conflict", "files": [a["file"], b["file"]],
                                     "detail": f"'{a['text'][:60]}' vs '{b['text'][:60]}'"})
                    break
        _ = pols
    cmds: dict[str, set[tuple[str, str]]] = {}
    pms: set[tuple[str, str]] = set()
    for f in files:
        p = ROOT / f["path"]
        if not p.exists() or f["pointer"] or f["kind"] == "constitution":
            continue
        t = p.read_text(errors="replace")
        for verb, cmd in CMD_RX.findall(t):
            v = {"tests": "test", "linting": "lint", "formatting": "format"}.get(verb.lower(), verb.lower())
            if re.search(r"(?i)\b(aidlc|git)\b", cmd) or not re.match(r"^(\./)?[\w.-]+(\s+\S+)+$", cmd.strip()) or "/" in cmd.split()[0].lstrip("./"):
                continue
            cmds.setdefault(v, set()).add((f["path"], cmd.strip()))
        for _, pm in PM_RX.findall(t):
            pms.add((f["path"], pm.lower()))
    for v, pairs in cmds.items():
        distinct = {c for _, c in pairs}
        if len(distinct) > 1 and len({fp for fp, _ in pairs}) > 1:
            fs = sorted({fp for fp, _ in pairs})
            if any(overlap(a, b) for a in fs for b in fs if a != b):
                findings.append({"type": "command-conflict", "files": fs, "detail": f"{v}: " + " vs ".join(sorted(distinct))[:160]})
    js = {pm for _, pm in pms if pm in {"npm", "pnpm", "yarn", "bun"}}
    py = {pm for _, pm in pms if pm in {"pip", "poetry", "uv", "pipenv"}}
    for group in (js, py):
        if len(group) > 1:
            findings.append({"type": "package-manager-conflict", "files": sorted({fp for fp, pm in pms if pm in group}), "detail": " vs ".join(sorted(group))})
    seen_k, uniq = set(), []
    for f in findings:
        k = (f["type"], tuple(f["files"]), f["detail"])
        if k not in seen_k:
            seen_k.add(k)
            uniq.append(f)
    return {"ts": now(), "files": files, "findings": uniq}


def cli(for_path: str | None, agent: str | None, do_check: bool) -> int:
    files = discover()
    if for_path:
        say(f"Instructions that apply to {for_path}" + (f" for {agent}" if agent else "") + " (highest precedence first):")
        for i in applicable(for_path, agent, files):
            tag = "NON-OVERRIDABLE" if i["non_overridable"] else f"tier {i['tier']}"
            say(f"  {tag:<15} {i['path']}" + (f"  (scope {i['scope_dir']}/)" if i["scope_dir"] else "") +
                (f"  globs {','.join(i['globs'])}" if i["globs"] else "") + ("  → pointer to AGENTS.md" if i["pointer"] else ""))
    r = check(files)
    write_json(LOCAL / "instructions.json", {"ts": r["ts"], "files": files, "findings": r["findings"]})
    if not for_path:
        say(f"{len(files)} instruction source(s):")
        for i in sorted(files, key=lambda x: (x["tier"], x["path"])):
            say(f"  tier {i['tier']} {'(non-overridable) ' if i['non_overridable'] else ''}{i['path']}" + (f"  [scope {i['scope_dir']}/]" if i["scope_dir"] else "")
                + (f"  [globs {','.join(i['globs'])}]" if i["globs"] else "") + ("  [pointer]" if i["pointer"] else ""))
    for f in r["findings"]:
        icon = "❌" if f["type"] in {"conflict", "command-conflict", "relaxes-non-overridable", "package-manager-conflict"} else "⚠️ "
        say(f"  {icon} {f['type']:<24} {' ↔ '.join(f['files'])}: {f['detail']}")
    bad = [f for f in r["findings"] if f["type"] in {"conflict", "command-conflict", "relaxes-non-overridable", "package-manager-conflict"}]
    if not r["findings"]:
        say("✅ no instruction conflicts, duplicates or stale references")
    return 1 if do_check and bad else 0

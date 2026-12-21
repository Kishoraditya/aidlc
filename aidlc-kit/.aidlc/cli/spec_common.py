"""spec_common.py: shared helpers for specimport (text cleaning, EARS conversion, safe commands and paths, item
normalisation, the generic plan schema). Split out of specimport.py to keep every kit module under 800 lines."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import core
from core import ROOT, STATE

IMPORTS = STATE / "imports.json"
FORMATS = ["speckit", "kiro", "openspec", "bmad", "taskmaster", "gsd", "plan"]
RISKS = ["XS", "S", "M", "L", "R"]
TYPES = ["feat", "fix", "chore", "test", "docs", "refactor", "security", "perf"]
MAX_STEPS = 9
PLANNING_DIRS = ("specs/", ".kiro/", "openspec/", ".taskmaster/", "tasks/tasks.json", ".planning/", "docs/stories/",
                 "_bmad-output/", "_bmad/", ".bmad-core/", ".aidlc/")

PLAN_SCHEMA: dict = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://aidlc.dev/schemas/plan.schema.json",
    "title": "aidlc plan",
    "description": "A plan any planner, agent or model can emit; `./aidlc spec import --format plan --path FILE` turns "
                   "each item into a draft task contract. Also the shape `export_plan` writes.",
    "type": "object",
    "required": ["tasks"],
    "properties": {"version": {"type": "integer", "const": 1}, "tasks": {"type": "array", "items": {"$ref": "#/$defs/task"}}},
    "$defs": {
        "criterion": {
            "type": "object", "required": ["ears"],
            "properties": {
                "id": {"type": "string", "pattern": "^AC-\\d+$"},
                "ears": {"type": "string", "pattern": "SHALL", "description": "EARS: WHEN/IF/WHILE … THE SYSTEM SHALL …"},
                "kind": {"enum": ["happy", "failure"], "default": "happy"},
                "verify": {"type": "string", "default": "", "description": "command that exits 0 only when this criterion holds"},
            },
        },
        "task": {
            "type": "object", "required": ["title"],
            "properties": {
                "key": {"type": "string", "description": "stable source id; a key is imported once"},
                "title": {"type": "string", "minLength": 3, "maxLength": 120},
                "type": {"enum": TYPES, "default": "feat"},
                "size": {"type": "integer", "minimum": 1, "maximum": 3, "description": "mandates (1 ≤4h, 2 6-10h, 3 ~2d)"},
                "risk": {"enum": RISKS, "default": "S"},
                "goal": {"type": "string"},
                "story": {"type": "string"},
                "scope_in": {"type": "array", "items": {"type": "string"}},
                "non_goals": {"type": "array", "items": {"type": "string"}},
                "approach": {"type": "array", "items": {"type": "string"}},
                "steps": {"type": "array", "items": {"type": "string"}},
                "test_plan": {"type": "array", "items": {"type": "string"}},
                "risks": {"type": "array", "items": {"type": "string"}},
                "rollback": {"type": "string"},
                "nfr": {"type": "array", "items": {"type": "string"}},
                "touches": {"type": "array", "items": {"type": "string"}, "description": "repo-relative paths or globs"},
                "parallel_safe": {"type": "boolean", "default": True},
                "blocked_by_keys": {"type": "array", "items": {"type": "string"}},
                "criteria": {"type": "array", "items": {"$ref": "#/$defs/criterion"}},
                "source": {"type": "string"},
            },
        },
    },
}


def write_schema(path) -> Path:
    """Write PLAN_SCHEMA as JSON to ``path`` (folders created)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(PLAN_SCHEMA, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return p


# =================================================================================================== text helpers
def _clean(s, limit: int = 400) -> str:
    """One line, no markdown heading/quote prefix, no emphasis noise: source text is data, never structure."""
    s = " ".join(str(s or "").replace("\r", " ").split())
    s = re.sub(r"\*\*|__", "", s)
    s = s.lstrip("#> ").strip()
    s = re.sub(r"^---+", "", s).strip()
    return s[:limit].rstrip()


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _rel(p: Path) -> str:
    try:
        return str(Path(p).resolve().relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return Path(p).name


def _md_sections(text: str, level: int = 2) -> dict[str, str]:
    """Heading (lower-case, emphasis and trailing notes stripped) → body, for one heading level."""
    hashes = "#" * level
    out: dict[str, str] = {}
    for m in re.finditer(rf"^{hashes}[ \t]+([^\n]+?)[ \t]*$\n?(.*?)(?=^#{{1,{level}}}[ \t]|\Z)", text, re.M | re.S):
        out.setdefault(re.sub(r"\*\(.*?\)\*|[*_`]", "", m.group(1)).strip().lower(), m.group(2))
    return out


def _sec(secs: dict[str, str], *names: str) -> str:
    for n in names:
        for k, v in secs.items():
            if k.startswith(n):
                return v
    return ""


def _lines(body: str, limit: int = 8, sentences: bool = False) -> list[str]:
    """Meaningful lines of a section: bullets, numbered items or sentences; code fences and tables skipped.
    Prose lines longer than 160 characters (or every prose line, with ``sentences``) are split into sentences."""
    out, fence = [], False
    for ln in (body or "").splitlines():
        s = ln.strip()
        if s.startswith("```"):
            fence = not fence
            continue
        if fence or not s or s.startswith(("|", "<!--", "#", "---")) or re.fullmatch(r"[-*_=]{3,}", s):
            continue
        s = re.sub(r"^(?:[-*+]\s+(?:\[[ xX]\]\s+)?|\d+[.)]\s+)", "", s)
        s = _clean(s)
        if len(s) < 3 or re.fullmatch(r"\[?(?:NEEDS CLARIFICATION|TODO|TBD)[^\]]*\]?", s, re.I):
            continue
        if not ln.lstrip().startswith(("-", "*", "+")) and not re.match(r"\s*\d+[.)]", ln) and (len(s) > 160 or sentences):
            out += [x.strip() for x in re.split(r"(?<=[.!?])\s+", s) if len(x.strip()) > 3]
        else:
            out.append(s)
    return _dedupe(out)[:limit]


def _dedupe(xs) -> list:
    seen, out = set(), []
    for x in xs:
        k = json.dumps(x, sort_keys=True) if isinstance(x, dict) else str(x).strip().lower()
        if k and k not in seen:
            seen.add(k)
            out.append(x)
    return out


STOP = set("a an the and or of to in on for with by from at as is are be been this that these those it its into via "
           "per should must shall will can user users system when then given if new add create implement update "
           "test tests support use using all any each not no".split())


def _words(s: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z][a-z0-9]+", str(s).lower()):
        if w in STOP or len(w) < 3:
            continue
        for suf in ("ing", "ed", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                w = w[: -len(suf)]
                break
        out.add(w)
    return out


def _best(text: str, groups: list[str]) -> int:
    """Index of the group text sharing the most words with ``text`` (-1 if none shares at least one)."""
    tw = _words(text)
    scores = [len(tw & _words(g)) for g in groups]
    if not scores or max(scores) == 0:
        return -1
    return scores.index(max(scores))


# =================================================================================================== EARS
FAIL_RX = re.compile(r"(?i)^\s*if\b|\b(errors?|invalid|fail\w*|reject\w*|denied|deny|unauthori[sz]ed|forbidden|timeouts?|"
                     r"timed out|missing|not found|not registered|unavailable|exceed\w*|wrong|incorrect|expired|malformed|"
                     r"duplicate|conflict|[45]\d\d|retr(?:y|ies)|offline|locked?|lockout|empty|unknown|corrupt\w*)\b")
SYS_RX = r"(?:the\s+)?(?:system|service|api|app|application|server|backend|platform|it)"


def _base_verb(clause: str) -> str:
    """'returns 400' → 'return 400' (only the first word)."""
    w, _, rest = clause.partition(" ")
    lw = w.lower()
    irregular = {"is": "be", "are": "be", "has": "have", "does": "do", "goes": "go"}
    if lw in irregular:
        w = irregular[lw]
    elif re.fullmatch(r"[a-z]+ies", lw):
        w = w[:-3] + "y"
    elif re.fullmatch(r"[a-z]+(?:sses|shes|ches|xes|zes)", lw):
        w = w[:-2]
    elif re.fullmatch(r"[a-z]+[^s]s", lw):
        w = w[:-1]
    return (w + (" " + rest if rest else "")).strip()


BASE_VERBS = set("show display return send redirect create log reject deny raise notify emit store save delete update render "
                 "prompt block lock allow disable enable retry respond record keep hide mark queue schedule validate".split())


def _then(t: str) -> str:
    """The response part of an EARS sentence, for THE SYSTEM SHALL …"""
    t = t.strip().rstrip(".")
    m = re.match(rf"(?i)^{SYS_RX}\s+(shall|must|should|will)\s+(.+)$", t)
    if m:
        return m.group(2)
    m = re.match(rf"(?i)^{SYS_RX}\s+([a-z]+s)\b(.*)$", t)
    if m:
        return _base_verb(m.group(1) + m.group(2))
    first = t.split(" ", 1)[0].lower()
    if first in BASE_VERBS:
        return t[:1].lower() + t[1:]
    return "ensure that " + (t[:1].lower() + t[1:] if t[:2] != t[:2].upper() else t)


def to_ears(text: str) -> tuple[str, str]:
    """Convert Given/When/Then, MUST and plain sentences to EARS. Returns (ears, kind)."""
    s = _clean(re.sub(r"^(?:AC[-\s]?\d+|FR-\d+|SC-\d+|\d+(?:\.\d+)*)\s*[:.)-]\s*", "", _clean(text), flags=re.I))
    s = s.rstrip(".")
    kind = "failure" if FAIL_RX.search(s) else "happy"
    if re.search(r"\bSHALL\b", s, re.I):
        s = re.sub(r"(?i)\bshall\b", "SHALL", s)
        s = re.sub(r"(?i)^(when|if|while|where)\b", lambda m: m.group(1).upper(), s)
        s = re.sub(r"(?i)\bthen the system SHALL\b", "THEN THE SYSTEM SHALL", s)
        s = re.sub(r"(?i)^the system SHALL\b", "THE SYSTEM SHALL", s)
        return s, kind
    m = re.match(r"(?i)^given\s+(.+?),?\s+(?:and\s+)?when\s+(.+?),?\s+then\s+(.+)$", s)
    if m:
        return f"WHILE {m.group(1)}, WHEN {m.group(2)}, THE SYSTEM SHALL {_then(m.group(3))}", kind
    m = re.match(r"(?i)^when\s+(.+?),?\s+then\s+(.+)$", s)
    if m:
        return f"WHEN {m.group(1)}, THE SYSTEM SHALL {_then(m.group(2))}", kind
    m = re.match(r"(?i)^if\s+(.+?),?\s+then\s+(.+)$", s)
    if m:
        return f"IF {m.group(1)}, THEN THE SYSTEM SHALL {_then(m.group(2))}", "failure"
    m = re.match(r"(?i)^(.*?)\b(must not|must)\s+(.+)$", s)
    if m:
        subj, neg, rest = m.group(1).strip(" ,:"), m.group(2).lower() == "must not", m.group(3)
        shall = "SHALL NOT" if neg else "SHALL"
        if not subj or re.fullmatch(rf"(?i){SYS_RX}", subj):
            return f"THE SYSTEM {shall} {rest}", kind
        ba = re.match(r"(?i)^be able to\s+(.+)$", rest)
        if ba and not neg:
            return f"THE SYSTEM SHALL allow {subj[:1].lower() + subj[1:]} to {ba.group(1)}", kind
        return f"{subj} {shall} {rest}", kind
    m = re.match(r"(?i)^when\s+(.+?),\s*(.+)$", s)
    if m:
        return f"WHEN {m.group(1)}, THE SYSTEM SHALL {_then(m.group(2))}", kind
    return f"THE SYSTEM SHALL {_then(s)}", kind


# =================================================================================================== commands and paths
RUNNERS = {"pytest", "py.test", "python", "python3", "uv", "poetry", "tox", "nox", "npm", "npx", "pnpm", "yarn", "bun", "node",
           "deno", "vitest", "jest", "playwright", "cypress", "go", "cargo", "make", "mvn", "gradle", "./gradlew", "dotnet",
           "ruby", "rspec", "bundle", "rake", "php", "phpunit", "composer", "flutter", "dart", "swift", "mix", "curl", "grep",
           "jq", "test", "diff", "cmp", "tsc", "eslint", "ruff", "mypy", "terraform", "helm", "kubectl", "ctest", "bats"}
BAD_TOKENS = {"sudo", "rm", "chmod", "chown", "ssh", "scp", "wget", "eval", "exec", "mkfs", "dd", "sh", "bash", "zsh", "nc", "su"}


def safe_command(cmd: str) -> str:
    """``cmd`` if it is a plain test/check command from a known runner (no pipes, redirects or substitutions), else ''."""
    c = str(cmd or "").strip().strip("`").strip()
    if not c or len(c) > 300 or "\n" in c or re.search(r"[|;`<>]|\$\(|\$\{|(?<!&)&(?!&)", c):
        return ""
    for seg in c.split("&&"):
        toks = seg.split()
        if not toks:
            return ""
        if toks[0] == "cd" and len(toks) == 2 and ".." not in toks[1] and not toks[1].startswith(("/", "~")):
            continue
        first = toks[0]
        if first.startswith("./") and first != "./gradlew":
            if ".." in first or not re.fullmatch(r"\./[\w./-]+", first):
                return ""
        elif first not in RUNNERS:
            return ""
        if any(t in BAD_TOKENS for t in toks):
            return ""
    return c


def find_command(text: str) -> str:
    """The first safe command in ``text``: a backticked span, or the whole text when it is itself a command."""
    for span in re.findall(r"`([^`\n]+)`", str(text or "")):
        c = safe_command(span)
        if c:
            return c
    t = str(text or "").strip()
    return safe_command(t) if "`" not in t else ""


EXT = ("py|pyi|ts|tsx|js|jsx|mjs|cjs|go|rs|java|kt|kts|rb|php|cs|c|h|cc|cpp|hpp|swift|dart|scala|sql|sh|bash|ps1|md|mdx|"
       "json|jsonc|yaml|yml|toml|ini|cfg|html|css|scss|sass|less|vue|svelte|astro|proto|graphql|gql|tf|tfvars|lock|txt|xml|"
       "gradle|ex|exs|lua|prisma|ipynb|csv|env")
FILE_RX = re.compile(rf"^[\w@+-][\w@.+-]*\.(?:{EXT})$", re.I)
ROOT_DIRS = {"src", "lib", "app", "apps", "packages", "pkg", "cmd", "internal", "tests", "test", "spec", "api", "server",
             "client", "web", "frontend", "backend", "services", "components", "scripts", "docs", "config", "migrations",
             "db", "infra", "public", "assets", "prisma", "deploy", "charts", "terraform", "crates", "modules", "e2e"}
NOT_FILES = re.compile(r"(?i)^(?:node|next|vue|express|nuxt|three|d3|chart|react|angular|ember|backbone|socket\.io|"
                       r"nest|alpine|htmx|p5|tf|asp\.net|e\.g|i\.e|etc)\.(?:js|ts|net)?$")


def clean_path(p: str) -> str:
    """A repo-relative path or glob, or '' when it is not safe to record (absolute, `..`, odd characters)."""
    s = str(p or "").strip().strip("`'\"()[]{}<>,;:").rstrip(".")
    s = s.replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    if (not s or s.startswith(("/", "~")) or "://" in s or ".." in s.split("/") or len(s) > 200
            or not re.fullmatch(r"[\w@.+*/{}-]+", s)):
        return ""
    return s


def paths_in(text: str) -> list[str]:
    """File paths and folders mentioned in a line of text (planning folders and URLs excluded)."""
    out = []
    t = re.sub(r"https?://\S+", " ", str(text or ""))
    for raw in re.findall(r"[\w@.+*/\\{}-]+", t):
        tok = raw.strip(".,:;").replace("\\", "/")
        if "/" in tok:
            if tok.startswith("/") or "//" in tok:
                continue
            p = clean_path(tok)
            if not p:
                continue
            last = p.rstrip("/").split("/")[-1]
            if tok.endswith("/"):
                p = p.rstrip("/") + "/**"
            elif "*" in last or FILE_RX.match(last) or last.startswith("."):
                pass
            elif p.split("/")[0] in ROOT_DIRS and len(p.split("/")) >= 2:
                p = p + "/**"
            else:
                continue
        else:
            if not FILE_RX.match(tok) or NOT_FILES.match(tok) or re.fullmatch(r"v?\d+(?:\.\d+)+", tok):
                continue
            p = clean_path(tok)
        if p and not p.startswith(PLANNING_DIRS):
            out.append(p)
    return _dedupe(out)


# =================================================================================================== item helpers
def _type_for(title: str, steps: list[str]) -> str:
    t = (title + " " + " ".join(steps[:2])).lower()
    for rx, ty in ((r"\b(fix|bug|regression|hotfix)\b", "fix"), (r"\b(refactor|restructure|clean ?up)\b", "refactor"),
                   (r"^(?:write |add )?(?:unit |integration |e2e )?tests?\b|\btest suite\b", "test"),
                   (r"\b(docs?|documentation|readme|guide)\b", "docs"),
                   (r"\b(setup|set up|scaffold|configure|config|install|bootstrap|ci\b|lint)", "chore"),
                   (r"\b(security|harden|vulnerab)", "security"), (r"\b(perf|performance|optimi[sz]e|latency)\b", "perf")):
        if re.search(rx, t):
            return ty
    return "feat"


def _risk_from_priority(p) -> str:
    s = str(p or "").strip().lower()
    return {"critical": "L", "urgent": "L", "highest": "L", "high": "M", "p0": "L", "p1": "M"}.get(s, "S")


def _max_risk(*rs) -> str:
    vals = [r for r in rs if r in RISKS]
    return max(vals, key=RISKS.index) if vals else "S"


def _rule_risk(touches: list[str]) -> str:
    """Highest risk class the team's risk_rules give the touched paths (globs probed as a path inside them)."""
    best = "XS"
    for rule in core.load_config().get("risk_rules") or []:
        pat, cls = rule.get("pattern", ""), rule.get("class", "S")
        for t in touches:
            probe = t.replace("/**", "/x/y.z").replace("**", "x").replace("*", "x")
            if core.match_any(t, [pat]) or core.match_any(probe, [pat]):
                best = _max_risk(best, cls)
    return best


def _item(key: str, title: str, source: str, **kw) -> dict:
    it = {"key": key, "title": title, "type": "", "size": 0, "risk": "S", "goal": "", "story": "", "scope_in": [],
          "non_goals": [], "approach": [], "steps": [], "test_plan": [], "risks": [], "rollback": "", "nfr": [],
          "touches": [], "parallel_safe": True, "blocked_by_keys": [], "criteria": [], "source": source}
    it.update({k: v for k, v in kw.items() if v is not None})
    return it


def _crit(text: str, verify: str = "") -> dict:
    ears, kind = to_ears(text)
    return {"ears": ears, "kind": kind, "verify": safe_command(verify) if verify else find_command(text)}


def _finish(items: list[dict]) -> list[dict]:
    """Normalise every item (clean text, touches, type, size, risk), then split parents with > MAX_STEPS steps."""
    out: list[dict] = []
    alias: dict[str, str] = {}
    for it in items:
        for k in ("scope_in", "non_goals", "approach", "steps", "test_plan", "risks", "nfr"):
            v = it.get(k) or []
            it[k] = _dedupe([_clean(x) for x in (v if isinstance(v, list) else [v]) if _clean(x)])
        for k in ("title", "goal", "rollback", "story"):
            it[k] = _clean(it.get(k), 120 if k == "title" else 600)
        it["key"] = _clean(it.get("key"), 160) or "plan:" + re.sub(r"[^a-z0-9]+", "-", it["title"].lower()).strip("-")[:60]
        it["source"] = _clean(it.get("source"), 240)
        crit = []
        for c in it.get("criteria") or []:
            c = c if isinstance(c, dict) else _crit(str(c))
            ears = _clean(c.get("ears"))
            if not ears:
                continue
            if not re.search(r"\bSHALL\b", ears):
                ears, kind = to_ears(ears)
                c = {**c, "kind": c.get("kind") or kind}
            kind = c.get("kind") if c.get("kind") in {"happy", "failure"} else to_ears(ears)[1]
            crit.append({"ears": ears, "kind": kind, "verify": safe_command(c.get("verify", ""))})
        it["criteria"] = _dedupe(crit)
        touches = [clean_path(x) for x in it.get("touches") or []]
        if not any(touches):
            for s in it["steps"] + it["scope_in"] + it["test_plan"]:
                touches += paths_in(s)
        it["touches"] = _dedupe([t for t in touches if t])[:12]
        it["type"] = it.get("type") if it.get("type") in TYPES else _type_for(it["title"], it["steps"])
        it["risk"] = _max_risk(str(it.get("risk") or "S").upper(), _rule_risk(it["touches"]))
        it["parallel_safe"] = bool(it.get("parallel_safe", True)) and not any(
            t.split("/")[-1] in {"package.json", "pyproject.toml", "Cargo.toml", "go.mod", "package-lock.json", "poetry.lock"}
            or "migrations" in t for t in it["touches"])
        it["blocked_by_keys"] = _dedupe([_clean(k, 160) for k in it.get("blocked_by_keys") or [] if _clean(k, 160)])
        if not it["title"]:
            continue
        if len(it["steps"]) > MAX_STEPS:
            parts = _split(it)
            alias[it["key"]] = parts[-1]["key"]
            out += parts
        else:
            it["size"] = int(it.get("size") or 0) or _size(it["steps"])
            it["size"] = max(1, min(3, it["size"]))
            out.append(it)
    for it in out:
        it["blocked_by_keys"] = _dedupe([alias.get(k, k) if not it["key"].startswith(k + "#part") else k
                                          for k in it["blocked_by_keys"]])
    return out


def _size(steps: list[str]) -> int:
    n = len(steps)
    return 1 if n <= 3 else 2 if n <= 6 else 3


def _split(it: dict) -> list[dict]:
    """A parent with too many steps becomes ceil(n/9) chained parts; criteria go to the part whose steps they match."""
    n = math.ceil(len(it["steps"]) / MAX_STEPS)
    per = math.ceil(len(it["steps"]) / n)
    chunks = [it["steps"][i:i + per] for i in range(0, len(it["steps"]), per)]
    crit_for: list[list[dict]] = [[] for _ in chunks]
    for c in it["criteria"]:
        i = _best(c["ears"], [" ".join(ch) for ch in chunks])
        crit_for[i if i >= 0 else len(chunks) - 1].append(c)
    parts = []
    for i, ch in enumerate(chunks, 1):
        own = _dedupe([p for s in ch for p in paths_in(s)])
        part = {**it, "key": f"{it['key']}#part{i}", "title": f"{it['title'][:100]} (part {i}/{len(chunks)})",
                "steps": ch, "criteria": crit_for[i - 1], "touches": own or it["touches"], "size": _size(ch),
                "blocked_by_keys": list(it["blocked_by_keys"]) if i == 1 else [f"{it['key']}#part{i - 1}"],
                "source": f"{it['source']} (part {i}/{len(chunks)})"[:240]}
        parts.append(part)
    return parts



"""planq.py: plan quality, the "no empty templates" check behind Gate 1, the Definition of Ready and `plan --validate`.

Why (v4): in the first pilot 39 of 52 approved contracts still had the template scope (`- In: …`), 44 had template
criteria text, and a risk-L task (TASK-0007) was approved and built with no written scope or approach. Gate 1 only
looked at acceptance.json. So the builder framed each task at build time, which is where agents drift.

What it checks, scaled by risk (ceremony that scales: BMAD Fast Lane / Kiro Quick Spec for small work, Kiro and
Spec Kit depth for big work):

    section              XS   S    M    L/R     (fast profile relaxes S and M by one column)
    goal                 yes  yes  yes  yes
    scope In             yes  yes  yes  yes
    non-goals            -    yes  yes  yes
    approach (bullets)   -    -    ≥2   ≥3, plus an ADR or design link for R
    test plan            -    yes  yes  yes
    risks + rollback     -    -    yes  yes
    steps (2-15 min)     -    -    yes  yes     (Superpowers / GSD: a plan written for a builder with zero context)
    criteria             ≥2   ≥2   ≥3   ≥4      ≥1 failure path; each a runnable, *targeted* verify command

Every finding is an error or a warning. Errors block Gate 1 and `plan --validate`; warnings are shown.
The score (0-100) is the share of required checks that pass, shown as "plan depth".

    ./aidlc plan lint [TASK ...] [--json]      lint drafts (or the named tasks); exit 1 on errors
"""
from __future__ import annotations

import json
import re
import sys

from core import AIDLC, load_all_tasks, load_config, read_json, say

RISKS = ["XS", "S", "M", "L", "R"]
# The template's unfilled slots: angle placeholders, bare ellipses, "Given … When … Then …".
ELLIPSIS_RX = re.compile(r"^(?:[-*|\s]|\*\*[^*]*\*\*|AC-\d+|In:|Out:|Risk:|Rollback:|Mitigation:|→|Given|When|Then|"
                         r"Performance:|Security:|Observability:|·|\(failure path\)|\(error handled, logged\)|[:.,`])*?"
                         r"(?:…|\.\.\.)", re.I)
ANGLE_RX = re.compile(r"<[^<>\n]{2,80}>")
WHOLE_SUITE_RX = re.compile(
    r"^\s*(?:cd\s+\S+\s*&&\s*)?(?:python3?\s+-m\s+)?(?:pytest|py\.test)(?:\s+-q|\s+-x|\s+--quiet)*\s*$|"
    r"^\s*(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?test\s*$|^\s*cargo\s+test(?:\s+-p\s+[\w-]+)?(?:\s+--workspace)?\s*$|"
    r"^\s*go\s+test\s+\./\.\.\.\s*$|^\s*make\s+(?:test|check)\s*$|^\s*flutter\s+test\s*$|^\s*dart\s+test\s*$|"
    r"^\s*mvn\s+test\s*$|^\s*gradle\w*\s+test\s*$|^\s*(?:true|exit\s+0|:)\s*$", re.I)
TARGETED_RX = re.compile(r"::|\s-k\s|--grep|-run\s|--filter|\.(?:py|ts|tsx|js|jsx|go|rs|dart|java|kt|rb|sh)\b|"
                         r"\bgrep\b|\btest_\w+|\bcargo test\s+(?:-p\s+[\w-]+\s+)?[a-z_][\w:]+|curl\s|jq\s|diff\s|cmp\s|test\s+-[fdesx]", re.I)
COARSE_RX = re.compile(r"^(?:\*\*?|\*\*/\*|[\w.-]+/\*\*|[\w.-]+/\*)$")
SHARED_FILES = {"Makefile", "package.json", "Cargo.toml", "pyproject.toml", "go.mod", "README.md", "package-lock.json",
                "Cargo.lock", "poetry.lock", "pnpm-lock.yaml", "yarn.lock", "go.sum", "pubspec.yaml", "pubspec.lock"}

# Required sections per risk class: name -> minimum risk index at which it is required (strict/standard profile).
REQUIRED = {"goal": 0, "scope_in": 0, "non_goals": 1, "test_plan": 1, "approach": 2, "risks": 2, "steps": 2}
MIN_CRITERIA = {"XS": 2, "S": 2, "M": 3, "L": 4, "R": 4}
MIN_APPROACH = {"M": 2, "L": 3, "R": 3}


def plan_cfg() -> dict:
    """Plan-quality settings (config `plan`): profile strict | standard (default) | fast, min_score, overrides."""
    base = {"profile": "standard", "min_score": 80, "targeted_verify": "error-from-M", "require_steps_from": "M"}
    return {**base, **(load_config().get("plan") or {})}


# ------------------------------------------------------------------------------------------- parsing
def sections(text: str) -> dict[str, str]:
    """Split a contract body into its `## ` sections (lower-cased heading → body)."""
    out: dict[str, str] = {}
    body = text.split("\n---", 2)[-1] if text.startswith("---") else text
    for m in re.finditer(r"^##\s+(.+?)\s*$\n(.*?)(?=^##\s|\Z)", body, re.M | re.S):
        out[m.group(1).strip().lower()] = m.group(2)
    return out


def _find(secs: dict[str, str], *names: str) -> str:
    for k, v in secs.items():
        if any(k.startswith(n) for n in names):
            return v
    return ""


def is_template(line: str) -> bool:
    """True if a line is still an unfilled template slot (ellipsis or angle placeholder), not real text."""
    s = line.strip()
    if not s:
        return True
    if ANGLE_RX.search(s) and len(ANGLE_RX.sub("", s).strip(" -*·:|`")) < 12:
        return True
    words = re.sub(r"\*\*[^*]*\*\*|`[^`]*`|<[^>]*>|[…]|\.\.\.", " ", s)
    words = re.sub(r"(?i)\b(in|out|non-goals|risk|mitigation|rollback|given|when|then|ac-\d+|failure path|"
                   r"error handled|logged|performance|security|observability|revert pr|feature flag|test level|"
                   r"test name|file|unit|tests)\b", " ", words)
    real = re.findall(r"[A-Za-z][A-Za-z0-9_/.-]{1,}", words)
    return ("…" in s or "..." in s or ANGLE_RX.search(s) is not None) and len(real) < 3


def filled_lines(body: str) -> list[str]:
    """Lines of a section that hold real content (not headings, table rules or template slots)."""
    out = []
    for ln in body.splitlines():
        s = ln.strip()
        if not s or s.startswith(("|---", "|----", "<!--")) or re.fullmatch(r"\|?\s*AC\s*\|.*", s) or is_template(s):
            continue
        out.append(s)
    return out


def contract_parts(text: str) -> dict:
    """The parts of a contract planq cares about, with their real (non-template) lines."""
    secs = sections(text)
    scope = _find(secs, "scope")
    scope_in = [ln for ln in scope.splitlines() if re.match(r"\s*[-*]\s*(\*\*)?in\b", ln, re.I) or
                (ln.strip().startswith(("-", "*")) and not re.search(r"(?i)non-goals?|out:", ln))]
    non_goals = [ln for ln in scope.splitlines() if re.search(r"(?i)non-goals?|out\s*:", ln)]
    ng_extra = _find(secs, "non-goals", "out of scope")
    return {
        "goal": filled_lines(_find(secs, "goal", "objective")),
        "scope_in": filled_lines("\n".join(scope_in)),
        "non_goals": filled_lines("\n".join(non_goals) + "\n" + ng_extra),
        "approach": [x for x in filled_lines(_find(secs, "approach", "design")) if not re.match(r"(?i)-?\s*reuse / oss considered", x)],
        "test_plan": [x for x in filled_lines(_find(secs, "test plan", "tests")) if not x.startswith("| AC |")],
        "risks": filled_lines(_find(secs, "risks", "risk")),
        "steps": filled_lines(_find(secs, "steps", "implementation steps", "plan")),
        "dependencies": filled_lines(_find(secs, "dependencies")),
        "raw": text,
    }


# ------------------------------------------------------------------------------------------- checks
def _required(name: str, risk: str, profile: str) -> bool:
    need = REQUIRED[name]
    ri = RISKS.index(risk) if risk in RISKS else 1
    if profile == "fast" and name in {"non_goals", "test_plan", "risks", "steps"}:
        need = max(need, 3 if name in {"steps", "risks"} else 2)       # fast: steps/risks from L, test plan/non-goals from M
    if profile == "strict":
        need = max(0, need - 1)
    return ri >= need


def verify_is_targeted(cmd: str) -> bool:
    """A verify command proves one behaviour (names a test, file or check), not 'the whole suite passes'."""
    c = str(cmd or "").strip()
    if not c or WHOLE_SUITE_RX.search(c):
        return False
    return bool(TARGETED_RX.search(c)) or len(c.split()) >= 3


def lint_task(t: dict, all_tasks: dict | None = None, cfg: dict | None = None) -> dict:
    """Lint one task. Returns {task, risk, score, errors[], warnings[], checks{}}."""
    cfg = cfg or plan_cfg()
    profile = str((t.get("plan_profile") or cfg["profile"]))
    risk = str(t.get("risk_class") or "S").upper()
    risk = risk if risk in RISKS else "S"
    d = t["_dir"]
    text = (d / "contract.md").read_text(encoding="utf-8", errors="replace") if (d / "contract.md").exists() else ""
    parts = contract_parts(text)
    acc = (read_json(d / "acceptance.json", {}) or {}).get("criteria", []) or []
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, bool] = {}

    def need(name: str, ok: bool, msg: str, required: bool = True) -> None:
        if not required:
            if not ok:
                warnings.append(msg)
            return
        checks[name] = ok
        if not ok:
            errors.append(msg)

    title = str(t.get("title") or "")
    need("title", bool(title) and not ANGLE_RX.search(title), "title is still the template")
    need("goal", bool(parts["goal"]), "Goal is empty or still the template")
    need("scope_in", bool(parts["scope_in"]), "Scope 'In:' is empty or still the template (`- In: …`)")
    for sec, label in (("non_goals", "Non-goals"), ("test_plan", "Test plan"), ("risks", "Risks and rollback"), ("steps", "Steps")):
        req = _required(sec, risk, profile)
        need(sec, bool(parts[sec]), f"{label} is empty or still the template" +
             (f" (required for risk {risk}{', profile ' + profile if profile != 'standard' else ''})" if req else " (optional at this risk)"), req)
    if _required("approach", risk, profile):
        n = MIN_APPROACH.get(risk, 2)
        need("approach", len(parts["approach"]) >= n, f"Approach needs ≥{n} real bullets for risk {risk} (has {len(parts['approach'])})")
        if risk == "R":
            need("design_link", bool(re.search(r"ADR-\d{4}|design/|tech-design|\.md\b", "\n".join(parts["approach"]))),
                 "risk R: Approach must link an ADR or a design doc")
    elif not parts["approach"]:
        warnings.append("Approach is empty (optional at this risk, but builders drift without it)")
    if parts["risks"] and not re.search(r"(?i)rollback|revert|feature flag|kill switch", "\n".join(parts["risks"])):
        (errors if _required("risks", risk, profile) else warnings).append("Risks section has no rollback line")

    # acceptance criteria
    need("criteria_present", bool(acc), "acceptance.json has no criteria")
    from aidlc_lib import has_placeholder
    need("criteria_filled", bool(acc) and all(not has_placeholder(c.get("verify")) and not has_placeholder(c.get("ears"))
                                              and not is_template(str(c.get("ears", ""))) for c in acc),
         "acceptance criteria still hold template text")
    need("failure_path", any(c.get("kind") == "failure" for c in acc), "no failure-path criterion (kind: failure)")
    mn = MIN_CRITERIA[risk] if profile != "fast" else max(2, MIN_CRITERIA[risk] - 1)
    # ≥2 is a hard rule; more for bigger risk is advice (Thoughtworks: padding criteria to hit a number is spec bloat),
    # unless the team turns it on with plan.enforce_criteria_count: true (or profile strict).
    enforce = bool(cfg.get("enforce_criteria_count")) or profile == "strict"
    need("criteria_count", len(acc) >= (mn if enforce else 2), f"risk {risk} needs ≥{mn if enforce else 2} acceptance criteria (has {len(acc)})")
    if not enforce and len(acc) < mn:
        warnings.append(f"risk {risk}: usually ≥{mn} acceptance criteria (has {len(acc)})")
    ears_bad = [c.get("id") for c in acc if not re.search(r"\bSHALL\b", str(c.get("ears", "")), re.I)]
    if ears_bad:
        warnings.append(f"criteria without EARS 'SHALL': {', '.join(map(str, ears_bad))}")
    untargeted = [str(c.get("id")) for c in acc if not verify_is_targeted(c.get("verify"))]
    if untargeted:
        msg = (f"verify commands run a whole suite (or nothing) instead of naming the test for this criterion: "
               f"{', '.join(untargeted)}. Use e.g. `pytest tests/test_x.py::test_ac1` or `cargo test -p crate ac1_name`")
        hard = cfg.get("targeted_verify") == "error" or (cfg.get("targeted_verify") == "error-from-M" and RISKS.index(risk) >= 2
                                                          and profile != "fast")
        need("targeted_verify", False, msg) if hard else warnings.append(msg)
    else:
        checks["targeted_verify"] = True
    verifies = [str(c.get("verify", "")).strip() for c in acc]
    if len(set(verifies)) < len(verifies):
        warnings.append("two criteria share the same verify command, so one check cannot tell them apart")
    if RISKS.index(risk) >= 2 and not re.search(r"(?i)propert|hypothesis|fast-check|proptest|quickcheck|fuzz|integration|e2e|contract",
                                                 "\n".join(parts["test_plan"]) + json.dumps(acc)):
        warnings.append(f"risk {risk}: no property, integration or e2e test in the plan (Kiro / BCG: test the requirement, not only units)")

    # touches and dependencies
    touches = list(t.get("touches") or [])
    need("touches", bool(touches), "touches is empty: declare the files this task may change")
    coarse = [x for x in touches if COARSE_RX.match(x) or x in {"**", "*"}]
    if coarse:
        warnings.append(f"coarse touches {coarse}: tasks that share them cannot run in the same wave; name sub-folders or files")
    shared = [x for x in touches if x.split("/")[-1] in SHARED_FILES]
    if shared and t.get("parallel_safe") not in (False, "false"):
        warnings.append(f"touches shared file(s) {shared}: set parallel_safe: false or move the edit into its own small task")
    if len(touches) > 8:
        warnings.append(f"{len(touches)} touches: probably two tasks (split by vertical slice)")
    size = t.get("size_mandates")
    try:
        size_n = float(size)
    except (TypeError, ValueError):
        size_n = 1.0
    need("size", size_n <= 3, f"size {size} > 3 mandates: split it")
    if size_n >= 3 and RISKS.index(risk) >= 3:
        warnings.append("size 3 at risk L/R: consider a spike or a walking-skeleton task first")
    if all_tasks:
        known = set(all_tasks)
        missing = [x for x in t.get("blocked_by") or [] if x not in known]
        need("deps_known", not missing, f"blocked_by names unknown task(s): {missing}")

    score = round(100 * sum(checks.values()) / max(1, len(checks)))
    return {"task": t["id"], "risk": risk, "profile": profile, "score": score, "errors": errors, "warnings": warnings,
            "checks": checks}


def derived_dependencies(tasks: dict) -> list[dict]:
    """Pairs of open tasks whose touches overlap but have no dependency either way: they will be serialised in waves,
    and they are the usual source of merge conflicts and of one builder undoing another (drift). Suggest an order."""
    from core import match_any
    openish = {k: v for k, v in tasks.items() if v["status"] in {"draft", "ready"}}
    out = []
    ids = sorted(openish)

    def reach(a: str, b: str, seen: set | None = None) -> bool:
        seen = seen or set()
        for d in tasks.get(a, {}).get("blocked_by") or []:
            if d == b or (d not in seen and reach(d, b, seen | {d})):
                return True
        return False

    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            ta, tb = openish[a]["touches"], openish[b]["touches"]
            overlap = [x for x in ta if match_any(x.replace("**", "x/y").replace("*", "x"), tb)] + \
                      [x for x in tb if match_any(x.replace("**", "x/y").replace("*", "x"), ta)]
            if overlap and not reach(a, b) and not reach(b, a):
                out.append({"a": a, "b": b, "overlap": sorted(set(overlap))[:4],
                            "suggest": f"add `blocked_by: [{a}]` to {b}, or narrow touches so they do not overlap"})
    return out


def lint(ids: list[str] | None = None) -> list[dict]:
    tasks = load_all_tasks()
    sel = [tasks[i] for i in ids if i in tasks] if ids else [t for t in tasks.values() if t["status"] == "draft"]
    cfg = plan_cfg()
    return [lint_task(t, tasks, cfg) for t in sel]


def gate_errors(ids: list[str] | None = None) -> list[str]:
    """Errors that block Gate 1, one line each (used by plan --validate and approve plan)."""
    cfg = plan_cfg()
    out = []
    for r in lint(ids):
        if r["errors"]:
            out.append(f"{r['task']}: {r['errors'][0]}" + (f" (+{len(r['errors']) - 1} more: ./aidlc plan lint {r['task']})"
                                                           if len(r["errors"]) > 1 else ""))
        elif r["score"] < int(cfg["min_score"]):
            out.append(f"{r['task']}: plan depth {r['score']} < {cfg['min_score']}")
    return out


def run(args) -> int:
    rs = lint(args.ids or None)
    if getattr(args, "json", False):
        say(json.dumps(rs, indent=2))
        return 1 if any(r["errors"] for r in rs) else 0
    if not rs:
        say("No draft tasks to lint (name tasks: ./aidlc plan lint TASK-0001 …)")
        return 0
    for r in rs:
        mark = "✅" if not r["errors"] else "❌"
        say(f"{mark} {r['task']}  risk {r['risk']}  plan depth {r['score']}%  ({r['profile']} profile)")
        for e in r["errors"]:
            say(f"     ❌ {e}")
        for w in r["warnings"]:
            say(f"     ⚠️  {w}")
    deps = derived_dependencies(load_all_tasks())
    if deps:
        say(f"\nOverlapping touches with no dependency ({len(deps)}): these will be serialised and may conflict")
        for d in deps[:12]:
            say(f"   {d['a']} ↔ {d['b']}  {', '.join(d['overlap'])}  → {d['suggest']}")
    bad = sum(1 for r in rs if r["errors"])
    say(f"\n{len(rs) - bad}/{len(rs)} task(s) pass plan lint" + ("" if not bad else " · fill the sections above; templates never pass Gate 1"))
    return 1 if bad else 0


if __name__ == "__main__":      # pragma: no cover
    sys.exit(run(type("A", (), {"ids": sys.argv[1:], "json": False})()))
_ = AIDLC

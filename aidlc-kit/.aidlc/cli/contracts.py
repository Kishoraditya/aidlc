"""contracts.py: interface & compatibility contracts (API, events, messages, DB, CLI, config).

    aidlc contracts scan       discover contracts → current snapshot (elements per contract)
    aidlc contracts baseline   save the snapshot as the accepted baseline (.aidlc/intelligence/interfaces.json)
    aidlc contracts diff       compare current vs baseline (or --base <git ref>): breaking vs additive changes
    aidlc contracts check      gate: exit 1 if breaking changes exist without a migration plan for the task
    aidlc contracts testgen    generate a compatibility test that pins the baseline's public elements

Kinds: OpenAPI (JSON/YAML) · JSON Schema · Avro · AsyncAPI · Protobuf · GraphQL SDL · SQL DDL · CLI (argparse,
click, package.json bin) · configuration (.env.example). Consumers come from the module graph, CODEOWNERS and
``config.contracts.consumers``. A breaking change needs ``migration-plan.md`` in the task folder (or an
accepted ADR referenced by the task) before review/approval passes.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path, PurePosixPath

from core import AIDLC, ROOT, STATE, TASKS, git, load_config, now, project_files, read_json, say, write_json

BASELINE = AIDLC / "intelligence" / "interfaces.json"


def _text(f: str, ref: str | None = None) -> str:
    if ref:
        return git("show", f"{ref}:./{f}")
    p = ROOT / f
    try:
        return p.read_text(errors="replace") if p.is_file() and p.stat().st_size < 3_000_000 else ""
    except OSError:
        return ""


def _openapi(doc: dict) -> dict:
    """Elements of an OpenAPI doc: operations, required params, request/response properties."""
    el = {}
    comps = ((doc.get("components") or {}).get("schemas") or {}) if isinstance(doc, dict) else {}

    def props(schema, depth=0):
        if not isinstance(schema, dict) or depth > 3:
            return {}, []
        if "$ref" in schema:
            schema = comps.get(schema["$ref"].split("/")[-1], {})
        p = schema.get("properties") or {}
        return {k: (v.get("type") if isinstance(v, dict) else None) for k, v in p.items()}, schema.get("required") or []
    for path, ops in (doc.get("paths") or {}).items() if isinstance(doc, dict) else []:
        for method, op in (ops or {}).items():
            if method.lower() not in {"get", "post", "put", "patch", "delete", "head", "options"} or not isinstance(op, dict):
                continue
            key = f"{method.upper()} {path}"
            el[f"op:{key}"] = "operation"
            for prm in op.get("parameters") or []:
                if isinstance(prm, dict) and prm.get("required"):
                    el[f"reqparam:{key}:{prm.get('name')}"] = prm.get("in", "")
            body = (((op.get("requestBody") or {}).get("content") or {}).get("application/json") or {}).get("schema")
            ps, req = props(body)
            for r in req:
                el[f"reqfield:{key}:{r}"] = ps.get(r)
            for code, resp in (op.get("responses") or {}).items():
                sch = (((resp or {}).get("content") or {}).get("application/json") or {}).get("schema") if isinstance(resp, dict) else None
                rp, _ = props(sch)
                for k, t in rp.items():
                    el[f"respfield:{key}:{code}:{k}"] = t
    return el


def _jsonschema(doc: dict) -> dict:
    el = {}
    for k, v in (doc.get("properties") or {}).items() if isinstance(doc, dict) else []:
        el[f"prop:{k}"] = v.get("type") if isinstance(v, dict) else None
    for r in (doc.get("required") or []) if isinstance(doc, dict) else []:
        el[f"required:{r}"] = True
    return el


def _proto(txt: str) -> dict:
    el = {}
    for msg, body in re.findall(r"message\s+(\w+)\s*\{([^}]*)\}", txt):
        for typ, name, num in re.findall(r"(?:repeated\s+|optional\s+)?([\w.]+)\s+(\w+)\s*=\s*(\d+)", body):
            el[f"field:{msg}.{name}"] = f"{typ}#{num}"
    for svc, body in re.findall(r"service\s+(\w+)\s*\{([^}]*)\}", txt):
        for rpc in re.findall(r"rpc\s+(\w+)", body):
            el[f"rpc:{svc}.{rpc}"] = "rpc"
    return el


def _graphql(txt: str) -> dict:
    el = {}
    for kind, name, body in re.findall(r"\b(type|input|interface|enum)\s+(\w+)[^{]*\{([^}]*)\}", txt):
        for field in re.findall(r"^\s*(\w+)\s*(?:\([^)]*\))?\s*:\s*([\w!\[\]]+)", body, re.M):
            el[f"{kind}:{name}.{field[0]}"] = field[1]
        if kind == "enum":
            for v in re.findall(r"^\s*([A-Z_][A-Z0-9_]*)\s*$", body, re.M):
                el[f"enum:{name}.{v}"] = "value"
    return el


def _sql(txt: str) -> dict:
    el = {}
    for table, body in re.findall(r"(?is)create\s+table\s+(?:if\s+not\s+exists\s+)?[`\"]?(\w+)[`\"]?\s*\((.*?)\);", txt):
        for line in body.split(","):
            m = re.match(r"\s*[`\"]?(\w+)[`\"]?\s+(\w+)", line)
            if m and m.group(1).lower() not in {"primary", "foreign", "unique", "constraint", "check", "key", "index"}:
                nn = "notnull" if re.search(r"(?i)not\s+null", line) and not re.search(r"(?i)default", line) else ""
                el[f"column:{table}.{m.group(1)}"] = f"{m.group(2).lower()}{':' + nn if nn else ''}"
    for table, col, typ, rest in re.findall(r"(?i)alter\s+table\s+(\w+)\s+add\s+(?:column\s+)?(\w+)\s+(\w+)([^;]*);", txt):
        nn = "notnull" if re.search(r"(?i)not\s+null", rest) and not re.search(r"(?i)default", rest) else ""
        el[f"column:{table}.{col}"] = f"{typ.lower()}{':' + nn if nn else ''}"
    for table, col in re.findall(r"(?i)alter\s+table\s+(\w+)\s+drop\s+(?:column\s+)?(\w+)", txt):
        el.pop(f"column:{table}.{col}", None)
        el[f"dropped:{table}.{col}"] = "dropped"
    for table in re.findall(r"(?i)drop\s+table\s+(?:if\s+exists\s+)?(\w+)", txt):
        for k in [k for k in el if k.startswith(f"column:{table}.")]:
            el.pop(k)
        el[f"dropped:{table}"] = "dropped"
    return el


def _cli(txt: str) -> dict:
    el = {}
    for opt in re.findall(r"add_argument\(\s*['\"](--?[\w-]+)['\"]", txt):
        el[f"option:{opt}"] = "argparse"
    for opt in re.findall(r"@click\.option\(\s*['\"](--?[\w-]+)['\"]", txt):
        el[f"option:{opt}"] = "click"
    for cmd in re.findall(r"add_parser\(\s*['\"]([\w-]+)['\"]", txt):
        el[f"command:{cmd}"] = "argparse"
    for cmd in re.findall(r"@\w+\.command\(\s*(?:name\s*=\s*)?['\"]?([\w-]*)", txt):
        if cmd:
            el[f"command:{cmd}"] = "click"
    return el


def scan(ref: str | None = None) -> dict:
    """Snapshot every contract: {file: {kind, elements}}."""
    import tiny_yaml
    files = project_files() if not ref else [f for f in git("ls-tree", "-r", "--name-only", ref).splitlines()
                                              if not f.startswith((".aidlc/", ".claude/"))]
    out = {}
    for f in files:
        name = PurePosixPath(f).name.lower()
        kind, el = None, {}
        if re.search(r"(openapi|swagger)[^/]*\.(json|ya?ml)$", name) or re.search(r"asyncapi[^/]*\.(json|ya?ml)$", name):
            txt = _text(f, ref)
            doc = (json.loads(txt) if f.endswith(".json") else tiny_yaml.loads(txt)) if txt else {}
            if isinstance(doc, dict) and "asyncapi" in doc:
                kind = "asyncapi"
                for ch, spec in (doc.get("channels") or {}).items():
                    el[f"channel:{ch}"] = "channel"
                    for op in ("publish", "subscribe"):
                        msg = ((spec or {}).get(op) or {}).get("message") or {}
                        for k in ((msg.get("payload") or {}).get("properties") or {}):
                            el[f"payload:{ch}:{op}:{k}"] = "field"
            else:
                kind, el = "openapi", _openapi(doc if isinstance(doc, dict) else {})
        elif name.endswith(".schema.json") or "/schemas/" in f and name.endswith(".json"):
            try:
                kind, el = "jsonschema", _jsonschema(json.loads(_text(f, ref) or "{}"))
            except json.JSONDecodeError:
                continue
        elif name.endswith(".avsc"):
            try:
                doc = json.loads(_text(f, ref) or "{}")
                kind, el = "avro", {f"field:{x.get('name')}": str(x.get("type")) for x in doc.get("fields", []) if isinstance(x, dict)}
            except json.JSONDecodeError:
                continue
        elif name.endswith(".proto"):
            kind, el = "protobuf", _proto(_text(f, ref))
        elif name.endswith((".graphql", ".gql")):
            kind, el = "graphql", _graphql(_text(f, ref))
        elif name.endswith(".sql") and ("migration" in f or "schema" in name):
            kind, el = "sql", _sql(_text(f, ref))
        elif name == ".env.example":
            kind = "config"
            el = {f"env:{m}": "var" for m in re.findall(r"^\s*([A-Z][A-Z0-9_]*)\s*=", _text(f, ref), re.M)}
        elif name.endswith(".py") and re.search(r"(^|/)(cli|__main__|main|manage|commands?)\.py$", f):
            el = _cli(_text(f, ref))
            kind = "cli" if el else None
        if kind and el:
            out[f] = {"kind": kind, "elements": el}
    pkg = read_json(ROOT / "package.json", {}) if not ref else {}
    if isinstance((pkg or {}).get("bin"), dict):
        out["package.json#bin"] = {"kind": "cli", "elements": {f"command:{k}": "bin" for k in pkg["bin"]}}
    # SQL migrations are cumulative: fold into one schema view
    sql = {k: v for k, v in out.items() if v["kind"] == "sql"}
    if sql:
        merged = {}
        for f in sorted(sql):
            for k, v in sql[f]["elements"].items():
                if k.startswith("dropped:"):
                    tgt = k.split(":", 1)[1]
                    for c in [c for c in merged if c == f"column:{tgt}" or c.startswith(f"column:{tgt}.")]:
                        merged.pop(c)
                    merged[k] = v
                else:
                    merged.pop(f"dropped:{k.split(':', 1)[1]}", None)
                    merged[k] = v
            out.pop(f)
        out["(database schema)"] = {"kind": "sql", "elements": merged}
    return out


BREAKING_RULES = {
    "openapi": lambda k, old, new: (k.startswith(("op:", "respfield:")) and new is None) or (k.startswith(("reqparam:", "reqfield:")) and old is None and new is not None)
                                   or (old is not None and new is not None and old != new and not k.startswith("op:")),
    "jsonschema": lambda k, old, new: (k.startswith("prop:") and new is None) or (k.startswith("required:") and old is None and new) or (old and new and old != new),
    "protobuf": lambda k, old, new: new is None or (old is not None and new is not None and old != new),
    "graphql": lambda k, old, new: new is None or (old is not None and new is not None and old != new),
    "sql": lambda k, old, new: (k.startswith("column:") and new is None) or (k.startswith("dropped:") and old is None)
                               or (k.startswith("column:") and old is None and str(new).endswith(":notnull"))
                               or (k.startswith("column:") and old and new and old.split(":")[0] != new.split(":")[0]),
    "avro": lambda k, old, new: new is None or (old and new and old != new),
    "asyncapi": lambda k, old, new: new is None,
    "cli": lambda k, old, new: new is None,
    "config": lambda k, old, new: False,     # removing an env var is announced, not blocking
}


def diff(base: str | None = None, quiet: bool = False) -> dict:
    """Current contracts vs baseline (file) or vs a git ref."""
    cur = scan()
    if base:
        old = scan(base)
    else:
        b = read_json(BASELINE, None)
        old = (b or {}).get("contracts")
        if old is None:
            return {"baseline": None, "breaking": [], "additive": [], "removed_contracts": [], "note": "no baseline: run aidlc contracts baseline"}
    breaking, additive, removed = [], [], []
    for f in sorted(set(old) | set(cur)):
        o, n = old.get(f), cur.get(f)
        if o and not n:
            removed.append(f)
            breaking.append({"file": f, "kind": o["kind"], "element": "(whole contract)", "change": "removed"})
            continue
        if not o:
            additive.append({"file": f, "kind": n["kind"], "element": "(new contract)", "change": "added"})
            continue
        rule = BREAKING_RULES.get(n["kind"], lambda *_: False)
        for k in sorted(set(o["elements"]) | set(n["elements"])):
            ov, nv = o["elements"].get(k), n["elements"].get(k)
            if ov == nv:
                continue
            change = "removed" if nv is None else "added" if ov is None else f"changed {ov} → {nv}"
            (breaking if rule(k, ov, nv) else additive).append({"file": f, "kind": n["kind"], "element": k, "change": change})
    res = {"baseline": base or "file", "breaking": breaking, "additive": additive, "removed_contracts": removed, "ts": now()}
    if not quiet:
        for c in breaking:
            say(f"  ❌ BREAKING {c['kind']:<10} {c['file']}  {c['element']}  ({c['change']})")
        for c in additive[:30]:
            say(f"  ✅ additive {c['kind']:<10} {c['file']}  {c['element']}  ({c['change']})")
        say(f"{len(breaking)} breaking · {len(additive)} additive change(s)")
    return res


def consumers(file: str) -> list[str]:
    """Who depends on a contract: config map, CODEOWNERS, internal importers."""
    import intel
    cfgc = (load_config().get("contracts") or {}).get("consumers", {})
    out = list(cfgc.get(file, []))
    out += intel.owners_of(file, intel.load().get("ownership", []))
    return sorted(set(out))


def _task_from_branch() -> str:
    m = re.search(r"TASK-\d{4,}", git("rev-parse", "--abbrev-ref", "HEAD") or "")
    return m.group(0) if m else ""


def check() -> int:
    """Gate: breaking changes need a migration plan (task folder) or an accepted ADR referenced by the task."""
    import os
    r = diff(quiet=True)
    if r.get("baseline") is None:
        say("ℹ️  contracts: no baseline yet (run ./aidlc contracts baseline once it is accepted)")
        return 0
    if not r["breaking"]:
        say(f"✅ contracts compatible ({len(r['additive'])} additive change(s))")
        return 0
    tid = os.environ.get("AIDLC_TASK") or _task_from_branch()
    plan = TASKS / tid / "migration-plan.md" if tid else None
    contract_md = (TASKS / tid / "contract.md").read_text() if tid and (TASKS / tid / "contract.md").exists() else ""
    adr_ok = any((STATE / "decisions" / f"{a}.md").exists() and re.search(r"(?im)^status:\s*accepted|\*\*Status:\*\*\s*accepted",
                 (STATE / "decisions" / f"{a}.md").read_text()) for a in re.findall(r"ADR-\d{4}", contract_md))
    for c in r["breaking"]:
        who = consumers(c["file"])
        say(f"  ❌ BREAKING {c['file']} {c['element']} ({c['change']})" + (f" → consumers: {', '.join(who)}" if who else ""))
    if (plan and plan.exists() and plan.read_text().count("<") < 3) or adr_ok:
        say(f"✅ {len(r['breaking'])} breaking change(s) covered by {'migration-plan.md' if plan and plan.exists() else 'an accepted ADR'}")
        return 0
    say(f"❌ {len(r['breaking'])} breaking contract change(s) without a migration plan. Add .aidlc/state/tasks/{tid or 'TASK-####'}/migration-plan.md "
        "(versioning, consumers, deprecation window, rollout, rollback) or reference an accepted ADR.")
    return 1


def testgen() -> Path:
    """Compatibility test pinning the baseline's public elements (pytest, stdlib-only checks)."""
    b = read_json(BASELINE, None)
    if not b:
        raise SystemExit("❌ no baseline: run ./aidlc contracts baseline first")
    keep = {f: [k for k, _ in sorted(v["elements"].items()) if k.startswith(("op:", "respfield:", "prop:", "field:", "rpc:", "column:", "type:", "option:", "command:", "channel:"))]
            for f, v in b["contracts"].items()}
    out = ROOT / "tests" / "test_contract_compat.py"
    out.parent.mkdir(exist_ok=True)
    out.write_text('"""Generated by `aidlc contracts testgen`: the accepted public contract must stay available.\n'
                   'Regenerate after an accepted, versioned breaking change (with a migration plan)."""\n'
                   "import json, subprocess, sys\n\nBASELINE = " + json.dumps(keep, indent=1) + "\n\n\n"
                   "def test_contracts_keep_baseline_elements():\n"
                   "    sys.path.insert(0, '.aidlc/cli')\n    import contracts\n    cur = contracts.scan()\n    missing = []\n"
                   "    for f, elements in BASELINE.items():\n        have = set((cur.get(f) or {}).get('elements', {}))\n"
                   "        missing += [f'{f}: {e}' for e in elements if e not in have]\n"
                   "    assert not missing, 'contract elements removed: ' + '; '.join(missing[:20])\n")
    say(f"✅ compatibility test → {out.relative_to(ROOT).as_posix()} ({sum(len(v) for v in keep.values())} pinned elements)")
    return out


def cli(action: str, base: str | None) -> int:
    if action == "scan":
        cur = scan()
        for f, v in cur.items():
            say(f"  • {v['kind']:<10} {f}  ({len(v['elements'])} elements)")
        say(f"{len(cur)} contract(s)")
        return 0
    if action == "baseline":
        write_json(BASELINE, {"ts": now(), "git_sha": git("rev-parse", "HEAD"), "contracts": scan()})
        say(f"✅ contract baseline saved → {BASELINE.relative_to(ROOT).as_posix()} (accept via PR/ADR)")
        return 0
    if action == "diff":
        r = diff(base)
        return 1 if r["breaking"] else 0
    if action == "check":
        return check()
    testgen()
    return 0

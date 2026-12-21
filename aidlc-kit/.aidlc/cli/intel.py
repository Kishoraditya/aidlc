"""intel.py: Repository Intelligence: a machine-readable, maintained model of the repository.

    aidlc intel build      (re)generate .aidlc/intelligence/repository.json
    aidlc intel show [S]   print the model or one section
    aidlc intel check      exit 1 when the model is stale (structural files changed since it was built)

Sections: identity · languages · frameworks · build · entry_points · api · workers · consumers · data_model ·
migrations · db_access · tests · ci · infrastructure · config · integrations · security_boundaries ·
critical_workflows · ownership · deployment · constraints · debt.

It is generated deterministically from the code (regex/AST-free heuristics, stdlib only). A ``human`` section
(critical workflows, boundaries, notes) is preserved across rebuilds, so people can correct and extend it.
The pipeline refreshes it automatically when a task changes structural files; ``intel check`` runs in CI.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

from core import AIDLC, ROOT, STATE, git, load_config, match_any, now, project_files, read_json, redact, say, tracked_files, write_json

INTEL = AIDLC / "intelligence"
REPO_JSON = INTEL / "repository.json"
LANG_EXT = {".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript",
            ".go": "Go", ".rs": "Rust", ".java": "Java", ".kt": "Kotlin", ".cs": "C#", ".rb": "Ruby", ".php": "PHP", ".c": "C",
            ".cc": "C++", ".cpp": "C++", ".h": "C/C++ header", ".swift": "Swift", ".scala": "Scala", ".sql": "SQL", ".tf": "Terraform",
            ".sh": "Shell", ".vue": "Vue", ".svelte": "Svelte", ".dart": "Dart", ".ex": "Elixir", ".exs": "Elixir"}
FRAMEWORKS = {"django": "Django", "flask": "Flask", "fastapi": "FastAPI", "starlette": "Starlette", "celery": "Celery",
              "sqlalchemy": "SQLAlchemy", "pydantic": "Pydantic", "express": "Express", "next": "Next.js", "react": "React",
              "vue": "Vue", "@angular/core": "Angular", "@nestjs/core": "NestJS", "fastify": "Fastify", "koa": "Koa",
              "prisma": "Prisma", "@prisma/client": "Prisma", "typeorm": "TypeORM", "mongoose": "Mongoose", "svelte": "Svelte",
              "gin-gonic/gin": "Gin", "labstack/echo": "Echo", "spring-boot": "Spring Boot", "actix-web": "Actix", "axum": "Axum",
              "rails": "Rails", "laravel/framework": "Laravel", "pytest": "pytest", "jest": "Jest", "vitest": "Vitest",
              "playwright": "Playwright", "@playwright/test": "Playwright", "langchain": "LangChain", "langgraph": "LangGraph"}
INTEGRATIONS = {"stripe": "Stripe", "boto3": "AWS", "aws-sdk": "AWS", "@aws-sdk/client-s3": "AWS S3", "twilio": "Twilio",
                "sendgrid": "SendGrid", "@sendgrid/mail": "SendGrid", "openai": "OpenAI", "anthropic": "Anthropic",
                "@anthropic-ai/sdk": "Anthropic", "google-cloud-storage": "GCP Storage", "firebase-admin": "Firebase",
                "slack_sdk": "Slack", "@slack/web-api": "Slack", "sentry-sdk": "Sentry", "@sentry/node": "Sentry",
                "razorpay": "Razorpay", "paypalrestsdk": "PayPal", "redis": "Redis", "kafka-python": "Kafka", "kafkajs": "Kafka",
                "confluent-kafka": "Kafka", "pika": "RabbitMQ", "amqplib": "RabbitMQ", "elasticsearch": "Elasticsearch",
                "requests": "HTTP client", "httpx": "HTTP client", "axios": "HTTP client", "datadog": "Datadog", "posthog": "PostHog"}
API_RX = [
    ("flask/fastapi", re.compile(r"@\w+\.(route|get|post|put|patch|delete|api_route)\(\s*['\"]([^'\"]+)['\"](?:.*methods\s*=\s*\[([^\]]*)\])?")),
    ("django", re.compile(r"\b(?:re_)?path\(\s*r?['\"]([^'\"]*)['\"]\s*,\s*([\w.]+)")),
    ("express", re.compile(r"\b(?:app|router|server)\.(get|post|put|patch|delete|all|use)\(\s*['\"`]([^'\"`]+)['\"`]")),
    ("spring", re.compile(r"@(Get|Post|Put|Patch|Delete|Request)Mapping\(\s*(?:value\s*=\s*)?['\"]([^'\"]+)['\"]")),
    ("go", re.compile(r"\b(?:HandleFunc|Handle|GET|POST|PUT|PATCH|DELETE)\(\s*\"([^\"]+)\"")),
    ("nest", re.compile(r"@(Get|Post|Put|Patch|Delete)\(\s*['\"]([^'\"]*)['\"]")),
]
WORKER_RX = re.compile(r"@(?:\w+\.)?(task|shared_task|periodic_task)\b|new\s+Worker\(|\bschedule\.every\b|@Scheduled\b|cron\s*\(|\bdramatiq\.actor\b|@app\.on_event\(\"startup\"\)")
CONSUMER_RX = re.compile(r"KafkaConsumer\(|\.subscribe\(\s*\[?['\"]|@KafkaListener|receive_message\(|basic_consume\(|consumer\.run\(|@SqsListener|PubSub|\.on\(\s*['\"]message['\"]")
ENTRY_RX = re.compile(r"if\s+__name__\s*==\s*['\"]__main__['\"]|^package\s+main\b|^func\s+main\(\)|public\s+static\s+void\s+main\(|^fn\s+main\(\)", re.M)
ORM_RX = [("SQLAlchemy", re.compile(r"class\s+(\w+)\([^)]*\b(Base|DeclarativeBase|db\.Model)\b")),
          ("Django", re.compile(r"class\s+(\w+)\([^)]*models\.Model\)")),
          ("Prisma", re.compile(r"^model\s+(\w+)\s*\{", re.M)),
          ("TypeORM", re.compile(r"@Entity\([^)]*\)\s*(?:export\s+)?class\s+(\w+)")),
          ("JPA", re.compile(r"@Entity[\s\S]{0,80}?class\s+(\w+)")),
          ("Mongoose", re.compile(r"new\s+(?:mongoose\.)?Schema\(")),
          ("Pydantic", re.compile(r"class\s+(\w+)\(BaseModel\)"))]
URL_RX = re.compile(r"https?://([a-z0-9.-]+\.[a-z]{2,})", re.I)
STRUCTURAL = ["**/package.json", "**/pyproject.toml", "**/requirements*.txt", "**/go.mod", "**/Cargo.toml", "**/pom.xml",
              "**/build.gradle*", "**/Dockerfile*", "**/*compose*.y*ml", "**/*.tf", "**/k8s/**", "**/migrations/**",
              ".github/workflows/*", ".gitlab-ci.yml", "**/urls.py", "**/routes/**", "**/routers/**", "**/*router*",
              "**/main.py", "**/app.py", "**/manage.py", "**/server.*", "**/index.ts", "**/index.js", "**/main.go",
              "**/openapi*", "**/*.proto", "**/schema.prisma", "**/models.py", "**/models/**", ".github/CODEOWNERS", "CODEOWNERS"]


def _read(f: str, limit: int = 400_000) -> str:
    p = ROOT / f
    try:
        return p.read_text(errors="replace")[:limit] if p.stat().st_size < 2_000_000 else ""
    except OSError:
        return ""


def structural_hash(files: list[str]) -> str:
    """Hash of the structural inputs: when it changes, the model is stale."""
    h = hashlib.sha256()
    for f in sorted(x for x in files if match_any(x, STRUCTURAL)):
        p = ROOT / f
        if p.is_file():
            h.update(f.encode())
            h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()[:16]


def _codeowners(files: set[str]) -> list[dict]:
    for f in (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"):
        if f in files:
            out = []
            for line in _read(f).splitlines():
                line = line.split("#", 1)[0].strip()
                if line and len(line.split()) >= 2:
                    pat, *owners = line.split()
                    out.append({"pattern": pat, "owners": owners})
            return out
    return []


def owners_of(path: str, rules: list[dict]) -> list[str]:
    """CODEOWNERS semantics: last matching rule wins."""
    hit = []
    for r in rules:
        pat = r["pattern"].lstrip("/")
        g = pat + "**" if pat.endswith("/") else pat
        if match_any(path, [g, f"**/{g}", g.rstrip("*") + "**"]) or pat == "*":
            hit = r["owners"]
    return hit


def build(quiet: bool = False) -> dict:
    """Generate the repository model."""
    import analyze as an
    import ecosystems as eco
    files = [f for f in project_files() if not f.startswith(("node_modules/", ".git/"))]
    fset = set(files)
    deps = an.parse_dependencies(files)
    dep_names = {d["name"].lower() for d in deps}
    langs = Counter(LANG_EXT[PurePosixPath(f).suffix] for f in files if PurePosixPath(f).suffix in LANG_EXT)
    loc = Counter()
    code_files = [f for f in files if PurePosixPath(f).suffix in LANG_EXT]
    api, workers, consumers, entry, models, ext_hosts, db_access = [], [], [], [], [], Counter(), Counter()
    for f in code_files[:6000]:
        txt = _read(f)
        if not txt:
            continue
        loc[LANG_EXT[PurePosixPath(f).suffix]] += txt.count("\n")
        for ln_no, line in enumerate(txt.splitlines(), 1):
            if len(line) > 400:
                continue
            for kind, rx in API_RX:
                m = rx.search(line)
                if m:
                    g = m.groups()
                    if kind == "flask/fastapi":
                        method = (g[0] if g[0] not in {"route", "api_route"} else (g[2] or "GET")).upper().replace("'", "").replace('"', "")
                        api.append({"method": method, "path": g[1], "file": f, "line": ln_no, "framework": kind})
                    elif kind == "django":
                        if "urls" in f:
                            api.append({"method": "ANY", "path": "/" + g[0].lstrip("^/").rstrip("$"), "file": f, "line": ln_no, "view": g[1], "framework": kind})
                    elif kind == "express":
                        if g[0] != "use" or g[1].startswith("/"):
                            api.append({"method": g[0].upper(), "path": g[1], "file": f, "line": ln_no, "framework": kind})
                    elif kind in {"spring", "nest"}:
                        api.append({"method": g[0].upper().replace("REQUEST", "ANY"), "path": g[1] or "/", "file": f, "line": ln_no, "framework": kind})
                    elif kind == "go" and g[0].startswith("/"):
                        api.append({"method": "ANY", "path": g[0], "file": f, "line": ln_no, "framework": kind})
                    break
            if WORKER_RX.search(line):
                workers.append({"file": f, "line": ln_no, "match": line.strip()[:80]})
            if CONSUMER_RX.search(line):
                consumers.append({"file": f, "line": ln_no, "match": line.strip()[:80]})
            for h in URL_RX.findall(line):
                h = h.lower()
                if not re.search(r"(localhost|example\.(com|org)|schema|w3\.org|github\.com/|json-schema|xmlns|apache\.org)", h):
                    ext_hosts[h] += 1
        if ENTRY_RX.search(txt):
            entry.append({"file": f, "kind": "main"})
        for orm, rx in ORM_RX:
            for m in rx.finditer(txt):
                models.append({"orm": orm, "name": m.group(1) if m.groups() else "schema", "file": f})
        for lib in ("SELECT ", "INSERT INTO", "UPDATE ", "DELETE FROM", ".query(", ".execute(", "session.", "objects.filter", "findMany(", "prisma."):
            if lib in txt:
                db_access[lib.strip(" .(")] += txt.count(lib)
    # entry points from manifests
    pkg = read_json(ROOT / "package.json", {}) or {}
    for k in ("main", "module"):
        if pkg.get(k):
            entry.append({"file": pkg[k], "kind": f"package.json {k}"})
    for name, target in (pkg.get("bin") or {}).items() if isinstance(pkg.get("bin"), dict) else []:
        entry.append({"file": target, "kind": f"bin:{name}"})
    for s in ("start", "dev", "serve"):
        if s in (pkg.get("scripts") or {}):
            entry.append({"file": "package.json", "kind": f"script:{s}", "cmd": pkg["scripts"][s]})
    pyproj = _read("pyproject.toml") if "pyproject.toml" in fset else ""
    m = re.search(r"\[project\.scripts\]([\s\S]*?)(\n\[|\Z)", pyproj)
    for line in (m.group(1).splitlines() if m else []):
        if "=" in line:
            k, v = line.split("=", 1)
            entry.append({"file": "pyproject.toml", "kind": f"console_script:{k.strip()}", "target": v.strip().strip('"')})
    for f in files:
        name = PurePosixPath(f).name
        if name in {"manage.py", "wsgi.py", "asgi.py", "Procfile"} or re.match(r"Dockerfile", name):
            if name.startswith("Dockerfile"):
                cmdm = re.findall(r"^(?:CMD|ENTRYPOINT)\s+(.+)$", _read(f), re.M)
                entry.append({"file": f, "kind": "container", "cmd": cmdm[-1][:120] if cmdm else None})
            else:
                entry.append({"file": f, "kind": name})
    # infrastructure
    infra = {"docker": [f for f in files if PurePosixPath(f).name.startswith("Dockerfile")],
             "compose_services": [s["name"] for s in eco.compose_services(files)],
             "kubernetes": [], "terraform": [], "helm": [f for f in files if f.endswith("Chart.yaml")], "serverless": [f for f in files if f.startswith("serverless.")]}
    for f in files:
        if f.endswith(".tf"):
            infra["terraform"] += [f"{a}.{b}" for a, b in re.findall(r'^resource\s+"([\w-]+)"\s+"([\w-]+)"', _read(f), re.M)]
        elif re.search(r"\.ya?ml$", f) and ("k8s" in f or "kubernetes" in f or "deploy" in f or "manifests" in f):
            for kind, name in re.findall(r"^kind:\s*(\w+)[\s\S]*?^\s*name:\s*([\w.-]+)", _read(f), re.M):
                infra["kubernetes"].append(f"{kind}/{name}")
    # tests
    test_files = [f for f in code_files if re.search(r"(^|/)(tests?|__tests__|spec)/|_test\.|\.test\.|\.spec\.|(^|/)test_", f)]
    tdirs = Counter(f.split("/")[0] for f in test_files)
    tframes = sorted({FRAMEWORKS[d] for d in dep_names if d in FRAMEWORKS and FRAMEWORKS[d] in {"pytest", "Jest", "Vitest", "Playwright"}}
                     | ({"go test"} if any(f.endswith("_test.go") for f in files) else set()))
    # ci
    import ci as cimod
    ci_model = cimod.inspect(quiet=True)
    # config
    env_vars = an.env_vars(files)
    config_files = [f for f in files if re.search(r"(^|/)(config|settings)(/|\.py$|\.ya?ml$|\.json$|\.toml$)|\.env\.example$|application\.(ya?ml|properties)$", f)]
    rules = _codeowners(fset)
    cfg = load_config()
    risk_paths = sorted({f.split("/")[0] + "/" + f.split("/")[1] if "/" in f else f for f in files if match_any(f, [r["pattern"] for r in cfg["risk_rules"] if r["class"] == "R"])})[:40]
    sec = sorted({re.sub(r"/[^/]+$", "/", f) for f in files if re.search(r"(^|/)(auth|security|permissions?|iam|acl|middleware|crypto|secrets?)(/|\.|_)", f, re.I)})[:30]
    groups = defaultdict(list)
    for a in api:
        groups[a["file"].split("/")[0] if "/" in a["file"] else "(root)"].append(f"{a['method']} {a['path']}")
    previous = read_json(REPO_JSON, {}) or {}
    debt = read_json(STATE / "tech-debt.json", {"items": []}) or {"items": []}
    adrs = []
    for p in sorted((STATE / "decisions").glob("ADR-*.md")) if (STATE / "decisions").exists() else []:
        t = p.read_text()
        if re.search(r"(?im)^status:\s*accepted", t) or "**Status:** accepted" in t:
            title = re.search(r"^#\s+(.+)$", t, re.M)
            adrs.append({"adr": p.stem, "title": title.group(1) if title else p.stem})
    remote = re.sub(r"//[^@/]+@", "//", git("remote", "get-url", "origin") or "")
    model = {
        "_doc": "Repository Intelligence (generated by `aidlc intel build`; edit only the `human` section). See process/32.",
        "generated": now(), "structural_hash": structural_hash(files), "git_sha": git("rev-parse", "HEAD"),
        "identity": {"name": ROOT.name, "remote": remote, "default_branch": cfg["base_branch"], "files": len(files),
                     "loc": dict(loc.most_common())},
        "languages": dict(langs.most_common()),
        "frameworks": sorted({FRAMEWORKS[d] for d in dep_names if d in FRAMEWORKS}),
        "ecosystems": [{k: e[k] for k in ("name", "install", "build", "test", "lint", "typecheck")} for e in eco.detect(files)],
        "build": {"make_targets": re.findall(r"^([\w-]+):", _read("Makefile"), re.M)[:40] if "Makefile" in fset else [],
                  "scripts": sorted((pkg.get("scripts") or {}).keys())},
        "entry_points": entry[:60],
        "api": {"endpoints": api[:400], "count": len(api), "by_area": {k: v[:30] for k, v in groups.items()}},
        "workers": workers[:60], "consumers": consumers[:60],
        "data_model": {"orm_models": models[:200], "sql_tables": re.findall(r"(?i)create\s+table\s+(?:if\s+not\s+exists\s+)?[`\"]?(\w+)", " ".join(_read(f) for f in files if f.endswith(".sql")))[:200]},
        "migrations": sorted({re.sub(r"/[^/]+$", "", f) for f in files if "/migrations/" in f or f.startswith("migrations/") or "alembic/versions" in f}),
        "db_access": dict(db_access.most_common(10)),
        "tests": {"files": len(test_files), "dirs": dict(tdirs.most_common(8)), "frameworks": tframes,
                  "ratio": round(len(test_files) / max(1, len(code_files) - len(test_files)), 2)},
        "ci": ci_model,
        "infrastructure": infra,
        "config": {"env_vars": sorted(env_vars.keys()), "files": config_files[:40]},
        "integrations": {"sdks": sorted({INTEGRATIONS[d] for d in dep_names if d in INTEGRATIONS}),
                         "external_hosts": [h for h, _ in ext_hosts.most_common(25)]},
        "security_boundaries": {"high_risk_paths": risk_paths, "auth_and_security_modules": sec},
        "critical_workflows": [{"area": k, "endpoints": len(v), "sample": v[:5]} for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:10]],
        "ownership": rules,
        "deployment": {"targets": sorted({x for x in ["kubernetes" if infra["kubernetes"] or infra["helm"] else None,
                                                     "terraform" if infra["terraform"] else None,
                                                     "containers" if infra["docker"] else None,
                                                     "serverless" if infra["serverless"] else None] if x}),
                       "workflows": [w["file"] for w in ci_model.get("workflows", []) if re.search(r"deploy|release|cd", w["file"] + " ".join(w.get("jobs", {}).keys()), re.I)]},
        "constraints": {"fitness": cfg["fitness"], "accepted_adrs": adrs},
        "debt": [{"title": d.get("title"), "area": d.get("area")} for d in debt.get("items", [])][:40],
        "human": previous.get("human") or {"critical_workflows": [], "boundaries": [], "notes": []},
    }
    model = json.loads(redact(json.dumps(model)))
    write_json(REPO_JSON, model)
    if not quiet:
        say(f"✅ repository intelligence → {REPO_JSON.relative_to(ROOT).as_posix()}")
        say(f"   languages: {', '.join(f'{k} {v}' for k, v in list(model['languages'].items())[:5]) or '-'}")
        say(f"   frameworks: {', '.join(model['frameworks']) or '-'} · endpoints: {len(api)} · workers: {len(workers)} · consumers: {len(consumers)}")
        say(f"   entry points: {len(entry)} · ORM models: {len(models)} · tests: {len(test_files)} files · CI: {ci_model.get('provider') or 'none'}")
        say(f"   integrations: {', '.join(model['integrations']['sdks']) or '-'} · owners rules: {len(rules)}")
    return model


def load() -> dict:
    """The current model (building it if missing)."""
    return read_json(REPO_JSON, None) or build(quiet=True)


def check() -> int:
    """Stale when structural inputs changed since the model was built."""
    m = read_json(REPO_JSON, None)
    if not m:
        say("❌ no repository intelligence yet: run ./aidlc intel build")
        return 1
    cur = structural_hash(project_files())
    if cur != m.get("structural_hash"):
        say(f"❌ repository intelligence is stale (structure changed since {m.get('generated')}): run ./aidlc intel build")
        return 1
    say(f"✅ repository intelligence is current ({m.get('generated')})")
    return 0


def for_files(paths: list[str]) -> dict:
    """The slice of the model relevant to some files (used by context packages and impact analysis)."""
    m = load()
    ps = set(paths)
    return {"endpoints": [e for e in m.get("api", {}).get("endpoints", []) if e["file"] in ps][:40],
            "entry_points": [e for e in m.get("entry_points", []) if e.get("file") in ps],
            "workers": [w for w in m.get("workers", []) if w["file"] in ps],
            "consumers": [c for c in m.get("consumers", []) if c["file"] in ps],
            "models": [x for x in m.get("data_model", {}).get("orm_models", []) if x["file"] in ps],
            "owners": sorted({o for p in paths for o in owners_of(p, m.get("ownership", []))})}


def show(section: str | None = None) -> None:
    m = load()
    say(json.dumps(m.get(section) if section else {k: v for k, v in m.items() if k not in {"api"}} | {"api": {"count": m["api"]["count"]}}, indent=2)[:20000])

"""context.py: task-specific context packages (minimum sufficient context, with full provenance).

A package has the 11 sections agents need: Objective, Scope, Dependencies, Architecture, Files, Standards,
Contracts, Tests, Risks, Evidence, Completion. Every item carries:
  * ``score``      relevance 0..1 (deterministic heuristics, see SCORES)
  * ``source``     where it came from (path / ADR / human / enterprise doc)
  * ``tier``       instruction-source tier (human > adr > process > contract > enterprise > project > code > inference)
  * ``sha`` / ``modified``   git provenance, so staleness can be judged
  * ``inline``     whether content is embedded (within budget) or listed as "load on demand"
Conflicts and stale context are detected and reported at the top of the package.

Context isolation ≠ knowledge isolation: shared contracts, accepted decisions, dependency outcomes and
reusable project knowledge (facts) relevant to the task are always included as summaries.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from core import (AIDLC, ROOT, STATE, est_tokens, event, git, load_all_tasks, load_config, match_any, now,
                  read_frontmatter, read_json, tracked_files, write_json)
from aidlc_lib import has_placeholder  # noqa: E402

SCORES = {"pack": 1.0, "touches": 0.95, "contract": 0.85, "acceptance": 1.0, "dependency": 0.8, "adr": 0.75,
          "standard": 0.7, "architecture": 0.65, "fact": 0.6, "same_dir": 0.55, "importer": 0.5, "test": 0.7}
TIER = ["human", "adr", "process", "contract", "enterprise", "project", "code", "inference"]
KNOWLEDGE = STATE / "knowledge" / "facts.jsonl"


def _sections(md: str) -> dict[str, str]:
    """Split markdown into {heading: body} (## and ### levels)."""
    out, cur, buf = {}, "_preamble", []
    for line in md.splitlines():
        m = re.match(r"^#{2,3}\s+(.*)", line)
        if m:
            out[cur] = "\n".join(buf).strip()
            cur, buf = m.group(1).strip(), []
        else:
            buf.append(line)
    out[cur] = "\n".join(buf).strip()
    return out


def _prov(path: str) -> dict:
    """Git provenance for a path."""
    info = git("log", "-1", "--format=%h|%cI", "--", path)
    sha, _, when = info.partition("|")
    return {"sha": sha or "uncommitted", "modified": when or ""}


def _days_since(iso: str) -> int | None:
    try:
        return (datetime.now(timezone.utc) - datetime.fromisoformat(iso.replace("Z", "+00:00"))).days
    except ValueError:
        return None


def _keywords(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z0-9_]{3,}", text.lower())} - {
        "this", "that", "with", "from", "task", "should", "will", "into", "when", "then", "shall", "have", "must"}


def _expand(globs: list[str], files: list[str]) -> list[str]:
    return [f for f in files if match_any(f, globs)] if globs else []


def _contract_text(tdir: Path) -> tuple[dict, dict]:
    c = (tdir / "contract.md").read_text()
    return read_frontmatter(tdir / "contract.md"), _sections(re.sub(r"^---.*?---", "", c, flags=re.S))


def facts_for(keywords: set[str], limit: int = 15) -> list[dict]:
    """Reusable project knowledge relevant to the task (keyword overlap), flagging expired facts."""
    if not KNOWLEDGE.exists():
        return []
    out = []
    for line in KNOWLEDGE.read_text().splitlines():
        if not line.strip():
            continue
        f = json.loads(line)
        overlap = len(keywords & _keywords(f["fact"] + " " + " ".join(f.get("tags", []))))
        if overlap:
            f["expired"] = bool(f.get("expires") and f["expires"] < now()[:10])
            f["_overlap"] = overlap
            out.append(f)
    return sorted(out, key=lambda x: -x["_overlap"])[:limit]


def build_package(tid: str, budget: int | None = None, write: bool = True) -> dict:
    """Assemble the task context package (JSON + Markdown) under the token budget."""
    cfg = load_config()
    budget = budget or int(cfg["budgets"]["context_tokens"])
    tasks = load_all_tasks()
    t = tasks[tid]
    tdir: Path = t["_dir"]
    fm, sec = _contract_text(tdir)
    files = tracked_files()
    kw = _keywords(str(fm.get("title", "")) + " " + sec.get(next((k for k in sec if k.lower().startswith("goal")), ""), "")
                   + " " + " ".join(t["touches"]))
    items: list[dict] = []
    warnings: list[str] = []

    def add(section, source, score, text="", kind="file", tier="project", inline_ok=True, **extra):
        items.append({"section": section, "source": source, "score": round(score, 2), "kind": kind, "tier": tier,
                      "text": text, "tokens": est_tokens(text) if text else 0, "inline_ok": inline_ok, **extra})

    # Objective / Scope / Completion from the contract (always inline)
    goal = next((v for k, v in sec.items() if k.lower().startswith("goal")), "")
    scope = next((v for k, v in sec.items() if k.lower().startswith("scope")), "")
    add("Objective", f"{tid}/contract.md#goal", 1.0, goal or "(goal missing in contract)", "spec", "contract")
    add("Scope", f"{tid}/contract.md#scope", 1.0, scope + f"\n\nMay modify (touches): {', '.join(t['touches']) or '— (set touches!)'}",
        "spec", "contract")
    if not t["touches"]:
        warnings.append("contract has no `touches:`, so conflict detection and file scoping are disabled")

    # Dependencies: outcomes, not history (knowledge without noise)
    for dep in t["blocked_by"]:
        d = tasks.get(dep)
        if not d:
            warnings.append(f"CONFLICT: dependency {dep} does not exist")
            continue
        ver = read_json(d["_dir"] / "verification.json", {}) or {}
        ho = read_json(d["_dir"] / "handoff.json", {}) or {}
        summary = (f"{dep} '{d.get('title')}', status={d['status']}, verified={ver.get('verified', False)} "
                   f"@ {str(ver.get('tree', ''))[:8]}. Touches: {', '.join(d['touches'])}. "
                   f"Outcome: {ho.get('state_summary', '—')}")
        add("Dependencies", f"{dep}", SCORES["dependency"], summary, "dependency", "project")
        if d["status"] not in {"integrated", "done"}:
            warnings.append(f"dependency {dep} is '{d['status']}', not integrated yet")

    # Architecture: relevant sections only
    arch = STATE / "architecture.md"
    if arch.exists():
        for head, body in _sections(arch.read_text()).items():
            overlap = len(kw & _keywords(head + " " + body))
            touched_dirs = {PurePosixPath(g.split("*")[0]).as_posix().rstrip("/") for g in t["touches"]}
            mentions = any(td and td in body for td in touched_dirs)
            if overlap or mentions:
                add("Architecture", f"architecture.md#{head}", min(1.0, SCORES["architecture"] + 0.05 * overlap + (0.2 if mentions else 0)),
                    body[:3000], "architecture", "project", **_prov(".aidlc/state/architecture.md"))
    # ADRs: referenced by the contract or mentioning touched paths; conflicts if not accepted
    contract_raw = (tdir / "contract.md").read_text()
    for adr in sorted((STATE / "decisions").glob("ADR-*.md")) if (STATE / "decisions").exists() else []:
        afm = read_frontmatter(adr)
        aid = str(afm.get("id") or adr.stem[:8])
        body = adr.read_text()
        referenced = aid in contract_raw
        relevant = referenced or any(PurePosixPath(g.split("*")[0]).as_posix() in body for g in t["touches"] if g.split("*")[0])
        if relevant:
            status = str(afm.get("status", "")).split("#")[0].strip()
            add("Architecture", f"decisions/{adr.name}", SCORES["adr"] + (0.2 if referenced else 0),
                _sections(body).get("Decision", "")[:1500], "adr", "adr", status=status, **_prov(f".aidlc/state/decisions/{adr.name}"))
            if status not in {"accepted"}:
                warnings.append(f"CONFLICT: {aid} is '{status}' (not accepted) but is relied on by this task")

    # Files: context pack + touches + same dir + importers (on demand)
    pack = (tdir / "context-pack.md").read_text() if (tdir / "context-pack.md").exists() else ""
    psec = _sections(pack)
    for head, body in psec.items():
        h = head.lower()
        if "not load" in h:
            continue
        on_demand = h.startswith(("reference", "expanded"))
        for p in re.findall(r"`([^`\s]+)`", body):
            rel = p.split("→")[0].strip()
            if "…" in rel or "<" in rel or not re.search(r"/|\.(py|ts|tsx|js|jsx|go|rs|java|sql|md|json|ya?ml|toml)$", rel):
                continue
            if (ROOT / rel).is_file():
                add("Files", rel, SCORES["importer"] if on_demand else SCORES["pack"], "", "file",
                    "process" if rel.startswith(".aidlc/process") else "code", inline_ok=not on_demand, **_prov(rel))
            elif not rel.startswith(".aidlc/") and "TASK-" not in rel:
                warnings.append(f"STALE: context-pack lists '{rel}', which does not exist")
    touched = _expand(t["touches"], files)
    for f in touched:
        add("Files", f, SCORES["touches"], "", "file", "code", **_prov(f))
    graph = read_json(STATE / "analysis" / "module-graph.json", {}) or {}
    importers = sorted({a for a, bs in graph.items() for b in bs if b in touched and a not in touched})
    for f in importers[:20]:
        add("Files", f, SCORES["importer"], "", "file", "code", inline_ok=False, note="imports a touched file (impact)")

    # Contracts
    for f in files:
        if match_any(f, cfg["contracts_globs"]) and (f in touched or any(k in f.lower() for k in kw) or f in contract_raw):
            add("Contracts", f, SCORES["contract"], "", "contract", "contract", **_prov(f))

    # Standards (enterprise + project conventions) filtered by the task's file types
    exts = {PurePosixPath(f).suffix for f in touched} or {PurePosixPath(g).suffix for g in t["touches"]}
    area = {"frontend" if exts & {".tsx", ".jsx", ".css", ".scss", ".vue", ".svelte", ".html"} else None,
            "backend" if exts & {".py", ".go", ".java", ".rs", ".cs", ".rb", ".ts", ".js"} else None,
            "data" if exts & {".sql"} else None, "infra" if exts & {".tf", ".yml", ".yaml"} else None, "all"} - {None}
    ent = ROOT / cfg["enterprise"]["path"]
    for doc in sorted(ent.glob("*.md")) if ent.exists() else []:
        dfm = read_frontmatter(doc)
        applies = set(dfm.get("applies_to") or ["all"]) if isinstance(dfm.get("applies_to"), list) else {"all"}
        if applies & area:
            body = re.sub(r"^---.*?---", "", doc.read_text(), flags=re.S).strip()
            if "<fill" in body and body.count("<fill") > 5:
                continue  # unfilled template, so skip
            add("Standards", f"enterprise/{doc.name}", SCORES["standard"], body[:2500], "standard", "enterprise",
                **_prov(os.path.relpath(doc, ROOT)))     # linked enterprise repos live outside the repo
            rb = str(dfm.get("review_by") or "")
            if rb and rb < now()[:10]:
                warnings.append(f"STALE: enterprise/{doc.name} review_by {rb} has passed. Confirm it's still valid")
    pc = STATE / "project-context.md"
    if pc.exists():
        conv = _sections(pc.read_text()).get("Conventions", "")
        if conv:
            add("Standards", "project-context.md#Conventions", SCORES["standard"], conv, "standard", "project")

    # Scoped instructions (nested AGENTS.md, path-scoped agent rules) that apply to the files of this task
    try:
        import instructions as ins
        all_ins = ins.discover()
        targets = touched or [g.split("*")[0].rstrip("/") or "." for g in t["touches"]] or ["."]
        seen_ins = set()
        for tgt in targets[:40]:
            for i in ins.applicable(tgt, None, all_ins):
                if i["path"] in seen_ins or i["pointer"] or i["kind"] in {"constitution", "enterprise"} or i["path"] == "AGENTS.md":
                    continue
                seen_ins.add(i["path"])
                body = (ROOT / i["path"]).read_text(errors="replace")[:2000]
                add("Standards", i["path"], SCORES["standard"] + 0.05 * (4 - min(i["tier"], 4)), body, "standard", "project",
                    scope=i["scope_dir"] or ",".join(i["globs"]), **_prov(i["path"]))
    except Exception as e:  # never block context on an optional analyser
        warnings.append(f"instruction resolution unavailable: {e}")

    # Repository map (machine-readable intelligence) for the touched files
    try:
        import intel
        sl = intel.for_files(touched)
        lines = [f"- endpoint {e['method']} {e['path']} ({e['file']}:{e['line']})" for e in sl["endpoints"][:15]]
        lines += [f"- entry point {e['file']} ({e['kind']})" for e in sl["entry_points"][:5]]
        lines += [f"- worker {w['file']}:{w['line']}" for w in sl["workers"][:5]] + [f"- consumer {c['file']}:{c['line']}" for c in sl["consumers"][:5]]
        lines += [f"- data model {m['orm']}:{m['name']} ({m['file']})" for m in sl["models"][:10]]
        if sl["owners"]:
            lines.append(f"- owners: {', '.join(sl['owners'])}")
        if lines:
            add("Architecture", ".aidlc/intelligence/repository.json", SCORES["architecture"] + 0.1, "\n".join(lines), "architecture", "project")
    except Exception as e:
        warnings.append(f"repository intelligence unavailable: {e}")

    # Execution boundaries (capabilities + budgets + contract), when generated
    capf, budf = read_json(tdir / "capabilities.json"), read_json(tdir / "budget.json")
    if capf:
        add("Risks", f"{tid}/execution-contract.json", 0.95,
            f"Execution contract: .aidlc/state/tasks/{tid}/execution-contract.json (exit states, retries, escalation).\n"
            f"Write scope: {', '.join(capf['repository']['write'][:8])}\nTools: {', '.join(capf['tools'])}\n"
            f"Network: {capf['external']['network']} · DB: {capf['external']['database']} · production: {capf['external']['production']}"
            + (f"\nBudgets: " + ", ".join(f"{k}={v}" for k, v in (budf or {}).get("effective", {}).items()) if budf else ""),
            "risk", "policy")

    # Tests and acceptance
    acc = read_json(tdir / "acceptance.json", {}) or {}
    crit = acc.get("criteria", [])
    add("Tests", f"{tid}/acceptance.json", SCORES["acceptance"],
        "\n".join(f"- {c['id']} [{c.get('kind', '')}] {c.get('ears', '')}  → verify: `{c.get('verify', '')}`  passes={c.get('passes')}"
                  for c in crit) or "NO ACCEPTANCE CRITERIA (blocker)", "acceptance", "contract")
    if not crit or any(has_placeholder(c.get("verify")) for c in crit):
        warnings.append("acceptance.json has placeholder/missing verify commands, so the task can't be verified")
    stems = {PurePosixPath(f).stem for f in touched}
    for f in files:
        if re.search(r"(test|spec)", f.lower()) and any(s and s in f for s in stems):
            add("Tests", f, SCORES["test"], "", "file", "code", **_prov(f))

    # Risks
    q = (tdir / "questions.md").read_text() if (tdir / "questions.md").exists() else ""
    blocking = [b for b in re.findall(r"^## (Q\d+ 🔴.*)$", q, re.M) if "<" not in b]
    answered = len(re.findall(r"\*\*Answer:\*\*\s*(?!<)\S", q))
    flaky = [k for k in (read_json(STATE / "flaky.json", {}) or {}) if any(s in k for s in stems)]
    risk = [f"Risk class: {t.get('risk_class')}; autonomy: {t.get('autonomy', 'L2')}; parallel_safe: {t.get('parallel_safe', True)}",
            f"Blocking questions: {len(blocking)} (answered: {answered})", *(f"- {b}" for b in blocking),
            f"Known flaky tests near this code: {', '.join(flaky) or 'none'}"]
    for b in sorted(tdir.glob("blocker-*.md")):
        risk.append(f"- Open blocker record: {b.name}")
    add("Risks", f"{tid}/questions.md + blockers", 0.9, "\n".join(risk), "risk", "project")

    # Evidence (previous results)
    ver = read_json(tdir / "verification.json")
    ho = read_json(tdir / "handoff.json")
    ev = []
    if ver:
        ev.append(f"Last verification: verified={ver.get('verified')} at tree {str(ver.get('tree'))[:8]} ({ver.get('ts')}); "
                  + ", ".join(f"{g['name']}={g['result']}" for g in ver.get("gates", [])))
    if ho:
        ev.append(f"Handoff from {ho.get('from')}: {ho.get('state_summary')}; next: {ho.get('next_steps')}")
    log = (tdir / "log.md").read_text() if (tdir / "log.md").exists() else ""
    ev += [l for l in log.splitlines() if l.lstrip("- ").startswith(("DECISION", "ASSUMPTION"))][-15:]
    add("Evidence", f"{tid}/verification.json, handoff.json, log.md", 0.9, "\n".join(ev) or "No previous work on this task.",
        "evidence", "project")

    # Reusable project knowledge
    for f in facts_for(kw):
        add("Knowledge", f"knowledge/facts.jsonl#{f['id']}", SCORES["fact"],
            f"{f['fact']} [source: {f.get('source')}; confidence: {f.get('confidence')}; verified: {f.get('verified_on')}]",
            "fact", "project")
        if f.get("expired"):
            warnings.append(f"STALE: knowledge fact {f['id']} expired on {f['expires']}. Re-verify before relying on it")

    # Evolving playbook (strategies/pitfalls learned from execution feedback)
    import extras
    for pb in extras.playbook_for(kw):
        add("Playbook", f"knowledge/playbook.jsonl#{pb['id']}", SCORES["fact"] + 0.05,
            f"[{pb['section']}] {pb['text']} (+{pb['helpful']}/−{pb['harmful']})", "fact", "project")
    for pb in extras.playbook_for(kw, kind="process"):          # kit plumbing: at most 2, ranked below product knowledge
        add("How to work here", f"knowledge/playbook.jsonl#{pb['id']}", SCORES["fact"] - 0.2,
            f"[{pb['section']}] {pb['text']}", "fact", "project")

    # v4: retrieved (hybrid BM25 + code graph + embeddings when configured): related files the globs did not find
    if (cfg.get("context") or {}).get("retrieval", True):
        try:
            import retrieval
            have = {i["source"].split("#")[0] for i in items}
            seen = 0
            for h in retrieval.strong(retrieval.for_task(tid, 20)):
                if h["path"] in have or seen >= 8:
                    continue
                have.add(h["path"])
                seen += 1
                add("Related (retrieved)", h["path"], max(0.3, min(0.6, 0.6 - 0.03 * seen)),
                    "; ".join(h["reasons"][:3]), "file", "project", inline_ok=False)
        except Exception as e:                       # retrieval is an addition: never break the package
            warnings.append(f"retrieval unavailable: {type(e).__name__}")

    # Completion
    gates = [g["name"] for g in cfg["gates"] if match_any_any(touched or t["touches"], g.get("when", ["**"]))
             and (not g.get("risk") or t.get("risk_class") in g["risk"])]
    add("Completion", "process/12-definition-of-done.md", 1.0,
        f"Verified completion requires: all acceptance criteria pass via `aidlc verify {tid}` at the committed tree; "
        f"required gates: {', '.join(gates) or '(configure gates in .aidlc/config.json)'}; test report; docs/ADR updated; "
        "human approval (Gate 2). 'Implemented' ≠ 'verified'.", "dod", "process")

    # Staleness: docs older than the code they describe
    code_mod = max((i.get("modified", "") for i in items if i["kind"] == "file"), default="")
    for i in items:
        if i["kind"] in {"architecture", "standard"} and i.get("modified") and code_mod:
            d_doc, d_code = _days_since(i["modified"]), _days_since(code_mod)
            if d_doc is not None and d_code is not None and d_doc - d_code > cfg["staleness_days"]:
                warnings.append(f"STALE?: {i['source']} last changed {d_doc}d ago, but related code changed {d_code}d ago")

    # Budget: inline highest-relevance file contents until the budget is used
    fixed = sum(i["tokens"] for i in items)
    remaining = budget - fixed
    for i in sorted([i for i in items if i["kind"] in {"file", "contract"} and i["inline_ok"]], key=lambda x: -x["score"]):
        p = ROOT / i["source"]
        try:
            txt = p.read_text(errors="ignore")
        except OSError:
            continue
        tok = est_tokens(txt)
        if i["score"] >= 0.85 and tok <= remaining and tok < 6000:
            i["text"], i["tokens"], i["inline"] = txt, tok, True
            remaining -= tok
        else:
            i["inline"] = False
    used = budget - remaining
    pkg = {"task": tid, "title": fm.get("title"), "built": now(), "budget_tokens": budget, "used_tokens": used,
           "warnings": warnings, "items": items,
           "on_demand": [i["source"] for i in items if i["kind"] in {"file", "contract"} and not i.get("inline")]}
    if write:
        write_json(tdir / "context-package.json", {k: v for k, v in pkg.items()} | {"items": [{k: v for k, v in i.items() if k != "text"} for i in items]})
        (tdir / "context-package.md").write_text(render(pkg))
        event("plan", "ok", tid, "context-package", used_tokens=used, budget=budget, items=len(items),
              on_demand=len(pkg["on_demand"]), warnings=len(warnings))
        if (cfg.get("context") or {}).get("boundary", True):      # v4: the task's explicit read/write boundary
            try:
                import taskbound
                taskbound.boundary(tid)
            except Exception:
                pass
    return pkg


def match_any_any(paths: list[str], globs: list[str]) -> bool:
    """True if any path matches any glob (or globs is '**')."""
    return "**" in globs or any(match_any(p, globs) for p in paths)


def render(pkg: dict) -> str:
    """Markdown rendering of a context package (what the agent reads)."""
    out = [f"# Context package: {pkg['task']} {pkg['title']}",
           f"> Built {pkg['built']} · budget {pkg['budget_tokens']} tokens · used ≈{pkg['used_tokens']} · "
           "**load only this; anything else must be added under 'Expanded' in log.md with a reason.**", ""]
    if pkg["warnings"]:
        out += ["## ⚠️ Conflicts / stale context (resolve before coding)", *(f"- {w}" for w in pkg["warnings"]), ""]
    # Order: stable, reusable sections first (prompt-cache friendly across tasks), task-specific after,
    # and a short recap at the END (models attend least to the middle of long inputs).
    order = ["Standards", "Playbook", "Objective", "Scope", "Dependencies", "Architecture", "Contracts", "Files", "Tests",
             "Risks", "Evidence", "Knowledge", "Related (retrieved)", "How to work here", "Completion"]
    for s in order:
        sec = [i for i in pkg["items"] if i["section"] == s]
        if not sec:
            continue
        out.append(f"## {s}")
        for i in sorted(sec, key=lambda x: -x["score"]):
            prov = f" · {i.get('sha', '')} {i.get('modified', '')[:10]}".rstrip() if i.get("sha") else ""
            tag = f"`{i['source']}` (score {i['score']}, tier {i['tier']}{prov})"
            if i["kind"] in {"file", "contract"}:
                out.append(f"- {tag} {'(inline below)' if i.get('inline') else '(load on demand)'} {i.get('note', '')}".rstrip())
                if i.get("inline"):
                    lang = PurePosixPath(i["source"]).suffix.lstrip(".")
                    out += [f"```{lang}", i["text"].rstrip(), "```"]
            else:
                out += [f"- {tag}", "", i["text"].strip(), ""]
        out.append("")
    obj = next((i["text"] for i in pkg["items"] if i["section"] == "Objective"), "")
    done = next((i["text"] for i in pkg["items"] if i["section"] == "Completion"), "")
    out += ["## Recap (read again before you start and before you finish)",
            f"- **Objective:** {obj.strip()[:400]}", f"- **Done means:** {done.strip()[:500]}",
            f"- **Open warnings:** {len(pkg['warnings'])}. **Stay inside:** the task's `touches`."]
    return "\n".join(out)


def compact(tid: str, keep: int = 10) -> dict:
    """Compact a task log: keep the last ``keep`` entries + all DECISION/ASSUMPTION lines; archive the full log (Layer 2)."""
    from core import store_evidence, task_dir
    tdir = task_dir(tid)
    log = tdir / "log.md"
    if not log.exists():
        return {"compacted": False}
    text = log.read_text()
    entries = re.split(r"(?m)^(?=### )", text)
    head, body = entries[0], entries[1:]
    if len(body) <= keep:
        return {"compacted": False, "entries": len(body)}
    ref = store_evidence(tid, log, "log-archive", "full log before compaction")
    old = body[:-keep]
    keep_lines = [l for e in old for l in e.splitlines() if re.search(r"\b(DECISION|ASSUMPTION|BLOCKER)\b", l)]
    summary = (f"### Compacted summary ({now()}): {len(old)} older entries archived at {ref['uri']}\n"
               + "\n".join(keep_lines) + "\n\n")
    log.write_text(head + summary + "".join(body[-keep:]))
    event("docs", "ok", tid, "compact", archived=len(old), uri=ref["uri"])
    return {"compacted": True, "archived_entries": len(old), "uri": ref["uri"]}

"""Kit lifecycle (v3.3): safe upgrade (verify → dry-run → snapshot → migrate → apply → rollback), state-schema
migrations, uninstall / eject, installation repair, and the compatibility matrix.

Principles
* Nothing the team wrote is ever deleted: state, ADRs, enterprise context, config and locally modified framework
  files are preserved (modified files get ``*.aidlc-new`` beside them).
* Every upgrade takes a snapshot first (``.aidlc.local/snapshots/<ts>.tar.gz``); ``rollback`` restores it exactly.
* State on disk carries ``schema_version``; migrations are small, ordered, idempotent functions, run on upgrade and by
  ``doctor --repair``. Downgrades across a schema change are refused.
* Eject = keep everything useful as plain files (tasks, ADRs, docs, history) and remove the harness (hooks, CLI, policy
  wiring) so a team that stops using AI-DLC is not left with a half-working toolchain.
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import tarfile
import time
from pathlib import Path

from core import AIDLC, LOCAL, ROOT, STATE, VERSION, git, now, read_json, say, write_json

SCHEMA_FILE = STATE / "schema.json"
SCHEMA_VERSION = 3          # 1 = v3.0 state, 2 = v3.2 (budgets/capabilities), 3 = v3.3 (chained journals, leases, ledger)
SNAPS = LOCAL / "snapshots"
COMPAT = {
    # kit version: (state schema, min python, notes)
    "3.0": (1, "3.9", "baseline"),
    "3.1": (1, "3.9", "adds research/eval; state compatible"),
    "3.2": (2, "3.9", "budgets, capabilities, envlife; migrates config (budgets.limits, sandbox)"),
    "3.3": (3, "3.9", "hash-chained state journals, leases, ledger, approval bindings; migrates journals (adds seq/chk)"),
    "3.4": (3, "3.9", "inception, board, health; state compatible"),
    "3.5": (3, "3.9", "fast lane/batches, autonomy policy, ledger merge driver, Windows portability; state compatible "
                     "(new: .aidlc/state/batches/, .aidlc/kit/installed.json; .gitattributes gains LF + ledger driver lines)"),
}


def _v(s: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", s)[:3])


def schema_version() -> int:
    s = read_json(SCHEMA_FILE, None)
    if s:
        return int(s.get("schema_version", 1))
    cfg = read_json(AIDLC / "config.json", {}) or {}
    return 2 if "budgets" in cfg and "limits" in (cfg.get("budgets") or {}) else 1


# ------------------------------------------------------------------------------------------- migrations
def _m1_to_2() -> list[str]:
    """v3.0/3.1 → v3.2: config gains budgets.limits, sandbox, autonomy; nothing removed."""
    p = AIDLC / "config.json"
    cfg = read_json(p, {}) or {}
    done = []
    cfg.setdefault("budgets", {}).setdefault("limits", {})
    cfg.setdefault("autonomy", {"max": "L4"})
    cfg.setdefault("sandbox", {"backend": "auto"})
    write_json(p, cfg)
    done.append("config: budgets.limits, autonomy, sandbox defaults")
    return done


def _m2_to_3() -> list[str]:
    """v3.2 → v3.3: chain every task's state.jsonl (seq/chk) so tampering is detectable from here on."""
    import statelock
    done = []
    for st in sorted((STATE / "tasks").glob("TASK-*/state.jsonl")) if (STATE / "tasks").exists() else []:
        lines = [l for l in st.read_text(errors="replace").splitlines() if l.strip()]
        recs, prev, changed = [], "genesis", False
        for i, l in enumerate(lines, 1):
            try:
                r = json.loads(l)
            except json.JSONDecodeError:
                continue
            if "chk" not in r:
                changed = True
                r = {k: v for k, v in r.items() if k not in {"seq", "chk"}}
                r["seq"] = i
                r["chk"] = statelock.chain(prev, r)
            prev = r["chk"]
            recs.append(json.dumps(r))
        if changed:
            st.with_suffix(".jsonl.pre-v3.3").write_text("\n".join(lines) + "\n")
            st.write_text("\n".join(recs) + "\n")
            done.append(f"chained {st.parent.name}/state.jsonl ({len(recs)} records; original kept as .pre-v3.3)")
    return done


MIGRATIONS = {1: _m1_to_2, 2: _m2_to_3}


def migrate(dry_run: bool = False) -> dict:
    cur = schema_version()
    steps = []
    v = cur
    while v < SCHEMA_VERSION:
        fn = MIGRATIONS[v]
        steps.append({"from": v, "to": v + 1, "doc": (fn.__doc__ or "").strip(), "done": [] if dry_run else fn()})
        v += 1
    if not dry_run:
        write_json(SCHEMA_FILE, {"schema_version": SCHEMA_VERSION, "kit": VERSION, "ts": now(),
                                 "history": (read_json(SCHEMA_FILE, {}) or {}).get("history", []) + [{"from": cur, "to": SCHEMA_VERSION, "ts": now()}]})
    return {"from": cur, "to": SCHEMA_VERSION, "steps": steps, "dry_run": dry_run}


# ------------------------------------------------------------------------------------------- snapshots
SNAP_PATHS = [".aidlc", "AGENTS.md", "CLAUDE.md", "GEMINI.md", "aidlc", "aidlc.cmd", "aidlc.ps1", ".claude/settings.json",
              ".github/workflows/aidlc.yml", ".github/workflows/aidlc-agent.yml", ".github/workflows/copilot-setup-steps.yml",
              ".devcontainer/devcontainer.json", ".pre-commit-config.yaml"]


def snapshot(label: str = "manual") -> Path:
    SNAPS.mkdir(parents=True, exist_ok=True)
    out = SNAPS / f"{time.strftime('%Y%m%dT%H%M%S')}-{re.sub(r'[^A-Za-z0-9._-]', '_', label)}.tar.gz"
    with tarfile.open(out, "w:gz") as tf:
        for rel in SNAP_PATHS:
            p = ROOT / rel
            if p.exists():
                tf.add(p, arcname=rel, filter=lambda ti: None if "__pycache__" in ti.name else ti)
        meta = json.dumps({"version": VERSION, "schema": schema_version(), "ts": now(), "label": label}).encode()
        ti = tarfile.TarInfo("SNAPSHOT.json")
        ti.size = len(meta)
        tf.addfile(ti, io.BytesIO(meta))
    return out


def snapshots() -> list[Path]:
    return sorted(SNAPS.glob("*.tar.gz")) if SNAPS.exists() else []


def rollback(path: str | None = None) -> dict:
    snaps = snapshots()
    target = Path(path) if path else (snaps[-1] if snaps else None)
    if not target or not target.exists():
        raise SystemExit("❌ no snapshot to roll back to (.aidlc.local/snapshots/)")
    with tarfile.open(target) as tf:
        names = [m.name for m in tf.getmembers()]
        if any(n.startswith("/") or ".." in Path(n).parts for n in names):
            raise SystemExit("❌ snapshot contains unsafe paths; refusing")
        meta = json.loads(tf.extractfile("SNAPSHOT.json").read()) if "SNAPSHOT.json" in names else {}
        # remove framework code that the snapshot does not have (files added by the failed upgrade)
        snap_set = set(names)
        for rel in (".aidlc/cli", ".aidlc/scripts", ".aidlc/policy"):
            base = ROOT / rel
            for f in base.rglob("*") if base.exists() else []:
                r = f.relative_to(ROOT).as_posix()
                if f.is_file() and r not in snap_set and "__pycache__" not in r:
                    f.unlink()
        for m in tf.getmembers():
            if m.name == "SNAPSHOT.json":
                continue
            tf.extract(m, ROOT)
    return {"restored": str(target), "version": meta.get("version"), "schema": meta.get("schema"), "files": len(names) - 1}


# ------------------------------------------------------------------------------------------- upgrade
SKIP = {"install.sh", "INSTALL.md", "README_APPEND.md", ".gitignore.aidlc", "KIT_README.md", ".gitattributes", "KIT_MANIFEST.json"}


# Files the solo install profile leaves out; kept in step with SOLO_SKIP_RE in install.sh (a self-test checks both).
PROFILE_SKIP = {"solo": r"^(CONTRIBUTING\.md|CODE_OF_CONDUCT\.md|\.github/CODEOWNERS|\.github/ISSUE_TEMPLATE/.*|"
                        r"\.aidlc/enterprise/.*|\.aidlc/tests/.*)$"}


def install_profile() -> str:
    """The profile this repo was installed with (solo, team or regulated); team when none was recorded."""
    p = AIDLC / "kit" / "profile"
    return (p.read_text().strip() if p.exists() else "") or "team"


def kit_files(kit: Path, profile: str | None = None) -> list[tuple[str, str]]:
    """(path in the kit, path in the project) for every file install.sh would copy, with the same remapping."""
    import re
    skip = PROFILE_SKIP.get(profile or install_profile())
    out = []
    for f in sorted(kit.rglob("*")):
        if not f.is_file() or {".git", ".aidlc.local", "__pycache__"} & set(f.relative_to(kit).parts):
            continue
        rel = f.relative_to(kit).as_posix()
        if rel in SKIP or (skip and re.match(skip, rel)):
            continue
        dst = {"FEATURES.md": ".aidlc/kit/FEATURES.md", "CHANGELOG.md": ".aidlc/kit/CHANGELOG.md"}.get(rel, rel)
        out.append((rel, dst))                       # the project CHANGELOG template keeps its own path: never overwrite CHANGELOG.md
    return out


def _kit_owned_unmodified(dst: str, kit: Path | None = None) -> bool:
    """True when the installed copy is still exactly what some kit release installed (so updating it loses nothing):
    the framework lock, this install's record (installed.json), or any release's hash in the new kit's history.json.
    Files under .aidlc/kit/ are the kit's own history and tracker: always the kit's."""
    import hashlib
    if dst.startswith(".aidlc/kit/"):
        return True
    p = ROOT / dst
    hist = (read_json((kit or ROOT) / ".aidlc" / "kit" / "history.json", {}) or {}).get("files") or {}
    if dst in hist and hashlib.sha256(p.read_bytes()).hexdigest() in hist[dst]:
        return True
    lock = (read_json(AIDLC / "framework.lock", {}) or {}).get("files", {})
    lock = {k.replace("\\", "/"): v for k, v in lock.items()}
    if dst in lock:
        return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:16] == lock[dst]
    inst = (read_json(AIDLC / "kit" / "installed.json", {}) or {}).get("files") or {}
    return dst in inst and hashlib.sha256(p.read_bytes()).hexdigest() == inst[dst]


def _record_install(kit: Path) -> None:
    """Refresh .aidlc/kit/installed-files.tsv, installed.json and src/ after an upgrade, and add the v3.5 .gitattributes lines."""
    import hashlib
    pairs = kit_files(kit)
    (AIDLC / "kit" / "src").mkdir(parents=True, exist_ok=True)
    (AIDLC / "kit" / "installed-files.tsv").write_text("".join(f"{s}\t{d}\n" for s, d in pairs), encoding="utf-8")
    old = (read_json(AIDLC / "kit" / "installed.json", {}) or {}).get("files") or {}
    files = dict(old)
    for s, d in pairs:
        a, b = kit / s, ROOT / d
        if b.is_file() and a.read_bytes() == b.read_bytes():
            files[d] = hashlib.sha256(b.read_bytes()).hexdigest()
    write_json(AIDLC / "kit" / "installed.json", {"files": dict(sorted(files.items()))})
    for n in ("install.sh", "README_APPEND.md", ".gitignore.aidlc", ".gitattributes", "INSTALL.md"):
        if (kit / n).is_file():
            shutil.copy(kit / n, AIDLC / "kit" / "src" / n)
    ga = ROOT / ".gitattributes"
    txt = ga.read_text(encoding="utf-8") if ga.exists() else ""
    if "merge=aidlc-ledger" not in txt:
        ga.write_text(txt.rstrip("\n") + "\n\n# AI-DLC v3.5\n* text=auto eol=lf\n*.cmd text eol=crlf\n*.ps1 text eol=crlf\n"
                      ".aidlc/state/ledger.jsonl merge=aidlc-ledger\n", encoding="utf-8")
    try:
        import gitsetup
        gitsetup.configure(quiet=True)
    except Exception:
        pass


def upgrade(src: str, dry_run: bool = False) -> dict:
    import governance as gv
    import integrity
    kit = Path(src).resolve()
    ok, probs = integrity.verify_kit_source(kit)
    if not ok and not os.environ.get("AIDLC_SKIP_VERIFY"):
        return {"ok": False, "stage": "verify", "problems": probs}
    new_v = (kit / ".aidlc" / "VERSION").read_text().strip()
    new_schema = COMPAT.get(".".join(new_v.split(".")[:2]), (SCHEMA_VERSION, "3.9", ""))[0]
    if new_schema < schema_version():
        return {"ok": False, "stage": "compat", "problems": [f"kit {new_v} uses state schema {new_schema}, this repo is at {schema_version()}: "
                                                            "downgrading across a schema change is not supported (restore a snapshot instead)"]}
    plan = []
    for src_rel, dst_rel in kit_files(kit):            # v3.5: every kit file (workflows, pointers, adapters…), not only the framework
        f, d = kit / src_rel, ROOT / dst_rel
        if d.exists() and d.read_bytes() == f.read_bytes():
            continue
        plan.append({"file": dst_rel, "src": src_rel,
                     "action": "add" if not d.exists() else "update" if _kit_owned_unmodified(dst_rel, kit) else "keep-local+write .aidlc-new"})
    mig = migrate(dry_run=True)
    if dry_run:
        return {"ok": True, "dry_run": True, "from": VERSION, "to": new_v, "plan": plan, "migrations": mig["steps"]}
    snap = snapshot(f"pre-upgrade-{new_v}")
    try:
        for p in plan:
            f, d = kit / p.get("src", p["file"]), ROOT / p["file"]
            d.parent.mkdir(parents=True, exist_ok=True)
            if p["action"].startswith("keep-local"):
                shutil.copy(f, d.with_name(d.name + ".aidlc-new"))
            else:
                shutil.copy(f, d)
        shutil.copy(kit / ".aidlc" / "VERSION", AIDLC / "VERSION")
        _record_install(kit)
        res = migrate()
        gv.write_lock()
        integrity.ledger_append("upgrade", new_v, {"from": VERSION, "to": new_v, "files": len(plan), "snapshot": snap.name})
    except Exception as e:  # any failure → automatic rollback
        rollback(str(snap))
        return {"ok": False, "stage": "apply", "problems": [f"{type(e).__name__}: {e}"], "rolled_back": str(snap)}
    return {"ok": True, "from": VERSION, "to": new_v, "plan": plan, "migrations": res["steps"], "snapshot": str(snap)}


# ------------------------------------------------------------------------------------------- uninstall / eject
HARNESS = [".aidlc/cli", ".aidlc/scripts", ".aidlc/policy", ".aidlc/tests", ".aidlc/schemas", ".aidlc/skills", ".aidlc/plugins",
           ".aidlc/adapters", ".aidlc/registry", "aidlc", "aidlc.cmd", "aidlc.ps1", ".github/workflows/aidlc.yml", ".github/workflows/aidlc-agent.yml",
           ".github/workflows/copilot-setup-steps.yml", ".github/workflows/aidlc-platforms.yml", ".aidlc/framework.lock"]
KEEP = [".aidlc/state", ".aidlc/enterprise", ".aidlc/process", ".aidlc/templates", "AGENTS.md", ".aidlc/CONSTITUTION.md", "docs"]


def eject(dry_run: bool = True) -> dict:
    """Remove the harness, keep the knowledge. Hooks in .claude/settings.json that call the guard are unwired."""
    removed, unwired = [], []
    for rel in HARNESS:
        p = ROOT / rel
        if p.exists():
            removed.append(rel)
            if not dry_run:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
    st = ROOT / ".claude" / "settings.json"
    if st.exists():
        try:
            cfg = json.loads(st.read_text())
            hooks = cfg.get("hooks") or {}
            for ev, arr in list(hooks.items()):
                keep = [h for h in arr if ".aidlc/" not in json.dumps(h)]
                if len(keep) != len(arr):
                    unwired.append(f".claude/settings.json hooks.{ev}")
                    hooks[ev] = keep
            if not dry_run:
                st.write_text(json.dumps(cfg, indent=2) + "\n")
        except json.JSONDecodeError:
            pass
    for hook in (ROOT / ".git" / "hooks").glob("*") if (ROOT / ".git" / "hooks").exists() else []:
        if hook.is_file() and "aidlc" in hook.read_text(errors="ignore"):
            unwired.append(f".git/hooks/{hook.name}")
            if not dry_run:
                hook.unlink()
    note = ROOT / ".aidlc" / "EJECTED.md"
    if not dry_run:
        note.write_text(f"# AI-DLC ejected ({now()}, kit {VERSION})\n\nThe harness (CLI, guard hooks, CI workflows) was removed. Kept as plain files:\n"
                        + "".join(f"- `{k}`\n" for k in KEEP if (ROOT / k).exists()) +
                        "\nTask contracts, state history, ADRs and evidence remain readable. Reinstall any time with `install.sh`.\n")
    return {"dry_run": dry_run, "removed": removed, "unwired": unwired, "kept": [k for k in KEEP if (ROOT / k).exists()]}


# ------------------------------------------------------------------------------------------- repair
def repair(yes: bool = False) -> list[str]:
    """Fix a partial or damaged installation: missing local layer, exec bits, skill links, schema, lock, identity key."""
    out = []
    for d in (LOCAL, STATE / "tasks", STATE / "logs"):
        if not d.exists():
            out.append(f"create {d.relative_to(ROOT).as_posix()}")
            if yes:
                d.mkdir(parents=True, exist_ok=True)
    for rel in ("aidlc", ".aidlc/cli/aidlc.py", ".aidlc/policy/guard.py", ".aidlc/cli/sandbox_ns.sh"):
        p = ROOT / rel
        if p.exists() and os.name == "posix" and not os.access(p, os.X_OK):
            out.append(f"chmod +x {rel}")
            if yes:
                p.chmod(p.stat().st_mode | 0o111)
    import gitsetup
    bad_bits = gitsetup.exec_bits(fix=yes)
    out += [f"git update-index --chmod=+x {b}" for b in bad_bits]
    if gitsetup.pre_push(install=False) == "missing":
        out.append("install the agent pre-push guard (.git/hooks/pre-push)")
        if yes:
            gitsetup.pre_push()
    if "aidlc ledger merge" not in git("config", "--get", "merge.aidlc-ledger.driver"):
        out.append("register the ledger merge driver")
        if yes:
            import ledgerops
            ledgerops.setup_merge_driver()
    sk = ROOT / ".claude" / "skills"
    for s in (AIDLC / "skills").glob("*/") if (AIDLC / "skills").exists() else []:
        link = sk / s.name
        if not link.exists():
            out.append(f"link .claude/skills/{s.name}")
            if yes:
                sk.mkdir(parents=True, exist_ok=True)
                try:
                    link.symlink_to(Path("../../.aidlc/skills") / s.name)
                except OSError:
                    shutil.copytree(s, link)
    if schema_version() < SCHEMA_VERSION:
        out.append(f"migrate state schema {schema_version()} → {SCHEMA_VERSION}")
        if yes:
            migrate()
    if not (AIDLC / "config.json").exists():
        out.append("config.json missing: run `./aidlc init`")
    elif not (AIDLC / "framework.lock").exists():
        out.append("write framework.lock")
        if yes:
            import governance as gv
            gv.write_lock()
    for half in sorted(ROOT.rglob("*.aidlc-new"))[:20]:
        out.append(f"unmerged upgrade file: {half.relative_to(ROOT).as_posix()} (merge by hand, then delete it)")
    return out


def compat_matrix() -> str:
    rows = ["| Kit | State schema | Min Python | Notes |", "|---|---|---|---|"]
    for k, (s, py, n) in COMPAT.items():
        rows.append(f"| {k} | {s} | {py} | {n} |")
    return "\n".join(rows)

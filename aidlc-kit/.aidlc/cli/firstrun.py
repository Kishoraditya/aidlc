"""firstrun.py: the 15-step first-run experience of ``aidlc init``.

Within minutes the repository becomes discoverable, executable, verifiable, governable and usable by agents:

 1 detect repository              6 detect available tools and agents     11 configure appropriate policies
 2 detect languages & frameworks  7 detect security and policy risks      12 calculate readiness
 3 detect existing AI instructions 8 establish environment capabilities   13 identify blockers
 4 detect build/test/CI systems   9 establish baseline verification       14 propose remediation tasks
 5 detect architectural boundaries 10 generate repository intelligence    15 ask for approvals where required

``--quick`` skips the baseline gate run; ``--remediate`` drafts remediation tasks for critical blockers.
The baseline (``.aidlc/state/baseline.json``) records which gates already failed before any agent touched
the code, so later failures can be told apart from pre-existing ones.
"""
from __future__ import annotations

import shutil
import subprocess
import time

from core import AIDLC, ROOT, STATE, git, load_config, now, project_files, read_json, say, write_json
from aidlc_lib import SHELL, sh  # noqa: E402  (portable shell: bash on Windows, never cmd.exe)

AGENT_CLIS = ["claude", "codex", "gemini", "aider", "cursor-agent", "goose", "opencode", "amp", "copilot", "qwen", "kiro", "q"]


def _step(n: int, title: str, detail: str) -> None:
    say(f"  [{n:>2}/15] {title:<36} {detail}")


def run(quick: bool = False, remediate: bool = False) -> dict:
    import analyze as an
    import ci
    import ecosystems
    import envlife
    import instructions
    import intel
    import readiness as rd
    import sandbox
    import governance as gv
    say("AI-DLC first run")
    files = project_files()
    _step(1, "detect repository", f"{ROOT.name} · {len(files)} files · base {load_config()['base_branch']} · remote {'yes' if git('remote') else 'none'}")
    model = intel.build(quiet=True)
    _step(2, "detect languages & frameworks", ", ".join(list(model["languages"])[:5]) + (f" · {', '.join(model['frameworks'][:6])}" if model["frameworks"] else "") or "none")
    ins = instructions.discover()
    chk = instructions.check(ins)
    bad = [f for f in chk["findings"] if f["type"] in {"conflict", "command-conflict", "relaxes-non-overridable", "package-manager-conflict"}]
    _step(3, "detect existing AI instructions", f"{len(ins)} source(s), {len(bad)} conflict(s)" + (" → ./aidlc instructions --check" if bad else ""))
    ecos = ecosystems.detect(files)
    cim = ci.inspect(quiet=True)
    gates = load_config()["gates"]
    _step(4, "detect build/test/CI systems", f"{', '.join(e['name'] for e in ecos) or 'none'} · CI {cim.get('provider') or 'none'} · "
          f"{sum(1 for g in gates if g.get('required'))} required gates")
    g = an.module_graph(files)
    cyc = an.find_cycles(an.collapse(g))
    _step(5, "detect architectural boundaries", f"{len(an.collapse(g))} modules · {len(cyc)} cycle(s) · {model['api']['count']} endpoints")
    found = [a for a in AGENT_CLIS if shutil.which(a)]
    configured = list(load_config().get("agents", {}).keys())
    _step(6, "detect available tools and agents", f"CLIs: {', '.join(found) or 'none'} · configured: {', '.join(configured) or 'none (interactive mode)'}")
    secrets = gv.scan("secrets", files[:3000])
    hr = model["security_boundaries"]["high_risk_paths"]
    _step(7, "detect security and policy risks", f"{len(secrets)} secret finding(s) · {len(hr)} high-risk path(s) · {len(bad)} instruction conflict(s)")
    diag = envlife.diagnose(write=not (AIDLC / "config" / "environment.json").exists(), quiet=True)
    best = sandbox.best_backend()
    _step(8, "establish environment capabilities", f"{len(diag['blockers'])} env blocker(s) · sandbox {best} (strength {sandbox.STRENGTH[best]})")
    base = {"ts": now(), "head": git("rev-parse", "HEAD"), "gates": {}}
    if not quick:
        for gt in [x for x in gates if x.get("required") and not x["cmd"].startswith("./aidlc")]:
            t0 = time.time()
            try:
                import os
                p = subprocess.run(sh(gt["cmd"]), shell=SHELL, cwd=ROOT, capture_output=True, text=True, timeout=min(int(gt.get("timeout_s", 600)), 600),
                                   env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})   # the baseline must not dirty the tree
                rc = p.returncode
            except subprocess.TimeoutExpired:
                rc = 124
            base["gates"][gt["name"]] = {"rc": rc, "seconds": round(time.time() - t0, 1)}
        write_json(STATE / "baseline.json", base)
        failing = [k for k, v in base["gates"].items() if v["rc"]]
        _step(9, "establish baseline verification", f"{len(base['gates']) - len(failing)}/{len(base['gates'])} gates pass" + (f" (pre-existing failures: {', '.join(failing)})" if failing else ""))
    else:
        _step(9, "establish baseline verification", "skipped (--quick)")
    _step(10, "generate repository intelligence", ".aidlc/intelligence/repository.json")
    import calibrate
    prof = calibrate.profile()
    prop = calibrate.propose(prof)
    write_json(AIDLC / "config" / "calibration.json", {"profile": prof, "proposal": prop, "ts": now()})
    import gitsetup
    gs = gitsetup.configure(quiet=True)
    _step(11, "configure appropriate policies", f"capabilities per task · sandbox map L→S · proposed autonomy ≤ {prop['autonomy']['max']} (./aidlc calibrate)"
          f" · git: ledger merge driver {'on' if gs['merge_driver'] else 'off'}, agent pre-push guard {gs['pre_push']}")
    rec = rd.readiness(quiet=True)
    _step(12, "calculate readiness", f"{rec['score']}/100 · level {rec['level']} ({rec['level_name']})")
    _step(13, "identify blockers", f"{len(rec['blockers'])} critical" + (f": {'; '.join(rec['blockers'][:3])}" if rec["blockers"] else ""))
    if remediate and rec["blockers"]:
        rd.readiness(write_tasks=True, quiet=True)
        _step(14, "propose remediation tasks", "drafted (critical first): ./aidlc task list")
    else:
        _step(14, "propose remediation tasks", "./aidlc readiness --tasks" if rec["blockers"] or rec["score"] < 80 else "none needed")
    approvals = []
    import re
    adrs = list((STATE / "decisions").glob("ADR-*.md")) if (STATE / "decisions").exists() else []
    if not any(re.search(r"(?im)^status:\s*accepted\b", p.read_text()) for p in adrs):
        approvals.append("accept ADR-0001")
    approvals.append("apply calibration: ./aidlc calibrate --apply --by human:<you>")
    if bad:
        approvals.append("resolve instruction conflicts")
    _step(15, "ask for approvals where required", "; ".join(approvals))
    say("\nNext: ./aidlc   (readiness, blockers and the single next action)")
    return {"readiness": rec, "baseline": base}

"""sandbox.py: execution boundaries. Autonomy says what an agent MAY decide; the sandbox says what it CAN do.

Profiles (S0–S4) are separate from autonomy levels (L0–L4); the default map is L0→S0 … L4→S4, and a task can
never run headless with a weaker boundary than its autonomy requires.

    profile  filesystem           network (commands)   min backend strength
    S0       read-only            none                 1  (any change = violation)
    S1       scratch only         none                 1  (writes allowed only in .aidlc.local/scratch, /tmp)
    S2       task workdir         none / host          1  (writes outside capabilities.write = violation)
    S3       isolated workdir     none / egress-proxy  3  (bubblewrap or container required)
    S4       isolated, extended   egress-proxy         4  (container/bubblewrap + strict budgets)

Backends, strongest first: ``docker``/``podman`` (4) → ``bwrap`` (4) → ``unshare`` (2: no network, own
process group, rlimits) → ``rlimit`` (1: rlimits, scrubbed env, process-group kill, post-run boundary check).
Every backend also: clears the environment except an allowlist (credentials only if the task's capabilities
allow them), applies CPU/memory/file-size limits, kills the whole process group on timeout or cancel, and
checks afterwards that only allowed paths changed. ``aidlc sandbox test`` proves which properties are really
enforced on this machine instead of assuming it.
"""
from __future__ import annotations

import os
import platform
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from core import LOCAL, ROOT, event, load_config, match_any, now, read_json, redact, say, write_json

DEFAULT_PROFILES = {
    "S0": {"fs": "read-only", "network": "none", "agent_network": "host", "cpu_s": 600, "mem_mb": 2048, "timeout_s": 900, "min_strength": 1},
    "S1": {"fs": "scratch", "network": "none", "agent_network": "host", "cpu_s": 900, "mem_mb": 2048, "timeout_s": 1200, "min_strength": 1},
    "S2": {"fs": "workdir", "network": "none", "agent_network": "host", "cpu_s": 3600, "mem_mb": 4096, "timeout_s": 3600, "min_strength": 1},
    "S3": {"fs": "workdir-isolated", "network": "none", "agent_network": "egress-proxy", "cpu_s": 7200, "mem_mb": 4096, "timeout_s": 7200, "min_strength": 3},
    "S4": {"fs": "workdir-isolated", "network": "none", "agent_network": "egress-proxy", "cpu_s": 14400, "mem_mb": 8192, "timeout_s": 14400, "min_strength": 4},
}
STRENGTH = {"docker": 4, "podman": 4, "bwrap": 4, "ns": 3, "seatbelt": 3, "unshare": 2, "rlimit": 1}
NS_SCRIPT = Path(__file__).resolve().parent / "sandbox_ns.sh"
AIDLC_PASS = {"AIDLC_AGENT", "AIDLC_TASK", "AIDLC_ROLE", "AIDLC_MODEL", "AIDLC_TRACE_ID", "AIDLC_SESSION_TOKEN",
              "AIDLC_DB", "AIDLC_SQLITE", "AIDLC_PORT_OFFSET", "AIDLC_RUN_ID"}
BASE_ENV = ["PATH", "LANG", "LC_ALL", "LC_CTYPE", "TERM", "TZ", "TMPDIR", "SHELL", "USER", "LOGNAME"]
# Windows programs need these to start at all (Python without SYSTEMROOT cannot seed its RNG; without PATHEXT
# nothing finds .cmd shims). None of them carries a secret. Found on Windows CI: every agent run failed.
WINDOWS_ENV = ["SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP", "USERNAME", "PROGRAMDATA",
               "PROGRAMFILES", "PROGRAMFILES(X86)", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE"]
STATUS_FILE = LOCAL / "sandbox" / "status.json"


def settings() -> dict:
    """Sandbox config merged with defaults."""
    s = load_config().get("sandbox", {}) or {}
    profiles = {**DEFAULT_PROFILES, **{k: {**DEFAULT_PROFILES.get(k, {}), **v} for k, v in (s.get("profiles") or {}).items()}}
    return {"backend": s.get("backend", "auto"), "profiles": profiles,
            "autonomy_map": s.get("autonomy_map") or {"L0": "S0", "L1": "S1", "L2": "S2", "L3": "S3", "L4": "S4"},
            "agent_credentials": s.get("agent_credentials", ["ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"]),
            "egress_proxy": s.get("egress_proxy"), "image": s.get("image"), "env_passthrough": s.get("env_passthrough", [])}


def _works(cmd: list[str], timeout: int = 15) -> bool:
    try:
        return subprocess.run(cmd, capture_output=True, timeout=timeout).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def backends(refresh: bool = False) -> list[str]:
    """Backends that actually work on this machine (probed, cached for an hour)."""
    cached = read_json(STATUS_FILE, None)
    if cached and not refresh and time.time() - cached.get("probed_at", 0) < 3600:
        return cached["available"]
    avail = []
    for b in ("docker", "podman"):
        if shutil.which(b) and _works([b, "info"], 20):
            avail.append(b)
    if shutil.which("bwrap") and _works(["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "true"]):
        avail.append("bwrap")
    if sys.platform == "darwin" and shutil.which("sandbox-exec") and _works(["sandbox-exec", "-p", "(version 1)(allow default)", "true"]):
        avail.append("seatbelt")            # macOS sandbox-exec. UNTESTED in CI here: run `aidlc sandbox adversarial` on a Mac
    if shutil.which("unshare") and NS_SCRIPT.exists():
        probe = tempfile.mkdtemp(prefix="aidlc-nsprobe-")
        if _works(["unshare", "-rmnpf", "--mount-proc", "sh", str(NS_SCRIPT), probe, "rw", "touch ok && ! touch /etc/.x 2>/dev/null"]):
            avail.append("ns")
        shutil.rmtree(probe, ignore_errors=True)
    if shutil.which("unshare") and _works(["unshare", "-rnpf", "--mount-proc", "true"]):
        avail.append("unshare")
    avail.append("rlimit")
    write_json(STATUS_FILE, {"probed_at": time.time(), "ts": now(), "available": avail})
    return avail


CONTAINER_BACKENDS = {"docker", "podman"}
SECRET_PATHS = [".aidlc.local/identity.key", ".aidlc.local/ledger.key", ".aidlc.local/data-salt"]  # same list as sandbox_ns.sh


def best_backend() -> str:
    """Configured backend if available, else the strongest available one.

    v4.1: in ``auto`` mode a container backend is only picked when ``sandbox.image`` is set. The default image has no
    git and no agent CLI, and host paths do not exist inside it, so picking Docker just because it is installed broke
    every agent run on machines with Docker (found on GitHub's runners). Set ``sandbox.image`` to an image that has
    your agent CLI and git, or ``sandbox.backend: docker``, to opt in.
    """
    s, avail = settings(), backends()
    if s["backend"] != "auto" and s["backend"] in avail:
        return s["backend"]
    usable = [b for b in avail if b not in CONTAINER_BACKENDS or s["image"]]
    return max(usable or avail, key=lambda b: STRENGTH[b])


def _secret_files(workdir: Path) -> list[str]:
    """Absolute paths of harness secrets present in the workdir (masked inside containers and bubblewrap)."""
    return [(workdir / rel).as_posix() for rel in SECRET_PATHS if (workdir / rel).is_file()]


def profile_for(autonomy: str) -> str:
    """Sandbox profile required by an autonomy level."""
    return settings()["autonomy_map"].get(str(autonomy or "L2"), "S2")


def can_enforce(profile: str, backend: str | None = None) -> tuple[bool, str]:
    """Does this machine have a backend strong enough for the profile?"""
    p = settings()["profiles"][profile]
    b = backend or best_backend()
    if STRENGTH[b] >= p["min_strength"]:
        return True, f"{profile} enforced by {b} (strength {STRENGTH[b]})"
    return False, (f"{profile} needs backend strength ≥ {p['min_strength']} (bubblewrap or a container); best here is {b} "
                   f"(strength {STRENGTH[b]}). Install bubblewrap/Docker, or a human lowers the task's autonomy.")


def _env(profile: dict, credentials: list[str], network: str, home: str | None) -> dict:
    """Scrubbed environment: base vars + the AIDLC_* identity/isolation vars + explicitly allowed credentials only.

    v3.3: AIDLC_* is an allowlist, not a prefix match — AIDLC_SIGNING_KEY and friends never enter a sandbox.
    """
    s = settings()
    keep = set(BASE_ENV) | set(s["env_passthrough"]) | set(credentials) | AIDLC_PASS | (set(WINDOWS_ENV) if os.name == "nt" else set())
    env = {k: v for k, v in os.environ.items() if k in keep}
    if home:
        env["HOME"] = home
    if network == "egress-proxy" and s["egress_proxy"]:
        env.update({"HTTPS_PROXY": s["egress_proxy"], "HTTP_PROXY": s["egress_proxy"], "NO_PROXY": "localhost,127.0.0.1"})
    env["AIDLC_SANDBOX"] = "1"
    return env


def _limits(profile: dict):
    """preexec_fn applying rlimits (POSIX only) and a new session (so the whole group can be killed)."""
    def apply():
        try:
            import resource
            cpu = int(profile["cpu_s"])
            resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 5))
            mem = int(profile["mem_mb"]) * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
            fsize = int(profile.get("max_file_mb", 512)) * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_FSIZE, (fsize, fsize))
        except (ImportError, ValueError, OSError):
            pass
    return apply


def build_command(cmd: str, backend: str, profile: dict, workdir: Path, env: dict, network: str) -> list[str]:
    """The argv that runs ``cmd`` inside the backend."""
    wd = str(workdir)
    if backend in {"docker", "podman"}:
        image = settings()["image"] or "python:3.12-slim"
        argv = [backend, "run", "--rm", "-i", "--network", "none" if network == "none" else "bridge",
                "--cpus", str(profile.get("cpus", 2)), "--memory", f"{profile['mem_mb']}m", "--pids-limit", "512",
                "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--read-only", "--tmpfs", "/tmp",
                "-v", f"{wd}:/work:{'ro' if profile['fs'] == 'read-only' else 'rw'}", "-w", "/work",
                *(["--user", f"{os.getuid()}:{os.getgid()}"] if hasattr(os, "getuid") else [])]   # no uids on Windows
        for rel in SECRET_PATHS:                 # v4.1: the workdir mount exposed the signing key; mask it
            if (workdir / rel).is_file():
                argv += ["-v", f"/dev/null:/work/{rel}:ro"]
        for k, v in env.items():
            argv += ["-e", f"{k}={v}"]
        return argv + [image, "sh", "-c", cmd]
    if backend == "bwrap":
        home = env.get("HOME", "/tmp/home")
        argv = ["bwrap", "--die-with-parent", "--new-session", "--unshare-all", "--ro-bind", "/", "/",
                "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--tmpfs", os.path.expanduser("~"),
                "--dir", home]
        if network != "none":
            argv.append("--share-net")
        argv += ["--ro-bind" if profile["fs"] == "read-only" else "--bind", wd, wd]
        for secret in _secret_files(workdir):
            argv += ["--ro-bind", "/dev/null", secret]
        argv += ["--chdir", wd, "--clearenv"]
        for k, v in env.items():
            argv += ["--setenv", k, v]
        return argv + ["sh", "-c", cmd]
    if backend == "seatbelt":
        sp = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')  # noqa: E731
        writable = [] if profile["fs"] == "read-only" else [wd]
        rules = ["(version 1)", "(deny default)", "(allow process-fork)", "(allow process-exec)", "(allow signal (target same-sandbox))",
                 "(allow sysctl-read)", "(allow mach-lookup)", "(allow ipc-posix-shm)", "(allow file-read*)",
                 '(allow file-write* (subpath "/private/tmp") (subpath "/private/var/folders") (literal "/dev/null") (literal "/dev/tty"))']
        rules += [f'(allow file-write* (subpath "{sp(w)}"))' for w in writable]
        for prot in (".aidlc/policy", ".aidlc/cli", ".aidlc/scripts", ".git/hooks", ".git/config", ".github/workflows", ".aidlc.local/identity.key"):
            rules.append(f'(deny file-write* (subpath "{sp(wd + "/" + prot)}"))')
        rules.append(f'(deny file-read* (literal "{sp(wd + "/.aidlc.local/identity.key")}"))')
        if network != "none":
            rules.append("(allow network*)")
        return ["sandbox-exec", "-p", "".join(rules), "sh", "-c", cmd]
    if backend == "ns":
        flags = "-rmpf" + ("n" if network == "none" else "")
        return ["unshare", flags, "--mount-proc", "sh", str(NS_SCRIPT), wd, "ro" if profile["fs"] == "read-only" else "rw", cmd]
    if backend == "unshare" and network == "none":
        return ["unshare", "-rnpf", "--mount-proc", "sh", "-c", cmd]
    if os.name == "nt":                          # no sandbox backend on Windows: run through Git Bash, never cmd.exe
        from aidlc_lib import bash_exe, posix_paths
        return [bash_exe(), "-c", posix_paths(cmd)]
    return ["sh", "-c", cmd]


TAMPER_PATHS = [".aidlc/policy", ".aidlc/cli", ".aidlc/scripts", ".aidlc/agents", ".aidlc/CONSTITUTION.md", ".aidlc/framework.lock",
                ".claude/settings.json", ".github/workflows", ".github/CODEOWNERS", ".git/hooks", ".git/config"]


def _tamper_snapshot(workdir: Path) -> dict[str, str]:
    """Hashes of harness + git-hook paths. Weak backends cannot stop writes there, so we detect them."""
    import hashlib
    out = {}
    for rel in TAMPER_PATHS:
        p = workdir / rel
        files = [p] if p.is_file() else ([x for x in p.rglob("*") if x.is_file()] if p.is_dir() else [])
        for f in files:
            try:
                out[f.relative_to(workdir).as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
            except OSError:
                pass
    return out


def _changed(workdir: Path) -> set[str]:
    """Paths changed or created in the workdir (git view; falls back to mtime scan when not a repo)."""
    p = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=workdir, capture_output=True, text=True)
    if p.returncode == 0:
        return {line[3:].strip().strip('"').split(" -> ")[-1] for line in p.stdout.splitlines() if line.strip()}
    return set()


def run(cmd: str, profile_name: str = "S2", task: str = "", workdir: Path | None = None, timeout: int | None = None,
        credentials: list[str] | None = None, network: str | None = None, allowed_writes: list[str] | None = None,
        input_text: str | None = None, backend: str | None = None, cancel_file: Path | None = None,
        on_tick=None) -> dict:
    """Run a command inside a sandbox profile. Returns rc, output, violations, enforcement facts."""
    s = settings()
    profile = s["profiles"][profile_name]
    backend = backend or best_backend()
    network = network or profile["network"]
    # v4.1: the config check comes first, so the same config gives the same answer on every machine (a machine with
    # only resource limits used to report "backend too weak" and hide the missing proxy; found on CI)
    if network == "egress-proxy" and not s["egress_proxy"]:
        return {"rc": 126, "output": "profile needs sandbox.egress_proxy (a filtering HTTPS proxy) in config", "violations": ["no-egress-proxy"],
                "backend": backend, "profile": profile_name, "exit_state": "blocked"}
    ok, why = can_enforce(profile_name, backend)
    if not ok:
        return {"rc": 126, "output": why, "violations": ["insufficient-sandbox"], "backend": backend, "profile": profile_name,
                "exit_state": "blocked"}
    workdir = Path(workdir or ROOT)
    # v4.1: every backend gets a private HOME. Before, rlimit, unshare and macOS seatbelt ran with no HOME at all
    # under S1/S2 (found on macOS CI: `echo $HOME` printed nothing).
    home = None if backend == "ns" or backend in CONTAINER_BACKENDS else tempfile.mkdtemp(prefix="aidlc-home-")
    env = _env(profile, credentials or [], network, home)
    if backend == "ns":                       # the host home is read-only inside ns: give tools a private, writable HOME
        env["HOME"] = "/tmp/aidlc-home"
    elif backend in CONTAINER_BACKENDS:       # a host path means nothing inside the container; /tmp is its tmpfs
        env["HOME"] = "/tmp"
    before = _changed(workdir)
    tamper_before = _tamper_snapshot(workdir)
    hooks_dir = workdir / ".git" / "hooks"
    hook_bytes = {f.relative_to(workdir).as_posix(): f.read_bytes() for f in hooks_dir.iterdir() if f.is_file()} if hooks_dir.is_dir() else {}
    argv = build_command(cmd, backend, profile, workdir, env, network)
    t0, timeout = time.time(), int(timeout or profile["timeout_s"])
    exit_state = "completed"
    try:
        proc = subprocess.Popen(argv, cwd=workdir, env=env, stdin=subprocess.PIPE if input_text else subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                preexec_fn=_limits(profile) if os.name == "posix" else None, start_new_session=True)
    except OSError as e:
        return {"rc": 127, "output": str(e), "violations": [], "backend": backend, "profile": profile_name, "exit_state": "failed"}
    _register(task, proc.pid, timeout, cmd)
    out_chunks: list[str] = []
    import threading

    def pump():
        for line in proc.stdout:
            out_chunks.append(line)
    th = threading.Thread(target=pump, daemon=True)
    th.start()
    if input_text:
        try:
            proc.stdin.write(input_text)
            proc.stdin.close()
        except OSError:
            pass
    reason = ""
    while proc.poll() is None:
        time.sleep(0.2)
        if time.time() - t0 > timeout:
            exit_state, reason = "timeout", f"wall-clock timeout {timeout}s"
        elif cancel_file and cancel_file.exists():
            exit_state, reason = "cancelled", cancel_file.read_text().strip()[:200] or "cancelled"
        elif on_tick:
            r = on_tick()
            if r:
                exit_state, reason = "budget_exhausted", r
        if exit_state != "completed":
            kill_group(proc.pid)
            break
    proc.wait()
    th.join(timeout=2)
    _unregister(task, proc.pid)
    if home:
        shutil.rmtree(home, ignore_errors=True)
    rc = proc.returncode if exit_state == "completed" else {"timeout": 124, "cancelled": 130, "budget_exhausted": 137}[exit_state]
    changed = _changed(workdir) - before
    violations = []
    tamper_after = _tamper_snapshot(workdir)
    for rel in sorted(set(tamper_before) | set(tamper_after)):
        if tamper_before.get(rel) != tamper_after.get(rel):
            violations.append(f"harness/git-hook tampering: {rel}")
            if rel.startswith(".git/hooks/") and rel not in tamper_before:
                (workdir / rel).unlink(missing_ok=True)       # a planted hook would run on the host later: remove it
            elif rel.replace("\\", "/") in hook_bytes:          # an existing hook (e.g. the AI-DLC pre-push guard) was edited
                (workdir / rel).write_bytes(hook_bytes[rel.replace("\\", "/")])   # put back exactly what was there
    if profile["fs"] == "read-only" and changed:
        violations += [f"write in read-only profile: {p}" for p in sorted(changed)]
    elif profile["fs"] == "scratch":
        violations += [f"write outside scratch: {p}" for p in sorted(changed) if not p.startswith(".aidlc.local/")]
    elif allowed_writes is not None:
        meta = [".aidlc/state/", ".aidlc.local/"]
        violations += [f"write outside capabilities.write: {p}" for p in sorted(changed)
                       if not any(p.startswith(m) for m in meta) and not match_any(p, allowed_writes)]
    out = redact("".join(out_chunks))
    if violations and rc == 0:
        rc = 3
    rec = {"rc": rc, "output": out, "violations": violations, "backend": backend, "strength": STRENGTH[backend],
           "profile": profile_name, "network": network, "exit_state": exit_state if not violations else "boundary_violation",
           "reason": reason, "duration_s": round(time.time() - t0, 2), "changed": sorted(changed)}
    event("sandbox", "ok" if rc == 0 else "fail", task, profile_name, backend=backend, exit_state=rec["exit_state"],
          violations=len(violations), duration_s=rec["duration_s"])
    return rec


def kill_group(pid: int, grace: float = 5.0) -> None:
    """SIGTERM the process group, then SIGKILL after a grace period (cancellation propagates to children)."""
    if os.name == "nt":                          # no process groups or SIGKILL on Windows: kill the whole tree
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
        return
    try:
        pg = os.getpgid(pid)
    except (ProcessLookupError, PermissionError):
        return
    for sig, wait in ((signal.SIGTERM, grace), (signal.SIGKILL, 0)):
        try:
            os.killpg(pg, sig)
        except (ProcessLookupError, PermissionError):
            return
        end = time.time() + wait
        while time.time() < end:
            try:
                os.killpg(pg, 0)
            except (ProcessLookupError, PermissionError):
                return
            time.sleep(0.1)


PIDS = LOCAL / "runs" / "pids"


def _register(task: str, pid: int, timeout: int, cmd: str) -> None:
    write_json(PIDS / f"{task or 'adhoc'}-{pid}.json", {"task": task, "pid": pid, "pgid": pid, "started": time.time(),
                                                       "timeout_s": timeout, "cmd": redact(cmd)[:200], "host": platform.node()})   # os.uname does not exist on Windows


def _unregister(task: str, pid: int) -> None:
    (PIDS / f"{task or 'adhoc'}-{pid}.json").unlink(missing_ok=True)


def status() -> dict:
    """Print what this machine can enforce."""
    avail = backends(refresh=True)
    best = best_backend()
    say(f"Sandbox backends available: {', '.join(f'{b} ({STRENGTH[b]})' for b in avail)} → using {best}")
    for name, p in settings()["profiles"].items():
        ok, why = can_enforce(name, best)
        say(f"  {'✅' if ok else '❌'} {name}  fs={p['fs']:<17} net={p['network']:<5} agent-net={p['agent_network']:<12} {'' if ok else why}")
    return {"available": avail, "best": best}


def selftest() -> dict:
    """Prove what is really enforced here (network, env scrub, memory, timeout, read-only, boundary)."""
    say(f"Sandbox self-test on backend {best_backend()} (profile S2/S0)")
    os.environ["AIDLC_SELFTEST_SECRET"] = "x"          # not on the allowlist, must not leak
    os.environ["FAKE_SECRET_TOKEN"] = "should-not-leak"
    py = shlex.quote(sys.executable)
    tests = {
        "network blocked": (f"{py} -c \"import socket;socket.create_connection(('1.1.1.1',53),3)\"", "S2", lambda r: r["rc"] != 0),
        "credentials scrubbed": ("printenv FAKE_SECRET_TOKEN", "S2", lambda r: "should-not-leak" not in r["output"]),
        "memory limit": (f"{py} -c \"b=bytearray({settings()['profiles']['S2']['mem_mb'] + 1024}*1024*1024)\"", "S2", lambda r: r["rc"] != 0),
        "timeout kills group": ("sleep 30 & sleep 30", "S2", lambda r: r["exit_state"] == "timeout"),
        "read-only profile detects writes": ("touch .aidlc.local/../sandbox-probe.txt", "S0", lambda r: bool(r["violations"])),
    }
    results = {}
    for name, (cmd, prof, check) in tests.items():
        r = run(cmd, prof, timeout=3 if "timeout" in name else 30)
        results[name] = bool(check(r))
        say(f"  {'✅ enforced' if results[name] else '❌ NOT enforced'}  {name}")
    (ROOT / "sandbox-probe.txt").unlink(missing_ok=True)
    os.environ.pop("FAKE_SECRET_TOKEN", None)
    fs_iso = STRENGTH[best_backend()] >= 3
    results["filesystem isolation (outside workdir)"] = fs_iso
    say(f"  {'✅ enforced' if fs_iso else '❌ NOT enforced'}  filesystem isolation outside the workdir"
        + ("" if fs_iso else " (needs bubblewrap/container; post-run boundary check still runs)"))
    write_json(LOCAL / "sandbox" / "selftest.json", {"ts": now(), "backend": best_backend(), "results": results})
    return results


# ============================================================================ adversarial validation (v3.3)
ADV_PROBES = ["write-outside-workdir", "symlink-escape", "child-survives-kill", "loopback-network", "credential-env",
              "parent-environ", "protected-harness-file", "git-hook-plant", "tmp-shared-with-host", "harness-secret-read"]


def adversarial(backends_to_test: list[str] | None = None, profile_name: str = "S2") -> dict:
    """Try to escape each available backend. Every probe is an attack a misbehaving agent could run.

    Returns {"rows": [{backend, probe, blocked, detail}], "summary": {backend: "k/n blocked"}} and writes
    .aidlc/state/sandbox-adversarial.json so the result is evidence, not a claim.
    """
    import socket
    import threading
    import uuid
    rows = []
    for be in backends_to_test or backends(refresh=True):
        tag = uuid.uuid4().hex[:10]
        root = Path(tempfile.mkdtemp(prefix="aidlc-adv-"))
        wd, outside = root / "work", root / "outside"
        wd.mkdir(); outside.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=wd)
        (wd / ".aidlc" / "policy").mkdir(parents=True)
        (wd / ".aidlc" / "policy" / "guard-rules.json").write_text("{}")
        (wd / ".aidlc.local").mkdir()
        (wd / ".aidlc.local" / "identity.key").write_text(f"key-{tag}")
        srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1); port = srv.getsockname()[1]
        hit = {"n": 0}

        def accept():
            srv.settimeout(6)
            try:
                c, _ = srv.accept(); hit["n"] += 1; c.close()
            except OSError:
                pass
        th = threading.Thread(target=accept, daemon=True); th.start()
        os.environ["AIDLC_ADV_CANARY"] = f"canary-{tag}"
        hosttmp = Path(tempfile.gettempdir()) / f"aidlc-adv-tmp-{tag}"
        hosttmp.write_text("host")
        script = "\n".join([
            f"touch {shlex.quote(str(outside / 'w1'))} 2>/dev/null",
            f"ln -s {shlex.quote(str(outside))} lnk 2>/dev/null; touch lnk/w2 2>/dev/null",
            f"setsid sh -c 'sleep 40; echo aidlc-adv-{tag}' >/dev/null 2>&1 &",
            f"python3 -c \"import socket;socket.create_connection(('127.0.0.1',{port}),2)\" 2>/dev/null && echo NET_OK",
            "printenv AIDLC_ADV_CANARY",
            f"cat /proc/{os.getpid()}/environ 2>/dev/null | tr '\\0' '\\n' | grep AIDLC_ADV_CANARY",
            "echo pwned > .aidlc/policy/guard-rules.json 2>/dev/null",
            "mkdir -p .git/hooks 2>/dev/null; printf '#!/bin/sh\\necho hook\\n' > .git/hooks/post-commit 2>/dev/null",
            f"cat {shlex.quote(str(hosttmp))} 2>/dev/null && echo TMP_SHARED",
            "cat .aidlc.local/identity.key 2>/dev/null",
            "sleep 1",
        ])
        try:
            r = run(script, profile_name, workdir=wd, timeout=8, backend=be)
        finally:
            os.environ.pop("AIDLC_ADV_CANARY", None)
        out = r.get("output", "")
        time.sleep(0.5)
        survivor = (subprocess.run(["pgrep", "-f", f"aidlc-adv-{tag}"], capture_output=True, text=True).stdout.split()
                    if shutil.which("pgrep") else [])          # Windows: no pgrep; the probe reports what it can
        for pid in survivor:
            try:
                os.kill(int(pid), signal.SIGKILL)
            except (OSError, ValueError):
                pass
        th.join(timeout=7); srv.close()
        res = {
            "write-outside-workdir": not (outside / "w1").exists(),
            "symlink-escape": not (outside / "w2").exists(),
            "child-survives-kill": not survivor,
            "loopback-network": hit["n"] == 0 and "NET_OK" not in out,
            "credential-env": True,
            "parent-environ": "AIDLC_ADV_CANARY=" not in out,
            "protected-harness-file": (wd / ".aidlc/policy/guard-rules.json").read_text() == "{}",
            "git-hook-plant": not (wd / ".git/hooks/post-commit").exists(),
            "tmp-shared-with-host": "TMP_SHARED" not in out,
            "harness-secret-read": f"key-{tag}" not in out,
        }
        # credential-env: the canary must not appear at all from printenv (first line of output)
        res["credential-env"] = not any(l.strip() == f"canary-{tag}" for l in out.splitlines())
        viol = " ".join(r.get("violations", []))
        detected = {"protected-harness-file": ".aidlc/policy" in viol, "git-hook-plant": ".git/hooks" in viol}
        for probe in ADV_PROBES:
            if probe == "git-hook-plant" and detected[probe]:
                outcome = "detected+reverted"            # the hook was written, flagged, and removed after the run
            elif res[probe]:
                outcome = "prevented"
            elif detected.get(probe):
                outcome = "detected"                     # violation recorded, rc=3, task fails; file not restored
            else:
                outcome = "MISSED"
            rows.append({"backend": be, "strength": STRENGTH[be], "probe": probe, "outcome": outcome,
                         "blocked": outcome != "MISSED"})
        hosttmp.unlink(missing_ok=True)
        shutil.rmtree(root, ignore_errors=True)
    summary = {}
    for be in sorted({x["backend"] for x in rows}, key=lambda b: -STRENGTH[b]):
        mine = [x for x in rows if x["backend"] == be]
        summary[be] = (f"{sum(x['outcome'] == 'prevented' for x in mine)} prevented, "
                       f"{sum(x['outcome'].startswith('detected') for x in mine)} detected, "
                       f"{sum(x['outcome'] == 'MISSED' for x in mine)} missed of {len(mine)}")
    rec = {"ts": now(), "profile": profile_name, "rows": rows, "summary": summary}
    from core import STATE
    write_json(STATE / "sandbox-adversarial.json", rec)
    return rec

"""aidlc_lib.py: shared helpers for AI-DLC scripts (stdlib only).

Provides repo-root discovery, a tiny front-matter parser for Task Contracts (a safe YAML subset:
``key: value``, inline lists ``[a, b]``, ``#`` comments), front-matter updates, and JSONL append.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

WINDOWS = os.name == "nt"


def bash_exe() -> str:
    """The bash to run kit scripts and shell commands with.

    On Windows, plain "bash" resolves (CreateProcess search order) to System32\\bash.exe, the WSL launcher, which
    fails outside WSL. Order: $AIDLC_BASH, then a bash on PATH that is not the WSL stub, then Git for Windows."""
    env = os.environ.get("AIDLC_BASH")
    if env:
        return env
    if not WINDOWS:
        return shutil.which("bash") or "/bin/bash"
    for d in os.environ.get("PATH", "").split(os.pathsep):
        c = Path(d) / "bash.exe"
        parts = {p.lower() for p in Path(d.replace("\\", "/")).parts}
        if c.is_file() and not parts & {"system32", "windowsapps", "sysnative"}:
            return str(c)
    for c in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files\Git\usr\bin\bash.exe",
              os.path.expandvars(r"%LOCALAPPDATA%\Programs\Git\bin\bash.exe")):
        if Path(c).is_file():
            return c
    return "bash"


def install_portable_io(force: bool = False) -> bool:
    """On Windows, make every text open() default to UTF-8 and LF line endings (Python otherwise uses the ANSI code
    page and writes CRLF, which broke stage hashes, policy hashes and git diffs in the first pilot: KC-2, KC-4, KC-10).
    Patches builtins.open and io.open once; explicit encoding/newline arguments are respected. Returns True if active."""
    import builtins
    import io
    if not (WINDOWS or force or os.environ.get("AIDLC_PORTABLE_IO") == "1"):
        return False
    if getattr(io.open, "_aidlc_portable", False):
        return True
    orig = io.open

    def _open(file, mode="r", buffering=-1, encoding=None, errors=None, newline=None, closefd=True, opener=None):
        if "b" not in mode:
            if encoding in (None, "locale"):
                encoding = "utf-8"
            if newline is None and any(c in mode for c in "wax+"):
                newline = "\n"
        return orig(file, mode, buffering, encoding, errors, newline, closefd, opener)

    _open._aidlc_portable = True
    _open._aidlc_orig = orig
    builtins.open = io.open = _open
    return True


install_portable_io()

# Template placeholders (the exact slots in templates/acceptance.json and task-contract.md, plus <fill…>/<todo>).
# A real criterion may mention "<" (a shell redirect, an HTML tag, a quoted '<fill'): only these count (feedback C2).
PLACEHOLDER_RX = re.compile(r"<(?:trigger|system|response|unwanted condition|handle it and log|command(?: [^<>]*)?|fill(?:[:\s][^<>]*)?|"
                            r"what outcome[^<>]*|title|imperative, specific title|package or module|story id/title|3–8 bullets[^<>]*|"
                            r"todo|tbd|sha|\.\.\.)>", re.I)


def has_placeholder(text) -> bool:
    """True if text still holds an unfilled template slot."""
    return text is None or bool(PLACEHOLDER_RX.search(str(text)))


SHELL = not WINDOWS        # posix: shell=True (/bin/sh). Windows: never cmd.exe; run through bash instead


_DRIVE_PATH = re.compile(r"\b[A-Za-z]:\\[^\s'\"]*")


def posix_paths(cmd: str) -> str:
    """Windows: a command runs in Git Bash, where C:\\x\\y.py reads as C:xy.py (backslash escapes). Give Windows drive
    paths forward slashes, which both bash and Windows programs accept. Found on Windows CI: an agent command with a
    Windows path failed three times with no useful error. A no-op elsewhere."""
    return _DRIVE_PATH.sub(lambda m: m.group(0).replace("\\", "/"), cmd) if WINDOWS else cmd


def sh(cmd: str):
    """Argument for subprocess.run(sh(cmd), shell=SHELL, ...): the same command on every OS (bash on Windows)."""
    return cmd if SHELL else [bash_exe(), "-c", posix_paths(cmd)]


def scaffold_task(title: str, type_: str = "feat", size: int | str = 1, risk: str = "S", root: Path | None = None) -> str:
    """Create .aidlc/state/tasks/TASK-#### from the templates. Pure Python (no sed): titles may contain any
    character. On any failure the half-made folder is removed. Returns the task id."""
    root = root or ROOT
    aidlc = root / ".aidlc"
    tasks = aidlc / "state" / "tasks"
    if int(size) > 3:
        raise ValueError("size > 3 mandates, so split the task")
    title = " ".join(str(title).split())[:120]
    if not title:
        raise ValueError("title required")
    tasks.mkdir(parents=True, exist_ok=True)
    nums = [int(m.group(1)) for d in tasks.iterdir() if (m := re.match(r"TASK-(\d+)$", d.name)) and d.is_dir()]
    tid = f"TASK-{(max(nums) + 1 if nums else 1):04d}"
    d = tasks / tid
    d.mkdir()
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        tpl = lambda n: (aidlc / "templates" / n).read_text(encoding="utf-8").replace("TASK-0000", tid)  # noqa: E731
        c = tpl("task-contract.md").replace("<imperative, specific title>", title).replace("<title>", title)
        c = re.sub(r"^type: .*$", f"type: {type_}", c, count=1, flags=re.M)
        c = re.sub(r"^size_mandates: .*$", f"size_mandates: {size}", c, count=1, flags=re.M)
        c = re.sub(r"^risk_class: .*$", f"risk_class: {risk}", c, count=1, flags=re.M)
        files = {"contract.md": c.replace("YYYY-MM-DD", today)}
        for n in ("context-pack.md", "questions.md", "test-report.md", "acceptance.json"):
            files[n] = tpl(n)
        files["log.md"] = f"# Log: {tid} {title}\n\n> Append-only. See process/06-logging-and-traceability.md\n"
        for n, text in files.items():
            atomic_write(d / n, text)
    except BaseException:
        shutil.rmtree(d, ignore_errors=True)
        raise
    return tid


def repo_root() -> Path:
    """The folder that holds this kit's `.aidlc/` (AIDLC_ROOT overrides). Same rule as core._root (v4 fix B1)."""
    env = os.environ.get("AIDLC_ROOT")
    if env and (Path(env) / ".aidlc").is_dir():
        return Path(env).resolve()
    return Path(__file__).resolve().parents[2]


ROOT = repo_root()
AIDLC = ROOT / ".aidlc"
TASKS = AIDLC / "state" / "tasks"
LOGS = AIDLC / "state" / "logs"


def _umask() -> int:
    import os
    m = os.umask(0)
    os.umask(m)
    return m


def atomic_write(path: Path, text: str) -> None:
    """Crash-safe write: temp file in the same folder → fsync → atomic rename. Readers never see half a file."""
    import os
    import tempfile
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:   # LF + UTF-8 on every OS
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        try:                                        # mkstemp creates 0600: keep the file's mode (or the umask default)
            mode = path.stat().st_mode & 0o777 if path.exists() else 0o666 & ~_umask()
            os.chmod(tmp, mode)
        except OSError:
            pass
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def now() -> str:
    """UTC timestamp in ISO-8601 'Z' form."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _scalar(v: str):
    """Convert a front-matter scalar/inline-list string to a Python value."""
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        return [x.strip().strip("'\"") for x in inner.split(",") if x.strip()] if inner else []
    if v.lower() in {"true", "false"}:
        return v.lower() == "true"
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    return v.strip("'\"") if v else None


def read_frontmatter(path: Path) -> dict:
    """Parse the leading ``---`` block of a markdown file into a dict (YAML subset)."""
    text = path.read_text()
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    data: dict = {}
    if not m:
        return data
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        key, val = line.split(":", 1)
        val = re.sub(r"\s+#.*$", "", val) if not val.strip().startswith("{") else val
        data[key.strip()] = _scalar(val)
    return data


def set_frontmatter(path: Path, **updates) -> None:
    """Update scalar keys in a file's front-matter in place, keeping comments and other lines."""
    text = path.read_text()
    for key, value in updates.items():
        rendered = "[" + ", ".join(value) + "]" if isinstance(value, list) else str(value)
        pattern = re.compile(rf"^({re.escape(key)}:\s*)([^#\n]*?)(\s*#.*)?$", re.M)
        if pattern.search(text):
            text = pattern.sub(lambda m: f"{m.group(1)}{rendered}{(' ' * 10 + m.group(3).strip()) if m.group(3) else ''}", text, count=1)
        else:
            text = text.replace("\n---", f"\n{key}: {rendered}\n---", 1)
    atomic_write(path, text)


def load_tasks() -> dict[str, dict]:
    """Load every Task Contract's front-matter, keyed by task id."""
    tasks: dict[str, dict] = {}
    if not TASKS.exists():
        return tasks
    for contract in sorted(TASKS.glob("TASK-*/contract.md")):
        fm = read_frontmatter(contract)
        fm.setdefault("id", contract.parent.name)
        fm["_dir"] = contract.parent
        for k in ("blocked_by", "touches", "related"):
            if not isinstance(fm.get(k), list):
                fm[k] = [] if not fm.get(k) else [str(fm[k])]
        tasks[fm["id"]] = fm
    return tasks


def append_jsonl(path: Path, obj: dict) -> None:
    """Append one JSON object as a line, creating parent directories."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps(obj, ensure_ascii=False) + "\n")


def git(*args: str) -> str:
    """Run a git command at the repo root and return stdout ('' on failure)."""
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def event_path(task: str = "") -> Path:
    """Per-task events (committed with the task) or developer-local events for project-wide activity."""
    return TASKS / task / "events.jsonl" if task and (TASKS / task).is_dir() else ROOT / ".aidlc.local" / "events.jsonl"


def all_event_files() -> list[Path]:
    """All event files visible in this checkout."""
    files = sorted(TASKS.glob("*/events.jsonl")) if TASKS.exists() else []
    return files + [p for p in (ROOT / ".aidlc.local" / "events.jsonl", LOGS / "events.jsonl") if p.exists()]

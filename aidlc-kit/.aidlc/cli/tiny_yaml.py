"""tiny_yaml.py: a small, safe, stdlib-only YAML reader for the subset used by CI files and API specs.

Supported: block mappings and sequences, plain/quoted scalars, ``|`` and ``>`` block scalars, comments,
simple flow sequences/maps on one line (``[a, b]``, ``{a: 1}``), ints/floats/bools/null.
Not supported (by design, returns best effort): anchors/aliases, tags, multi-document streams, complex keys.

It never executes anything (unlike yaml.load); it is good enough for GitHub Actions / GitLab CI / OpenAPI /
AsyncAPI / Kubernetes manifests, which is all the kit needs. If PyYAML is installed it is used instead.
"""
from __future__ import annotations

import json
import re

try:  # prefer a real parser when available (still safe_load only)
    import yaml as _pyyaml  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    _pyyaml = None


def _scalar(s: str):
    """Convert a plain scalar to a Python value."""
    s = s.strip()
    if s == "" or s in {"~", "null", "Null", "NULL"}:
        return None
    if s[0] in "\"'" and s[-1] == s[0] and len(s) >= 2:
        body = s[1:-1]
        return body.replace("''", "'") if s[0] == "'" else body.encode().decode("unicode_escape", "ignore")
    if s in {"true", "True", "TRUE", "yes", "on"}:
        return True
    if s in {"false", "False", "FALSE", "no", "off"}:
        return False
    if re.fullmatch(r"[-+]?\d+", s):
        return int(s)
    if re.fullmatch(r"[-+]?\d*\.\d+([eE][-+]?\d+)?", s):
        return float(s)
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        return [] if not inner else [_scalar(x) for x in _split_flow(inner)]
    if s.startswith("{") and s.endswith("}"):
        inner = s[1:-1].strip()
        out = {}
        for part in _split_flow(inner) if inner else []:
            if ":" in part:
                k, v = part.split(":", 1)
                out[str(_scalar(k))] = _scalar(v)
        return out
    return s


def _split_flow(s: str) -> list[str]:
    """Split a flow collection body on top-level commas."""
    parts, depth, cur, q = [], 0, "", None
    for ch in s:
        if q:
            cur += ch
            if ch == q:
                q = None
            continue
        if ch in "\"'":
            q = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(cur.strip())
            cur = ""
            continue
        cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


def _strip_comment(line: str) -> str:
    """Remove a trailing comment that is not inside quotes."""
    q = None
    for i, ch in enumerate(line):
        if q:
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i].rstrip()
    return line.rstrip()


def loads(text: str):
    """Parse YAML text into Python objects (subset; see module docstring)."""
    if _pyyaml is not None:
        try:
            return _pyyaml.safe_load(text)
        except Exception:
            pass
    stripped = text.strip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            pass
    raw = text.replace("\t", "  ").splitlines()
    lines: list[tuple[int, str, int]] = []  # (indent, content, original index)
    for i, ln in enumerate(raw):
        if ln.strip() in {"---", "..."}:
            continue
        c = _strip_comment(ln)
        if c.strip():
            lines.append((len(c) - len(c.lstrip(" ")), c.strip(), i))
    pos = 0

    def block_scalar(style: str, parent_indent: int, start_idx: int) -> str:
        """Read a | or > block scalar from the raw lines after start_idx."""
        nonlocal pos
        body, ind = [], None
        j = start_idx + 1
        while j < len(raw):
            ln = raw[j].replace("\t", "  ")
            if ln.strip() == "":
                body.append("")
                j += 1
                continue
            cur = len(ln) - len(ln.lstrip(" "))
            if cur <= parent_indent:
                break
            ind = cur if ind is None else ind
            body.append(ln[ind:] if cur >= ind else ln.strip())
            j += 1
        while pos < len(lines) and lines[pos][2] < j:
            pos += 1
        while body and body[-1] == "":
            body.pop()
        return "\n".join(body) + "\n" if style.startswith("|") else " ".join(x for x in body if x) + "\n"

    def parse(indent: int):
        nonlocal pos
        if pos >= len(lines):
            return None
        if lines[pos][1].startswith("- ") or lines[pos][1] == "-":
            seq = []
            while pos < len(lines) and lines[pos][0] == indent and (lines[pos][1].startswith("- ") or lines[pos][1] == "-"):
                ind, content, idx = lines[pos]
                item = content[1:].strip()
                pos += 1
                if not item:
                    seq.append(parse(lines[pos][0]) if pos < len(lines) and lines[pos][0] > indent else None)
                elif re.match(r"^[^\"'\[{][^:]*:(\s|$)", item) or re.match(r"^[\"'][^\"']+[\"']:(\s|$)", item):
                    # inline mapping start inside a sequence item: re-inject as a mapping at a deeper indent
                    pos -= 1
                    lines[pos] = (ind + 2, item, idx)
                    seq.append(parse(ind + 2))
                elif item in {"|", ">", "|-", ">-", "|+", ">+"}:
                    seq.append(block_scalar(item, ind, idx))
                else:
                    seq.append(_scalar(item))
            return seq
        mapping: dict = {}
        while pos < len(lines) and lines[pos][0] == indent and not lines[pos][1].startswith("- "):
            ind, content, idx = lines[pos]
            m = re.match(r"^(\"[^\"]*\"|'[^']*'|[^:]+?)\s*:(\s+(.*))?$", content)
            if not m:
                pos += 1
                continue
            rk = m.group(1).strip()
            key = rk[1:-1] if rk[:1] in "\"'" and rk[-1:] == rk[:1] else rk   # keys stay strings ('on' is not True)
            val = (m.group(3) or "").strip()
            pos += 1
            if val in {"|", ">", "|-", ">-", "|+", ">+"}:
                mapping[key] = block_scalar(val, ind, idx)
            elif val:
                mapping[key] = _scalar(val)
            elif pos < len(lines) and (lines[pos][0] > indent or (lines[pos][0] == indent and lines[pos][1].startswith("- "))):
                mapping[key] = parse(lines[pos][0])
            else:
                mapping[key] = None
        return mapping

    return parse(lines[0][0]) if lines else None


def load_file(path) -> object:
    """Parse a YAML (or JSON) file; returns None on any error."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return loads(fh.read())
    except OSError:
        return None

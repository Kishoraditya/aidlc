"""reuse.py: open-source components a task builds on, visible in its contract (pilot feedback, "missing" #5).

Contract front-matter: ``reuses: [openmls@0.6 (MIT), sqlcipher@4.6 (BSD-3-Clause)]``. `plan --validate` checks that
each entry has a name, a version and a licence, and that the licence is allowed: ``licences.allowed`` in config
(default: common permissive licences). Copyleft (GPL/AGPL/SSPL/…) needs the name in ``licences.approved``, which a
human sets after legal review. The entries also appear in the fast-lane brief and the PR body.
"""
from __future__ import annotations

import re

from core import load_config

ALLOWED = ["MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "MPL-2.0", "Zlib", "Unlicense", "CC0-1.0", "PostgreSQL",
           "Python-2.0", "BSL-1.0", "0BSD", "OpenSSL", "LGPL-2.1", "LGPL-3.0"]
COPYLEFT = re.compile(r"\b(A?GPL|SSPL|EUPL|OSL|BUSL|Commons Clause|CC-BY-NC)", re.I)
ENTRY = re.compile(r"^\s*([A-Za-z0-9@/._+-]+?)@([\w.+-]+)\s*\(?\s*([A-Za-z0-9.+-]+(?:[ -][A-Za-z0-9.+-]+)?)\s*\)?\s*$")


def entries(t: dict) -> list[str]:
    r = t.get("reuses") or []
    return [str(x) for x in (r if isinstance(r, list) else [r]) if str(x).strip()]


def check(t: dict) -> list[str]:
    cfg = load_config().get("licences") or {}
    allowed = {x.lower() for x in (cfg.get("allowed") or ALLOWED)}
    approved = {x.lower() for x in cfg.get("approved") or []}
    out = []
    for e in entries(t):
        m = ENTRY.match(e)
        if not m:
            out.append(f"{t['id']}: reuses '{e}' must look like name@version (Licence)")
            continue
        name, _ver, lic = m.groups()
        if name.lower() in approved:
            continue
        if COPYLEFT.search(lic):
            out.append(f"{t['id']}: reuses {name} under {lic} (copyleft): a human adds it to licences.approved after legal review")
        elif lic.lower() not in allowed:
            out.append(f"{t['id']}: reuses {name} under {lic}, not in licences.allowed")
    return out


def summary(t: dict) -> str:
    return ", ".join(entries(t)) or "none"

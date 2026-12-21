"""Resilient calls to external tools and APIs (v3.3): retries with backoff + Retry-After, circuit breakers,
credential-expiry detection and partial-response handling.

Every outbound HTTP call the harness makes (integrations, CI providers, notifications, registries) goes through
``http()``. Failure semantics are explicit so the pipeline can classify them:

* ``CredentialExpired`` : 401/403 or provider "token expired" text. Never retried; a human renews the credential.
* ``RateLimited``       : 429 / 403 with rate-limit headers after the retry budget. Carries ``retry_after``.
* ``CircuitOpen``       : this host failed N times recently; calls short-circuit until the cool-down ends.
* ``PartialResponse``   : body truncated or not valid JSON when JSON was expected (retried, then raised).

State lives in ``.aidlc.local/circuits.json`` (per host), so a burst of failures in one run protects the next.
"""
from __future__ import annotations

import http.client as httpclient
import json
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from email.utils import parsedate_to_datetime

from core import LOCAL, event, load_config, read_json, write_json

CIRCUITS = LOCAL / "circuits.json"


class ExternalError(RuntimeError):
    kind = "tool_failure"


class CredentialExpired(ExternalError):
    kind = "credential_expired"


class RateLimited(ExternalError):
    kind = "rate_limited"

    def __init__(self, msg: str, retry_after: float | None = None):
        super().__init__(msg)
        self.retry_after = retry_after


class CircuitOpen(ExternalError):
    kind = "circuit_open"


class PartialResponse(ExternalError):
    kind = "partial_response"


def _cfg() -> dict:
    c = (load_config().get("resilience") or {})
    return {"retries": int(c.get("retries", 3)), "base_delay": float(c.get("base_delay_s", 0.5)), "max_delay": float(c.get("max_delay_s", 30)),
            "breaker_failures": int(c.get("breaker_failures", 5)), "breaker_cooldown": float(c.get("breaker_cooldown_s", 120)),
            "timeout": float(c.get("timeout_s", 30))}


def _retry_after(headers) -> float | None:
    v = headers.get("Retry-After") if headers else None
    if not v:
        reset = headers.get("X-RateLimit-Reset") if headers else None
        if reset and str(reset).isdigit():
            return max(0.0, int(reset) - time.time())
        return None
    if str(v).strip().isdigit():
        return float(v)
    try:
        return max(0.0, parsedate_to_datetime(v).timestamp() - time.time())
    except (TypeError, ValueError):
        return None


def circuit(host: str) -> dict:
    return (read_json(CIRCUITS, {}) or {}).get(host, {"failures": 0, "opened_at": 0})


def _set_circuit(host: str, ok: bool) -> None:
    c = _cfg()
    allc = read_json(CIRCUITS, {}) or {}
    s = allc.get(host, {"failures": 0, "opened_at": 0})
    if ok:
        s = {"failures": 0, "opened_at": 0}
    else:
        s["failures"] = s.get("failures", 0) + 1
        if s["failures"] >= c["breaker_failures"]:
            s["opened_at"] = time.time()
    allc[host] = s
    write_json(CIRCUITS, allc)


def http(method: str, url: str, headers: dict | None = None, body: dict | bytes | None = None, expect_json: bool = True,
         retries: int | None = None, sleep=time.sleep) -> dict | str:
    """One resilient HTTP call. Returns parsed JSON (or text). Raises a typed ExternalError."""
    c = _cfg()
    retries = c["retries"] if retries is None else retries
    host = urllib.parse.urlparse(url).netloc
    st = circuit(host)
    if st.get("opened_at") and time.time() - st["opened_at"] < c["breaker_cooldown"]:
        raise CircuitOpen(f"circuit open for {host}: {st['failures']} recent failures; retry after {int(c['breaker_cooldown'] - (time.time() - st['opened_at']))}s")
    data = body if isinstance(body, bytes) else (json.dumps(body).encode() if body is not None else None)
    hdrs = {"Accept": "application/json", **({"Content-Type": "application/json"} if body is not None and not isinstance(body, bytes) else {}), **(headers or {})}
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, method=method, headers=hdrs, data=data)
            with urllib.request.urlopen(req, timeout=c["timeout"]) as r:
                raw = r.read()
                declared = r.headers.get("Content-Length")
                if declared and declared.isdigit() and int(declared) != len(raw):
                    raise PartialResponse(f"{host}: got {len(raw)} of {declared} bytes")
                txt = raw.decode(errors="replace")
                if expect_json:
                    try:
                        out = json.loads(txt) if txt.strip() else {}
                    except json.JSONDecodeError as e:
                        raise PartialResponse(f"{host}: response is not valid JSON ({e.msg} at {e.pos})") from e
                else:
                    out = txt
            _set_circuit(host, True)
            return out
        except urllib.error.HTTPError as e:
            text = ""
            try:
                text = e.read().decode(errors="replace")[:300]
            except Exception:
                pass
            ra = _retry_after(e.headers)
            limited = e.code == 429 or (e.code == 403 and (e.headers.get("X-RateLimit-Remaining") == "0" or "rate limit" in text.lower()))
            if e.code in (401, 403) and not limited or "token expired" in text.lower() or "bad credentials" in text.lower():
                event("integration", "fail", "", "credential-expired", host=host, http_status=e.code)
                raise CredentialExpired(f"{host} rejected the credential (HTTP {e.code}). Renew it; the harness will not retry.") from e
            if limited:
                last = RateLimited(f"{host} rate-limited (HTTP {e.code})", ra)
                if attempt < retries and (ra is None or ra <= c["max_delay"]):
                    sleep(ra if ra is not None else min(c["max_delay"], c["base_delay"] * 2 ** attempt))
                    continue
                raise last from e
            if 500 <= e.code < 600 or e.code in (408, 409):
                last = ExternalError(f"{host} HTTP {e.code}: {text[:120]}")
                _set_circuit(host, False)
            else:
                raise ExternalError(f"{host} HTTP {e.code}: {text[:160]}") from e   # 4xx: our bug, not transient
        except PartialResponse as e:
            last = e
            _set_circuit(host, False)
        except httpclient.HTTPException as e:          # IncompleteRead, RemoteDisconnected mid-body …
            last = PartialResponse(f"{host}: truncated response ({type(e).__name__})")
            _set_circuit(host, False)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = ExternalError(f"{host} unreachable: {getattr(e, 'reason', e)}")
            _set_circuit(host, False)
        if attempt < retries:
            sleep(min(c["max_delay"], c["base_delay"] * 2 ** attempt) * (0.5 + random.random()))
    event("integration", "fail", "", "external-call", host=host, error=str(last)[:160])
    raise last if last else ExternalError(f"{host}: failed")

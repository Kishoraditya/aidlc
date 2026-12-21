"""providers.py: a pluggable model-provider layer for the aidlc harness (stdlib only).

Purpose
    The harness is deterministic software first. A model is called only at the few places where rules cannot decide
    (planning, review, triage) and for embeddings (semantic context retrieval). This module is the one door to those
    calls: it maps a *role* to a "provider/model" spec, sends one request in that provider's own wire format, retries
    transient failures, redacts the prompt before it leaves the machine, and logs usage (never the prompt).

Configuration (merged by core.load_config(): defaults → .aidlc/config.json → .aidlc.local/config.json)::

    "models": {
      "roles": {"planner": "anthropic/<model-id>", "reviewer": "openai/<model-id>", "triage": "...",
                "builder": "...", "embed": "openai/<embedding-model-id>"},
      "default": "",                 # used for any chat role without its own entry (never for "embed")
      "timeout_s": 120, "max_retries": 2, "backoff_s": 1.0,
      "prices": {"anthropic/<model-id>": {"in_per_mtok": 0, "out_per_mtok": 0}},
      "providers": {"<name>": {"base_url": "...", "api_key_env": "...", "kind": "openai"}}
    }

    No model ids are built in: every role is "not configured" until you name one. Keys live only in environment
    variables; config names the variable (``api_key_env``), never the value.

Environment
    AIDLC_MODEL_<ROLE>      e.g. AIDLC_MODEL_PLANNER=openrouter/<vendor>/<model-id>; wins over config.
    <NAME>_BASE_URL         overrides a provider's base url (OPENAI_BASE_URL, GEMINI_BASE_URL, BEDROCK_BASE_URL, ...).
    AIDLC_MODELS_FAKE       path to a JSON file {role: "text" | ["t1", "t2", ...], "*": fallback}. complete() then
                            returns canned text with no network (for other modules' tests). A list is consumed in order
                            across processes (the file is rewritten); its last item repeats once the rest are used.

Model spec
    "provider/model"; the model part may itself hold slashes (openrouter/<vendor>/<model-id>).

Honesty note
    Every wire format here was written from each provider's public API docs and tested only against a local mock
    server (tests/test_providers.py). No live provider was called while building it. Run ``aidlc models test --role X``
    (one tiny real call, a few tokens, your choice and your bill) before relying on a provider.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit

import core

ROLES = ["planner", "reviewer", "triage", "builder", "embed"]
MODEL_DEFAULTS: dict = {"roles": {}, "default": "", "timeout_s": 120, "max_retries": 2, "backoff_s": 1.0,
                        "prices": {}, "providers": {}}

# name → kind, base url, key env var(s) (any one of them is enough). key_optional: the server may run without a key.
# json_format: the API accepts response_format json_object. max_tokens_field: OpenAI's own API wants the newer name.
BUILTIN: dict[str, dict] = {
    "anthropic": {"kind": "anthropic", "base_url": "https://api.anthropic.com", "key_env": ["ANTHROPIC_API_KEY"]},
    "openai": {"kind": "openai", "base_url": "https://api.openai.com/v1", "key_env": ["OPENAI_API_KEY"],
               "max_tokens_field": "max_completion_tokens"},
    "azure": {"kind": "azure", "base_url": "", "base_env": "AZURE_OPENAI_ENDPOINT", "key_env": ["AZURE_OPENAI_API_KEY"],
              "max_tokens_field": "max_completion_tokens"},
    "gemini": {"kind": "gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta",
               "key_env": ["GEMINI_API_KEY", "GOOGLE_API_KEY"]},
    "bedrock": {"kind": "bedrock", "base_url": "", "key_env": ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"]},
    "cohere": {"kind": "cohere", "base_url": "https://api.cohere.com", "key_env": ["COHERE_API_KEY"]},
    "openrouter": {"kind": "openai", "base_url": "https://openrouter.ai/api/v1", "key_env": ["OPENROUTER_API_KEY"]},
    "deepseek": {"kind": "openai", "base_url": "https://api.deepseek.com", "key_env": ["DEEPSEEK_API_KEY"]},
    "mistral": {"kind": "openai", "base_url": "https://api.mistral.ai/v1", "key_env": ["MISTRAL_API_KEY"]},
    "groq": {"kind": "openai", "base_url": "https://api.groq.com/openai/v1", "key_env": ["GROQ_API_KEY"]},
    "xai": {"kind": "openai", "base_url": "https://api.x.ai/v1", "key_env": ["XAI_API_KEY"]},
    "together": {"kind": "openai", "base_url": "https://api.together.xyz/v1", "key_env": ["TOGETHER_API_KEY"]},
    "fireworks": {"kind": "openai", "base_url": "https://api.fireworks.ai/inference/v1", "key_env": ["FIREWORKS_API_KEY"]},
    "perplexity": {"kind": "openai", "base_url": "https://api.perplexity.ai", "key_env": ["PERPLEXITY_API_KEY"],
                   "json_format": False},
    "cerebras": {"kind": "openai", "base_url": "https://api.cerebras.ai/v1", "key_env": ["CEREBRAS_API_KEY"]},
    "moonshot": {"kind": "openai", "base_url": "https://api.moonshot.ai/v1", "key_env": ["MOONSHOT_API_KEY"]},
    "qwen": {"kind": "openai", "base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
             "key_env": ["DASHSCOPE_API_KEY"]},
    "nvidia": {"kind": "openai", "base_url": "https://integrate.api.nvidia.com/v1", "key_env": ["NVIDIA_API_KEY"]},
    "huggingface": {"kind": "openai", "base_url": "https://router.huggingface.co/v1", "key_env": ["HF_TOKEN"]},
    "ollama": {"kind": "openai", "base_url": "http://localhost:11434/v1", "key_env": []},
    "lmstudio": {"kind": "openai", "base_url": "http://localhost:1234/v1", "key_env": []},
    "vllm": {"kind": "openai", "base_url": "", "key_env": ["VLLM_API_KEY"], "key_optional": True},
    "litellm": {"kind": "openai", "base_url": "", "key_env": ["LITELLM_API_KEY"], "key_optional": True},
}
ALIASES = {"dashscope": "qwen", "hf": "huggingface", "google": "gemini", "aws": "bedrock", "claude": "anthropic"}
EMBED_KINDS = {"openai", "azure", "gemini", "cohere", "bedrock"}


class ProviderError(RuntimeError):
    """A model call failed. The message never holds a key or the prompt."""


class NotConfigured(ProviderError):
    """The role has no model, or the provider's key/endpoint is missing."""


# --------------------------------------------------------------------------------------------------
# Configuration and resolution
# --------------------------------------------------------------------------------------------------
def settings() -> dict:
    """The merged ``models`` section with defaults filled in."""
    return core._merge(MODEL_DEFAULTS, core.load_config().get("models") or {})


def _provider_def(name: str, cfg: dict) -> dict | None:
    """Built-in definition merged with ``models.providers.<name>``; a config-only provider is OpenAI-compatible."""
    base = dict(BUILTIN.get(name) or {})
    over = (cfg.get("providers") or {}).get(name) or {}
    if not base and not over:
        return None
    d = core._merge(base or {"kind": "openai", "base_url": "", "key_env": []}, over)
    if over.get("api_key_env"):
        keys = over["api_key_env"]
        d["key_env"] = list(keys) if isinstance(keys, list) else [keys]
    return d


def _env_base(name: str, d: dict) -> str:
    """Base-url override from the environment: <NAME>_BASE_URL, then the provider's own variable (Azure, vLLM...)."""
    for var in (f"{name.upper()}_BASE_URL", d.get("base_env") or ""):
        if var and os.environ.get(var):
            return os.environ[var].strip()
    return ""


def _spec_for(role: str, cfg: dict) -> str:
    env = os.environ.get("AIDLC_MODEL_" + re.sub(r"[^A-Z0-9]", "_", role.upper()))
    if env:
        return env.strip()
    spec = (cfg.get("roles") or {}).get(role) or ""
    if not spec and role != "embed":           # a chat default would not be an embedding model
        spec = cfg.get("default") or ""
    return str(spec).strip()


def resolve(role: str) -> dict | None:
    """Resolve a role to its provider and model. None when the role has no model at all.

    Returns {"role", "provider", "model", "kind", "base_url", "key_env": [names], "configured", "missing": [...],
    "options": {...provider settings}}. ``missing`` names what is absent (env var names, never values)."""
    cfg = settings()
    spec = _spec_for(role, cfg)
    if not spec:
        return None
    prov, _, model = spec.partition("/")
    prov = ALIASES.get(prov.lower(), prov.lower())
    out = {"role": role, "provider": prov, "model": model, "kind": "", "base_url": "", "key_env": [],
           "configured": False, "missing": [], "options": {}}
    if not model:
        out["missing"].append(f"model spec '{spec}' must be provider/model")
        return out
    d = _provider_def(prov, cfg)
    if d is None:
        out["missing"].append(f"unknown provider '{prov}' (add it under models.providers)")
        return out
    out.update(kind=d.get("kind", "openai"), key_env=list(d.get("key_env") or []), options=d)
    base = _env_base(prov, d) or d.get("base_url") or ""
    if out["kind"] == "bedrock":
        out["options"]["region"] = (os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")
                                    or d.get("region") or "us-east-1")
        base = base or f"https://bedrock-runtime.{out['options']['region']}.amazonaws.com"
        if not os.environ.get("AWS_BEARER_TOKEN_BEDROCK"):
            out["missing"] += [k for k in out["key_env"] if not os.environ.get(k)]
    elif out["key_env"] and not d.get("key_optional") and not any(os.environ.get(k) for k in out["key_env"]):
        out["missing"].append(" or ".join(out["key_env"]))
    if out["kind"] == "azure":
        out["options"]["api_version"] = os.environ.get("AZURE_OPENAI_API_VERSION") or d.get("api_version") or "2024-10-21"
    if not base:
        out["missing"].append(d.get("base_env") or f"{prov.upper()}_BASE_URL")
    out["base_url"] = base.rstrip("/")
    out["configured"] = not out["missing"]
    return out


def _key(r: dict) -> str:
    return next((os.environ[k] for k in r["key_env"] if os.environ.get(k)), "")


def available() -> list[dict]:
    """One row per role and per built-in provider: is it usable? Shows env var *names* only, never values."""
    cfg = settings()
    rows = []
    for role in sorted(set(ROLES) | set(cfg.get("roles") or {})):
        r = resolve(role)
        rows.append({"type": "role", "name": role, "spec": f"{r['provider']}/{r['model']}" if r else "",
                     "configured": bool(r and r["configured"]),
                     "missing": [] if (r and r["configured"]) else ((r or {}).get("missing") or ["no model set"])})
    for name in sorted(set(BUILTIN) | set(cfg.get("providers") or {})):
        d = _provider_def(name, cfg) or {}
        keys = list(d.get("key_env") or [])
        key_set = (bool(os.environ.get("AWS_BEARER_TOKEN_BEDROCK")) or all(os.environ.get(k) for k in keys)) \
            if d.get("kind") == "bedrock" else (not keys or d.get("key_optional") or any(os.environ.get(k) for k in keys))
        rows.append({"type": "provider", "name": name, "kind": d.get("kind", "openai"), "key_env": keys,
                     "key_set": bool(key_set), "base_url": _env_base(name, d) or d.get("base_url") or "(set via env)"})
    return rows


# --------------------------------------------------------------------------------------------------
# AWS Signature Version 4 (for Bedrock), stdlib only
# --------------------------------------------------------------------------------------------------
def _hmac(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def sigv4_headers(method: str, url: str, headers: dict, body: bytes, region: str, service: str,
                  access_key: str, secret_key: str, session_token: str = "", amz_date: str = "") -> dict:
    """Return the headers to add (Authorization, X-Amz-Date, X-Amz-Security-Token) for an AWS SigV4 request.

    Steps (AWS "Signature Version 4 signing process"):
      1. canonical request = method, canonical URI, canonical query, canonical headers, signed header names,
         hex SHA-256 of the body. Non-S3 services encode each path segment *twice*: the path we send is already
         encoded once (a model id's ':' is %3A), so quoting it again turns '%' into '%25', as botocore does.
      2. string to sign = algorithm, timestamp, credential scope (date/region/service/aws4_request), hash of (1).
      3. signing key = HMAC chain over "AWS4"+secret → date → region → service → "aws4_request".
      4. signature = hex HMAC(signing key, string to sign).
    Every header passed in ``headers`` is signed, plus host and x-amz-date (and the session token when given)."""
    u = urlsplit(url)
    t = amz_date or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    date = t[:8]
    add = {"X-Amz-Date": t}
    if session_token:
        add["X-Amz-Security-Token"] = session_token
    signed = {k.lower().strip(): " ".join(str(v).split()) for k, v in {**headers, **add}.items()}
    signed["host"] = u.netloc
    names = sorted(signed)
    canonical_uri = quote(u.path or "/", safe="/-_.~")
    pairs = sorted((quote(k, safe="-_.~"), quote(v, safe="-_.~"))
                   for k, _, v in (p.partition("=") for p in u.query.split("&") if p))
    canonical_query = "&".join(f"{k}={v}" for k, v in pairs)
    canonical = "\n".join([method.upper(), canonical_uri, canonical_query,
                           "".join(f"{n}:{signed[n]}\n" for n in names), ";".join(names),
                           hashlib.sha256(body or b"").hexdigest()])
    scope = f"{date}/{region}/{service}/aws4_request"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", t, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    k = _hmac(_hmac(_hmac(_hmac(("AWS4" + secret_key).encode(), date), region), service), "aws4_request")
    sig = hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest()
    add["Authorization"] = (f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, "
                            f"SignedHeaders={';'.join(names)}, Signature={sig}")
    return add


# --------------------------------------------------------------------------------------------------
# HTTP with retries
# --------------------------------------------------------------------------------------------------
def _auth(r: dict, url: str, headers: dict, body: bytes) -> dict:
    """Provider-specific authentication headers (computed per attempt: SigV4 is time-stamped)."""
    kind, key = r["kind"], _key(r)
    if kind == "anthropic":
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}
    if kind == "azure":
        return {"api-key": key}
    if kind == "gemini":
        return {"x-goog-api-key": key}
    if kind == "bedrock":
        if os.environ.get("AWS_BEARER_TOKEN_BEDROCK"):
            return {"Authorization": "Bearer " + os.environ["AWS_BEARER_TOKEN_BEDROCK"]}
        return sigv4_headers("POST", url, headers, body, r["options"]["region"], "bedrock",
                             os.environ.get("AWS_ACCESS_KEY_ID", ""), os.environ.get("AWS_SECRET_ACCESS_KEY", ""),
                             os.environ.get("AWS_SESSION_TOKEN", ""))
    return {"Authorization": "Bearer " + key} if key else {}


def _retry_after(err: urllib.error.HTTPError) -> float | None:
    val = err.headers.get("Retry-After") if err.headers is not None else None
    try:
        return max(0.0, float(val)) if val is not None else None
    except ValueError:                 # an HTTP-date: fall back to exponential backoff
        return None


def _error_text(raw: bytes) -> str:
    """Short, redacted error message from a provider's error body (never echoes headers)."""
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
        err = data.get("error", data) if isinstance(data, dict) else data
        if isinstance(data, list) and data:
            err = data[0].get("error", data[0]) if isinstance(data[0], dict) else data[0]
        msg = err.get("message") if isinstance(err, dict) else err
        msg = msg or (data.get("message") if isinstance(data, dict) else "")
    except (ValueError, AttributeError):
        msg = raw.decode("utf-8", "replace")
    return core.redact(str(msg or "")[:300])


def _post(r: dict, url: str, payload: dict, cfg: dict) -> dict:
    """POST JSON with auth; retry 429/5xx/network errors with exponential backoff (honouring Retry-After)."""
    body = json.dumps(payload).encode("utf-8")
    retries, backoff = int(cfg.get("max_retries", 2)), float(cfg.get("backoff_s", 1.0))
    timeout = float(cfg.get("timeout_s", 120))
    for attempt in range(retries + 1):
        headers = {"Content-Type": "application/json", "Accept": "application/json",
                   "User-Agent": f"aidlc-kit/{core.VERSION}"}
        headers.update(_auth(r, url, headers, body))
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as e:
            raw = e.read() if hasattr(e, "read") else b""
            transient = e.code == 429 or e.code >= 500
            if transient and attempt < retries:
                wait = _retry_after(e)
                time.sleep(min(60.0, wait if wait is not None else backoff * (2 ** attempt)))
                continue
            err = ProviderError(f"{r['provider']} HTTP {e.code}: {_error_text(raw) or e.reason}")
            err.code = e.code  # type: ignore[attr-defined]
            raise err from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if attempt < retries:
                time.sleep(min(60.0, backoff * (2 ** attempt)))
                continue
            reason = getattr(e, "reason", e)
            raise ProviderError(f"{r['provider']} unreachable at {urlsplit(url).netloc}: {core.redact(str(reason))}") from None
        except ValueError:
            raise ProviderError(f"{r['provider']} returned a non-JSON response") from None
    raise ProviderError(f"{r['provider']}: retries exhausted")   # pragma: no cover (loop always returns or raises)


# --------------------------------------------------------------------------------------------------
# Wire formats: build a chat request, parse a chat response
# --------------------------------------------------------------------------------------------------
JSON_HINT = "Respond with a single valid JSON value only: no prose, no code fences."


def _build_chat(r: dict, prompt: str, system: str, max_tokens: int, temperature: float, json_mode: bool) -> tuple[str, dict]:
    kind, model, base, opt = r["kind"], r["model"], r["base_url"], r["options"]
    if json_mode:                       # every API gets the instruction; some also get a native JSON switch
        system = (system + "\n\n" + JSON_HINT).strip()
    send_temp = opt.get("temperature", True) is not False
    if kind == "anthropic":
        p = {"model": model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
        if system:
            p["system"] = system
        if send_temp:
            p["temperature"] = temperature
        return f"{base}/v1/messages", p
    if kind in ("openai", "azure"):
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        p = {"messages": msgs, opt.get("max_tokens_field", "max_tokens"): max_tokens}
        if send_temp:
            p["temperature"] = temperature
        if json_mode and opt.get("json_format", True):
            p["response_format"] = {"type": "json_object"}
        if kind == "azure":
            return f"{base}/openai/deployments/{quote(model, safe='')}/chat/completions?api-version={opt['api_version']}", p
        p["model"] = model
        return f"{base}/chat/completions", p
    if kind == "gemini":
        gc: dict = {"maxOutputTokens": max_tokens}
        if send_temp:
            gc["temperature"] = temperature
        if json_mode:
            gc["responseMimeType"] = "application/json"
        p = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": gc}
        if system:
            p["systemInstruction"] = {"parts": [{"text": system}]}
        return f"{base}/models/{_gemini_model(model)}:generateContent", p
    if kind == "bedrock":
        ic: dict = {"maxTokens": max_tokens}
        if send_temp:
            ic["temperature"] = temperature
        p = {"messages": [{"role": "user", "content": [{"text": prompt}]}], "inferenceConfig": ic}
        if system:
            p["system"] = [{"text": system}]
        return f"{base}/model/{quote(model, safe='')}/converse", p
    if kind == "cohere":
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        p = {"model": model, "messages": msgs, "max_tokens": max_tokens}
        if send_temp:
            p["temperature"] = temperature
        return f"{base}/v2/chat", p
    raise NotConfigured(f"provider kind '{kind}' is not supported (use anthropic, openai, azure, gemini, bedrock, cohere)")


def _gemini_model(model: str) -> str:
    return model[len("models/"):] if model.startswith("models/") else model


def _parse_chat(kind: str, d: dict) -> tuple[str, int, int]:
    """(text, input_tokens, output_tokens) from each API's response shape."""
    if kind == "anthropic":
        text = "".join(b.get("text", "") for b in d.get("content") or [] if b.get("type", "text") == "text")
        u = d.get("usage") or {}
        return text, int(u.get("input_tokens") or 0), int(u.get("output_tokens") or 0)
    if kind in ("openai", "azure"):
        ch = (d.get("choices") or [{}])[0]
        content = (ch.get("message") or {}).get("content") or ""
        if isinstance(content, list):   # some compatible servers return content parts
            content = "".join(c.get("text", "") for c in content if isinstance(c, dict))
        u = d.get("usage") or {}
        return content, int(u.get("prompt_tokens") or 0), int(u.get("completion_tokens") or 0)
    if kind == "gemini":
        cand = (d.get("candidates") or [{}])[0]
        text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts") or [] if not p.get("thought"))
        u = d.get("usageMetadata") or {}
        return text, int(u.get("promptTokenCount") or 0), int(u.get("candidatesTokenCount") or 0)
    if kind == "bedrock":
        msg = (d.get("output") or {}).get("message") or {}
        text = "".join(c.get("text", "") for c in msg.get("content") or [] if "text" in c)
        u = d.get("usage") or {}
        return text, int(u.get("inputTokens") or 0), int(u.get("outputTokens") or 0)
    if kind == "cohere":
        msg = d.get("message") or {}
        text = "".join(c.get("text", "") for c in msg.get("content") or [] if c.get("type", "text") == "text")
        tok = (d.get("usage") or {}).get("tokens") or (d.get("usage") or {}).get("billed_units") or {}
        return text, int(tok.get("input_tokens") or 0), int(tok.get("output_tokens") or 0)
    return "", 0, 0


# --------------------------------------------------------------------------------------------------
# Usage logging and cost
# --------------------------------------------------------------------------------------------------
def _cost(cfg: dict, provider: str, model: str, tin: int, tout: int) -> tuple[float, bool]:
    prices = cfg.get("prices") or {}
    p = prices.get(f"{provider}/{model}") or prices.get(model)
    if not isinstance(p, dict):
        return 0.0, False
    return round(tin * float(p.get("in_per_mtok", 0)) / 1e6 + tout * float(p.get("out_per_mtok", 0)) / 1e6, 6), True


def calls_log() -> Path:
    """Developer-local usage log (Layer 3): one JSON line per call, never the prompt or the answer."""
    return core.LOCAL / "models" / "calls.jsonl"


def _log(role: str, provider: str, model: str, task: str, tin: int, tout: int, cost: float, known: bool,
         latency: float, ok: bool, error: str = "") -> None:
    rec = {"ts": core.now(), "role": role, "provider": provider, "model": model, "task": task,
           "input_tokens": tin, "output_tokens": tout, "cost_usd": cost, "cost_known": known,
           "latency_s": round(latency, 3), "ok": ok}
    if error:
        rec["error"] = error
    try:
        path = calls_log()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
    except OSError:
        pass
    try:
        core.event("model", "ok" if ok else "fail", task, "model-call", role=role, provider=provider, model=model,
                   input_tokens=tin, output_tokens=tout, cost_usd=cost, latency_s=round(latency, 3))
    except Exception:  # noqa: BLE001  (telemetry must never break a model call)
        pass


# --------------------------------------------------------------------------------------------------
# Offline hook
# --------------------------------------------------------------------------------------------------
def _fake(role: str) -> str | None:
    """Canned text from AIDLC_MODELS_FAKE, or None when the hook is off."""
    path = os.environ.get("AIDLC_MODELS_FAKE")
    if not path:
        return None
    data = core.read_json(Path(path), None)
    if not isinstance(data, dict):
        raise ProviderError(f"AIDLC_MODELS_FAKE file is missing or not a JSON object: {path}")
    key = role if role in data else "*"
    if key not in data:
        raise NotConfigured(f"AIDLC_MODELS_FAKE has no entry for role '{role}' (and no '*')")
    val = data[key]
    if isinstance(val, list):
        if not val:
            raise ProviderError(f"AIDLC_MODELS_FAKE list for '{key}' is empty")
        text = val[0]
        if len(val) > 1:                 # consume in order; the last item repeats
            data[key] = val[1:]
            core.write_json(Path(path), data)
        return text if isinstance(text, str) else json.dumps(text)
    return val if isinstance(val, str) else json.dumps(val)


# --------------------------------------------------------------------------------------------------
# Public calls
# --------------------------------------------------------------------------------------------------
def _require(role: str) -> dict:
    r = resolve(role)
    if r is None:
        env = "AIDLC_MODEL_" + re.sub(r"[^A-Z0-9]", "_", role.upper())
        raise NotConfigured(f"no model configured for role '{role}': set models.roles.{role} "
                            f"(e.g. in .aidlc.local/config.json) or {env}=provider/<model-id>")
    if not r["configured"]:
        raise NotConfigured(f"role '{role}' → {r['provider']}/{r['model']} is not usable; missing: {', '.join(r['missing'])}")
    return r


def complete(role: str, prompt: str, system: str = "", max_tokens: int = 2000, temperature: float = 0.0,
             json_mode: bool = False, task: str = "") -> dict:
    """One chat completion for ``role``.

    Returns {"text", "model", "provider", "usage": {"input_tokens", "output_tokens"}, "cost_usd", "latency_s"}.
    The prompt and system text are redacted (core.redact, plus the provider key itself) before they are sent.
    Raises NotConfigured / ProviderError."""
    t0 = time.monotonic()
    canned = _fake(role)
    if canned is not None:
        _log(role, "fake", "fake", task, 0, 0, 0.0, True, 0.0, True)
        return {"text": canned, "model": "fake", "provider": "fake",
                "usage": {"input_tokens": 0, "output_tokens": 0}, "cost_usd": 0.0, "latency_s": 0.0}
    r = _require(role)
    cfg = settings()
    key = _key(r)
    prompt, system = core.redact(prompt), core.redact(system)
    if key and len(key) >= 8:            # belt and braces: the key may have been set after redaction was cached
        prompt, system = prompt.replace(key, "[REDACTED:env-secret]"), system.replace(key, "[REDACTED:env-secret]")
    url, payload = _build_chat(r, prompt, system, max_tokens, temperature, json_mode)
    try:
        data = _post(r, url, payload, cfg)
        text, tin, tout = _parse_chat(r["kind"], data)
    except ProviderError as e:
        _log(role, r["provider"], r["model"], task, 0, 0, 0.0, False, time.monotonic() - t0, False,
             f"HTTP {getattr(e, 'code', '')}".strip() if getattr(e, "code", None) else "error")
        raise
    latency = time.monotonic() - t0
    cost, known = _cost(cfg, r["provider"], r["model"], tin, tout)
    _log(role, r["provider"], r["model"], task, tin, tout, cost, known, latency, True)
    return {"text": text, "model": r["model"], "provider": r["provider"],
            "usage": {"input_tokens": tin, "output_tokens": tout}, "cost_usd": cost, "latency_s": round(latency, 3)}


def embed(texts: list[str], role: str = "embed") -> list[list[float]]:
    """Embedding vectors, one per text, for openai-compatible (incl. ollama), azure, gemini, cohere and bedrock (Titan).
    Texts are redacted first. Raises NotConfigured for providers without an embeddings API here (e.g. anthropic)."""
    r = _require(role)
    if r["kind"] not in EMBED_KINDS:
        raise NotConfigured(f"provider '{r['provider']}' has no embeddings API in this layer; "
                            "point models.roles.embed at an openai-compatible, azure, gemini, cohere or bedrock model")
    cfg, t0 = settings(), time.monotonic()
    texts = [core.redact(t) for t in texts]
    kind, base, model = r["kind"], r["base_url"], r["model"]
    tin = 0
    try:
        if kind in ("openai", "azure"):
            url = (f"{base}/openai/deployments/{quote(model, safe='')}/embeddings?api-version={r['options']['api_version']}"
                   if kind == "azure" else f"{base}/embeddings")
            payload = {"input": texts} if kind == "azure" else {"model": model, "input": texts}
            d = _post(r, url, payload, cfg)
            rows = sorted(d.get("data") or [], key=lambda x: x.get("index", 0))
            vecs = [row["embedding"] for row in rows]
            tin = int((d.get("usage") or {}).get("prompt_tokens") or 0)
        elif kind == "gemini":
            m = _gemini_model(model)
            d = _post(r, f"{base}/models/{m}:batchEmbedContents",
                      {"requests": [{"model": f"models/{m}", "content": {"parts": [{"text": t}]}} for t in texts]}, cfg)
            vecs = [e["values"] for e in d.get("embeddings") or []]
        elif kind == "cohere":
            d = _post(r, f"{base}/v2/embed", {"model": model, "texts": texts, "input_type": "search_document",
                                              "embedding_types": ["float"]}, cfg)
            emb = d.get("embeddings") or {}
            vecs = emb.get("float") if isinstance(emb, dict) else emb
            tin = int(((d.get("meta") or {}).get("billed_units") or {}).get("input_tokens") or 0)
        else:                            # bedrock Titan: one InvokeModel call per text
            vecs = []
            for t in texts:
                d = _post(r, f"{base}/model/{quote(model, safe='')}/invoke", {"inputText": t}, cfg)
                vecs.append(d["embedding"])
                tin += int(d.get("inputTextTokenCount") or 0)
    except (KeyError, TypeError) as e:
        _log(role, r["provider"], model, "", 0, 0, 0.0, False, time.monotonic() - t0, False, "bad-response")
        raise ProviderError(f"{r['provider']} embeddings response had an unexpected shape ({type(e).__name__})") from None
    except ProviderError:
        _log(role, r["provider"], model, "", 0, 0, 0.0, False, time.monotonic() - t0, False, "error")
        raise
    if len(vecs or []) != len(texts):
        raise ProviderError(f"{r['provider']} returned {len(vecs or [])} embeddings for {len(texts)} texts")
    cost, known = _cost(cfg, r["provider"], model, tin, 0)
    _log(role, r["provider"], model, "", tin, 0, cost, known, time.monotonic() - t0, True)
    return [[float(x) for x in v] for v in vecs]


def parse_json(text: str):
    """Extract the first JSON object or array from model output (handles ```json fences and surrounding prose).
    Raises ValueError when none parses."""
    s = (text or "").strip()
    fence = re.search(r"```(?:json|JSON)?\s*\n?(.*?)```", s, re.S)
    candidates = ([fence.group(1).strip()] if fence else []) + [s]
    dec = json.JSONDecoder()
    for c in candidates:
        try:
            return json.loads(c)
        except ValueError:
            pass
        for i, ch in enumerate(c):
            if ch in "{[":
                try:
                    return dec.raw_decode(c, i)[0]
                except ValueError:
                    continue
    raise ValueError("no JSON object or array found in model output")


# --------------------------------------------------------------------------------------------------
# CLI: aidlc models list|check|test [--role R]
# --------------------------------------------------------------------------------------------------
def run(args) -> int:
    """``list``: roles and providers (configured yes/no, which env var is missing). ``check``: validate config with no
    network (exit 1 when a configured role is not usable). ``test``: one tiny real call for --role (costs a few
    tokens on your account; it is your choice to run it)."""
    action, only = getattr(args, "action", "list"), getattr(args, "role", None)
    rows = available()
    if action == "list":
        core.say("Roles:")
        for r in rows:
            if r["type"] == "role" and (not only or r["name"] == only):
                state = "yes" if r["configured"] else "no "
                core.say(f"  {r['name']:<10} {state}  {r['spec'] or '-':<40} {'; '.join(r['missing'])}")
        if not only:
            core.say("Providers:")
            for r in rows:
                if r["type"] == "provider":
                    keys = " / ".join(r["key_env"]) or "(no key needed)"
                    core.say(f"  {r['name']:<12} {r['kind']:<9} key {'set    ' if r['key_set'] else 'missing'}  {keys}")
        return 0
    if action == "check":
        bad = 0
        for role in ([only] if only else [r["name"] for r in rows if r["type"] == "role"]):
            r = resolve(role)
            if r is None:
                if only:
                    core.say(f"  {role}: not configured")
                continue
            if r["configured"]:
                core.say(f"  ok    {role} → {r['provider']}/{r['model']}")
            else:
                bad += 1
                core.say(f"  FAIL  {role} → {r['provider']}/{r['model']}: missing {', '.join(r['missing'])}")
        for spec, p in (settings().get("prices") or {}).items():
            if not isinstance(p, dict) or not all(isinstance(p.get(k, 0), (int, float)) for k in ("in_per_mtok", "out_per_mtok")):
                bad += 1
                core.say(f"  FAIL  models.prices['{spec}'] needs numeric in_per_mtok / out_per_mtok")
        core.say("models: config ok" if not bad else f"models: {bad} problem(s)")
        return 1 if bad else 0
    if action == "test":
        if not only:
            core.say("models test needs --role (it makes one real call, which costs a few tokens)")
            return 2
        try:
            if only == "embed":
                v = embed(["ping"], role=only)
                core.say(f"  ok    {only}: {len(v[0])}-dim vector")
            else:
                out = complete(only, "Reply with the single word: pong", max_tokens=16, task="models-test")
                core.say(f"  ok    {only} → {out['provider']}/{out['model']}: {out['text'].strip()[:40]!r} "
                         f"({out['usage']['input_tokens']}+{out['usage']['output_tokens']} tokens, {out['latency_s']}s)")
            return 0
        except ProviderError as e:
            core.say(f"  FAIL  {only}: {e}")
            return 1
    core.say(f"unknown models action: {action}")
    return 2

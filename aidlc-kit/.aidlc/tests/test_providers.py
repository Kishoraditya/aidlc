"""Tests for cli/providers.py: every provider's wire format against a local mock server (127.0.0.1 only).

No real provider is ever called and no real key is used: keys below are obvious fakes."""
from __future__ import annotations

import contextlib
import http.server
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "cli"))
sys.path.insert(0, str(HERE / "scripts"))

# core.py computes ROOT at import time: point it at an empty temp project first.
TMP = Path(tempfile.mkdtemp(prefix="aidlc-providers-"))
(TMP / ".aidlc").mkdir()
_OLD_ROOT = os.environ.get("AIDLC_ROOT")
_ISOLATED = ("core", "providers", "aidlc_lib")
_PREV_MODULES = {m: sys.modules.pop(m) for m in _ISOLATED if m in sys.modules}   # fresh copies bound to TMP
os.environ["AIDLC_ROOT"] = str(TMP)

import core  # noqa: E402
import providers  # noqa: E402

# Restore at once: AIDLC_ROOT must not leak into other test modules' subprocesses (it re-roots every ./aidlc call).
if _OLD_ROOT is None:
    os.environ.pop("AIDLC_ROOT", None)
else:
    os.environ["AIDLC_ROOT"] = _OLD_ROOT

_SAVED_CORE = {k: getattr(core, k) for k in ("ROOT", "AIDLC", "STATE", "TASKS", "LOGS", "LOCAL")}


class Mock:
    """Records every request (header names lower-cased); answers in each API's real response shape, or from a queue of (status, headers, body)."""

    def __init__(self):
        self.hits: list[dict] = []
        self.queue: list[tuple] = []
        self.openai_content = "hello from openai"
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n else b""
                outer.hits.append({"method": "POST", "path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()},
                                   "raw": raw, "body": json.loads(raw or b"{}")})
                st, hd, body = outer.queue.pop(0) if outer.queue else (200, {}, outer.route(self.path, outer.hits[-1]["body"]))
                data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
                self.send_response(st)
                for k, v in hd.items():
                    self.send_header(k, v)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass

        self.httpd = http.server.HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def route(self, path: str, body: dict):
        p = urlsplit(path).path
        if p.endswith("/v1/messages"):
            return {"id": "msg_1", "type": "message", "role": "assistant", "content": [{"type": "text", "text": "hello from anthropic"}],
                    "stop_reason": "end_turn", "usage": {"input_tokens": 11, "output_tokens": 5}}
        if p.endswith("/chat/completions"):
            return {"id": "c1", "object": "chat.completion", "choices": [{"index": 0, "message": {"role": "assistant",
                    "content": self.openai_content}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10}}
        if p.endswith(":generateContent"):
            return {"candidates": [{"content": {"role": "model", "parts": [{"text": "hello from gemini"}]}, "finishReason": "STOP"}],
                    "usageMetadata": {"promptTokenCount": 9, "candidatesTokenCount": 4, "totalTokenCount": 13}}
        if p.endswith("/converse"):
            return {"output": {"message": {"role": "assistant", "content": [{"text": "hello from bedrock"}]}}, "stopReason": "end_turn",
                    "usage": {"inputTokens": 12, "outputTokens": 6, "totalTokens": 18}}
        if p.endswith("/v2/chat"):
            return {"id": "co1", "finish_reason": "COMPLETE", "message": {"role": "assistant", "content": [{"type": "text", "text": "hello from cohere"}]},
                    "usage": {"billed_units": {"input_tokens": 8, "output_tokens": 2}, "tokens": {"input_tokens": 8, "output_tokens": 2}}}
        if p.endswith("/embeddings"):     # returned out of order on purpose: the client must sort by index
            n = len(body.get("input") or [])
            return {"object": "list", "data": [{"object": "embedding", "index": i, "embedding": [float(i), 0.5]} for i in reversed(range(n))],
                    "usage": {"prompt_tokens": 3, "total_tokens": 3}}
        if p.endswith(":batchEmbedContents"):
            return {"embeddings": [{"values": [0.1 * (i + 1), 0.2]} for i, _ in enumerate(body.get("requests") or [])]}
        if p.endswith("/v2/embed"):
            return {"id": "e1", "embeddings": {"float": [[0.3, 0.4] for _ in body.get("texts") or []]},
                    "meta": {"billed_units": {"input_tokens": 2}}}
        if p.endswith("/invoke"):
            return {"embedding": [0.7, 0.8, 0.9], "inputTextTokenCount": 1}
        return {"error": {"message": "unknown path " + p}}


MOCK: Mock | None = None
PROVIDER_ENV = [v for d in providers.BUILTIN.values() for v in d.get("key_env", [])] + [
    "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_VERSION", "AWS_SESSION_TOKEN", "AWS_REGION", "AWS_DEFAULT_REGION",
    "AWS_BEARER_TOKEN_BEDROCK", "AIDLC_MODELS_FAKE"]


def setUpModule():  # noqa: N802
    global MOCK
    for k, v in {"ROOT": TMP, "AIDLC": TMP / ".aidlc", "STATE": TMP / ".aidlc" / "state",
                 "TASKS": TMP / ".aidlc" / "state" / "tasks", "LOGS": TMP / ".aidlc" / "state" / "logs",
                 "LOCAL": TMP / ".aidlc.local"}.items():
        setattr(core, k, v)       # in case another test module imported core first with another root
    MOCK = Mock()


def tearDownModule():  # noqa: N802
    MOCK.httpd.shutdown()
    for k, v in _SAVED_CORE.items():
        setattr(core, k, v)
    for m in _ISOLATED:                      # later imports get the real modules again
        sys.modules.pop(m, None)
    sys.modules.update(_PREV_MODULES)
    if _OLD_ROOT is None:
        os.environ.pop("AIDLC_ROOT", None)
    else:
        os.environ["AIDLC_ROOT"] = _OLD_ROOT
    shutil.rmtree(TMP, ignore_errors=True)


class Base(unittest.TestCase):
    def setUp(self):
        self._env = dict(os.environ)
        for k in list(os.environ):
            if k in PROVIDER_ENV or k.startswith("AIDLC_MODEL_") or k.endswith("_BASE_URL"):
                del os.environ[k]
        core._SECRET_VALUES = None
        MOCK.hits.clear()
        MOCK.queue.clear()
        MOCK.openai_content = "hello from openai"
        shutil.rmtree(TMP / ".aidlc.local", ignore_errors=True)
        self.config({})

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)
        core._SECRET_VALUES = None

    def config(self, roles: dict, **extra):
        models = {"roles": roles, "backoff_s": 0.01, "max_retries": 2, "timeout_s": 5, **extra}
        core.write_json(TMP / ".aidlc.local" / "config.json", {"models": models})

    def env(self, **kv):
        os.environ.update({k: str(v) for k, v in kv.items()})

    @property
    def hit(self) -> dict:
        self.assertTrue(MOCK.hits, "the mock server received no request")
        return MOCK.hits[-1]


class TestProviders(Base):
    def test_anthropic(self):
        """anthropic: /v1/messages, x-api-key + version headers, top-level system, usage and priced cost."""
        self.config({"planner": "anthropic/test-model"}, prices={"anthropic/test-model": {"in_per_mtok": 3, "out_per_mtok": 15}})
        self.env(ANTHROPIC_API_KEY="fake-anthropic-key-000", ANTHROPIC_BASE_URL=MOCK.url)
        out = providers.complete("planner", "plan it", system="be brief", max_tokens=50)
        h = self.hit
        self.assertEqual(h["path"], "/v1/messages")
        self.assertEqual(h["headers"]["x-api-key"], "fake-anthropic-key-000")
        self.assertEqual(h["headers"]["anthropic-version"], "2023-06-01")
        self.assertEqual(h["body"]["system"], "be brief")
        self.assertEqual(h["body"]["messages"], [{"role": "user", "content": "plan it"}])
        self.assertEqual(h["body"]["max_tokens"], 50)
        self.assertEqual(out["text"], "hello from anthropic")
        self.assertEqual(out["usage"], {"input_tokens": 11, "output_tokens": 5})
        self.assertAlmostEqual(out["cost_usd"], (11 * 3 + 5 * 15) / 1e6)

    def test_openai(self):
        """openai: /chat/completions with Bearer auth, system message and max_completion_tokens."""
        self.config({"reviewer": "openai/test-model"})
        self.env(OPENAI_API_KEY="fake-openai-key-000", OPENAI_BASE_URL=MOCK.url + "/v1")
        out = providers.complete("reviewer", "review it", system="sys")
        h = self.hit
        self.assertEqual(h["path"], "/v1/chat/completions")
        self.assertEqual(h["headers"]["authorization"], "Bearer fake-openai-key-000")
        self.assertEqual(h["body"]["model"], "test-model")
        self.assertEqual(h["body"]["messages"][0], {"role": "system", "content": "sys"})
        self.assertIn("max_completion_tokens", h["body"])
        self.assertEqual((out["text"], out["usage"]["input_tokens"], out["usage"]["output_tokens"]), ("hello from openai", 7, 3))

    def test_openai_compatible_with_slashed_model(self):
        """openrouter: an OpenAI-compatible provider keeps a model id that contains slashes; deepseek sends max_tokens."""
        self.config({"triage": "openrouter/vendor/test-model", "builder": "deepseek/test-chat"})
        self.env(OPENROUTER_API_KEY="fake-or-key-000", OPENROUTER_BASE_URL=MOCK.url + "/api/v1",
                 DEEPSEEK_API_KEY="fake-ds-key-000", DEEPSEEK_BASE_URL=MOCK.url)
        providers.complete("triage", "x")
        self.assertEqual(self.hit["path"], "/api/v1/chat/completions")
        self.assertEqual(self.hit["body"]["model"], "vendor/test-model")
        self.assertEqual(self.hit["headers"]["authorization"], "Bearer fake-or-key-000")
        providers.complete("builder", "x")
        self.assertEqual(self.hit["path"], "/chat/completions")
        self.assertIn("max_tokens", self.hit["body"])

    def test_azure(self):
        """azure: deployment URL with api-version, api-key header, no model in the body."""
        self.config({"planner": "azure/my-deploy"})
        self.env(AZURE_OPENAI_API_KEY="fake-azure-key-000", AZURE_OPENAI_ENDPOINT=MOCK.url)
        out = providers.complete("planner", "hi")
        h = self.hit
        self.assertEqual(h["path"], "/openai/deployments/my-deploy/chat/completions?api-version=2024-10-21")
        self.assertEqual(h["headers"]["api-key"], "fake-azure-key-000")
        self.assertNotIn("model", h["body"])
        self.assertEqual(out["text"], "hello from openai")

    def test_gemini(self):
        """gemini: :generateContent, x-goog-api-key, systemInstruction, JSON mime type in json_mode, usageMetadata."""
        self.config({"planner": "gemini/test-gem"})
        self.env(GOOGLE_API_KEY="fake-gemini-key-000", GEMINI_BASE_URL=MOCK.url + "/v1beta")
        out = providers.complete("planner", "hi", system="sys", json_mode=True)
        h = self.hit
        self.assertEqual(h["path"], "/v1beta/models/test-gem:generateContent")
        self.assertEqual(h["headers"]["x-goog-api-key"], "fake-gemini-key-000")
        self.assertTrue(h["body"]["systemInstruction"]["parts"][0]["text"].startswith("sys"))
        self.assertEqual(h["body"]["contents"][0]["role"], "user")
        self.assertEqual(h["body"]["generationConfig"]["responseMimeType"], "application/json")
        self.assertEqual((out["text"], out["usage"]["input_tokens"], out["usage"]["output_tokens"]), ("hello from gemini", 9, 4))

    def test_bedrock_sigv4(self):
        """bedrock: Converse path with quoted model id, SigV4 Authorization + x-amz-date that re-verify server side."""
        self.config({"reviewer": "bedrock/vendor.test-model-v1:0"})
        self.env(AWS_ACCESS_KEY_ID="AKIDFAKEFAKEFAKE", AWS_SECRET_ACCESS_KEY="fake-secret-000", AWS_REGION="eu-west-1",
                 AWS_SESSION_TOKEN="fake-session-token", BEDROCK_BASE_URL=MOCK.url)
        out = providers.complete("reviewer", "hi", system="sys")
        h = self.hit
        self.assertEqual(h["path"], "/model/vendor.test-model-v1%3A0/converse")
        auth = h["headers"]["authorization"]
        self.assertTrue(auth.startswith("AWS4-HMAC-SHA256 Credential=AKIDFAKEFAKEFAKE/"), auth)
        self.assertIn("/eu-west-1/bedrock/aws4_request", auth)
        self.assertIn("x-amz-date", h["headers"])
        self.assertEqual(h["headers"]["x-amz-security-token"], "fake-session-token")
        self.assertEqual(h["body"]["system"], [{"text": "sys"}])
        self.assertEqual(out["text"], "hello from bedrock")
        # Re-derive the signature from what the server received: proves the signed request is the sent request.
        signed = {k: h["headers"][k] for k in ("content-type", "accept", "user-agent")}
        again = providers.sigv4_headers("POST", MOCK.url + h["path"], signed, h["raw"], "eu-west-1", "bedrock",
                                        "AKIDFAKEFAKEFAKE", "fake-secret-000", "fake-session-token", h["headers"]["x-amz-date"])
        self.assertEqual(again["Authorization"], auth)

    def test_sigv4_aws_test_vector(self):
        """SigV4 matches AWS's published get-vanilla test vector."""
        out = providers.sigv4_headers("GET", "https://example.amazonaws.com/", {}, b"", "us-east-1", "service",
                                      "AKIDEXAMPLE", "wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY", amz_date="20150830T123600Z")
        self.assertEqual(out["Authorization"],
                         "AWS4-HMAC-SHA256 Credential=AKIDEXAMPLE/20150830/us-east-1/service/aws4_request, "
                         "SignedHeaders=host;x-amz-date, "
                         "Signature=5fa00fa31553b73ebf1942676e86291e8372ff2a2260956d9b8aae1d763fbf31")

    def test_bedrock_bearer_token(self):
        """bedrock: AWS_BEARER_TOKEN_BEDROCK replaces SigV4 and access keys are then not required."""
        self.config({"reviewer": "bedrock/test-model"})
        self.env(AWS_BEARER_TOKEN_BEDROCK="fake-bedrock-bearer", BEDROCK_BASE_URL=MOCK.url)
        self.assertTrue(providers.resolve("reviewer")["configured"])
        providers.complete("reviewer", "hi")
        self.assertEqual(self.hit["headers"]["authorization"], "Bearer fake-bedrock-bearer")

    def test_cohere(self):
        """cohere: /v2/chat with Bearer auth; text from message.content, tokens from usage."""
        self.config({"triage": "cohere/test-command"})
        self.env(COHERE_API_KEY="fake-cohere-key-000", COHERE_BASE_URL=MOCK.url)
        out = providers.complete("triage", "hi", system="sys")
        self.assertEqual(self.hit["path"], "/v2/chat")
        self.assertEqual(self.hit["headers"]["authorization"], "Bearer fake-cohere-key-000")
        self.assertEqual(self.hit["body"]["messages"][0]["role"], "system")
        self.assertEqual((out["text"], out["usage"]["input_tokens"], out["usage"]["output_tokens"]), ("hello from cohere", 8, 2))

    def test_env_role_override(self):
        """AIDLC_MODEL_<ROLE> wins over the config entry."""
        self.config({"planner": "anthropic/config-model"})
        self.env(AIDLC_MODEL_PLANNER="deepseek/env-model", DEEPSEEK_API_KEY="fake-ds-key-000", DEEPSEEK_BASE_URL=MOCK.url)
        r = providers.resolve("planner")
        self.assertEqual((r["provider"], r["model"]), ("deepseek", "env-model"))
        providers.complete("planner", "hi")
        self.assertEqual(self.hit["body"]["model"], "env-model")

    def test_not_configured(self):
        """No model → resolve None + NotConfigured; model without key → NotConfigured naming the env var."""
        self.assertIsNone(providers.resolve("planner"))
        with self.assertRaises(providers.NotConfigured):
            providers.complete("planner", "hi")
        self.config({"planner": "anthropic/test-model"})
        r = providers.resolve("planner")
        self.assertFalse(r["configured"])
        self.assertIn("ANTHROPIC_API_KEY", r["missing"])
        with self.assertRaises(providers.NotConfigured) as cm:
            providers.complete("planner", "hi")
        self.assertIn("ANTHROPIC_API_KEY", str(cm.exception))
        self.assertIsInstance(cm.exception, providers.ProviderError)
        self.assertEqual(MOCK.hits, [])

    def test_redaction(self):
        """A secret held in an env var named *_TOKEN never reaches the request body."""
        planted = "zq9-very-" + "hidden-value-123"   # built at runtime: no literal for secret scanners (KC-7)
        self.config({"planner": "anthropic/test-model"})
        self.env(MY_SERVICE_TOKEN=planted, ANTHROPIC_API_KEY="fake-anthropic-key-000", ANTHROPIC_BASE_URL=MOCK.url)
        providers.complete("planner", f"use {planted} and fake-anthropic-key-000 here", system=f"sys {planted}")
        raw = self.hit["raw"].decode()
        self.assertNotIn(planted, raw)
        self.assertNotIn("fake-anthropic-key-000", raw)
        self.assertIn("[REDACTED", raw)

    def test_retry_on_429(self):
        """A 429 with Retry-After is retried, then the success is returned."""
        self.config({"planner": "openai/test-model"})
        self.env(OPENAI_API_KEY="fake-openai-key-000", OPENAI_BASE_URL=MOCK.url)
        MOCK.queue.append((429, {"Retry-After": "0"}, {"error": {"message": "rate limited"}}))
        out = providers.complete("planner", "hi")
        self.assertEqual(len(MOCK.hits), 2)
        self.assertEqual(out["text"], "hello from openai")

    def test_error_is_clear_and_secret_free(self):
        """A 400 raises ProviderError with provider and HTTP code, never the key; it is not retried."""
        self.config({"planner": "openai/test-model"})
        self.env(OPENAI_API_KEY="fake-openai-key-000", OPENAI_BASE_URL=MOCK.url)
        MOCK.queue.append((400, {}, {"error": {"message": "bad model"}}))
        with self.assertRaises(providers.ProviderError) as cm:
            providers.complete("planner", "hi")
        msg = str(cm.exception)
        self.assertIn("openai HTTP 400: bad model", msg)
        self.assertNotIn("fake-openai-key-000", msg)
        self.assertEqual(len(MOCK.hits), 1)

    def test_json_mode_and_parse_json(self):
        """json_mode sets response_format and adds an instruction; parse_json reads fenced and prose-wrapped JSON."""
        self.config({"planner": "openai/test-model"})
        self.env(OPENAI_API_KEY="fake-openai-key-000", OPENAI_BASE_URL=MOCK.url)
        MOCK.openai_content = 'Here you go:\n```json\n{"tasks": [1, 2], "ok": true}\n```\nDone.'
        out = providers.complete("planner", "hi", json_mode=True)
        self.assertEqual(self.hit["body"]["response_format"], {"type": "json_object"})
        self.assertIn("JSON", self.hit["body"]["messages"][0]["content"])
        self.assertEqual(providers.parse_json(out["text"]), {"tasks": [1, 2], "ok": True})
        self.assertEqual(providers.parse_json('noise [1, {"a": 2}] trailing'), [1, {"a": 2}])
        self.assertEqual(providers.parse_json('{bad} then {"b": 1}'), {"b": 1})
        with self.assertRaises(ValueError):
            providers.parse_json("no json here")

    def test_embeddings_openai_compatible(self):
        """embed via ollama (no key): /embeddings, vectors re-ordered by index."""
        self.config({"embed": "ollama/test-embed"})
        self.env(OLLAMA_BASE_URL=MOCK.url + "/v1")
        vecs = providers.embed(["a", "b", "c"])
        self.assertEqual(self.hit["path"], "/v1/embeddings")
        self.assertNotIn("authorization", self.hit["headers"])
        self.assertEqual(vecs, [[0.0, 0.5], [1.0, 0.5], [2.0, 0.5]])

    def test_embeddings_gemini(self):
        """embed via gemini :batchEmbedContents, one vector per text."""
        self.config({"embed": "gemini/test-embedding"})
        self.env(GEMINI_API_KEY="fake-gemini-key-000", GEMINI_BASE_URL=MOCK.url + "/v1beta")
        vecs = providers.embed(["a", "b"])
        self.assertEqual(self.hit["path"], "/v1beta/models/test-embedding:batchEmbedContents")
        self.assertEqual(self.hit["body"]["requests"][1]["model"], "models/test-embedding")
        self.assertEqual(len(vecs), 2)
        self.assertAlmostEqual(vecs[1][0], 0.2)

    def test_embeddings_other_kinds(self):
        """embed via cohere /v2/embed and bedrock Titan /invoke; anthropic raises NotConfigured."""
        self.config({"embed": "cohere/test-embed"})
        self.env(COHERE_API_KEY="fake-cohere-key-000", COHERE_BASE_URL=MOCK.url)
        self.assertEqual(providers.embed(["a"]), [[0.3, 0.4]])
        self.config({"embed": "bedrock/vendor.titan-test:0"})
        self.env(AWS_ACCESS_KEY_ID="AKIDFAKEFAKEFAKE", AWS_SECRET_ACCESS_KEY="fake-secret-000", BEDROCK_BASE_URL=MOCK.url)
        self.assertEqual(providers.embed(["a", "b"]), [[0.7, 0.8, 0.9], [0.7, 0.8, 0.9]])
        self.assertEqual(self.hit["path"], "/model/vendor.titan-test%3A0/invoke")
        self.config({"embed": "anthropic/test-model"})
        self.env(ANTHROPIC_API_KEY="fake-anthropic-key-000")
        with self.assertRaises(providers.NotConfigured):
            providers.embed(["a"])

    def test_fake_hook(self):
        """AIDLC_MODELS_FAKE returns canned text in order (last repeats), with '*' fallback and no network."""
        fake = TMP / "fake.json"
        core.write_json(fake, {"planner": ["first", "second"], "*": {"verdict": "pass"}})
        self.env(AIDLC_MODELS_FAKE=str(fake))
        self.assertEqual(providers.complete("planner", "x")["text"], "first")
        self.assertEqual(providers.complete("planner", "x")["text"], "second")
        self.assertEqual(providers.complete("planner", "x")["text"], "second")
        self.assertEqual(providers.parse_json(providers.complete("reviewer", "x")["text"]), {"verdict": "pass"})
        self.assertEqual(MOCK.hits, [])

    def test_calls_log_has_no_prompt(self):
        """calls.jsonl gets one line per call with tokens, cost and latency, but never the prompt text."""
        self.config({"planner": "anthropic/test-model"})
        self.env(ANTHROPIC_API_KEY="fake-anthropic-key-000", ANTHROPIC_BASE_URL=MOCK.url)
        providers.complete("planner", "UNIQUE-PROMPT-MARKER please", system="UNIQUE-SYSTEM-MARKER", task="T-1")
        text = providers.calls_log().read_text()
        self.assertNotIn("UNIQUE-PROMPT-MARKER", text)
        self.assertNotIn("UNIQUE-SYSTEM-MARKER", text)
        rec = json.loads(text.strip().splitlines()[-1])
        self.assertEqual((rec["role"], rec["provider"], rec["model"], rec["task"], rec["ok"]),
                         ("planner", "anthropic", "test-model", "T-1", True))
        self.assertEqual((rec["input_tokens"], rec["output_tokens"], rec["cost_known"]), (11, 5, False))
        self.assertIn("latency_s", rec)

    def test_cli_list_and_check(self):
        """`list` shows env var names but no key values; `check` fails on a missing key, passes once it is set."""
        self.config({"planner": "anthropic/test-model"})
        args = type("A", (), {"action": "check", "role": None})()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(providers.run(args), 1)
        self.assertIn("ANTHROPIC_API_KEY", buf.getvalue())
        self.env(ANTHROPIC_API_KEY="fake-anthropic-key-000")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(providers.run(args), 0)
            args.action = "list"
            self.assertEqual(providers.run(args), 0)
        out = buf.getvalue()
        self.assertIn("planner", out)
        self.assertIn("OPENROUTER_API_KEY", out)
        self.assertNotIn("fake-anthropic-key-000", out)
        rows = providers.available()
        self.assertTrue(any(r["type"] == "provider" and r["name"] == "anthropic" and r["key_set"] for r in rows))

    def test_custom_provider_from_config(self):
        """models.providers adds a new OpenAI-compatible provider with its own base url and key variable."""
        self.config({"planner": "acme/test-model"},
                    providers={"acme": {"base_url": MOCK.url + "/acme/v1", "api_key_env": "ACME_API_KEY"}})
        self.assertFalse(providers.resolve("planner")["configured"])
        self.env(ACME_API_KEY="fake-acme-key-000")
        providers.complete("planner", "hi")
        self.assertEqual(self.hit["path"], "/acme/v1/chat/completions")
        self.assertEqual(self.hit["headers"]["authorization"], "Bearer fake-acme-key-000")


if __name__ == "__main__":
    unittest.main()

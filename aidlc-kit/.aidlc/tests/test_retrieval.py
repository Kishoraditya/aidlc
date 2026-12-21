"""Tests for cli/retrieval.py: chunking, BM25, code graph, fusion, incremental index, task boundaries.

Each test drives the module in a subprocess (cwd and AIDLC_ROOT = a temp project), because core.py fixes the project
root at import time. The semantic ranker is exercised against a local mock embeddings server (127.0.0.1 only)."""
from __future__ import annotations

import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]

FILES = {
    "app/__init__.py": "",
    "app/billing.py": '''
        """Invoices."""


        def calculateInvoiceTotal(items, taxRate):
            subtotal = sum(i.price for i in items)
            return subtotal * (1 + taxRate)


        def render_receipt(order):
            return "<p>" + str(order) + "</p>"
        ''',
    "app/ledger.py": '''
        from app.billing import calculateInvoiceTotal


        def post_entry(amount):
            """Record one monthly entry and round the totals."""
            return round(amount, 2)


        def monthly_report(rows):
            return [post_entry(r) for r in rows]
        ''',
    "app/zebra.py": '''
        from app.ledger import post_entry


        def qux_flamingo(x):
            return post_entry(x) * 7
        ''',
    "app/unrelated.py": '''
        def compute_weather(city):
            return {"city": city, "sky": "clear"}
        ''',
    "web/client.ts": "export function fetchJson(url: string) {\n  return fetch(url).then(r => r.json());\n}\n",
    "web/api.ts": "import { fetchJson } from './client';\n\nexport const loadUsers = async () => fetchJson('/users');\n",
    "go.mod": "module example.com/demo\n\ngo 1.21\n",
    "internal/store/store.go": "package store\n\nfunc Save(k string) error {\n\treturn nil\n}\n",
    "cmd/main.go": 'package main\n\nimport (\n\t"fmt"\n\t"example.com/demo/internal/store"\n)\n\nfunc main() {\n\tfmt.Println(store.Save("x"))\n}\n',
    "Cargo.toml": '[package]\nname = "demo"\nversion = "0.1.0"\n',
    "src/lib.rs": "mod parser;\nuse crate::parser::parse_line;\n\npub fn run() {\n    parse_line(\"a\");\n}\n",
    "src/parser.rs": "pub fn parse_line(s: &str) -> usize {\n    s.len()\n}\n",
    "docs/guide.md": "# Guide\n\nIntro text.\n\n## Deployment\n\nShip the containers to staging first.\n\n## Weather\n\nClouds.\n",
    "tests/test_ledger.py": "from app.ledger import post_entry\n\n\ndef test_post_entry():\n    assert post_entry(1.234) == 1.23\n",
    "AGENTS.md": "# Agents\n",
}

CONTRACT = """---
id: TASK-0001
title: Fix rounding of monthly totals
type: fix
status: ready
risk: S
size: 1
touches: [app/ledger.py]
blocked_by: []
---
# TASK-0001: Fix rounding of monthly totals

## Goal
Monthly report totals must round half up to two decimals for finance reports.

## Scope
- In: rounding inside the monthly report helper
- **Non-goals:** currency conversion

## Approach
- Replace round() with Decimal quantize in the rounding helper
- Keep the report signature unchanged

## Test plan
| AC | Test level | Test name / file |
|----|-----------|------------------|
| AC-1 | unit | tests/test_ledger.py::test_post_entry |

## Steps
1. Switch the rounding helper to Decimal quantize
"""

ACCEPTANCE = {"task": "TASK-0001", "criteria": [
    {"id": "AC-1", "ears": "WHEN a value of 1.235 is rounded THE SYSTEM SHALL return 1.24", "kind": "happy",
     "verify": "python3 -m pytest tests/test_ledger.py::test_post_entry", "passes": False},
    {"id": "AC-2", "ears": "IF the amount is negative THEN THE SYSTEM SHALL round half away from zero", "kind": "failure",
     "verify": "python3 -m pytest tests/test_ledger.py -k negative", "passes": False}]}


def _clean_env(extra: dict | None = None) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("AIDLC_") and not re.search(r"(?i)_API_KEY$|_BASE_URL$", k)}
    env.update(extra or {})
    return env


class RetrievalTest(unittest.TestCase):
    """A small multi-language project with one task."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="aidlc-retrieval-"))
        shutil.copytree(KIT / ".aidlc", self.tmp / ".aidlc", ignore=shutil.ignore_patterns("state", "__pycache__"))
        (self.tmp / ".aidlc" / "state" / "tasks").mkdir(parents=True)
        for rel, body in FILES.items():
            p = self.tmp / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(textwrap.dedent(body).lstrip("\n"))
        td = self.tmp / ".aidlc" / "state" / "tasks" / "TASK-0001"
        td.mkdir()
        (td / "contract.md").write_text(CONTRACT)
        (td / "acceptance.json").write_text(json.dumps(ACCEPTANCE))
        for cmd in (["git", "init", "-q"], ["git", "add", "-A"],
                    ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "init"]):
            subprocess.run(cmd, cwd=self.tmp, check=True, capture_output=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def py(self, code: str, env: dict | None = None):
        """Run code with retrieval imported in the temp project; the code sets ``out``, returned as JSON."""
        prog = (f"import sys, json\nsys.path.insert(0, {str(self.tmp / '.aidlc' / 'cli')!r})\n"
                f"sys.path.insert(0, {str(self.tmp / '.aidlc' / 'scripts')!r})\nimport retrieval as R\n"
                + textwrap.dedent(code) + "\nprint('@@' + json.dumps(out))\n")
        p = subprocess.run([sys.executable, "-c", prog], cwd=self.tmp, capture_output=True, text=True,
                           env=_clean_env({"AIDLC_ROOT": str(self.tmp), **(env or {})}), timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr[-3000:])
        return json.loads(p.stdout.rsplit("@@", 1)[1])

    # ------------------------------------------------------------------------------------------- tests
    def test_identifier_splitting(self):
        """camelCase, acronyms, digits, snake_case and kebab-case split into lower-case parts."""
        out = self.py('out = [R.split_ident("parseHTTPResponse2xx"), R.split_ident("user_account-id"), '
                      'R.tokens("calculateInvoiceTotal invoices parsing the")]')
        self.assertEqual(out[0], ["parse", "http", "response", "2", "xx"])
        self.assertEqual(out[1], ["user", "account", "id"])
        self.assertIn("invoic", out[2])
        self.assertIn("calculateinvoicetotal", out[2])
        self.assertNotIn("the", out[2])
        self.assertEqual(out[2].count("invoic"), 2)          # "invoice" from the identifier and "invoices" stem alike

    def test_bm25_finds_camelcase_symbol_from_words(self):
        """A query written in words ranks the chunk defining calculateInvoiceTotal first."""
        out = self.py('R.build()\nout = R.query("calculate invoice total", k=5)')
        self.assertEqual(out[0]["path"], "app/billing.py")
        self.assertEqual(out[0]["symbol"], "calculateInvoiceTotal")
        self.assertIn("bm25 rank 1", out[0]["reasons"])

    def test_graph_surfaces_importer_with_no_shared_words(self):
        """for_task returns a file that imports the touched file although it shares no words with the task."""
        out = self.py('out = R.for_task("TASK-0001", k=20)')
        zebra = [r for r in out if r["path"] == "app/zebra.py"]
        self.assertTrue(zebra, [r["path"] for r in out])
        self.assertIn("imports touched file app/ledger.py", zebra[0]["reasons"])
        self.assertFalse(any(x.startswith("bm25") for x in zebra[0]["reasons"]), zebra[0]["reasons"])
        self.assertTrue(all(r["reasons"] for r in out))
        self.assertNotIn("app/unrelated.py", [r["path"] for r in out[:5]])

    def test_multilanguage_import_edges(self):
        """TS relative imports, Go module imports and Rust mod/use resolve to project files."""
        out = self.py('R.build()\nout = {f: R.edges(f) for f in ["web/api.ts", "cmd/main.go", "src/lib.rs", "app/ledger.py"]}')
        self.assertEqual(out["web/api.ts"]["imports"], ["web/client.ts"])
        self.assertEqual(out["cmd/main.go"]["imports"], ["internal/store/store.go"])
        self.assertEqual(out["src/lib.rs"]["imports"], ["src/parser.rs"])
        self.assertIn("app/zebra.py", out["app/ledger.py"]["imported_by"])
        self.assertIn("app/billing.py", out["app/ledger.py"]["imports"])

    def test_incremental_rebuild(self):
        """A second build reuses every file; after one edit only that file is re-indexed."""
        first = self.py("out = R.build(force=True)")
        self.assertGreaterEqual(first["indexed"], 10)
        again = self.py("out = R.build()")
        self.assertEqual(again["indexed"], 0)
        time.sleep(0.05)
        (self.tmp / "app" / "unrelated.py").write_text("def compute_weather(city):\n    return city.upper()\n")
        third = self.py("out = R.build()")
        self.assertEqual(third["indexed"], 1)
        self.assertEqual(third["reused"], first["indexed"] - 1)

    def test_markdown_chunked_by_heading(self):
        """Markdown chunks follow headings and carry the heading as symbol."""
        out = self.py('R.build()\nout = R.query("ship containers staging", k=3)')
        self.assertEqual(out[0]["path"], "docs/guide.md")
        self.assertEqual(out[0]["symbol"], "Deployment")

    def test_boundary_sets(self):
        """Write = touches + test files from the test plan; read adds retrieved files, docs and the task folder."""
        b = self.py('out = R.boundary("TASK-0001")')
        self.assertEqual(b["write"], ["app/ledger.py", "tests/test_ledger.py"])
        for p in ("app/ledger.py", "AGENTS.md", ".aidlc/state/tasks/TASK-0001/**", "app/zebra.py"):
            self.assertIn(p, b["read"])
        self.assertTrue((self.tmp / ".aidlc/state/tasks/TASK-0001/boundary.json").exists())

    def test_check_and_expand(self):
        """Writes outside touches are refused even after expand; reads outside need a reasoned expansion."""
        out = self.py('''
            b = R.boundary("TASK-0001")
            assert "web/api.ts" not in b["read"], b["read"]
            res = {"w_in": R.check_path("TASK-0001", "app/ledger.py", "write"),
                   "w_out": R.check_path("TASK-0001", "web/api.ts", "write"),
                   "r_out": R.check_path("TASK-0001", "web/api.ts", "read"),
                   "esc": R.check_path("TASK-0001", "../etc/passwd", "read")}
            try:
                R.expand("TASK-0001", "web/api.ts", "  ")
                res["no_reason"] = "accepted"
            except ValueError:
                res["no_reason"] = "refused"
            res["exp"] = R.expand("TASK-0001", "web/api.ts", "need the users endpoint shape token=abcdef123456")
            res["r_after"] = R.check_path("TASK-0001", "web/api.ts", "read")
            res["w_after"] = R.check_path("TASK-0001", "web/api.ts", "write")
            out = res
        ''')
        self.assertTrue(out["w_in"][0])
        self.assertEqual(out["w_out"], [False, "outside touches: ask for a plan change"])
        self.assertFalse(out["r_out"][0])
        self.assertFalse(out["esc"][0])
        self.assertEqual(out["no_reason"], "refused")
        self.assertTrue(out["r_after"][0], out["r_after"])
        self.assertIn("[REDACTED]", out["r_after"][1])
        self.assertEqual(out["w_after"], [False, "outside touches: ask for a plan change"])
        events = (self.tmp / ".aidlc/state/tasks/TASK-0001/events.jsonl").read_text()
        self.assertIn("context-expand", events)
        self.assertNotIn("abcdef123456", events)

    def test_lexical_graph_mode_without_embeddings(self):
        """With no embedding model configured the mode is lexical+graph and retrieval still works."""
        out = self.py('r = R.for_task("TASK-0001", k=5)\nout = {"mode": R.mode(), "last": R.LAST["mode"], "n": len(r)}')
        self.assertEqual(out["mode"], "lexical+graph")
        self.assertEqual(out["last"], "lexical+graph")
        self.assertGreater(out["n"], 0)

    def test_cli_json(self):
        """`aidlc retrieval` prints JSON results and exits 1 on a refused check."""
        cli = str(self.tmp / ".aidlc" / "cli" / "aidlc.py")
        env = _clean_env({"AIDLC_ROOT": str(self.tmp)})
        p = subprocess.run([sys.executable, cli, "retrieval", "query", "calculate", "invoice", "--json"], cwd=self.tmp,
                           capture_output=True, text=True, env=env, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["results"][0]["path"], "app/billing.py")
        p = subprocess.run([sys.executable, cli, "retrieval", "check", "TASK-0001", "web/api.ts", "--mode", "write"], cwd=self.tmp,
                           capture_output=True, text=True, env=env, timeout=120)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)

    def test_semantic_ranker_with_mock_embeddings(self):
        """With an embedding model configured, vectors are cached per chunk and the semantic ranker contributes."""
        vocab = ["money", "invoice", "weather", "sky", "ledger", "entry", "fetch", "deploy"]

        class H(http.server.BaseHTTPRequestHandler):
            calls = []

            def do_POST(self):  # noqa: N802
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                H.calls.append(len(body["input"]))
                vecs = [[float(t.lower().count(w)) + 0.01 for w in vocab] for t in body["input"]]
                data = json.dumps({"data": [{"index": i, "embedding": v} for i, v in enumerate(vecs)],
                                   "usage": {"prompt_tokens": 1}}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass

        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            env = {"AIDLC_MODEL_EMBED": "openai/fake-embed", "OPENAI_API_KEY": "sk-" + "test-not-a-real-key-000000",
                   "OPENAI_BASE_URL": f"http://127.0.0.1:{srv.server_port}/v1", "NO_PROXY": "127.0.0.1,localhost"}
            out = self.py('s = R.build()\nr = R.query("sky weather", k=3)\nout = {"s": s, "r": r, "mode": R.LAST["mode"]}', env)
            self.assertEqual(out["mode"], "lexical+graph+semantic")
            self.assertGreater(out["s"]["embedded"], 0)
            self.assertEqual(out["r"][0]["path"], "app/unrelated.py")
            self.assertTrue(any(x.startswith("semantic") for x in out["r"][0]["reasons"]))
            again = self.py("out = R.build()", env)
            self.assertEqual(again["embedded"], 0)                 # cached by text hash + model
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()

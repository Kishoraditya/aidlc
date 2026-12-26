"""commands_v4.py: CLI registry for the v4 harness commands (kept apart so each module stays small).

  evaluate TASK|BATCH   independent review before the human (rules + model panel)     evaluator.py
  card TASK             the one-page task card a builder needs                          card.py
  retrieval …           hybrid retrieval (BM25 + code graph + embeddings) and boundaries retrieval.py, taskbound.py
  spec detect|import    follow through from Spec Kit, Kiro, OpenSpec, BMAD, Taskmaster, GSD specimport.py
  models list|check|test   model providers (Claude, OpenAI, Gemini, Bedrock, OpenRouter …) providers.py
  mcp serve|tools|config   aidlc as an MCP server (control layer for any coding tool)    mcp_server.py
  harness agents|setup|run|decisions   deterministic loops around agent steps          harness.py
  outcomes              lead time, review wait, fix rounds, cost, reverts, drift         outcomes.py
v4.1 (first users):
  try [--keep|--pause]  one-minute guided run of one governed change on a sample repo     tryout.py
  export TASK [--out DIR|--stdout]  a task's full context to work on in another folder    export.py
  holdout add|list|run  acceptance tests the builder cannot read                          holdout.py
  commands [--for R]    the few commands each role needs (lite view)                      support.py
  feedback              anonymous local outcomes summary to paste into an issue           support.py
  issue-report          bug-report bundle with secrets removed                            support.py
  fast bisect           which task broke a batch's shared gate (registered with `fast`)   bisect_batch.py
  harness flags         do installed agent CLIs still accept the adapter flags            harness.py
"""
from __future__ import annotations

import sys


def register(sub) -> None:
    s = sub.add_parser("evaluate", help="independent evaluation before the human review: rules + reviewer model panel")
    s.add_argument("id"); s.add_argument("--panel", default=""); s.add_argument("--no-model", dest="no_model", action="store_true")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("card", help="the one-page task card (all a builder needs)")
    s.add_argument("id"); s.add_argument("--write", action="store_true")
    s = sub.add_parser("retrieval", help="hybrid context retrieval and task boundaries: build|query|task|boundary|check|expand")
    s.add_argument("action", choices=["build", "query", "task", "boundary", "check", "expand"]); s.add_argument("rest", nargs="*")
    s.add_argument("-k", type=int, default=20); s.add_argument("--mode", default="read"); s.add_argument("--reason", default="")
    s.add_argument("--force", action="store_true"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("spec", help="follow through from other spec kits: detect|import|schema")
    s.add_argument("action", choices=["detect", "import", "schema"]); s.add_argument("path", nargs="?")
    s.add_argument("--format", default="auto"); s.add_argument("--epic"); s.add_argument("--dry-run", dest="dry_run", action="store_true")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("models", help="model providers: list|check|test --role R")
    s.add_argument("action", nargs="?", choices=["list", "check", "test"], default="list"); s.add_argument("--role")
    s = sub.add_parser("mcp", help="aidlc as an MCP server: serve|tools|config [client]")
    s.add_argument("action", nargs="?", choices=["serve", "tools", "config"], default="serve"); s.add_argument("client", nargs="?")
    s = sub.add_parser("harness", help="deterministic loops around agent steps: agents|setup|run|decisions")
    s.add_argument("action", choices=["agents", "setup", "run", "decisions", "flags"]); s.add_argument("--task"); s.add_argument("--json", action="store_true"); s.add_argument("--batch", action="store_true")
    s.add_argument("--rounds", type=int); s.add_argument("--parallel", type=int, default=3); s.add_argument("--agent")
    s.add_argument("--builder"); s.add_argument("--reviewer"); s.add_argument("--planner")
    s = sub.add_parser("outcomes", help="measured outcomes per task (lead time, review wait, fix rounds, cost, reverts) and drift")
    s.add_argument("--days", type=int, default=0); s.add_argument("--json", action="store_true")
    s = sub.add_parser("try", help="a guided run of one governed change on a sample repo (no model, key or network)")
    s.add_argument("--keep", action="store_true"); s.add_argument("--dir"); s.add_argument("--pause", action="store_true")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("holdout", help="hold-out acceptance tests the builder cannot read: add|list|run")
    s.add_argument("action", choices=["add", "list", "run"]); s.add_argument("id", nargs="?"); s.add_argument("--ears")
    s.add_argument("--verify"); s.add_argument("--kind", default="happy", choices=["happy", "failure", "edge"]); s.add_argument("--json", action="store_true")
    s = sub.add_parser("commands", help="the few commands each role needs (lead, builder, reviewer, ci, maintainer)")
    s.add_argument("--for", dest="role"); s.add_argument("--all", action="store_true")
    s = sub.add_parser("feedback", help="an anonymous local summary of outcomes to paste into an issue (nothing is sent)")
    s.add_argument("--out")
    s = sub.add_parser("issue-report", help="a bug-report bundle with secrets, e-mails and paths removed")
    s.add_argument("--out"); s.add_argument("--cmd", dest="failing_cmd", default="")


def handle(a) -> bool:
    c = a.cmd
    if c == "evaluate":
        import evaluator
        sys.exit(evaluator.run(a))
    if c == "card":
        import card
        sys.exit(card.run(a))
    if c == "retrieval":
        import retrieval
        r = list(a.rest or [])
        a.text, a.id = " ".join(r), (r[0] if r else "")
        a.path = r[1] if len(r) > 1 else ""
        sys.exit(retrieval.run(a))
    if c == "spec":
        import specimport
        sys.exit(specimport.run(a))
    if c == "models":
        import providers
        sys.exit(providers.run(a))
    if c == "mcp":
        import mcp_server
        sys.exit(mcp_server.run(a))
    if c == "harness":
        import harness
        sys.exit(harness.run(a))
    if c == "outcomes":
        import outcomes
        sys.exit(outcomes.run(a))
    if c == "try":
        import tryout
        sys.exit(tryout.run(a))
    if c == "holdout":
        import holdout
        sys.exit(holdout.run(a))
    if c in {"commands", "feedback", "issue-report"}:
        import support
        sys.exit(support.run(a))
    return False

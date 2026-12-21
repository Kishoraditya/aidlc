# 42. The harness release (v4): plan once and properly, review before the human, keep agents inside their task

**Bottom line:** v4 makes aidlc a harness: deterministic code runs the loop (select, check, verify, review, retry,
record) and models are called only where rules cannot decide (writing plan text, implementing, judging a diff).
Plans can no longer pass Gate 1 as templates, batches take most of the work, every task is evaluated before a human
reads it, and a builder needs one page (the task card), not the kit. Everything in v3.5 still holds.

Commands for each reader:

| You are | You use | Details |
|---|---|---|
| a builder agent | the task card and 3 commands, or the MCP tools | `./aidlc card TASK`, `./aidlc build-and-test next`, `./aidlc retrieval task TASK`; MCP: `aidlc_next`, `aidlc_task_card`, `aidlc_submit` |
| a human lead | `fast on`, `approve plan`, `approve BATCH`, `outcomes` | one switch, one plan approval per epic, one review per wave, measured results |
| a tool (Claude Code, Codex, Cursor, …) | the MCP server | `./aidlc mcp config <client>` prints the snippet |
| a team on Spec Kit, Kiro, OpenSpec, BMAD, Taskmaster, GSD | `./aidlc spec import` | keep planning where you plan; aidlc governs the build |

## 1. The fast add-on

`./aidlc fast on --by human:<you>` sets the fast autonomy preset and plan profile in one human step. Then
`./aidlc fast plan "<request>"` writes the epic (planner model, ≤2 lint feedback rounds) and `./aidlc fast go`
builds wave after wave. What gets lighter and what never does is listed in `fastmode.py`'s header; in short:
fewer required plan sections for S/M, small clean plans approved by the policy you chose, L in batches, XS
auto-approved after a passing evaluation; never: empty templates, the failure path, the scope veto, the ledger,
human-only approval of L/R plans, or R in a batch.

## 2. Planning: no empty templates, depth that scales

Plan lint (`./aidlc plan lint`, run by `plan --validate` and `approve plan`) requires, by risk:

| | XS | S | M | L/R |
|---|---|---|---|---|
| goal, scope In | ✓ | ✓ | ✓ | ✓ |
| non-goals, test plan | | ✓ | ✓ | ✓ |
| approach | | | ≥2 bullets | ≥3, R links an ADR/design |
| risks with rollback, steps (2–15 min) | | | ✓ | ✓ |
| criteria | ≥2, a failure path, each verify names its test (whole-suite commands are an error from M) | | | |

### Why decomposition was weaker in practice (Five Whys)

1. Why did builders drift? They framed scope and approach at build time.
2. Why? The contract body was the template (39 of 52 the pilot contracts).
3. Why did Gate 1 accept it? It checked acceptance.json, touches and size, never the body.
4. Why was the body empty? `inception tasks` copied only a one-line goal; the decompose skill asked an agent to
   fill it, and nothing checked that it did.
5. Why nothing checked? Planning quality was a *skill* (prose an agent may follow), not a *gate* (code that refuses).

Fix: the gate (planq), the source (delivery stories carry Scope / Approach / Steps lines into contracts), and the
feedback loop (fast plan sends refused tasks back to the planner with the exact errors). Dependencies are still
declared by the planner, but overlapping `touches` with no dependency are now reported with a suggested order.

## 3. Batches and review load

Balanced batches take risk up to M; the fast preset takes L as its own flagged commit; R never batches. A batch is
sized to review capacity (`fast.max_mandates`, default 10; 16 in fast) and each task is evaluated before the one
review. In the pilot this would cover 27 of the 34 remaining tasks at balanced and all but the R tasks in fast mode
[inferred from the review's wave analysis].

## 4. Verification before the human

`./aidlc evaluate` runs in the approval step of every task (single or batch): rule checks first (scope veto,
criteria, freshness, weakened tests, size over budget, incomplete plan), then a reviewer model panel if one is
configured (lenses correctness / security / scope, JSON findings, a confidence filter, a warning when the reviewer
shares the builder's model family). A blocker sends the task back to `executing`; `harness run` feeds the findings
to the builder for up to 2 rounds (Stripe caps CI at 2 rounds for the same reason: a third rarely helps).

## 5. Context: retrieval beyond paths, and boundaries agents stay inside

Retrieval fuses BM25 (identifier-split tokens, path and symbol boosts), a code graph (imports and symbol references
for Python, JS/TS, Go, Rust, Java/Kotlin, Dart) and, when an embedding model is configured, cosine similarity
(reciprocal rank fusion). Each result says why it was picked. The task boundary:

* **write** = `touches` + test files named in the test plan. Never widened by an agent; a plan change is a human act.
* **read** = write + the context package + strongly related retrieved files + always-allowed docs + expansions,
  each expansion with a reason that is logged and counted.

Enforcement: the sandbox already blocks writes outside allowed paths; v4 adds the guard hook on reads
(`context.enforce_reads: block | warn | off`), the MCP `aidlc_read` tool, and the evaluator's scope veto at the end.
Honest limit: a Bash `cat` is not parsed by the guard; the sandbox profile and the drift counts are the backstop.

## 6. Where agents drift, and what stops it

| Drift | Where it shows | Control in v4 |
|---|---|---|
| Framing the task at build time | empty scope/approach | plan lint at Gate 1 |
| Editing outside the task | changed files ⊄ touches | sandbox write block; evaluator scope veto |
| Reading the whole repo | context bloat, wrong patterns copied | boundary + guard on reads; retrieval with reasons |
| Making tests pass by weakening them | asserts removed, skips added | test integrity → evaluator blocker |
| Proving the wrong thing | whole-suite verify commands | targeted verify per criterion |
| Gold-plating | diff beyond criteria, size over budget | scope lens; review budget |
| Losing the plot over long sessions | repeated failures | task card as a fresh brief; fix rounds capped |
| Process knowledge crowding product knowledge | playbook noise | plumbing items in "How to work here", max 2 |

`./aidlc outcomes` counts each of these over time, so the controls can be tuned with data.

## 7. aidlc as a control layer: the MCP server

`./aidlc mcp serve` (stdio JSON-RPC) exposes the task state to any MCP client: next task, card, context, search,
boundary-checked reads, write checks, expansions, log, questions, submit, verify, evaluate, plan lint, fast lane.
There is no approve tool. Mutating tools call the real CLI in a subprocess, so behaviour is identical to the
command line.

## 8. The harness, and which open-source harness it builds on

`./aidlc harness decisions` lists every decision point with the rule that decides it and the model fallback.
Only three steps call a model: writing plan text, implementing, and judging a diff (plus failure triage when rules
say "unknown"). The outer loop is aidlc's own pipeline, because no open-source harness binds approvals to evidence.
The inner build step drives existing agents through adapters (Claude Code, Codex, Gemini CLI, Aider, OpenCode,
Goose, Cursor agent, Amp, OpenHands, mini-SWE-agent). With none installed, `microagent.py` runs a stdlib port of
mini-SWE-agent's loop (MIT): one bash command per turn, linear history, a stop sentinel. Choice criteria: licence,
activity, minimal dependencies (the kit is stdlib-only), and evidence (mini-SWE-agent reports >74% on SWE-bench
Verified with this loop). Adapters' flags come from each tool's docs and were not run in the build environment.

## 9. Model providers

`providers.py` speaks to Anthropic, OpenAI, Azure OpenAI, Gemini, AWS Bedrock (SigV4 or bearer), Cohere and the
OpenAI-compatible OpenRouter, DeepSeek, Mistral, Groq, xAI, Together, Fireworks, Perplexity, Cerebras, Moonshot,
Qwen, NVIDIA, Hugging Face, Ollama, LM Studio, vLLM and a LiteLLM proxy (100+ more). Roles (planner, builder,
reviewer, triage, embed) map to `provider/model` in `.aidlc.local/config.json → models.roles` or
`AIDLC_MODEL_<ROLE>`; keys come from each provider's usual env var. No model id is built in. Every wire format was
tested against a local mock only: run `./aidlc models test --role <r>` once (a few tokens, your account).

## 10. Where state lives: do we need Temporal?

**Decision: no, not by default.** Temporal gives durable execution (a workflow resumes exactly where it stopped,
with retries and timers) at the cost of running a Temporal cluster (or Temporal Cloud), workers, and SDK
dependencies. aidlc's loop is short-lived, single-repo and already resumable: every step is idempotent, the run
journal is hash-chained and replayed by `./aidlc resume`, leases expire, and state is files a reviewer can read in
the PR. For a copy-in, stdlib-only kit the cost outweighs the gain.

When Temporal (or Restate, Inngest, DBOS) *would* help: an organisation running hundreds of headless agents across
many repositories, needing cross-repo scheduling, timers measured in days and central visibility. The seam for that
is the MCP server and the run journal: a Temporal workflow can call `aidlc_next`, `aidlc_submit` and
`aidlc_evaluate` as activities without changing the kit. State in git stays the record of truth for approvals.

What v4 does about state noise instead: one state commit per task or batch (v3.5), fewer files per step, and
`outcomes` reports the state-commit share so it can be watched.

## 11. Size and learnability

A builder needs the card (one page) or the MCP tools; a lead needs five commands (`fast on`, `fast plan`,
`approve plan`, `approve BATCH`, `outcomes`). The rest of the kit is for the harness and for audits, and loads on
demand. The 41 process docs remain the reference, not the onboarding.

## 12. Limits (honest)

* Live provider calls and real Windows/macOS runs are untested here. Adapter flags: checked against `--help` for six
  CLIs in v4.1 (`harness flags`); live builds through them are not.
* v4.1 added hold-out acceptance tests (`holdout.py`, after BCG's hidden test store) and batch bisection
  (`fast bisect`, after Gas Town's Refinery and merge queues). See `43-first-users.md`.
* Retrieval without embeddings misses synonyms; graph edges are resolved by convention, not by a compiler.
* The guard parses Read/Edit/Write/Grep calls and, since v4.1, the obvious shell reads (cat, grep, sed, `< file` …);
  variables, globs and code that opens files are not seen, so the sandbox profile stays the backstop.

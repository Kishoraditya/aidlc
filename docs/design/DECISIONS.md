# v4 decisions (ADR summaries)

Each entry: the question, what we chose, why, and what would change our mind. The user's questions from the v4
request are answered here; details live in `aidlc-kit/.aidlc/process/42-harness-v4.md`.

## D1. Build on an open-source harness, or our own?

**Chosen:** aidlc's own pipeline stays the outer loop; the inner build step drives existing open-source agents
through adapters; `micro` is a stdlib port of mini-SWE-agent's loop (MIT) for when none is installed.

**Why:** we compared OpenHands, SWE-agent, mini-SWE-agent, Aider, OpenCode, Goose, Cline, Plandex and Codex CLI.
None binds human approvals to evidence (diff hash, fresh verification, policy hash) or keeps a hash-chained ledger,
which is aidlc's distinctive value. All of them are good builders. So we govern, and they build. mini-SWE-agent was
ported rather than depended on because the kit is stdlib-only and the loop is about 100 lines.

**Would change if:** a harness adds an approval/evidence layer and a plugin API for gates; then aidlc becomes a
plugin for it.

## D2. Where does state live? Temporal?

**Chosen:** files in git (approvals, contracts, ledger) plus the local run journal; no Temporal by default.

**Why:** Temporal's durable execution needs a cluster or Temporal Cloud and SDK dependencies. aidlc's steps are
idempotent, the journal is replayed by `resume`, and leases expire, so it is already resumable. What hurt the pilot was
the number of state commits (119 of 171), not durability; v3.5's one state commit per batch fixes that.

**Would change if:** many repositories and hundreds of headless agents need central scheduling and day-long timers.
Then a Temporal workflow calls the MCP tools (`aidlc_next`, `aidlc_submit`, `aidlc_evaluate`) as activities.

## D3. Ceremony that scales

**Chosen:** depth by risk class (XS→R) and by profile (strict/standard/fast). Gate 1 depth is enforced by code.
Batches carry up to M (balanced) or L (fast) with a review budget; R is always alone and human-approved.

**Why:** the pilot paid per-task ceremony for tasks that needed none, while 39 of 52 plans were empty. v4 moves the
cost to the plan (once, properly) and makes the per-task cost mostly automatic.

## D4. The plan was a skeleton and its process cost was per task

**Chosen:** plan lint + planner feedback rounds + inception stories that carry scope/approach/steps into contracts;
review load sized per batch; evaluation runs before the human so the human reviews a batch, not each task.

## D5. Why decomposition was weak in practice

Five Whys in process/42 §2. Root cause: plan quality was a skill (advice), not a gate (code). Now it is a gate.

## D6. Context: beyond paths and keywords

**Chosen:** BM25 + code graph + optional embeddings, fused with reciprocal rank fusion; every hit explains why it
was picked; boundaries enforced on reads. Embeddings are optional so the kit still works offline and with no key.

**Would change if:** a language-server index is available in the repo; the graph should then use it.

## D7. aidlc as a control layer (MCP)

**Chosen:** a stdio MCP server with task tools; mutating tools call the CLI in a subprocess; no approve tool.

**Why:** any client (Claude Code, Codex, Cursor, Gemini CLI, VS Code) gets the same rules without a per-tool
integration, and the human-only actions stay out of reach of agents.

## D8. Model providers

**Chosen:** one stdlib HTTP layer for native APIs (Anthropic, OpenAI, Azure, Gemini, Bedrock, Cohere) plus the
OpenAI-compatible family; roles map to `provider/model`; no model id is built in; keys only from env.

**Not verified:** live calls; each wire format is tested against a local mock.

## D9. Size and learnability

**Chosen:** builders need one page (the task card) or the MCP tools; leads need five commands. The 42 process docs
are reference for audits and for the harness, not onboarding.

# Agents, MCP and model providers

**Bottom line:** aidlc does not replace your coding agent; it governs it. Connect any agent in one of three ways
(MCP tools, a headless adapter, or interactive), and give aidlc model roles only for the few steps that need one.
Keys stay in environment variables or `.aidlc.local/`; no model id is built in.

## What is enforced for each agent

aidlc enforces in two places, and they cover agents differently. Say this plainly when you compare it with anything.

| Check | Claude Code | Agents over MCP | The other headless adapters (Codex, Gemini CLI, Aider, OpenCode, Goose, Cursor, Amp, OpenHands, mini) |
|---|---|---|---|
| Pre-tool guard (blocks a command or a file edit before it runs: secrets, force-push, `aidlc approve`, protected paths, the read boundary) | yes, as a PreToolUse hook | yes, through the MCP tools | no: these CLIs have no hook aidlc can wire in, and they run with their own non-interactive flags (for example `--yolo`, `--yes-always`, `--force`) |
| Plan gate (Gate 1), fresh verification, the evaluator's scope veto and test-integrity checks, hold-out tests | yes | yes | yes, after the agent's run and before any human looks |
| Human approval bound to the diff (Gate 2), the ledger, `aidlc audit` | yes | yes | yes |

So for a non-Claude adapter, aidlc cannot stop a bad command while it runs; it catches the result before it reaches
you. Run those agents in `./aidlc sandbox` or a container when that matters.

## Three ways to connect an agent

| Way | Best for | Setup |
|---|---|---|
| MCP | agents that speak MCP (Claude Code, Codex, Cursor, Gemini CLI, VS Code, …) | `./aidlc mcp config <client>` and add the snippet to the client |
| Headless adapter | unattended or CI builds | `./aidlc harness setup --builder <adapter>` then `./aidlc harness run --task TASK` |
| Interactive | you drive the agent yourself | `./aidlc build-and-test next`, hand the agent the card, run it again when done |

### MCP

```bash
./aidlc mcp config claude       # prints {"mcpServers": {"aidlc": {"command": "python3", "args": [".../aidlc.py", "mcp", "serve"], …}}}
./aidlc mcp tools               # the tool list
```

Set `AIDLC_AGENT` in the snippet to the agent's identity (for example `claude-code-1`); approvals stay human-only.

| Tool | What it does |
|---|---|
| `aidlc_status`, `aidlc_waves` | project state; the plan as waves |
| `aidlc_next` | claim the next ready task (dependencies checked, context built, branch created) |
| `aidlc_task_card`, `aidlc_context` | the one-page card; the full context package |
| `aidlc_search`, `aidlc_read`, `aidlc_check_write`, `aidlc_expand` | retrieval; boundary-checked reads; write checks; read expansion with a reason |
| `aidlc_log`, `aidlc_question` | progress notes; a question for a human |
| `aidlc_verify`, `aidlc_evaluate`, `aidlc_submit` | verification; evaluation; hand back for review |
| `aidlc_plan_lint`, `aidlc_fast`, `aidlc_handoff` | plan depth; fast lane; portable hand-off |

There is no approve tool. Mutating tools call the CLI in a subprocess, so behaviour matches the command line.

### Headless adapters

```bash
./aidlc harness agents                          # which are installed
./aidlc harness flags                           # do the installed CLIs still accept the flags aidlc uses
./aidlc harness setup --builder claude --reviewer codex
./aidlc harness run --task TASK-0003            # build → verify → evaluate → up to 2 fix rounds → review request
./aidlc harness run --batch --parallel 3        # the fast lane, headless
```

| Adapter | Command aidlc runs (prompt on stdin) | Flags checked 19 Dec 2026 |
|---|---|---|
| claude | `claude -p --permission-mode acceptEdits --output-format text` | yes, Claude Code 2.1.353 |
| codex | `codex exec --sandbox workspace-write -` | yes, codex-cli 0.179.0 (`--full-auto` was removed) |
| gemini | `gemini --yolo -p "$(cat)"` | yes, 0.74.1 |
| opencode | `opencode run "$(cat)"` | yes, 1.19.6 |
| amp | `amp -x "$(cat)"` | yes |
| mini | `mini -y -t "$(cat)"` | yes, mini-swe-agent 3.1.0 |
| aider, goose, cursor, openhands | see `harness.py` | not yet: please send a test report |
| micro | built-in loop over `providers.py` (needs `models.roles.builder`) | n/a |

"Checked" means the flags appear in `--help`; a live build through each adapter has not been run.

## Model roles

| Role | Used by | Needed for |
|---|---|---|
| planner | `fast plan` | writing epics and task contracts as JSON |
| builder | `micro` | the built-in builder (only when you have no agent CLI) |
| reviewer | evaluator panel | an independent model review before the human (correctness, security, scope lenses) |
| triage | failure classification | when rules cannot classify a failure |
| embed | retrieval | semantic ranking (optional) |

Set them by environment variable (wins) or in `.aidlc.local/config.json` (machine-local, never committed):

```bash
export AIDLC_MODEL_PLANNER=anthropic/<model-id>
export AIDLC_MODEL_REVIEWER=openai/<model-id>
export AIDLC_MODEL_EMBED=openai/<embedding-model-id>
```

```json
{"models": {"roles": {"planner": "anthropic/<model-id>", "reviewer": "openrouter/<vendor>/<model-id>"}}}
```

Then:

```bash
./aidlc models list      # roles and providers, which key variable is missing
./aidlc models check     # validates the config, no call
./aidlc models test --role reviewer    # one short call on your account
```

Providers: Anthropic, OpenAI, Azure OpenAI, Gemini, AWS Bedrock (SigV4 or bearer), Cohere, and OpenAI-compatible
OpenRouter, DeepSeek, Mistral, Groq, xAI, Together, Fireworks, Perplexity, Cerebras, Moonshot, Qwen, NVIDIA, Hugging
Face, Ollama, LM Studio, vLLM and a LiteLLM proxy. Keys come from each provider's usual variable
(`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, …). Local models (Ollama, LM Studio, vLLM) need no key.

**Untested:** every wire format is tested against a local mock only. Please run `models test` for your provider and
send a [test report](../contributing/testing-tasks.md#s5-model-provider).

## Choosing models

- Use a reviewer from a different model family from the builder; the evaluator warns when they share one.
- The planner benefits most from a strong model; the reviewer from a careful one; embeddings can be small.
- Cost is recorded per call (`.aidlc.local/models/calls.jsonl`, no prompt text) and shown by `./aidlc outcomes`.

Reference: process document [42 §7-§9](../../aidlc-kit/.aidlc/process/42-harness-v4.md).

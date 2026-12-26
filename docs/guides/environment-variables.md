# Environment variables

The core loop (install, init, plan, build, verify, approve) needs none. Your coding agent signs in with its own
login, and aidlc calls no model unless you give it a model role. Everything below is optional unless a row says
otherwise.

## Identity and human-only steps

| Variable | Set by | What it does |
|---|---|---|
| `AIDLC_AGENT` | the agent's config, the MCP server, the harness | Marks the shell as an agent session and names the agent in the ledger. Approvals, overrides, grants and budget extensions are refused while it is set. |
| `CLAUDECODE`, `CLAUDE_CODE_ENTRYPOINT`, `GEMINI_CLI`, `CODEX_SANDBOX`, `CODEX_SANDBOX_NETWORK_DISABLED`, `CURSOR_AGENT`, `AI_AGENT` | the agent harness itself | The same refusal as `AIDLC_AGENT`, even when the agent never sets `AIDLC_AGENT`. Add your own with `approval.agent_env_markers` in `.aidlc/config.json`. |
| `AIDLC_ROLE`, `AIDLC_MODEL`, `AIDLC_TASK` | the harness | The agent's role, model and current task, for the ledger and the boundary checks. |
| `AIDLC_SESSION_TOKEN` | `./aidlc session issue` or the pipeline | A signed session for headless runs; required when `identity.require_token` is on. |

If an approval says it is human-only and you are a person, run it in your own terminal, outside the agent. The guard
hook blocks unsetting these markers from inside Claude Code; the limits of that are in
[SECURITY.md](../../SECURITY.md#limits-of-local-approvals).

## Model roles (optional)

| Variable | What it does |
|---|---|
| `AIDLC_MODEL_<ROLE>` | The model for one role, for example `AIDLC_MODEL_PLANNER=openrouter/<vendor>/<model>`; wins over the config. |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` or `GOOGLE_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`, `MISTRAL_API_KEY`, `GROQ_API_KEY`, `XAI_API_KEY`, `TOGETHER_API_KEY`, `FIREWORKS_API_KEY`, `PERPLEXITY_API_KEY`, `CEREBRAS_API_KEY`, `MOONSHOT_API_KEY`, `DASHSCOPE_API_KEY`, `NVIDIA_API_KEY`, `COHERE_API_KEY` | Provider keys, read by name only and never stored. |
| `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_API_VERSION` | Azure OpenAI. |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`, `AWS_REGION`, `AWS_BEARER_TOKEN_BEDROCK` | Amazon Bedrock. |

Ollama and LM Studio need no key. A custom provider names its key variable in config (`api_key_env`), never the value.

## Integrations and operations (optional)

| Variable | What it does |
|---|---|
| `JIRA_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` | `./aidlc intake jira:KEY-1` and write-back to the issue. |
| `LINEAR_API_KEY` | `./aidlc intake linear:ABC-1`. GitHub and GitLab use your `gh` and `glab` logins instead. |
| `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Send gate, transition and tool-call spans to your OpenTelemetry collector. |
| `AIDLC_TRACE_ID` | Group events under one trace. |
| `AIDLC_SIGNING_KEY` | Signs ledger entries (or set `integrity.signing_key`). Never passed into a sandbox. |
| `AIDLC_NO_NOTIFY` | Turn off Slack, Teams, e-mail and webhook notifications for this run. |
| `AIDLC_REQUIRE_TRAILERS=1` | The CI check also requires `Task:` and `Agent:` trailers on every commit. |
| `AIDLC_OFFLINE` | Skip the network lookups in quality checks (package registry ages). |

## Platform and maintenance

| Variable | What it does |
|---|---|
| `AIDLC_ROOT` | The repository aidlc works on, when it is not the current directory. |
| `AIDLC_BASH` | The bash to use on Windows (otherwise Git Bash is found, never the WSL stub). |
| `AIDLC_PORTABLE_IO=1` | Force Windows-style console handling elsewhere (for tests). |
| `AIDLC_ALLOW_DOWNGRADE=1` | Let an upgrade install an older kit. |
| `AIDLC_SKIP_VERIFY=1` | Skip the kit manifest check during an upgrade. Never set it in CI or for an agent. |
| `AIDLC_FAST_CMD`, `AIDLC_FAST_PROFILE`, `AIDLC_FAST_TIMEOUT`, `AIDLC_MICRO_STEPS` | Set by the fast lane and the built-in micro agent for their workers; you rarely set them yourself. |

The `.env.example` that the kit installs is a template for your own application's settings, not aidlc's.

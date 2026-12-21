# 03 — Context Engineering: how context is used per task

Agents have no memory between sessions, and an oversized context makes their output worse.
**The repo is the memory. The Context Pack is the working set.**

## Context layers (load top → bottom, stop when sufficient)

| Layer | Content | Load when | Budget guide |
|---|---|---|---|
| L0 Always | `AGENTS.md`, `00-start-here.md` | Every session | ~2k tokens |
| L1 Project | `state/project-context.md`, `state/architecture.md` (relevant section) | Every task | ~3k |
| L2 Task | `contract.md`, `context-pack.md`, `questions.md`, last 20 lines of `log.md` | Every task | ~2k |
| L3 Decisions | ADRs listed in the pack | Listed only | ~1k each |
| L4 Code | Files/symbols listed in the pack (+ their tests) | Listed only | ≤ 40% of window |
| L5 Process | The specific `process/*.md` the task needs (e.g. testing policy) | On demand | ~1–2k |
| L6 External | Library docs (via MCP/docs tools), papers, OSS repos | On demand, cite the source in log | as needed |

## Rules

1. **Pack-first.** Read the files in `context-pack.md`. To read anything else, add it to the pack's "Expanded" section with a one-line reason.
2. **Search, don't scan.** Use grep, symbol search or code-graph tools to find code. Never read whole directories.
3. **Summarise and drop.** After reading a large file, write a 3–5 line summary into `log.md` and work from the summary.
4. **Fresh session per task.** Don't carry one task's context into the next. Do a handoff and restart.
5. **Compaction trigger.** When you reach ~70% of the context window, write a `handoff.md` and continue in a new session.
6. **No secrets in context.** Never paste `.env`, tokens or customer data into prompts or logs.
7. **Cite provenance.** In logs, tag claims as `[source: file/ADR/url]`, `[reasoning]` or `[ASSUMPTION]`.

## Who writes the Context Pack?

The agent that decomposes the work (Inception) writes it. The executing agent may expand it, but must log each expansion.
A human reviewer can see exactly what the agent knew, which makes reviews and post-mortems explainable.

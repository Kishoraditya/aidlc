# Roadmap

**Bottom line:** the next milestone is **proof**, not features: run v4.1 on real platforms, real agents, real
providers and a real backlog, and publish the numbers. Then make the first run lighter and the evidence richer.
Dates are targets, not promises; the plan moves with test reports.

## Now: v4.1 pre-release testing (weeks of 22 Dec 2026 to 1 Feb 2027)

| Item | Why | State |
|---|---|---|
| CI on Linux, macOS, Windows × Python 3.9/3.13 | the pilot's top problem was Windows | Linux, macOS and Windows pass the full self-test on Python 3.9 and 3.13 (21 Dec 2026); CI runs on every push to main |
| Live checks of 3 providers (Anthropic, OpenAI, one OpenAI-compatible or Ollama) | wire formats are mock-tested only | needs keys and a small budget |
| End-to-end runs of 3 adapters (Claude Code, Codex, Gemini CLI) plus mini | flags checked, builds not run | needs accounts |
| v4.1 on a real backlog, with `outcomes` before/after | the launch claim is "fewer reviews"; it needs numbers | not started |
| 5 to 8 design partners through scenarios S1 to S8 | activation: install to a first evaluated task in 30 minutes | not started |
| 2-minute demo recorded with `./aidlc try --pause` | the README's first screen | script ready (`try --pause`) |
| Public repository with a clean first commit | community development happens here | done 21 Dec 2026 |

## Built in v4.1 (from the launch backlog)

Guided first run (`try`), hold-out tests, shell-read boundaries, batch bisection, `feedback`, `issue-report`, the lite
command view, adapter flag checks, one-line installers, root CI and release workflows, and the fixes B13 to B16.

## Next: v4.2

| Item | From |
|---|---|
| Claude Code plugin and MCP registry listings | Spec Kit and skill packs live inside the agent |
| Evidence from the running app (screenshots, recordings, browser checks) attached to criteria | pstack, Antigravity |
| Keep imported specs in sync after merge (write status back to Spec Kit, Kiro, OpenSpec, Taskmaster) | OpenSpec living specs |
| Capture decisions from PR reviews into ADRs | the spec-drift gap |
| A lite install profile (only the files the five commands need; the rest on demand) | Thoughtworks on spec bloat |
| Signed releases (manifest signature) and an SBOM in the release workflow | OpenSSF practice |

## Later

| Item | Note |
|---|---|
| Public benchmark: 20 tickets, a plain agent vs Spec Kit vs aidlc fast | needs a token budget |
| Task state outside product commits (git notes or a state branch) as an option | the pilot's state-commit share |
| Best-of-N attempts for hard tasks, merged by the evaluator | pstack `/arena`, Cursor |
| Read Word, Excel and PDF files in inception research | AWS AI-DLC 2.11.4 |
| External task store or workflow-engine integration for many repositories | only when someone needs it (design decision D2) |
| OpenSSF Baseline level 1 badge | after the public repository exists |

## How to influence it

Open a feature request with the problem you hit, or a test report that shows the gap. Items with a test report
behind them move first.

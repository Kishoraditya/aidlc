---
id: BL-002
title: Live checks of three model providers
type: test
size: S
risk: S
status: open
labels: [test-report, help wanted]
needs: an API key for one provider and a few cents, or Ollama locally
---

# BL-002: Live checks of three model providers

## Why
Every provider wire format is tested against a local mock only. The first live call per provider proves the format.

## Scope
- **In:** `./aidlc models test --role reviewer` for Anthropic, OpenAI and one of OpenRouter, DeepSeek or Ollama; fix any format bug with a mock test that reproduces it.
- **Out:** Adding provider SDKs (stdlib only); storing keys anywhere but environment variables or `.aidlc.local/`.

## Likely files
`aidlc-kit/.aidlc/cli/providers.py`, `aidlc-kit/.aidlc/tests/`

## Acceptance criteria
- When `models test` runs against a live provider, it shall return a reply and record cost in `calls.jsonl` with no prompt text.
- When a format bug is found, a mock test shall fail before the fix and pass after it.

## How to show it's done
Test report (scenario S5 in `docs/contributing/testing-tasks.md`) with the provider, model family and output.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-002: Live checks of three model providers`, so nobody duplicates the work.

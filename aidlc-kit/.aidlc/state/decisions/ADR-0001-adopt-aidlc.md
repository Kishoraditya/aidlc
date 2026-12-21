---
id: ADR-0001
title: Adopt AI-DLC / AI-first SDLC
status: proposed   # a human sets "accepted"
date: YYYY-MM-DD
deciders: [<lead>]
proposed_by: aidlc-kit
doc_change_class: A
reversibility: two-way
review_date: <+90 days>
---

# ADR-0001: Adopt AI-DLC / AI-first SDLC

## Context
AI coding agents (Claude Code, Codex, Gemini, Kiro, Cursor, Copilot) contribute a growing share of the code.
Without shared rules they lose context between sessions, skip tests, make silent decisions and produce
PRs that are hard to review.

## Options
1. Ad-hoc prompting per developer
2. Tool-specific rules (e.g. only `.cursorrules`)
3. **Tool-agnostic, file-based process (`AGENTS.md` + `.aidlc/`), adapted from AWS Labs AI-DLC (MIT-0)**

## Decision
Option 3. `AGENTS.md` is the entry point, and `.aidlc/` holds process, templates and living state.
Humans approve at three gates (plan, PR, release).

## Consequences
- + Any agent can start cold and reach the same behaviour. Work is auditable end to end.
- − Some overhead per task (contract, pack, report). This is mitigated by adaptive depth (XS skips most of it).
- Follow-up: tune thresholds (coverage, PR size) after 2 weeks of use.

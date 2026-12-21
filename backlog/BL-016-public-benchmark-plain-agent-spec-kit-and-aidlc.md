---
id: BL-016
title: Public benchmark: plain agent, Spec Kit and aidlc fast
type: test
size: L
risk: S
status: open
labels: [help wanted]
needs: a token budget and one agent CLI
---

# BL-016: Public benchmark: plain agent, Spec Kit and aidlc fast

## Why
The claim that aidlc cuts reviews needs public numbers.

## Scope
- **In:** 20 tickets on a public sample repository, run three ways; publish lead time, reviews, fix rounds and cost.
- **Out:** Picking tickets after seeing results.

## Likely files
`aidlc-kit/.aidlc/cli/bench.py`, `aidlc-kit/.aidlc/evals/`

## Acceptance criteria
- The benchmark shall publish its tickets before any run.
- Results shall include every run, including failures.

## How to show it's done
A reproducible script and the raw results committed under `aidlc-kit/.aidlc/evals/`.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-016: Public benchmark: plain agent, Spec Kit and aidlc fast`, so nobody duplicates the work.

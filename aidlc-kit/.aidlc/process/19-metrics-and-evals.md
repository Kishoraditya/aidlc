# 19 — Metrics and Evals: is AI-DLC actually working?

Feelings are a poor guide. In METR's 2025 randomised trial, experienced developers using early-2025 AI tools were
**19% slower**, yet believed they were about 20% faster. METR's 2026 follow-up says its own estimates are hard to interpret
because of selection effects. So: **measure your own repo** and don't import anyone's headline numbers.

`python3 .aidlc/scripts/metrics.py` computes most of these from `.aidlc/state/` (no external service needed).

## Delivery (DORA-style, adapted)

| Metric | Definition | Source |
|---|---|---|
| Lead time per task | `in-progress` → merged | task logs / git |
| Throughput | Tasks done per week, by size | backlog |
| Change failure rate | Merged tasks that caused a revert/hotfix ÷ merged | `fix` tasks with `discovered_from` a done task |
| Mean time to restore | Incident → fix merged | post-mortems |

## AI-specific quality

| Metric | Why | Target to start with |
|---|---|---|
| **First-pass PR acceptance** | Approved without a "changes requested" | ≥ 60% |
| **Rework rate** | Review rounds per PR | ≤ 1.5 |
| **Gate-stop rate** | Tasks where an agent correctly stopped and asked | Not zero (zero suggests it's guessing) |
| **Escaped defects** | Bugs found after merge per 10 tasks | Trending down |
| **Estimate accuracy** | Actual vs `size_mandates` | Within ±1 mandate for 80% of tasks |
| **Cost per task** | tokens/$ from events | Tracked per role and model |
| **Human review minutes per PR** | The real bottleneck | Trending down without escaped defects going up |
| **Context expansions** | Files read beyond the pack | Low (if high, the context packs are poor) |

## Evals for agent and prompt changes

Changing `AGENTS.md`, a role card, a skill or a model is a **change to a production system**. Evaluate it:
1. Keep a **golden set** in `.aidlc/evals/` (5–20 representative past tasks with known-good outcomes).
2. Replay them with the new config (in a sandbox) and compare acceptance pass rate, review findings and cost.
3. Use a **different model family as judge**, with a rubric, randomised order and capped length (see biases in `13`).
4. Accept the change only if it doesn't regress quality. Record the result in an ADR.

## Review cadence

Weekly: metrics snapshot plus learning-log review (Start / Stop / Continue). Monthly: tune thresholds (coverage, PR size, autonomy levels) via ADR.

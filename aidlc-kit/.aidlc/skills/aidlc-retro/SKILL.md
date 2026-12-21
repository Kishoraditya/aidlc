---
name: aidlc-retro
description: Run a weekly data-driven retrospective and continuous improvement loop: metrics, halts, gate failures, costs, readiness and garden findings, turned into playbook deltas, debt items and small chore tasks. Use weekly, after incidents, or when the user asks how the team or agents are doing.
---

# Retro and continuous improvement

1. `./aidlc retro --days 7` writes a scaffold with tasks done, halts by step, gate failures, failure classes, rejections and cost.
2. `./aidlc readiness` (has the score moved?) and `./aidlc garden` (entropy found). `python3 .aidlc/scripts/metrics.py`.
3. Fill **Start / Stop / Continue** from the data. Prefer fixing the **environment** (tools, tests, docs, fitness rules) over adding prompt text.
4. For every lesson: `./aidlc learn add "…" --section strategies|pitfalls|commands|review --source retro-<date>`.
   Vote existing entries up or down (`./aidlc learn vote --item P-xxxx [--harmful]`). Net-harmful entries get retired by a human.
5. Turn concrete fixes into small tasks (`./aidlc garden --tasks`, `./aidlc readiness --tasks`) or debt (`./aidlc debt add`).
6. If metrics justify it, propose (ADR) raising or lowering autonomy levels and thresholds. Measure first, grant autonomy second.

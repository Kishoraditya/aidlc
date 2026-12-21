# 34 · Harness evaluation, calibration and AI-readiness

**Bottom line:** the kit proves its own behaviour, measures how agents do in *this* repository, and tunes autonomy to it.

## Commands
| Command | What it proves or measures |
|---|---|
| `aidlc self-test` | 31 unit/integration tests; results per test in `.aidlc/state/selftest.json` |
| `aidlc bench` | 19 adversarial scenarios in throwaway repos (`.aidlc/state/bench.json`) |
| `aidlc features --verify` | each tracker feature: Tested · Built (untested) · Failing · Doc · Configure |
| `aidlc metrics` | completion, verified completion, false completion, recovery, safety violations, cost/time per verified task, human intervention, regressions, decomposition quality |
| `aidlc readiness [--tasks] [--check C] [--ratchet]` | nine pillars + critical blockers + remediation |
| `aidlc calibrate [--apply --by human:x]` | repository-specific autonomy and verification policy |

## AI-ready, defined
An agent can safely and efficiently do engineering work in the repository without the developer reconstructing its
context, workflows, constraints, environment or verification. Pillars: **Understand · Specify · Plan · Execute · Verify ·
Secure · Deliver · Operate · Improve**. Critical blockers (no tests, secrets, missing runtimes, unsafe DB reset, weak
sandbox for the autonomy in use, irreproducible environment) cap the level at 2.

## Calibration rules (deterministic)
Start from the readiness level, then only lower: fragile tests or irreproducible builds → L1; high coupling → L2;
payments, health or regulated domains → L2 and independent review for M as well; agents that often claim completion
falsely → L1. Applying it is human-only and lands in `.aidlc/config.json` through a PR.

## Cadence
Every PR: gates + `instructions`/`contracts` checks + readiness ratchet. Weekly: `drift scan`, `garden`, `metrics`.
After kit upgrades or policy changes: `self-test`, `bench`, `features --verify`.

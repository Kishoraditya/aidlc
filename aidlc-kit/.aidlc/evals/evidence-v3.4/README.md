# Release evidence for v3.4.0 (generated, not hand-written)

Produced on Linux (x86_64) on 2026-11-28 by:

| File | Command | Result |
|---|---|---|
| `selftest.json`, `selftest-pythons.json` | `./aidlc self-test` on Python 3.9.25 and 3.13 | 112/112 on both (15 new: inception, board, health) |
| `bench.json` | `./aidlc bench` | 19/19 scenarios |
| `feature-verification.md` | `./aidlc features --verify` | 333 tested · 4 untested · 22 configure · 21 doc (of 380) |
| `corpus.json` | `./aidlc corpus run` (carried over from v3.3.0, 2026-11-22; onboarding code unchanged) | 6/6, onboarding score 1.0 |
| `sandbox-adversarial.json` | `./aidlc sandbox adversarial` (carried over from v3.3.0; sandbox code unchanged) | ns 10/10 prevented |

Also checked by hand for this release: the clickdummy, board and health pages were run in a headless DOM (jsdom):
screen navigation, saving and downloading feedback (the file `feedback import` reads), filters, and that untrusted
text is shown as text.

Re-run them in your environment; your numbers are the ones that count. No CI evidence yet: run the `aidlc` workflow.

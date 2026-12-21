# Release evidence for v3.5.0 (generated, not hand-written)

Produced on Linux (x86_64) on 2026-12-11 by:

| File | Command | Result |
|---|---|---|
| `selftest.json`, `selftest-pythons.json` | `./aidlc self-test` on Python 3.9.25 and 3.13 | 136/136 on both (24 new for v3.5) |
| (log only) | `./aidlc self-test` inside a repo installed from this zip | 136 run, 0 failed, 3 skipped (they need the kit's own install.sh). v3.4 had 8 failures + 2 errors here |
| `bench.json` | `./aidlc bench` | 19/19 scenarios |
| `corpus.json` | `./aidlc corpus run` on click, requests, fastapi, cobra, express, ripgrep | 6/6, no crashes, onboarding score 1.0 |
| `sandbox-adversarial.json` | `./aidlc sandbox adversarial` | ns 10/10 prevented; unshare and rlimit miss some probes (recorded) |
| `feature-verification.md` | `./aidlc features --verify` | 360 tested · 4 untested · 22 configure · 21 doc (of 407) |

Also checked for this release: `actionlint` + `shellcheck` clean on every workflow and script; a fresh install passes
the kit's own CI gates (self-test `test_v07`); an upgrade from v3.4 updates untouched kit files and keeps edited ones.

Not checked: Windows and macOS. The Windows fixes are tested on Linux by simulation (forced I/O shim, fake
System32 and Git paths, CRLF files). Run the `aidlc-platforms` workflow on GitHub for real evidence.
Re-run all of this in your environment; your numbers are the ones that count.

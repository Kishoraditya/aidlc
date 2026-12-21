# 39. Measurement: does the kit help? (v3.3)

Coverage is not the risk any more; proof is. Three instruments, from cheapest to most convincing.

1. **Self-tests + bench** (`aidlc self-test`, `aidlc bench`): every feature row in FEATURES.md is Tested only when a test that
   exercises it passed in the last run; `aidlc features --update-tracker` recomputes status and dimensions.
2. **Real-repo corpus** (`aidlc corpus run .aidlc/evals/corpus/public-repos.json --kit <kit>`): installs and initialises the
   kit on real repositories and scores onboarding against hand-written ground truth (ecosystems, unit gate, CI, tests).
   Add your own repos to the corpus; keep ground truth honest (decide it before you run, record any change and why).
3. **A/B with and without the kit** (`aidlc experiment run --agent-cmd "<agent>" --instances <SWE-bench-style JSONL>`):
   identical agent, identical instances; control = plain checkout, treatment = kit + task contract + governed pipeline.
   Scored by the instance's own FAIL_TO_PASS / PASS_TO_PASS tests. The report gives Wilson intervals and an exact McNemar test
   and refuses to name a winner below 30 paired instances. Track cost and time too: a kit that resolves the same number of
   tasks with fewer false completions and less human time is still a win; one that is slower and no safer is not.

Export traces to your observability stack with `aidlc otel export` (OTLP/HTTP JSON) to compare runs over time.

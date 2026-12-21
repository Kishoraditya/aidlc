---
description: AI-DLC: execute the next eligible task end to end (claim → context → implement → verify → approval → handoff)
---
Follow `.aidlc/skills/aidlc-build-task/SKILL.md` exactly. Start with `export AIDLC_AGENT=claude-code` and run `./aidlc build-and-test next`.
Implement only from the generated context package, then run `./aidlc build-and-test next` again to verify and hand off.
Report: steps covered (titles + files), summary of all files changed, and test results.

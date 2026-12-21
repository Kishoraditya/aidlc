---
name: aidlc-resolve-conflict
description: Resolve disagreements between agents, models, documents or a spec and the code using the AI-DLC precedence list and conflict ladder; escalate to a human with a conflict record when needed. Use when two sources or agents disagree or a decision is contested.
---

# Resolve a conflict

Follow `.aidlc/process/13-decisions-conflicts-biases.md`:

1. **Precedence**: check the source-of-truth list (human-in-thread > accepted ADR > AGENTS/process > contract > context/architecture > code > external). If one source outranks the other, apply it, log `DECISION:` and stop.
2. **Executable truth**: if a test, a run or a measurement can settle it, do that.
3. **Structured critique** (max 2 rounds): the claim + evidence, then a specific defect or a concession.
4. **Cross-model judge**: a different model family, anonymised options in random order, a rubric, and capped lengths.
5. **Human**: fill `.aidlc/templates/conflict-record.md` into the task folder, mark the task `blocked`, and `msg.py send --type block --to human:lead`.

Never resolve by majority vote among copies of the same model. One-way decisions always end at a human and an ADR.

# Examples

Copy-paste recipes. Each was run on 19 Dec 2026 unless marked *untested*.

## 1. The guided demo

```bash
./aidlc try                 # narrated, deleted afterwards
./aidlc try --keep          # keep the sample repo and explore it
./aidlc try --pause         # wait for Enter between steps (screen recordings)
./aidlc try --json          # machine-readable, for CI
```

## 2. One task, by hand

```bash
./aidlc task new --title "Validate e-mail on signup" --touches "src/signup.py,tests/test_signup.py" --risk S
./aidlc plan lint TASK-0001
./aidlc approve plan all --by human:you
./aidlc build-and-test next --task TASK-0001
./aidlc card TASK-0001
# implement, commit with "Task: TASK-0001"
./aidlc build-and-test next --task TASK-0001
./aidlc approve TASK-0001 --by human:you
```

## 3. Override a gate, with a reason (human only)

```bash
./aidlc gate-override TASK-0001 --gate mutation --by human:you --reason "mutation tool times out on CI runners; tracked in TASK-0009"
```

The override is in the ledger and in `./aidlc audit`.

## 4. A batch of small tasks

```bash
./aidlc fast on --by human:you
./aidlc fast plan --from plan.json        # generic plan JSON: ./aidlc spec schema prints the schema
./aidlc fast go
./aidlc fast bisect --drop                # if a shared gate fails
```

## 5. A hold-out test

```bash
./aidlc holdout add TASK-0002 --ears "IF the token is expired THEN THE API SHALL return 401" \
  --verify "python3 -m pytest -q .aidlc/holdout/test_auth_holdout.py" --kind failure
./aidlc evaluate TASK-0002
```

## 6. Keep an agent's reads inside the task

```json
{"context": {"enforce_reads": "block"}}
```

```bash
./aidlc retrieval boundary TASK-0003                                   # see the sets
./aidlc retrieval check TASK-0003 src/billing/tax.py                   # may it read this?
./aidlc retrieval expand TASK-0003 src/billing/tax.py --reason "totals call tax rounding"
```

## 7. MCP for Claude Code

```bash
./aidlc mcp config claude > /tmp/aidlc-mcp.json     # merge into your Claude Code MCP settings
```

Then ask the agent: "Use the aidlc tools: take the next task, read its card, build it, submit it."

## 8. A headless builder with a reviewer from another family *(adapters: flags checked, live run untested)*

```bash
./aidlc harness setup --builder claude --reviewer codex
./aidlc harness run --task TASK-0004 --rounds 2
```

## 9. Model roles *(live calls untested)*

```bash
export OPENROUTER_API_KEY=…
export AIDLC_MODEL_PLANNER=openrouter/<vendor>/<model-id>
export AIDLC_MODEL_REVIEWER=ollama/<local-model>       # no key needed
./aidlc models check && ./aidlc models test --role planner
```

## 10. Import a Spec Kit plan

```bash
./aidlc spec detect
./aidlc spec import --format speckit --dry-run
./aidlc spec import --format speckit --epic EPIC-001
```

## 11. Reports for humans

```bash
./aidlc report              # STATUS.md + status.html
./aidlc board               # the Kanban board
./aidlc visualize           # Mermaid diagrams + the local control centre
./aidlc outcomes --days 30 --json
```

## 12. When something goes wrong

```bash
./aidlc doctor
./aidlc explain TASK-0005               # why it is in this state
./aidlc issue-report --cmd "./aidlc build-and-test next --task TASK-0005"
./aidlc feedback                        # an anonymous summary you can paste into a discussion
```

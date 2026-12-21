# The context layer

**Bottom line:** each task gets the smallest context that is enough, and a boundary it must stay inside. Retrieval
finds the files that matter (keywords, a code graph across seven languages, and embeddings if you configure them),
each with a reason. The task's **write set** is its `touches` plus the tests its plan names; its **read set** is the
write set plus the context package, strongly related files and a few always-allowed docs. Reading anything else
needs a logged reason. Hold-out tests are never readable. The guard hook, the MCP server and the evaluator enforce
it, and `./aidlc outcomes` counts every time a builder pushed against it.

## Why it exists

In the first pilot, builders framed their tasks at build time, read the whole repository, and copied patterns from
unrelated code. Context packages were built from glob matches and Python imports only, so a relevant TypeScript
caller or Go package was invisible, and nothing said where an agent was allowed to read or write.

## What a builder gets

| Artefact | Command | What it holds |
|---|---|---|
| Task card | `./aidlc card TASK` (MCP: `aidlc_task_card`) | one page: goal, scope, steps, criteria with verify commands, may-write and may-read sets, commands, five rules |
| Context package | `./aidlc context TASK` (MCP: `aidlc_context`) | objective, scope, relevant files with reasons, tests, risks, evidence and completion rules, a playbook from the learning log |
| Retrieval | `./aidlc retrieval task TASK`, `query "<text>"` (MCP: `aidlc_search`) | ranked files and chunks with the reason each was picked |
| Boundary | `./aidlc retrieval boundary TASK`, `check TASK PATH` | the write and read sets, expansions |

## How retrieval ranks files

1. **Chunks.** Code is cut by top-level definition (Python AST; regexes for JS/TS, Go, Rust, Java/Kotlin, Dart),
   Markdown by heading, everything else by 60-line windows. Kit files, binaries, lock files, vendored and generated
   folders, files over 300 KB and hold-out tests are skipped.
2. **Lexical (BM25)** over identifier-split tokens, with path and symbol names boosted, so "invoice total" finds
   `calculateInvoiceTotal`.
3. **Code graph** from imports and symbol references: one import hop from a touched file is strong, a shared symbol
   is medium, two hops is weak.
4. **Semantic (optional)**: when `models.roles.embed` is set, chunks are embedded once and cached in
   `.aidlc.local/index/`.
5. **Fusion** by reciprocal rank (k = 60), at most two chunks per file, with reasons such as
   `bm25 rank 2`, `imports touched file src/a.py`, `semantic 0.81`.

The index is incremental and local (`.aidlc.local/index/`). Build it with `./aidlc retrieval build`; it rebuilds
itself when needed.

## The boundary

```text
write = touches ∪ test files named in the test plan                    (never widened by an agent)
read  = write ∪ context-package files ∪ strongly related retrieved files
        ∪ AGENTS.md, README*, project context, architecture notes, kit process docs
        ∪ the task's own folder ∪ expansions (each with a reason)
never = hold-out tests (.aidlc/holdout/ and holdout.paths), whatever the sets say
```

"Strongly related" means a graph link, a semantic match, or a lexical score at least 40% of the best hit, so small
repositories do not call every file related.

### Expanding the read set

```bash
./aidlc retrieval expand TASK-0007 src/billing/tax.py --reason "invoice totals call tax rounding"
```

The reason is redacted, stored in `boundary.json`, logged as a `context-expand` event and counted in the drift
report. The evaluator flags expansions without a real reason. Writes never expand: changing `touches` is a plan
change a human approves.

## Enforcement points

| Where | What it checks | Mode |
|---|---|---|
| Guard hook (`.aidlc/policy/guard.py`, wired as a Claude Code PreToolUse hook; `guard.py path|cmd` for other harnesses) | Read, Grep and Glob calls; since v4.1, shell reads such as `cat`, `head`, `tail`, `grep`, `rg`, `sed`, `awk`, `wc`, `< file` | `context.enforce_reads`: `block` (default), `warn` (log only), `off` |
| MCP server | `aidlc_read` refuses paths outside the read set; `aidlc_check_write` answers for writes | always |
| Sandbox | writes outside the allowed paths fail the run | by profile |
| Evaluator | changed files outside `touches` are a blocker (scope veto) | `review.evaluate`: `block` (default), `warn`, `off` |
| Hold-out | hold-out paths refused in every mode, including folder searches that would read them | always |

Set the mode in `.aidlc/config.json`:

```json
{"context": {"enforce_reads": "block"}}
```

### What the shell-read check sees, and what it does not

It parses the common forms an agent uses and skips the pattern argument of tools like `grep` and `sed`:

| Command | Paths checked |
|---|---|
| `cat src/a.py` | `src/a.py` |
| `grep -n foo src/a.py \| head -5` | `src/a.py` |
| `sed -n 1,40p x.py && wc -l < y.py` | `x.py`, `y.py` |
| `X=1 cat a/b.md` | `a/b.md` |
| `cat $F`, `python3 -c "open(...)"` | nothing: variables, globs and code that opens files are not seen |

A folder search (`grep -r foo src/`) is allowed unless the folder contains `.aidlc/holdout/` and the command does not
exclude it (`--exclude-dir=holdout`). For untrusted unattended runs, the sandbox profile is the real boundary.

## Measuring it

```bash
./aidlc outcomes
```

```text
Where agents drifted:
  scope veto (changed outside touches)       1
  evaluation blocks (any rule)               1
  sandbox: write outside allowed paths       0
  context expansions                         0
  reads outside the boundary (guard)         0
  hold-out reads refused (guard)             0
  verification failures                      0
  handoffs to another agent                  0
  pipeline halts                             1
  weakened-test findings (this branch)       0
```

High expansion counts usually mean `touches` or the context package are too narrow; high guard refusals usually
mean the agent is exploring instead of following the card.

## Limits

- Without an embedding model, synonyms are missed ("charge" vs "payment").
- Imports are resolved by convention, not by a compiler (no tsconfig paths beyond `@/`, no Go vendoring, no Rust
  re-exports).
- Symbol references are name-based; names defined in more than three files are ignored.
- The guard sees tool calls and common shell reads, not every file a program opens.

Reference: process documents [03](../aidlc-kit/.aidlc/process/03-context-engineering.md),
[25](../aidlc-kit/.aidlc/process/25-task-context-packages.md), [42 §5](../aidlc-kit/.aidlc/process/42-harness-v4.md)
and [43](../aidlc-kit/.aidlc/process/43-first-users.md).

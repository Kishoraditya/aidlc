# FAQ

**Is this AWS AI-DLC?** No. aidlc is independent and not affiliated with AWS. It started from the
[AWS AI-DLC methodology](https://github.com/awslabs/aidlc-workflows) (MIT-0) and is credited for it. aidlc adds a
harness: code-enforced plan depth, an evaluator, task boundaries, hold-out tests, evidence-bound human approvals, a
hash-chained ledger, batching and an MCP server. Both ship a command called `aidlc`; don't install both in one
repository. See [COMPARISON.md](../COMPARISON.md).

**Do I need an API key?** No, for everything except `fast plan` (planner), the reviewer model panel, the built-in
`micro` builder and embeddings. Your coding agent uses its own account.

**Which agents work?** Any agent that speaks MCP, plus adapters for Claude Code, Codex, Gemini CLI, Aider, OpenCode,
Goose, Cursor agent, Amp, OpenHands and mini-SWE-agent. Six adapters' flags were checked on 19 Dec 2026; no live
build through an adapter has been run yet.

**Does it send data anywhere?** No. It runs offline. Model calls go only to the providers you configure. `feedback`
and `issue-report` write local files that you read and post yourself.

**Does it slow me down?** Gate 1 costs minutes per task; the evaluator and batches save review time. For a single
trivial change it is overhead; use XS risk or skip it. Measure with `./aidlc outcomes`; we have no public benchmark yet.

**Why stdlib-only Python?** So it installs anywhere with nothing to resolve, and so the supply chain you have to trust
is the kit's own files (verified against `KIT_MANIFEST.json`).

**Can an agent approve its own work?** No: approve commands refuse agent sessions, there is no MCP approve tool, the
guard blocks edits to approval records, and the ledger makes tampering visible.

**What if the agent edits a file outside its task?** The evaluator vetoes it before you see it, and the sandbox blocks
it in headless runs.

**Can I use it with a monorepo?** Yes: install in the sub-project folder. aidlc's root is the folder that holds
`.aidlc/` (or `AIDLC_ROOT`), not the git top level.

**Do I need Temporal or a server?** No. State is files in git plus a local journal. See
[design decision D2](design/DECISIONS.md).

**How do I remove it?** `./aidlc eject` (dry run), then `./aidlc eject --yes`. Tasks, ADRs and docs stay as plain files.

**What licence?** MIT.

**Who maintains it?** One maintainer today. Issues get a first reply within three days; see
[CONTRIBUTING.md](../CONTRIBUTING.md).

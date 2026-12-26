# Changelog

All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning: [SemVer](https://semver.org/). Each entry references its `TASK-####`.

## [Unreleased]

## [4.1.0] - 2026-12-23
First public release.

### Fixed (found by an outside pre-launch audit)
- `aidlc try` passes when started inside Claude Code, Cursor, Codex or Gemini CLI: the demo's own human step no
  longer inherits the agent harness's markers (a regression from the approval hardening below).
- `aidlc audit` fails when an approved task's code, criteria or evidence changed after approval, as `aidlc approval
  check` already did.
- `aidlc build-and-test next` exits non-zero (3) when a task halts or the evaluator blocks it, so CI does not pass it.
- The PII scan no longer reads aidlc's own run ids (`RUN-20261226-140501`) as card numbers; about 1 in 10 passed
  the card checksum and failed `aidlc audit`.
- Docs say plainly where the pre-tool guard runs (Claude Code and MCP) and that the plan gate, evaluator and Gate 2
  cover every adapter; a new environment-variable reference; the comparison's self-graded matrix is replaced by a
  plain positioning table.
- The kit's CODEOWNERS ships commented out instead of with `@OWNER` placeholders that GitHub would try to use.
- Stale lines: the roadmap's Windows status, the length of `aidlc try`, the kit version in AGENTS.md; the README and
  getting started now say the self-test needs pytest for the sample project's tests.

### Added
- `aidlc export TASK [--out DIR | --stdout]`: one task's card, contract, criteria, context package and the files it
  may change, to work on in another folder or tool, with RETURN.md on bringing the change back. Hold-out tests,
  secret files and the ledger stay out. Test F9.
- Install profiles: `install.sh --profile solo|team|regulated` (and `get.sh --profile`). Solo leaves out team-only
  files (about 40); regulated sets `approval.source: pr`. The profile is kept on reinstall and upgrade. Test F10.
- `aidlc inception start --file PRD.md` fills IDEA.md from an existing PRD's own sections; what it does not cover
  stays a question, and the PRD is kept as `inception/source-prd.md`. Test F11.
- Docs: adding aidlc to an existing repository (merging `.aidlc-new` files), and a design note on keeping task state
  out of product commits and a global install (proposal, not built). AGENTS.md §2 is now ten commands and a pointer.

### Security (approvals stay with you)
- Approvals, overrides, grants and budget extensions are refused when an agent harness's own marker is set
  (`CLAUDECODE`, `CLAUDE_CODE_ENTRYPOINT`, `GEMINI_CLI`, `CODEX_SANDBOX`, `AI_AGENT`, `CURSOR_AGENT`), not only
  when the agent sets `AIDLC_AGENT`. Teams add more with `approval.agent_env_markers`.
- The guard hook reads commands with quotes and backslash escapes taken out, so `./aidlc "approve"` is blocked
  like `./aidlc approve`, and it blocks unsetting or blanking those markers (`unset`, `env -u`, `env -i`, `X=`).
- `.aidlc/config.json` and `.aidlc.local/config.json` are harness-protected: agents cannot turn on auto-approval.
- Harness-protected paths are enforced in Claude Code sessions with no task active, not only when `AIDLC_AGENT` is set.
- New `approval.source: pr`: Gate 2 only from a CODEOWNER's GitHub review (`./aidlc approve TASK --from-pr`).
- Tests B19 to B21. SECURITY.md explains what local approvals can and cannot guarantee.

### Fixed (found while recording the demo)
- A scope veto's advice in the pipeline output is no longer cut mid-sentence ("…or move the edit to its");
  long findings are shortened at a word, with an ellipsis.
- A headless build whose agent fails before doing anything (for example a CLI that is not signed in) shows the
  agent's last output in the halt message and the task log, not only "agent failed 3× (unknown)"; the harness points
  to the task log instead of a `feedback.md` it never wrote.

### Fixed (Windows, found by the first full Windows CI run: 16 of 214 self-tests failed)
- Paths printed and recorded by the CLI are POSIX on every OS (research records, fixture registry, capability checks,
  sandbox tamper detection), so records match across machines and harness tampering is detected on Windows.
- Agent and shell commands with Windows drive paths run in Git Bash with forward slashes (`aidlc_lib.posix_paths`).
- The weak sandbox keeps the few environment variables Windows programs need to start (SYSTEMROOT, PATHEXT, TEMP, …).
- Agent CLIs and `gh` are run by their full path, so npm-style `.cmd` shims work; `harness flags --json` prints only JSON.
- Skill folders copied instead of linked (Git Bash `ln -s`) count as kit files while they match the kit's skills.
- `doctor`/support scrubbing covers macOS `/private` paths written with either slash.
- Self-tests: Windows-runnable fake CLIs, directory symlinks, and the exec bit checked in git's index on Windows.

### 4.1.0 pre-release notes
First users. Everything a newcomer meets in the first ten minutes, plus the gaps the 100-tool comparison found.
Feature tracker section 53. Licence: MIT (`.aidlc/LICENSE`).

### Added
- `./aidlc try`: a guided run of one governed change on a bundled sample repository, with no model, key or network
  (install, Gate 1 refusing a template, plan, scope veto, re-verification, an agent refused at approval, human
  approval, task card and outcomes). `--pause` for demos, `--json` for CI.
- Hold-out acceptance tests (`./aidlc holdout add|list|run`): human-written criteria and test files under
  `.aidlc/holdout/` that builders cannot read (boundary, guard, MCP, retrieval, card); the evaluator runs them before
  every human review and reports a failure by id and EARS only.
- The read boundary covers shell reads: the guard parses `cat`, `head`, `tail`, `grep`, `rg`, `sed`, `awk`, `wc`,
  `< file` and similar, and refuses folder searches that would read hold-out tests.
- `./aidlc fast bisect [--gate G] [--drop]`: find the task, or the interaction between tasks, that breaks a batch's
  shared gate by replaying task commits in throwaway worktrees; `--drop` reverts it (no history rewrite) and requeues it.
- `./aidlc feedback` (anonymous local outcomes summary) and `./aidlc issue-report` (bug bundle with secrets, e-mails,
  user names and the repo path removed). Nothing is sent anywhere.
- `./aidlc commands [--for lead|builder|reviewer|ci|maintainer]`: the lite view, five commands per role.
- `./aidlc harness flags`: checks each installed agent CLI's `--help` for every flag the adapter uses.
- Repository root (not installed into projects): `get.sh` and `get.ps1` one-line installers, CI workflows (Linux on
  pull requests; Linux/macOS/Windows × Python 3.9/3.13 on main and on demand), a weekly agent-flag check, and a
  tag-driven draft release with checksums and a file list.
### Fixed
- B13 A task the evaluator sent back was never verified again in the resumed run (verify stayed "done"), so it could
  not pass without starting a new run. New execute work now invalidates every later step.
- B14 The drift report always showed 0 for scope vetoes, sandbox write blocks, verification failures, hand-offs and
  halts: it read fields that events keep under `attrs`. Evaluation events now carry the blocking rules.
- B15 A fresh install reported 3 "weakened test" blockers: the kit's own tests counted as the project's work. Kit files
  installed unchanged are skipped; an edited kit file counts again.
- B16 Found by the first CI run on GitHub's runners, where Docker works. In auto mode aidlc picked Docker for every
  agent run, inside python:3.12-slim, which has no git and no agent CLI, so every headless build failed. The workdir
  mount also let the container read `.aidlc.local/identity.key`. Auto mode now picks a container backend only when
  `sandbox.image` is set, and Docker, Podman and bubblewrap mask the signing key, ledger key and data salt, as the
  namespace backend already did.
- B17 Found by the first OS × Python matrix run after the merge (19–20 Dec 2026):
  - Windows: the installer and CLI crashed printing ✅ on cp1252 consoles; they now use UTF-8 and never crash on a
    character the console cannot show. The Docker command used `os.getuid`, which Windows lacks.
  - macOS: the issue report left the repo path in when macOS spelled it `/var/...` instead of `/private/var/...`.
  - Every sandbox backend now gives tools a private HOME (resource limits, `unshare` and macOS `sandbox-exec` ran
    them with no HOME at all under S1/S2).
  - Python 3.9/3.10: `aidlc garden` and stale-ADR checks crashed on git's `...Z` timestamps, and `aidlc restore`
    needed tarfile's data filter, which macOS's arm64 Python 3.9.13 lacks (members are now checked by hand there).
- The release workflow had a YAML error, so GitHub reported it as failed on every push; it now runs only on tags.
- Codex adapter: `codex exec --full-auto` was removed in codex-cli 0.179; the adapter now uses `--sandbox workspace-write`.
- The installer printed "AI-DLC v3 installed"; it now prints the kit version and points to `./aidlc try`.
### Checked here (19 Dec 2026, Linux, Python 3.13)
- Adapter flags against `--help` of Claude Code 2.1.353, codex-cli 0.179.0, Gemini CLI 0.74.1, OpenCode 1.19.6,
  Amp 0.0.1797681644 and mini-swe-agent 3.1.0 (help text only, no model call).
### Not verified here
- Live provider calls and live builds through any agent adapter (they need your account and key); Aider, Goose,
  Cursor agent and OpenHands flags; `get.ps1` and the root workflows (no PowerShell or Actions run here); Windows
  and macOS runs of the v4 and v4.1 modules.

## [4.0.0] - merged 2026-12-19 (never tagged)
The harness release. Deterministic code runs the loop; models are called only for plan text, implementation and
diff judgement. Design and reasons: `.aidlc/process/42-harness-v4.md`; what was taken from each of the 60 compared
approaches: `docs/design/ADOPTION.md` in the aidlc repository (extended to 100+ in `COMPARISON.md`). Feature
tracker section 52.

### Fixed (found while testing against the first pilot)
- B1 `ROOT` was the git top level, so a kit installed in a sub-folder (or this repository) resolved the wrong tree and
  `self-test` could not even find its tests. ROOT is now `AIDLC_ROOT` or the folder that holds `.aidlc`.
- B2–B4 Definition of Ready scored a template as 100%: it now checks that the goal and scope are written, required
  sections, criteria count, the failure path, EARS and touches; risk XS counts; unresolved `blocked_by` blocks.
- B5 `git show rev:path` and `diff --name-only` were relative to the git root, not the kit root (wrong or empty
  results in sub-folder installs): `rev:./path` and `--relative` everywhere.
- B6 The kit manifest and source verification broke on CRLF checkouts and Windows paths; caches (`__pycache__`,
  `.ruff_cache`, …) no longer count as modified kit files.
- B7 `upgrade` ran the old CLI against new files, so it needed to run twice: it now hands over to the new kit's CLI.
- B8 `garden` reported links with spaces, `<…>` destinations and code spans as broken (100 findings in the pilot → 20).
- B9 Headless fast-lane workers inherited the parent's ROOT and failed with `boundary_violation`.
- B10 Context packages filled the playbook with process plumbing unrelated to the task: process items now sit in
  "How to work here" (max 2) and product items need a keyword overlap.
- B11 The experiment's treatment arm wrote a template plan and could not pass Gate 1.
- B12 Non-ASCII paths came back quoted from git (`core.quotepath`) and broke matching.
### Added
- Fast add-on: `fast on|off` (human), `fast plan "<request>" [--from spec]` (planner model, ≤2 lint rounds, policy
  Gate 1 for small clean plans), `fast go` (wave after wave). Batches take risk up to M (balanced) or L (fast);
  R never batches; a review budget (`fast.max_mandates`) sizes each batch.
- Plan depth at Gate 1: `plan lint`; templates never pass; required sections by risk; targeted verify commands;
  derived dependencies from overlapping touches; contracts carry Steps and Dependencies; inception stories carry
  Scope/Approach/Steps/Risks into contracts.
- Evaluation before the human: `evaluate TASK` (scope veto, criteria fresh and passing, weakened tests, size budget,
  plan depth, optional reviewer model panel with lenses). Runs in every approval step; blocks by default.
- Context v2: `retrieval build|query|task|boundary|check|expand` (BM25 + code graph + optional embeddings, fused);
  a task boundary (write/read sets) enforced by the guard on reads, by MCP reads and by the evaluator.
- `card TASK`: the one page a builder needs.
- `mcp serve|tools|config`: aidlc as an MCP control layer (no approve tool).
- `models list|check|test`: providers Anthropic, OpenAI, Azure, Gemini, Bedrock, Cohere and 15+ OpenAI-compatible
  ones (OpenRouter, DeepSeek, Mistral, Groq, xAI, Together, Fireworks, Ollama, vLLM, LiteLLM, …); roles via config/env.
- `spec import|detect|schema`: Spec Kit, Kiro, OpenSpec, BMAD, Taskmaster, GSD and plan JSON into detailed contracts.
- `harness run|agents|setup|decisions`: the fix loop (≤2 rounds with findings fed back), adapters for 10 coding
  agents, and `micro`, a stdlib port of mini-SWE-agent's loop.
- `outcomes`: lead time, review wait, fix rounds, evaluation results, model cost, state-commit share and a drift table.
### Not verified here
- Live provider calls (all wire formats tested against a local mock only), agent adapter flags (CLIs not installed),
  Windows/macOS runs of the new modules.

## [3.5.0] - 2026-12-11
From the first product built with the kit (the first pilot product's field feedback). The governance core
stays; the repetition around it goes, and the kit works on Windows. IDs below are the pilot's.

### Added: going faster (tracker 51.1–51.5)
- `./aidlc waves`: the plan as waves of tasks with no dependency and no file overlap, with the serial vs parallel estimate.
- `./aidlc fast`: a wave of small tasks as ONE batch: one branch, repository gates once for the batch (acceptance per
  task), one state commit, one PR (`pr body|open BATCH-…`), one approval (`approve BATCH-…`). `--run --parallel N`
  builds each task headless in its own worktree at the same time. `fast drop|abort|status`. Skill `aidlc-fast`.
- `./aidlc autonomy`: the policy per risk class, presets careful / balanced (default, same levels as before) / fast,
  `set` and `task` overrides, `explain` (lowest of contract, risk class, blast radius, repo cap). Human-only, in the ledger.
### Fixed: Windows and mixed teams (P1–P5, KC-1..5, KC-10)
- The right bash on Windows (never the WSL stub); every verify/gate/agent command runs through bash, not cmd.exe.
- UTF-8 everywhere (re-exec in UTF-8 mode; text I/O shim) and LF on write; hashes (policy, stage, lock) ignore CRLF
  and use POSIX paths, so a Windows approval is valid on Linux; old Windows locks still read.
- `.gitattributes`: `* text=auto eol=lf`; `aidlc git-setup` (run by init/doctor --fix) records exec bits in git.
- Task and ADR scaffolding in Python: titles with `/`, `&`, `|` work; no half-made folder on failure (A2).
### Fixed: the kit failing its own gates (G1–G6, KC-6..8)
- `aidlc.yml` parsed wrong (two `run:` keys in one step, none in another), so its PR gate never ran: fixed.
  Every action pinned to a commit SHA; no `${{ }}` inside `run:` (actionlint + shellcheck clean); self-test, bench and
  sandbox probes on demand; dependency review only on public repos (G5).
- Test fixtures build fake tokens at runtime (G3). The ledger records `human:<name>`, not an email; the PII scan skips
  the signer field by schema and unmodified kit files (G4). governance.py split under the 800-line rule (G6).
- Release test: a fresh install + init passes ledger, kit, extensions, secrets, PII, audit, architecture, lint, policy,
  instructions, data, test-quality and approval checks. Kit-installed files count as the kit's until edited.
- Self-test now runs inside an installed repo (the pilot saw 8 failures + 2 errors): the installer records where each
  file went and keeps its own sources in `.aidlc/kit/`.
### Fixed: state, merges and approvals (S1–S4, KC-9, H4, A6, A10, A11)
- One state commit per task (`state.commit: gate`; `step` = old behaviour) and one per batch (S1).
- Ledger: `merge=aidlc-ledger` driver re-chains instead of forking; `./aidlc ledger rebase` repairs a forked one (S2).
- An approval survives merging main when the task's own changes are identical (S3); diffs and bindings use
  `origin/<base>` unless the local base is ahead (S4).
- `approve plan all` with nothing to approve, or on a copy behind origin, is refused with a `git pull` hint and records
  nothing (H4, A10); `approve … --commit` commits the record, on a new branch when on main (A6, A11).
### Fixed: pipeline (A1, A3, A4, A8, A9, C1–C5, R1, R3)
- A run whose task already finished is never resumed (A1). Gates can set `cwd` (A3); pytest exit 5 passes with a note
  (C3); a gate failing for lack of network is `unavailable`, not a code defect (A4).
- `sync`: integrated + approved → done, violations recorded once (A8). `adr new|accept|reject|link`: human-only ADR
  decisions in the ledger; `adr link` satisfies the audit without rewriting history (A5, A9).
- CI: plan/state-only PRs need no TASK id; batch PRs; Dependabot skipped; scoped skips `[aidlc-skip:<check>]` with a
  required justification (C1, R3). Placeholders matched against the template's real slots (C2). `pr body` writes the
  sections CI expects (C5). Agent pre-push guard: no push to main from an agent session, even without branch protection (R1).
### Added: for humans (H1–H3, H5–H7) and the "missing" list
- `./aidlc report`: STATUS.md + status.html (MVP scope with progress, plan, blockers and 🔴 questions, approvals,
  batches, waves, health, autonomy); `backlog.md` generated (H1, H2). Board: Draft column, counts match `status` (H3).
- The approval request shows the `--explain` template when one is needed (H5). Model and role default from local
  config; only AIDLC_AGENT stays explicit (H6). `status` lists the actions that raise readiness (H7). Windows shell: Git Bash (H8).
- `./aidlc kit patch add|list|export` (missing #4). `reuses:` in contracts, licences checked at plan --validate (#5).
  Legal and policy checklist in inception design with IN/EU/US packs (#6).
- Sandbox: an existing git hook an agent edits is restored byte for byte (found while testing the pre-push guard).
### Changed
- `upgrade` reaches every kit file (workflows, pointers, adapters), not only `.aidlc/`: a file that matches any
  release (the kit now carries `.aidlc/kit/history.json`, seeded with 3.3 and 3.4) or this install's record is
  updated; one the project edited gets `*.aidlc-new`. `autonomy:` in new contracts is empty (= from the risk class).
- `aidlc.cmd` and `aidlc.ps1` ship with CRLF, as `.gitattributes` declares, so a kit kept in git still matches its
  manifest after checkout.
- Removed a stray `.aidlc/intelligence/ci.json` that shipped in 3.3 and 3.4 (a dev artefact; it is generated per repo).
### Upgrading from 3.4 or older
- Run `./aidlc upgrade --from <kit>` **twice**. The first pass runs your installed (old) upgrader, which only knows
  `.aidlc/`; the second runs the v3.5 one and updates workflows, `.gitattributes`, the ledger merge driver and the
  pre-push guard. `./aidlc` (no arguments) reminds you if the second pass is missing.
### Not done, said plainly
- No Windows or macOS CI run was possible here: the Windows fixes are tested on Linux by simulation (forced shim, fake
  System32/Git paths, CRLF files). Run the `aidlc-platforms` workflow to get real evidence.
- State still lives in git (S1 reduced, not removed); moving it to notes or a state branch is a bigger change.

## [3.4.0] - 2026-11-28
### Added: inception, from idea to approved plan (tracker section 49)
- `./aidlc inception`: eleven ordered stages (intake → constraints → clickdummy → problem → market → journeys → prd →
  tech-research → design → delivery → gate). Each is checked before the next starts; constraints, PRD, design and
  Gate 1 need a human (refused in agent sessions). Files live in the project (`IDEA.md`, `inception/`), never in the kit.
- HTML clickdummy right after intake: `screens.md` becomes one offline page with navigation, fake data and a feedback
  form per screen. Feedback from users, owners and investors is downloaded, imported (validated, redacted,
  de-duplicated), summarised, and every item must be referenced in problem, journeys or PRD.
- Checks that refuse, not just forms: unsourced market claims, decision claims with one source, journey steps without a
  feature, features off every journey, copyleft or unmaintained dependencies, designs over budget or using a forbidden
  vendor or cloud, compliance without a control, delivery plans past the deadline or beyond team capacity.
- Staleness: changing an earlier stage turns every later stage stale until it is redone or a human confirms it;
  `run --from <stage>` reopens on purpose. Templates for saas, consumer and internal products with their own required sections.
- `inception tasks` turns stories into draft task contracts; `inception gate` runs `plan --validate`, records readiness
  and approves Gate 1. Skill `aidlc-inception`, process doc 40.
### Added: team dashboards (tracker section 50)
- `./aidlc board`: Kanban (ready, in progress, verifying, awaiting approval, blocked, done) with owner, blocker reason and
  since when, every step, PR with CI/review, evidence; filters; terminal, JSON and offline HTML.
- `./aidlc health`: nine areas red/amber/green with the one next action; `--strict` for scheduled CI. Both pages are
  built by `./aidlc visualize` and linked from the control centre. `./aidlc` (no arguments) points to them and to inception.
### Tests
- 15 new tests (`tests/test_inception.py`); 112 self-tests pass on Python 3.9 and 3.13; bench 19/19. The three HTML pages
  were also run in a headless DOM (navigation, saving and downloading feedback, filters, escaping).
### Fixed during the work
- The kit's own architecture gate refused the first `inception.py` (1,055 lines > 800); split into four modules.

## [3.3.0] - 2026-11-22
### Changed (finalize: prove what exists before adding more)
- 140 features that were "Built (untested)" in 3.2 now have tests that drive the real CLI (`tests/test_coverage.py`, 26 tests); writing them and the v3.3 tests found and fixed 10 bugs (below).
- Tracker gains six dimensions per feature (implementation, testing, enforcement, portability, evidence, maturity), computed from evidence.
- Onboarding measured on six real GitHub repositories (click, requests, fastapi, cobra, express, ripgrep): score 0.85 → 1.0 after the fixes below.
### Added: integrity (P0)
- State integrity: atomic writes, per-task locks, hash-chained journals, roll-forward of interrupted transitions, tamper flagged for a human, leases with heartbeats/expiry, schema versioning + migrations.
- Identity at execution time (registry ids/aliases, role, ownership, autonomy ceiling, signed session tokens); harness-protected paths (symlink/TOCTOU-safe).
- Approvals bound to diff/acceptance/evidence/policy with expiry, checked at merge; tamper-evident ledger with optional SSH signatures; evidence bundles.
- Sandbox `ns` backend (read-only host, private /tmp/HOME, pid namespace, harness + git hooks read-only, secrets masked) and `aidlc sandbox adversarial` (10 escape probes per backend, honest per-backend outcomes). Tamper detection on every backend.
- Supply chain: KIT_MANIFEST verified by the installer, downgrade refusal, extension injection scan + human hash pins.
- Secret leakage: AIDLC_* passthrough is an allowlist, redaction by value, leak scanner over every harness output.
### Added: test quality, enforcement, human leverage, platforms (P1/P2)
- Test-integrity gate, AST mutation testing, dependency hallucination/typosquat checks, conventions lint, pre-commit bootstrap, policy tests.
- Approvals from CODEOWNER PR reviews, notifications (Slack/Teams/webhook/email), PR size cap + split plan, review load, comprehension check, Definition of Ready, team-lead queue + skill, trust promotion, agent drift, API resilience layer.
- Cloud agents: devcontainer, Copilot setup steps, ephemeral-runner agent workflow, `aidlc cloud check`. Python 3.9+ verified (full suite on 3.9 and 3.13). Windows launchers and a platform CI matrix (unrun). macOS seatbelt backend (untested).
- Lifecycle: upgrade dry-run/snapshot/auto-rollback, eject, doctor --repair, compatibility matrix, durable loop unit.
- Scale: Python AST symbol index + call-graph impact (incremental), monorepo workspaces, cross-repo impact, adapters for Android/iOS/notebooks/DVC/Unity/docs-only/IaC-only.
- Measurement: OTLP trace export, SWE-bench-style runner + A/B with/without the kit (Wilson CI, exact McNemar), real-repo corpus runner.
### Fixed
- `blocker --log` crashed when given error text instead of a file.
- Context packages crashed with an enterprise repo linked from outside the repository.
- `deploy plan` and `readiness` crashed when `deploy.environments` was a list.
- Every `AIDLC_*` variable (incl. signing-key paths) was passed into sandboxes; now an allowlist.
- `docs-only` adapter matched code repositories that have docs; unit gate unnamed for single non-Python/Node ecosystems.
- Obfuscated execution (`base64 -d | sh`, `eval "$x"`, `sh -c "$x"`) was allowed by the guard.
- Headless agents whose config id was not a registered identity were silently denied every tool call; now refused up front with the fix (`registry_id`).
- `install.sh` copied the kit's own local layer (`.aidlc.local`) into target repos.
- The kit's own FEATURES.md and CHANGELOG.md were installed at the project root (and the project's own FEATURES.md was then hidden from scans). They now go to `.aidlc/kit/`; the project gets an empty CHANGELOG.
- Research questions, tech-debt titles, playbook lessons and blocker titles were written without redaction (found by the secret-canary test).

## [3.2.0] - 2026-11-22
### Added (gap review: execution infrastructure first)
- Environment lifecycle `aidlc env diagnose|bootstrap|start|health|reset|teardown|verify` with per-task isolation and a reproducibility check.
- Execution sandbox profiles S0–S4, separate from autonomy L0–L4 (Docker/Podman, bubblewrap, unshare, rlimit); `aidlc sandbox test` proves enforcement.
- Capability-based tool authorization per task, checked by the guard hook at execution time; expiring human grants, revocation, tool-call audit.
- Repository intelligence (`.aidlc/intelligence/repository.json`), kept current; fed into context packages.
- Execution contracts, cancellation propagation, recovery from zombies, abandoned claims, stale locks and corrupt state.
- Multidimensional budgets (11 dimensions) with warn, stop, escalate and human extension.
- CI interface, engineering integrations (GitHub, GitLab, Jira, Linear), impact intelligence, test-data management, deployment readiness, production feedback.
- Instruction resolution, contract intelligence, drift engine, ecosystem adapters, harness bench (19 scenarios), harness metrics, feature verification, calibration.
- Nine-pillar AI-readiness with critical blockers; 15-step `init`; no-arg command shows readiness, blockers and the next action.
### Fixed
- Gate detection, readiness and analysis counted the kit's own files as the project's.
- Corrupt state lines no longer crash history reads; build artifacts no longer invalidate verification; better failure classification.

## [3.1.0]
### Added
- Research-driven: `aidlc readiness` (+CI ratchet), `aidlc garden`, `aidlc retro`, `aidlc learn` playbook, `aidlc llms-txt`, no-arg guide, `aidlc next`, session-level model routing, cache-friendly context ordering + recap, fitness remediation hints + file-size rule, skills product-review/investigate/retro, process/30 research synthesis, FEATURES.md tracker

### Added
- AI-DLC kit v3: `aidlc` CLI with the 15-step `build-and-test next` pipeline, verified-vs-implemented state machine, context packages
  (budgets, relevance, provenance, staleness), 3-layer storage policy, enterprise onboarding (17 areas), research/blocker methodology,
  architecture fitness/drift/impact, testing matrix, audit, release provenance, control-centre dashboard, constitution, framework self-tests
- Previously v2 (`AGENTS.md`, `.aidlc/` process 01–21, Agent Skills, task graph, acceptance gating,
  mailbox + handoff capsules, events/OTel mapping, enforced guardrails + kill switch, metrics, PR/issue templates, CI gates) [TASK-0000]

### Changed
### Deprecated
### Removed
### Fixed
### Security

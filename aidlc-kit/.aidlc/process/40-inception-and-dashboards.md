# 40. Inception: from idea to approved plan, plus the board and health views (v3.4)

`./aidlc plan "<request>"` is for one change in an existing product. For a new product or a large new area, run
**inception** first. It takes an idea to an approved plan in checked steps, so the team agrees on direction,
constraints and design before any code is written.

```
./aidlc inception start --type saas      # or consumer | internal; writes IDEA.md
./aidlc inception                        # where am I, what is missing, creates the next file from its template
```

| # | Stage | File (in your project) | Complete when | Human gate |
|---|---|---|---|---|
| 1 | intake | `IDEA.md` | problem, users, why now, scope, success metric, beliefs, product type filled; gaps → `inception/questions.md` | |
| 2 | constraints | `inception/constraints.md` | team size, budget, future deadline, clouds/vendors, compliance, agents; enterprise onboarding answered | yes |
| 3 | clickdummy | `inception/clickdummy/screens.md` → `index.html`, `inception/feedback.jsonl` | ≥2 screens, every link resolves, page rebuilt, feedback from users, owners and investors | |
| 4 | problem | `inception/problem.md` | five whys, root need, assumptions with a test, kill criteria, feedback acted on | |
| 5 | market | `inception/market.md` | every claim cites a URL; `(decision)` claims cite two different sites | |
| 6 | journeys | `inception/journeys.md` | personas, jobs, pain points; every future step names a feature `F-n` | |
| 7 | prd | `inception/prd.md` | MoSCoW table, ≥1 Must, journey features defined, every Must/Should on a journey, all feedback addressed | yes |
| 8 | tech-research | `inception/tech-research.md` | reuse / fork / build per need; known licence, active in the last 12 months, copyleft approved | |
| 9 | design | `inception/design/` | C4, data model, APIs, threat model, cost, ADRs; within budget, vendors, clouds, compliance | yes |
| 10 | delivery | `inception/delivery.md` | stories sized 1–3 with criteria; Must features covered; milestones before the deadline; fits team capacity | |
| 11 | gate | (task contracts) | `inception tasks` made the tasks, `plan --validate` passes | yes (Gate 1) |

**Clickdummy first.** Right after intake, describe the screens in `screens.md` and run `./aidlc inception clickdummy`.
You get one HTML file (no server, no internet) with working navigation, fake data and a feedback form on every
screen. Send it to users, owners and investors. Each person clicks through, answers "is this the right direction?",
rates it, says what they expected, and presses **Download feedback**. Import the files:

```
./aidlc inception feedback import --file feedback-ab12.json   # validated, secrets redacted, duplicates skipped
./aidlc inception feedback add --screen Home --role investor --direction no --text "How does this make money?"
./aidlc inception feedback summary                            # inception/feedback-summary.md
```

Every feedback id (`FB-001` …) must be referenced in `problem.md`, `journeys.md` or `prd.md`, so nothing anyone said
is silently dropped.

**Refusals.** Stages are not just forms: a design that costs more than the budget, uses a forbidden vendor or a cloud
you did not allow, or leaves a compliance item without a control is refused. So is a delivery plan that needs more
mandates than the team can do before the deadline, or a milestone after it.

**Staleness.** Each finished stage records a hash of its own files and of every stage before it. Change an earlier
stage (say the feedback changes the problem) and every later stage turns **stale**. Update it, or if it really needs
no change, `./aidlc inception confirm <stage> --by human:<name>`. Gated stages must be approved again. `./aidlc
inception run --from <stage>` reopens a stage and everything after it on purpose.

**Product types.** `saas`, `consumer` and `internal` use the same stages; each adds required sections (pricing tiers
and tenancy for SaaS; acquisition, platforms and first-run for consumer; stakeholders, existing systems and change
management for internal tools). Templates: `.aidlc/templates/inception/<type>/`.

**Hand-off.** `./aidlc inception tasks` turns each story into a draft task contract (feature, milestone, touches,
happy and failure criteria). `./aidlc inception gate --by human:<name>` checks everything, runs `plan --validate`,
records readiness and approves Gate 1; then `./aidlc build-and-test next`.

Agents can draft every stage (skill `aidlc-inception`) but cannot approve a gate: approvals are refused inside an
agent session.

## Kanban board: `./aidlc board`

Columns: ready · in progress · verifying · awaiting approval · blocked · done. Each card shows the owner (agent or
human), epic, risk, how long it has been in its state, why it is blocked and since when, every step with its time and
actor, the PR with its CI and review state (from `./aidlc pr status`), and the evidence (verification fresh or stale,
acceptance criteria passing, stored evidence). Filters: `--owner`, `--epic`, `--risk`; the HTML adds an age filter.
Output: terminal, `--json`, and `.aidlc.local/visuals/board.html`.

## Project health: `./aidlc health`

Nine areas, each red / amber / green (grey = no data yet) with the one next action: readiness, plan and milestones,
blocked and ageing work, approval queue, completion quality (verified vs false completion), CI, budget and cost burn
(`budgets.monthly_usd`), risks and incidents, sandbox and security. `--strict` exits 1 if any area is red, for a
scheduled CI job. Thresholds: `health` in `.aidlc/config.json` (`ageing_days`, `blocked_red_days`,
`approval_red_days`, `false_completion_red`, `false_completion_amber`). `./aidlc visualize` builds both pages next to
the control centre and links them.

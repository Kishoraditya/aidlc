# 37. Human leverage: approvals, notifications, review load, readiness, trust (v3.3)

Human attention is the bottleneck. Route decisions to the right person, keep each decision small, and make trust a
function of evidence.

- **Async approvals**: a CODEOWNER approves the PR on the current head commit → `aidlc approve TASK --from-pr` records a bound
  Gate-2 approval. Stale reviews, bot reviews and the author's own approval never count.
- **Notifications** (`config.notifications`): Slack, Teams, generic webhooks or SMTP on `awaiting_approval`, `blocked`,
  `failed`, `violation`. Redacted; a failed notification never breaks a run. `aidlc notify test`.
- **Size and load**: `aidlc size` (cap `pr.max_lines`, split plan by module), `aidlc reviewers` (least-loaded owner).
- **Comprehension**: approving L/R risk or oversized changes needs `--explain` in the approver's words (≥25 words, naming a
  changed file or symbol).
- **Definition of Ready** (`aidlc dor TASK`, threshold `dor.min_score`): Gate 1 refuses tasks without a goal, EARS criteria,
  a failure path, runnable checks, touches, a risk class, a sane size and resolved dependencies.
- **Team lead** (`aidlc lead`, skill `aidlc-team-lead`): one queue of what needs a human, ordered by how much work it unblocks.
- **Trust** (`aidlc trust`): first-pass verification, rejection rate, violations and denials per agent → promote/demote
  recommendations, never above the registry ceiling; a human applies, it is ledgered. `aidlc agents drift` flags agents whose
  behaviour is getting worse.
- **Resilience**: every outbound call retries with backoff and `Retry-After`, opens a circuit after repeated failures,
  never retries an expired credential, and treats truncated responses as failures.

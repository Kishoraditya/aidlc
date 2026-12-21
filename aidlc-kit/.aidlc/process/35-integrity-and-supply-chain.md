# 35. Integrity: state, identity, approvals, sandbox and supply chain (v3.3)

The harness is only as trustworthy as its weakest record. v3.3 makes every record either atomic, chained or signed,
and checks identity and boundaries at the moment of action, not at the moment of planning.

## State
| Risk | Defence | Check |
|---|---|---|
| Crash mid-write | temp file → fsync → rename (`atomic_write`) | test_53 |
| Two agents claim one task | `O_EXCL` lease + per-task lock; exactly one winner | `aidlc lease show T`, test_40 |
| Lost or edited history | `state.jsonl` hash chain (`seq`, `chk`) | `aidlc recover` |
| Crash between journal and contract | roll forward from the journal | `aidlc recover --yes` |
| History rewritten | flagged **AMBIGUOUS**, never auto-fixed (exit 2) | human reviews, `aidlc ledger verify` |
| Old state after upgrade | ordered migrations, originals kept | `aidlc migrate`, `aidlc compat` |

## Identity and authority
- `AIDLC_AGENT` must resolve to an entry (id or alias) in `agents/registry.yaml`; the role must be listed there; the task
  must be unowned or owned by that agent; the task autonomy must not exceed the agent's ceiling (and `policy/trust.json`).
- Headless runs carry a signed, task-scoped, expiring session token (`AIDLC_SESSION_TOKEN`). Agents cannot mint one.
  Turn on `identity.require_token` to require it for every agent session.
- Harness-protected paths (policy, CLI, scripts, registry, ledger, approvals, CI, CODEOWNERS, `.claude/settings.json`)
  are denied to agents through file tools and shell writes, after resolving symlinks.

## Approvals and evidence
- `aidlc approve` binds the approval to the code diff from the merge-base, `acceptance.json`, `verification.json` and the
  policy hash, with a TTL (`approval.ttl_hours`, default 72). `aidlc sync` re-checks the binding against the merged branch;
  a mismatch is recorded as a violation, the task is not marked done.
- `ledger.jsonl` chains approvals, verifications, overrides, trust changes and upgrades. Set `integrity.signing_key`
  (an SSH key path) or `AIDLC_SIGNING_KEY` to sign entries with `ssh-keygen -Y sign`; keep that key off agent machines.
- Tamper-evident ≠ tamper-proof: someone with write access can rewrite and re-chain history. Signatures, branch protection
  and CI running `aidlc ledger verify` make that visible.

## Sandbox: measure, don't claim
`aidlc sandbox adversarial` attacks every available backend with 10 probes and writes `.aidlc/state/sandbox-adversarial.json`:
write outside the workdir, symlink escape, setsid survivor, loopback network, credential env, parent environ, harness edit,
git-hook plant, shared /tmp, harness secret read. Outcomes are *prevented*, *detected* (run fails with rc 3) or **MISSED**.
The Linux `ns` backend (no root needed) is the default where it works. Weak backends are labelled, never hidden.

## Supply chain
- Packaging writes `KIT_MANIFEST.json` (sha256 of every file, optional signature). `install.sh` verifies it before copying
  anything and refuses downgrades (`AIDLC_ALLOW_DOWNGRADE=1` to override). `aidlc upgrade` does the same, snapshots first and
  rolls back automatically on failure.
- Third-party skills, plugins, instruction files and MCP configs: `aidlc extensions scan` (prompt-injection, exfiltration,
  pipe-to-shell, invisible unicode), `aidlc extensions pin --by human:<you>` (refuses files with findings), `extensions verify` in CI.

## Secrets in indirect channels
Redaction runs on every harness write by pattern **and by value** (any env var whose name looks secret). Sandboxes receive
an allowlist of `AIDLC_*` variables only. `aidlc scan leaks` sweeps logs, events, transcripts, evidence, partials, handoffs
and the artifact store; test_50 proves a shapeless canary never lands in any of them.

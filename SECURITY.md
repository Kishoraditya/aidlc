# Security policy

**Please do not report security problems in public issues.** Use GitHub's private vulnerability reporting on this
repository (Security → Report a vulnerability). You get an acknowledgement within 3 days and a fix plan within 14.

## What counts

aidlc's job is to keep agents inside rules, so these are security problems here even when nothing is "hacked":

- an agent session can approve a plan or a change, grant itself a capability, or change autonomy;
- a builder can write outside `touches`, or read outside its boundary, through a path the docs say is enforced;
- a builder can read hold-out tests through the guard, MCP, retrieval, the card or the context package;
- the ledger, approvals or evidence can be edited without `./aidlc audit` or `./aidlc ledger verify` noticing;
- the installer installs a modified kit without a verification failure;
- a secret appears in a file aidlc writes to git, in `feedback` or `issue-report` output, or in model-call logs;
- the MCP server exposes an approve action or reads outside the boundary.

Known limits that are **not** vulnerabilities (they are documented): the guard does not see files opened by
arbitrary code, variables or globs in shell commands; adapter flags can drift; the kit is a safety net, and
unattended runs need a real sandbox.

## Limits of local approvals

aidlc refuses approvals, overrides, grants and budget extensions inside agent sessions. It knows it is in one when
`AIDLC_AGENT` is set or when the agent harness's own marker is (for example `CLAUDECODE`, `GEMINI_CLI`,
`CODEX_SANDBOX`; add others with `approval.agent_env_markers`). The guard hook also blocks `aidlc approve` in quoted
or escaped forms and attempts to unset those markers, agents cannot edit `.aidlc/config.json` (where auto-approval
is set), and the MCP server has no approve tool.

This stops an agent that tries to approve its own work in the ordinary ways. It does not stop a program that runs as
your operating-system user and deliberately hides what it is: on one machine, nothing local can fully tell that
program from you. When you need a guarantee, set `"approval": {"source": "pr"}` in `.aidlc/config.json`. Gate 2 then
comes only from an approving review by a CODEOWNER on the pull request's current commit (`./aidlc approve TASK
--from-pr`); reviews by the PR author and by bots do not count, and GitHub itself does not let an author approve
their own pull request. Run agents in a sandbox or container (`./aidlc sandbox`) for L3 and L4 autonomy.

Reports of a way around these checks are welcome under the disclosure process below.

## Supported versions

| Version | Supported |
|---|---|
| 4.1.x (pre-release) | yes |
| 4.0.x | fixes go into 4.1 |
| 3.x and older | no |

## Disclosure

We fix, release, then publish an advisory crediting the reporter (unless you prefer not). Please give us 30 days
before disclosing publicly.

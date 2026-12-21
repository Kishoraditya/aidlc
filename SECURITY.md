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

## Supported versions

| Version | Supported |
|---|---|
| 4.1.x (pre-release) | yes |
| 4.0.x | fixes go into 4.1 |
| 3.x and older | no |

## Disclosure

We fix, release, then publish an advisory crediting the reporter (unless you prefer not). Please give us 30 days
before disclosing publicly.

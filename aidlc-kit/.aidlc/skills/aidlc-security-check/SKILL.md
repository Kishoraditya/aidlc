---
name: aidlc-security-check
description: Run the AI-DLC security role on a task or PR (scanners, threat model, Rule of Two, OWASP Agentic Top 10, MCP/dependency review). Use for R-class tasks, auth/payments/PII/infra changes, new dependencies or MCP servers, or when asked for a security review.
---

# Security check

1. Run scanners: `gitleaks detect`, SAST (Semgrep/CodeQL), dependency audit (`pip-audit` / `npm audit` / `osv-scanner`). Record the counts.
2. For R-class work: fill `.aidlc/templates/threat-model.md` (STRIDE + the agentic section).
3. **Rule of Two**: does any role or session combine untrusted input, sensitive data and external action? If yes, require a human approval point or split the session.
4. Map the change against the OWASP Agentic Top 10 table in `.aidlc/process/17-agent-security-and-guardrails.md`.
5. New MCP server or skill? It must be added to `.aidlc/policy/mcp-allowlist.yaml` (pinned version, scopes, owner) and reviewed like code.
6. Check that no secrets, tokens or PII appear in code, logs, fixtures, prompts or events.
7. Output findings to the task folder (`security.md`), graded with fixes. Never suppress a finding without an ADR that has an expiry date.

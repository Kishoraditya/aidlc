# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| latest `main` / most recent release | ✅ |
| older | ❌ |

## Reporting a vulnerability

**Do not open a public issue.** Instead:

1. Use **GitHub → Security → Report a vulnerability** (private advisory), or
2. Email **<security@your-org.example>** with steps to reproduce, impact and affected versions.

We aim to acknowledge reports within **3 business days** and to send a remediation plan within **10 business days**.
We will credit reporters who want credit, once a fix is released.

## Our practices

- Secret scanning, SAST, dependency and licence review on every PR (`.github/workflows/aidlc.yml`)
- Least-privilege tokens for AI agents. Agents get no production credentials.
- Threat model + expert review for auth, payments, personal data, infrastructure and migrations
- Rules: [`.aidlc/process/08-security-compliance.md`](.aidlc/process/08-security-compliance.md)

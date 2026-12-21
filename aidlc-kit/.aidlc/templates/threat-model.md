# Threat Model: <feature/system> (TASK/EPIC-000)

## 1. Scope and data-flow diagram
```mermaid
flowchart LR
  user -->|HTTPS| api --> db[(DB)]
  api --> llm[LLM provider]
```
Trust boundaries: …   Assets: …   Entry points: …

## 2. STRIDE
| Threat | Where | Risk (L/M/H) | Mitigation | Test |
|---|---|---|---|---|
| Spoofing | | | | |
| Tampering | | | | |
| Repudiation | | | | |
| Information disclosure | | | | |
| Denial of service | | | | |
| Elevation of privilege | | | | |

## 3. Agentic / LLM threats (if the feature uses AI or agents act on it)
| Check | Answer |
|---|---|
| Rule of Two: untrusted input + sensitive data + external action all present? | |
| Prompt injection paths (direct / indirect via docs, web, tools) | |
| Tools/MCP the model can call, and their permissions (least agency) | |
| Output handling (is model output ever executed, rendered as HTML or used in SQL?) | |
| Data sent to model providers (PII? retention? region?) | |
| Human approval points for irreversible actions | |

## 4. Residual risk and sign-off (expert): ___

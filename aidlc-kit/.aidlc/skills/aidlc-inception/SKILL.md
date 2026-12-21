---
name: aidlc-inception
description: Take a product idea to an approved plan with the AI-DLC inception stages (IDEA.md, constraints, HTML clickdummy and stakeholder feedback, problem, sourced market research, journeys, PRD, build-vs-reuse, design within constraints, delivery plan, Gate 1). Use when the user has a new product or a large new area, mentions IDEA.md, a clickdummy or prototype for feedback, or asks to research, design and plan before building.
---

# Inception: idea → approved plan

Process: `.aidlc/process/40-inception-and-dashboards.md`. You draft; humans approve.

1. Run `./aidlc inception`. It names the current stage, what is missing, and creates the stage's file from its template.
   Work on **that stage only**; never fill later stages ahead (they would go stale).
2. Fill the file from what the human told you, the enterprise context (`.aidlc/enterprise/`) and research. When
   something is unknown, write a question in `inception/questions.md` instead of inventing an answer.
3. Stage notes:
   - **clickdummy**: describe 3–8 key screens in `screens.md` with realistic fake data; `./aidlc inception clickdummy`;
     ask the human to share `inception/clickdummy/index.html` with users, owners and investors and import the
     downloaded files. Never write feedback yourself.
   - **market**: search the web; every `- Claim:` cites `[n]` with a real URL in Sources; tag claims that drive a
     decision `(decision)` and give two sources from different sites. Never cite a page you did not open.
   - **tech-research**: search GitHub / package registries / MCP registries first (`process/09-open-source-policy.md`);
     record licence and last release date as you found them.
   - **design**: stay inside `constraints.md` (budget, allowed clouds, forbidden vendors, compliance). If the idea cannot
     fit, say so and propose what to cut; do not hide cost.
   - **delivery**: stories of 1–3 mandates with a happy and a failure criterion, each followed by a runnable `Verify:`.
4. Run `./aidlc inception check <stage>` until it is clean, then tell the human what changed and, for gated stages
   (constraints, prd, design), ask them to run `./aidlc inception approve <stage> --by human:<name>`.
5. If a stage turns **stale**, re-read the earlier change and update this stage; ask the human to `confirm` only if
   nothing needs to change.
6. After delivery: `./aidlc inception tasks`, then the human runs `./aidlc inception gate --by human:<name>`.

Never approve, confirm or run the gate yourself (they are refused in agent sessions). Never write product code here.

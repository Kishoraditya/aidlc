"""Regenerate the root FEATURES.md summary from aidlc-kit/FEATURES.md (the tracker). Run: python3 scripts/gen_features_summary.py"""
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]   # repository root
src = (ROOT / "aidlc-kit/FEATURES.md").read_text()
sections, cur = [], None
for ln in src.splitlines():
    if ln.startswith("## "):
        cur = {"title": ln[3:].strip(), "rows": []}
        sections.append(cur)
        continue
    m = re.match(r"^\| (\d+\.\d+) \| (.+?) \| (Tested|Built \(untested\)|Planned|Configure|Doc) \| (.*?) \|", ln)
    if m and cur:
        cur["rows"].append(m.groups())
total = sum(len(s["rows"]) for s in sections)
counts = {}
for s in sections:
    for r in s["rows"]:
        counts[r[2]] = counts.get(r[2], 0) + 1

def short(t, n=170):
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= n else t[: n - 1].rsplit(" ", 1)[0] + " …"

o = []
o.append("# aidlc features\n")
o.append(f"**Bottom line:** {total} features in {len(sections)} areas. "
         + ", ".join(f"{v} {k.lower()}" for k, v in sorted(counts.items(), key=lambda x: -x[1]))
         + ". *Tested* means a self-test or bench scenario covering it passed in the last tracker run; nothing is hand-marked. "
         "The source of truth, with six evidence dimensions per feature, is [`aidlc-kit/FEATURES.md`](aidlc-kit/FEATURES.md) "
         "(installed into projects as `.aidlc/kit/FEATURES.md`). How it compares with other tools: [`COMPARISON.md`](COMPARISON.md).\n")
o.append("## What makes aidlc different\n")
o.append("""| # | Feature | Command | Why it matters |
|---|---|---|---|
| 1 | Plans cannot pass Gate 1 as templates; depth scales with risk | `./aidlc plan lint` | empty plans are the main reason agents drift |
| 2 | An evaluator runs before any human reads the change | `./aidlc evaluate TASK` | scope creep, stale evidence and weakened tests never reach your review |
| 3 | Hold-out acceptance tests the builder cannot read | `./aidlc holdout add` | stops "pass the tests" without "meet the need" |
| 4 | Per-task read and write boundaries, enforced on tool and shell reads | `./aidlc retrieval boundary TASK` | agents stay inside the task |
| 5 | Human-only approvals bound to the diff, criteria, fresh verification and policy | `./aidlc approve TASK --by human:you` | an agent can never approve, and an approval goes stale when the code changes |
| 6 | Hash-chained ledger of every decision | `./aidlc audit` | tamper-evident record for reviews and audits |
| 7 | Risk-scaled batching: one review per wave of small tasks | `./aidlc fast on`, `fast go` | fewer reviews without dropping a control |
| 8 | Bisect a failing batch to the task that broke it | `./aidlc fast bisect` | drop one task instead of the batch |
| 9 | One policy across 10 agent CLIs and any MCP client | `./aidlc harness setup`, `./aidlc mcp serve` | the same rules whatever tool your team uses |
| 10 | Pluggable model providers, no model id built in | `./aidlc models list` | Claude, OpenAI, Gemini, Bedrock, OpenRouter, Ollama and more |
| 11 | Measured outcomes and a drift report | `./aidlc outcomes` | know whether it made you faster |
| 12 | A ten-minute guided first run, offline | `./aidlc try` | see the whole loop before adopting it |
""")
o.append("## Areas\n")
o.append("| # | Area | Features | Tested |\n|---|---|---|---|")
for i, s in enumerate(sections, 1):
    if not s["rows"]:
        continue
    t = sum(1 for r in s["rows"] if r[2] == "Tested")
    anchor = re.sub(r"[^a-z0-9 -]", "", s["title"].lower()).replace(" ", "-")
    o.append(f"| {s['title'].split('.')[0]} | [{s['title'].split('. ', 1)[-1]}](#{anchor}) | {len(s['rows'])} | {t} |")
o.append("")
for s in sections:
    if not s["rows"]:
        continue
    o.append(f"## {s['title']}\n")
    o.append("| # | Feature | Status | Where |\n|---|---|---|---|")
    for n, f, st, w in s["rows"]:
        o.append(f"| {n} | {short(f)} | {st} | {short(w, 90)} |")
    o.append("")
o.append("## Regenerating\n\n```bash\ncd aidlc-kit\n./aidlc self-test && ./aidlc bench && ./aidlc features --update-tracker\n```\n\n"
         "Then `python3 scripts/gen_features_summary.py` regenerates this summary (see `docs/maintainers/releasing.md`).\n")
(ROOT / "FEATURES.md").write_text("\n".join(o) + "\n")
print(total, counts)

"""clickdummy.py: the HTML clickdummy and stakeholder feedback (feature 49.14). See inception.py for the commands."""
from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path

from core import event, load_config, now, redact
from inception_lib import CLICK, FEEDBACK, INC, ROOT, _read

# --------------------------------------------------------------------------------------------------
# feedback (49.14)
# --------------------------------------------------------------------------------------------------
def feedback_roles() -> list[str]:
    return list((load_config().get("inception") or {}).get("feedback_roles") or ["user", "owner", "investor"])


def load_feedback() -> list[dict]:
    out = []
    for line in FEEDBACK.read_text().splitlines() if FEEDBACK.exists() else []:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def parse_screens(text: str | None = None) -> list[dict]:
    """Screens from screens.md: name, description, elements (field/list/button/link with optional target)."""
    text = _read(INC / "clickdummy" / "screens.md") if text is None else text
    screens = []
    for m in re.finditer(r"^##\s+Screen:\s*(.+?)\s*$(.*?)(?=^##\s|\Z)", text, re.I | re.M | re.S):
        real, body = m.group(1).strip(), m.group(2)
        desc, els = [], []
        for line in body.splitlines():
            em = re.match(r"^\s*-\s*(field|list|button|link)\s*:\s*(.+?)\s*$", line, re.I)
            if em:
                kind, rest = em.group(1).lower(), em.group(2)
                if kind in {"button", "link"}:
                    label, _, target = rest.partition("->")
                    els.append({"kind": kind, "label": label.strip(), "target": target.strip()})
                else:
                    label, _, val = rest.partition("=")
                    els.append({"kind": kind, "label": label.strip(),
                                "value": [v.strip() for v in val.split(";") if v.strip()] if kind == "list" else val.strip()})
            elif line.strip():
                desc.append(line.strip())
        screens.append({"name": real, "description": " ".join(desc), "elements": els})
    return screens


def feedback_add(screen: str, role: str, text: str, direction: str = "unsure", rating: int | None = None,
                 name: str = "", expectation: str = "", source: str = "cli") -> dict:
    """Record one piece of feedback (validated, redacted, given an id FB-nnn)."""
    roles = feedback_roles()
    if role not in roles:
        raise SystemExit(f"❌ role must be one of {', '.join(roles)}")
    names = {s["name"].lower(): s["name"] for s in parse_screens()}
    if screen.lower() not in names and screen.lower() != "general":
        raise SystemExit(f"❌ unknown screen '{screen}' (screens: {', '.join(names.values())}, or 'general')")
    if direction not in {"yes", "no", "unsure"}:
        raise SystemExit("❌ direction must be yes | no | unsure")
    if rating is not None and not 1 <= int(rating) <= 5:
        raise SystemExit("❌ rating must be 1–5")
    if not str(text).strip():
        raise SystemExit("❌ feedback text is empty")
    rec = {"id": f"FB-{len(load_feedback()) + 1:03d}", "ts": now(), "screen": names.get(screen.lower(), "general"),
           "role": role, "name": redact(name)[:80], "direction": direction, "rating": int(rating) if rating else None,
           "text": redact(str(text))[:2000], "expectation": redact(expectation)[:1000], "source": source}
    FEEDBACK.parent.mkdir(parents=True, exist_ok=True)
    with FEEDBACK.open("a") as fh:
        fh.write(json.dumps(rec) + "\n")
    event("inception", "ok", "", "feedback", screen=rec["screen"], role=role, direction=direction)
    return rec


def feedback_import(path: str) -> list[dict]:
    """Import the JSON the clickdummy's 'Download feedback' button saves (a list of entries). Untrusted input."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise SystemExit(f"❌ cannot read feedback file: {e}")
    items = data.get("feedback", data) if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise SystemExit("❌ expected a JSON list of feedback entries")
    seen = {(f.get("screen"), f.get("role"), f.get("text")) for f in load_feedback()}
    out = []
    for x in items:
        if not isinstance(x, dict):
            continue
        key = (x.get("screen"), x.get("role"), redact(str(x.get("text", "")))[:2000])
        if key in seen:
            continue                                  # importing the same download twice adds nothing
        out.append(feedback_add(str(x.get("screen", "general")), str(x.get("role", "")), str(x.get("text", "")),
                                str(x.get("direction", "unsure")), x.get("rating") or None, str(x.get("name", "")),
                                str(x.get("expectation", "")), source=Path(path).name))
        seen.add(key)
    return out


def feedback_summary() -> Path:
    """inception/feedback-summary.md: per screen and role, direction counts and every comment with its id."""
    fb = load_feedback()
    lines = ["# Clickdummy feedback summary", "", f"{len(fb)} entries. Reference ids (FB-…) in problem.md, journeys.md and prd.md.", ""]
    for role in feedback_roles():
        mine = [f for f in fb if f["role"] == role]
        d = {k: sum(1 for f in mine if f["direction"] == k) for k in ("yes", "no", "unsure")}
        lines.append(f"- **{role}**: {len(mine)} entries · right direction: {d['yes']} yes, {d['no']} no, {d['unsure']} unsure")
    for screen in sorted({f["screen"] for f in fb}):
        lines += ["", f"## {screen}", ""]
        for f in [x for x in fb if x["screen"] == screen]:
            lines.append(f"- {f['id']} ({f['role']}, direction {f['direction']}{', ' + str(f['rating']) + '/5' if f.get('rating') else ''}): "
                         f"{f['text']}" + (f" · expects: {f['expectation']}" if f.get("expectation") else ""))
    out = INC / "feedback-summary.md"
    out.write_text("\n".join(lines) + "\n")
    return out


def _fb_refs(text: str) -> set[str]:
    return set(re.findall(r"\bFB-\d{3,}\b", text))


# --------------------------------------------------------------------------------------------------
# clickdummy (49.14)
# --------------------------------------------------------------------------------------------------
def build_clickdummy() -> Path:
    """One self-contained HTML file: every screen, working navigation, fake data, a feedback form per screen."""
    src = INC / "clickdummy" / "screens.md"
    if not src.exists():
        raise SystemExit("❌ inception/clickdummy/screens.md is missing (run ./aidlc inception)")
    screens = parse_screens()
    if not screens:
        raise SystemExit("❌ no '## Screen: <name>' sections in screens.md")
    idea = _read(ROOT / "IDEA.md")
    title = (re.search(r"^#\s+(.+)$", idea, re.M).group(1).strip() if re.search(r"^#\s+(.+)$", idea, re.M) else "Prototype")
    title = ROOT.name if title.lower() == "idea" else title
    digest = hashlib.sha256(src.read_bytes()).hexdigest()[:16]
    ids = {s["name"]: f"s{i}" for i, s in enumerate(screens)}
    lookup = {k.lower(): v for k, v in ids.items()}
    esc = html.escape
    secs = []
    for s in screens:
        parts = [f'<section class="screen" id="{ids[s["name"]]}" data-name="{esc(s["name"])}"><h2>{esc(s["name"])}</h2>',
                 f'<p class="desc">{esc(s["description"])}</p><div class="els">']
        for e in s["elements"]:
            if e["kind"] == "field":
                parts.append(f'<div class="field"><label>{esc(e["label"])}</label><div class="val">{esc(e["value"])}</div></div>')
            elif e["kind"] == "list":
                parts.append(f'<div class="list"><label>{esc(e["label"])}</label><ul>' +
                             "".join(f"<li>{esc(v)}</li>" for v in e["value"]) + "</ul></div>")
            else:
                tgt = lookup.get(e["target"].lower())
                cls = "btn" if e["kind"] == "button" else "lnk"
                parts.append(f'<a class="{cls}" href="#{tgt}" data-go="{tgt}">{esc(e["label"])}</a>' if tgt else
                             f'<span class="{cls} dead" title="no screen named {esc(e["target"])}">{esc(e["label"])}</span>')
        parts.append("</div></section>")
        secs.append("".join(parts))
    roles = "".join(f'<option value="{esc(r)}">{esc(r)}</option>' for r in feedback_roles())
    nav = "".join(f'<a href="#{ids[s["name"]]}" data-go="{ids[s["name"]]}">{esc(s["name"])}</a>' for s in screens)
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="aidlc-source" content="{digest}"><title>{esc(title)}: clickdummy</title>
<style>
:root{{--bg:#f6f7f9;--card:#fff;--ink:#1d2330;--mute:#5d6676;--line:#dde1e7;--acc:#2f5bd3}}
@media (prefers-color-scheme:dark){{:root{{--bg:#14171c;--card:#1d2128;--ink:#e8ebf0;--mute:#9aa3b2;--line:#2c323b;--acc:#7da2ff}}}}
*{{box-sizing:border-box}}body{{margin:0;font:15px/1.5 system-ui,sans-serif;background:var(--bg);color:var(--ink)}}
.banner{{background:var(--acc);color:#fff;padding:8px 16px;font-size:13px}}
.wrap{{display:grid;grid-template-columns:200px 1fr 320px;gap:16px;padding:16px;max-width:1280px;margin:auto}}
nav a{{display:block;padding:6px 10px;border-radius:6px;color:var(--ink);text-decoration:none}}nav a.on{{background:var(--card);font-weight:600}}
.screen{{display:none;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:20px}}.screen.on{{display:block}}
.desc{{color:var(--mute)}}.field,.list{{margin:12px 0}}label{{font-size:12px;color:var(--mute);display:block}}.val{{font-size:18px}}
.btn{{display:inline-block;background:var(--acc);color:#fff;padding:8px 14px;border-radius:6px;margin:8px 8px 0 0;text-decoration:none}}
.lnk{{display:inline-block;margin:8px 8px 0 0;color:var(--acc)}}.dead{{opacity:.5;cursor:not-allowed}}
aside{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px}}
aside select,aside input,aside textarea{{width:100%;margin:4px 0 10px;padding:6px;font:inherit;background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:6px}}
aside button{{padding:8px 12px;border-radius:6px;border:1px solid var(--line);background:var(--bg);color:var(--ink);cursor:pointer;margin:4px 4px 0 0}}
#count{{color:var(--mute);font-size:13px}}@media (max-width:900px){{.wrap{{grid-template-columns:1fr}}}}
</style></head><body>
<div class="banner">Prototype with fake data, to check direction before anything is built. Feedback stays in this browser until you download it.</div>
<div class="wrap"><nav>{nav}</nav><main>{''.join(secs)}</main>
<aside><h3>Feedback on <span id="cur"></span></h3>
<label>I am a</label><select id="role">{roles}</select>
<label>Name (optional)</label><input id="name">
<label>Is this the right direction?</label><select id="dir"><option value="yes">Yes</option><option value="unsure" selected>Not sure</option><option value="no">No</option></select>
<label>Rating</label><select id="rating"><option value="">-</option><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select>
<label>What works, what doesn't</label><textarea id="text" rows="4"></textarea>
<label>What did you expect here?</label><textarea id="exp" rows="2"></textarea>
<button id="save">Save feedback</button><button id="dl">Download feedback</button>
<p id="count"></p></aside></div>
<script>
(function(){{
  var KEY="aidlc-clickdummy-{digest}", items=[];
  try{{items=JSON.parse(localStorage.getItem(KEY)||"[]")}}catch(e){{items=[]}}
  function persist(){{try{{localStorage.setItem(KEY,JSON.stringify(items))}}catch(e){{}}}}
  function show(id){{
    var cur=null;document.querySelectorAll(".screen").forEach(function(s){{var on=s.id===id;s.classList.toggle("on",on);if(on)cur=s}});
    document.querySelectorAll("nav a").forEach(function(a){{a.classList.toggle("on",a.dataset.go===id)}});
    document.getElementById("cur").textContent=cur?cur.dataset.name:"";
  }}
  function count(){{document.getElementById("count").textContent=items.length+" saved in this browser"}}
  document.addEventListener("click",function(e){{var a=e.target.closest("[data-go]");if(a&&a.dataset.go){{e.preventDefault();show(a.dataset.go);history.replaceState(null,"","#"+a.dataset.go)}}}});
  document.getElementById("save").onclick=function(){{
    var t=document.getElementById("text").value.trim();if(!t){{alert("Write a comment first");return}}
    items.push({{screen:document.getElementById("cur").textContent,role:document.getElementById("role").value,
      name:document.getElementById("name").value,direction:document.getElementById("dir").value,
      rating:document.getElementById("rating").value?Number(document.getElementById("rating").value):null,
      text:t,expectation:document.getElementById("exp").value,ts:new Date().toISOString()}});
    document.getElementById("text").value="";document.getElementById("exp").value="";persist();count();
  }};
  document.getElementById("dl").onclick=function(){{
    var b=new Blob([JSON.stringify({{source:"{digest}",feedback:items}},null,2)],{{type:"application/json"}});
    var a=document.createElement("a");a.href=URL.createObjectURL(b);a.download="feedback-{digest}.json";a.click();
  }};
  show((location.hash||"#s0").slice(1));count();
}})();
</script></body></html>
"""
    out = CLICK / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    event("inception", "ok", "", "clickdummy", screens=len(screens))
    return out



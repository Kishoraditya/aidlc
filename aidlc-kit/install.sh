#!/usr/bin/env bash
# install.sh: drop the AI-DLC kit into an existing repository without overwriting anything.
#
# Usage:   bash path/to/aidlc-kit/install.sh [--profile solo|team|regulated] [target-repo-dir]   (default: team, current dir)
# Profiles: team      everything (default): community files, CODEOWNERS, issue templates, enterprise templates, kit tests
#           solo      leaves out what only a team needs: CONTRIBUTING, CODE_OF_CONDUCT, CODEOWNERS, issue templates,
#                     .aidlc/enterprise/ and the kit's own tests (about 40 fewer files). The gates are the same.
#           regulated everything in team, and Gate 2 approvals come only from PR reviews (approval.source: pr)
#           A reinstall or `aidlc upgrade` keeps the profile recorded in .aidlc/kit/profile unless you pass another.
# Safe:    existing files are NEVER overwritten; a "*.aidlc-new" copy is written next to them instead.
#          .gitignore is merged (appended once); README gets the AI-DLC section appended once.
set -euo pipefail
export PYTHONUTF8=1          # Windows consoles default to cp1252, which cannot print the ✅/❌ marks

KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROFILE=""; ARG_TARGET=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --profile) PROFILE="${2:-}"; shift 2 ;;
    --profile=*) PROFILE="${1#--profile=}"; shift ;;
    -h|--help) sed -n '2,12p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) ARG_TARGET="$1"; shift ;;
  esac
done
TARGET="$(cd "${ARG_TARGET:-.}" && pwd)"
[[ -z "$PROFILE" && -f "$TARGET/.aidlc/kit/profile" ]] && PROFILE="$(tr -d '[:space:]' < "$TARGET/.aidlc/kit/profile")"
PROFILE="${PROFILE:-team}"
case "$PROFILE" in solo|team|regulated) ;; *) echo "❌ unknown profile '$PROFILE' (use solo, team or regulated)"; exit 1 ;; esac
# Kept in step with lifecycle.PROFILE_SKIP (the self-test checks that both agree).
SOLO_SKIP_RE='^(CONTRIBUTING\.md|CODE_OF_CONDUCT\.md|\.github/CODEOWNERS|\.github/ISSUE_TEMPLATE/.*|\.aidlc/enterprise/.*|\.aidlc/tests/.*)$'
[[ "$KIT" == "$TARGET" ]] && { echo "❌ Run from inside your repo or pass its path"; exit 1; }

SKIP_RE='^(install\.sh|INSTALL\.md|README_APPEND\.md|\.gitignore\.aidlc|KIT_README\.md|\.gitattributes|KIT_MANIFEST\.json)$'
copied=0; conflicts=0

# v3.3 supply chain: verify the kit against KIT_MANIFEST.json before copying anything; refuse downgrades.
# This catches corrupted/partial/edited kits. Against a deliberately tampered kit it only helps when the manifest is
# signed and you verify it with a key you got out of band: `ssh-keygen -Y verify` (see docs/process/35-supply-chain.md).
if [[ -f "$KIT/KIT_MANIFEST.json" ]]; then
  python3 -I -X utf8 - "$KIT" "$TARGET" <<'PY' || { echo "❌ kit verification failed: not installing (AIDLC_SKIP_VERIFY=1 to override at your own risk)"; [[ -n "${AIDLC_SKIP_VERIFY:-}" ]] || exit 1; }
import hashlib, json, os, re, sys
from pathlib import Path
kit, target = Path(sys.argv[1]), Path(sys.argv[2])
m = json.loads((kit / "KIT_MANIFEST.json").read_text())
bad = [r for r, h in m["files"].items() if not (kit / r).is_file() or hashlib.sha256((kit / r).read_bytes()).hexdigest() != h]
for r in bad[:20]:
    print(f"  ❌ modified or missing: {r}")
v = lambda s: tuple(int(x) for x in re.findall(r"\d+", s)[:3])
cur = (target / ".aidlc" / "VERSION").read_text().strip() if (target / ".aidlc" / "VERSION").exists() else "0"
down = v(m["version"]) < v(cur) and not os.environ.get("AIDLC_ALLOW_DOWNGRADE")
if down:
    print(f"  ❌ downgrade refused: kit {m['version']} < installed {cur} (AIDLC_ALLOW_DOWNGRADE=1 to override)")
print(f"✅ kit {m['version']} verified: {len(m['files'])} files match KIT_MANIFEST.json{' (signed)' if m.get('sig') else ' (unsigned)'}" if not bad and not down else "")
sys.exit(1 if bad or down else 0)
PY
else
  echo "⚠️  no KIT_MANIFEST.json: this kit cannot be verified (built from source?)"
fi

MAP="$(mktemp)"
while IFS= read -r -d '' src; do
  rel="${src#"$KIT"/}"
  [[ "$rel" =~ $SKIP_RE ]] && continue
  [[ "$PROFILE" == "solo" && "$rel" =~ $SOLO_SKIP_RE ]] && continue
  srcrel="$rel"
  # The kit's own tracker and history are not your project's: they go under .aidlc/kit/, never your repo root.
  case "$rel" in
    FEATURES.md|CHANGELOG.md) rel=".aidlc/kit/$rel" ;;
    .aidlc/templates/CHANGELOG.project.md)                          # your project starts with an empty changelog
      mkdir -p "$TARGET/.aidlc/templates"; cp "$src" "$TARGET/.aidlc/templates/CHANGELOG.project.md"
      printf '%s\t%s\n' "$srcrel" ".aidlc/templates/CHANGELOG.project.md" >> "$MAP"
      rel="CHANGELOG.md" ;;
  esac
  printf '%s\t%s\n' "$srcrel" "$rel" >> "$MAP"
  dest="$TARGET/$rel"
  mkdir -p "$(dirname "$dest")"
  if [[ -e "$dest" ]] && cmp -s "$src" "$dest"; then
    continue                                   # already installed, identical
  elif [[ -e "$dest" ]]; then
    cp "$src" "$dest.aidlc-new"; conflicts=$((conflicts + 1))
    echo "⚠️  exists, wrote $rel.aidlc-new (merge it manually)"
  else
    cp "$src" "$dest"; copied=$((copied + 1))
  fi
done < <(find "$KIT" -type f -not -path '*/.git/*' -not -path '*/.aidlc.local/*' -not -path '*/__pycache__/*' -print0)

# Keep what a reinstall needs (v3.5): where every kit file went, and the installer's own source-only files. This lets an
# installed repo rebuild the kit (self-test, upgrades, `aidlc kit patch`) without the original download.
mkdir -p "$TARGET/.aidlc/kit/src"
sort -u "$MAP" > "$TARGET/.aidlc/kit/installed-files.tsv"; rm -f "$MAP"
# Hash of every file installed exactly as shipped: such a file is the kit's own (no pin needed) until someone edits it.
python3 -I -X utf8 - "$KIT" "$TARGET" <<'PY' || true
import hashlib, json, sys
from pathlib import Path
kit, t = Path(sys.argv[1]), Path(sys.argv[2])
out, old = {}, {}
try:
    old = json.loads((t / ".aidlc/kit/installed.json").read_text())
except (OSError, ValueError):
    pass
for line in (t / ".aidlc/kit/installed-files.tsv").read_text().splitlines():
    src, _, dst = line.partition("\t")
    a, b = kit / src, t / dst
    if a.is_file() and b.is_file() and a.read_bytes() == b.read_bytes():
        out[dst] = hashlib.sha256(b.read_bytes()).hexdigest()
    elif dst in old.get("files", {}):
        out[dst] = old["files"][dst]
(t / ".aidlc/kit/installed.json").write_text(json.dumps({"files": dict(sorted(out.items()))}, indent=1) + "\n")
PY
echo "$PROFILE" > "$TARGET/.aidlc/kit/profile"
if [[ "$PROFILE" == "regulated" ]]; then        # Gate 2 approvals only from PR reviews by CODEOWNERS (SECURITY.md)
  python3 -I -X utf8 - "$TARGET" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1]) / ".aidlc" / "config.json"
cfg = json.loads(p.read_text()) if p.exists() else {}
cfg.setdefault("approval", {})["source"] = "pr"
p.write_text(json.dumps(cfg, indent=2) + "\n")
PY
  echo "✅ regulated profile: Gate 2 approvals come from PR reviews (.aidlc/config.json approval.source = pr)"
fi
for f in install.sh README_APPEND.md .gitignore.aidlc .gitattributes INSTALL.md; do
  [[ -f "$KIT/$f" ]] && cp "$KIT/$f" "$TARGET/.aidlc/kit/src/$f"
done

# .gitignore merge (idempotent)
if ! grep -q "AI-DLC kit additions" "$TARGET/.gitignore" 2>/dev/null; then
  cat "$KIT/.gitignore.aidlc" >> "$TARGET/.gitignore"; echo "✅ merged .gitignore"
fi

# .gitattributes merge (idempotent): union merge for append-only AI-DLC logs
if ! grep -q "AI-DLC: append-only" "$TARGET/.gitattributes" 2>/dev/null; then
  cat "$KIT/.gitattributes" >> "$TARGET/.gitattributes"; echo "✅ merged .gitattributes (LF line endings, union merge for AI-DLC logs, ledger driver)"
elif ! grep -q "merge=aidlc-ledger" "$TARGET/.gitattributes"; then           # upgrade from < 3.5: add the v3.5 lines once
  printf '\n# AI-DLC v3.5\n* text=auto eol=lf\n*.cmd text eol=crlf\n*.ps1 text eol=crlf\n.aidlc/state/ledger.jsonl merge=aidlc-ledger\n' >> "$TARGET/.gitattributes"
  echo "✅ .gitattributes: LF line endings + ledger merge driver added"
fi

# README append (idempotent)
README="$TARGET/README.md"
[[ -f "$README" ]] || echo "# $(basename "$TARGET")" > "$README"
if ! grep -q "AI-DLC: how this repo is built" "$README"; then
  cat "$KIT/README_APPEND.md" >> "$README"; echo "✅ appended AI-DLC section to README.md"
fi

chmod +x "$TARGET/aidlc" "$TARGET"/.aidlc/cli/aidlc.py "$TARGET"/.aidlc/scripts/*.sh "$TARGET"/.aidlc/scripts/*.py "$TARGET"/.aidlc/policy/guard.py 2>/dev/null || true

# Expose the portable Agent Skills to harnesses that auto-discover a skills dir (relative symlinks, idempotent).
skills_dir=".claude/skills"
mkdir -p "$TARGET/$skills_dir"
for s in "$TARGET"/.aidlc/skills/*/; do
  name="$(basename "$s")"; link="$TARGET/$skills_dir/$name"
  [[ -e "$link" ]] || ln -s "../../.aidlc/skills/$name" "$link"
done
echo "✅ linked .aidlc/skills → .claude/skills (link them into other tools' skill dirs as needed)"

# Commit template with provenance trailers
git -C "$TARGET" config commit.template .gitmessage 2>/dev/null && echo "✅ git commit template set (.gitmessage)" || true

[[ -e "$TARGET/.claude/settings.json.aidlc-new" ]] && \
  echo "⚠️  .claude/settings.json existed: merge the deny rules + PreToolUse hook from settings.json.aidlc-new"

echo ""
KIT_VERSION="$(cat "$KIT/.aidlc/VERSION" 2>/dev/null || echo unknown)"
echo "🎉 aidlc $KIT_VERSION installed ($PROFILE profile): $copied files copied, $conflicts conflicts (*.aidlc-new)."
echo "Next (see INSTALL.md for the full checklist):"
echo "  0. ./aidlc init && ./aidlc   (readiness and the next action) · new here? ./aidlc try · the five commands: ./aidlc commands"
echo "  1. Fill in .aidlc/state/project-context.md, AGENTS.md §2 commands, .aidlc/agents/registry.yaml"
[[ "$PROFILE" == "solo" ]] || echo "  2. Add owners in .github/CODEOWNERS; set contacts in SECURITY.md / CODE_OF_CONDUCT.md"
echo "  3. GitHub: protect 'main' (PR + 'aidlc' checks + 1 review + CODEOWNERS); one bot identity/token per agent"
echo "  4. pre-commit install && pre-commit install --hook-type commit-msg"
echo "  5. Self-test guardrails: python3 .aidlc/policy/guard.py cmd 'git push -f origin main'   (expect: blocked)"
echo "  6. Accept ADR-0001, then tell your agent: \"Read AGENTS.md and start TASK-0001\""

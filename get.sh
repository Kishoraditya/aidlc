#!/usr/bin/env bash
# get.sh: install aidlc into the current git repository in one line.
#
#   curl -fsSL https://raw.githubusercontent.com/Kishoraditya/aidlc/main/get.sh | bash
#   curl -fsSL https://raw.githubusercontent.com/Kishoraditya/aidlc/main/get.sh | bash -s -- --ref v4.1.0 --dir path/to/repo
#   … | bash -s -- --profile solo        (solo | team | regulated: see docs/guides/existing-repo.md)
#
# What it does, in order (read it first: piping a script into bash runs it as you):
#   1. downloads the release tarball of --ref (default: the latest GitHub release, else main) into a temp folder
#   2. runs aidlc-kit/install.sh, which verifies every kit file against KIT_MANIFEST.json before copying anything,
#      never overwrites an existing file (writes *.aidlc-new next to it) and refuses downgrades
#   3. deletes the temp folder, then prints the next steps (./aidlc init, ./aidlc try)
# It needs bash, git, python3 (3.9+), and curl or wget. It changes nothing outside the target repository.
# AIDLC_TARBALL=/path/to/aidlc.tar.gz installs from a local tarball instead (offline installs and the self-test).
set -euo pipefail

REPO="Kishoraditya/aidlc"
REF=""
DIR="."
PROFILE=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --ref) REF="$2"; shift 2 ;;
    --dir) DIR="$2"; shift 2 ;;
    --profile) PROFILE="$2"; shift 2 ;;
    -h|--help) sed -n '2,14p' "$0" 2>/dev/null || true; exit 0 ;;
    *) echo "❌ unknown option $1 (use --ref TAG, --dir PATH and --profile solo|team|regulated)"; exit 2 ;;
  esac
done

for tool in git python3; do
  command -v "$tool" >/dev/null || { echo "❌ $tool is required"; exit 1; }
done
TARGET="$(cd "$DIR" && pwd)"
git -C "$TARGET" rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "❌ $TARGET is not a git repository (git init first)"; exit 1; }

fetch() {   # fetch URL OUT
  if command -v curl >/dev/null; then curl -fsSL "$1" -o "$2"; elif command -v wget >/dev/null; then wget -q "$1" -O "$2"
  else echo "❌ curl or wget is required"; exit 1; fi
}

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
if [[ -n "${AIDLC_TARBALL:-}" ]]; then
  cp "$AIDLC_TARBALL" "$TMP/aidlc.tar.gz"
else
  if [[ -z "$REF" ]]; then
    REF="$(fetch "https://api.github.com/repos/$REPO/releases/latest" /dev/stdout 2>/dev/null \
           | python3 -c 'import json,sys; print(json.load(sys.stdin).get("tag_name",""))' 2>/dev/null || true)"
    REF="${REF:-main}"
  fi
  echo "⬇️  aidlc $REF from github.com/$REPO"
  fetch "https://codeload.github.com/$REPO/tar.gz/$REF" "$TMP/aidlc.tar.gz"
fi
tar -xzf "$TMP/aidlc.tar.gz" -C "$TMP"
KIT="$(find "$TMP" -maxdepth 3 -type f -name install.sh -path '*aidlc-kit/install.sh' | head -1)"
[[ -n "$KIT" ]] || { echo "❌ the download holds no aidlc-kit/install.sh"; exit 1; }
bash "$KIT" ${PROFILE:+--profile "$PROFILE"} "$TARGET"
echo ""
echo "Next:  cd $TARGET && ./aidlc init && ./aidlc       (new here? ./aidlc try runs a guided demo in a sample repo)"

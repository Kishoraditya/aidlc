#!/bin/sh
# AI-DLC "ns" sandbox backend (v3.3): runs inside `unshare -rmpf [--net] --mount-proc` (user, mount, pid[, net]).
#   * every host mount is remounted read-only; only the workdir is writable
#   * /tmp and /dev/shm are fresh tmpfs (no shared scratch with the host)
#   * harness files and git hook/config paths inside the workdir are re-bound read-only
#     (an agent cannot rewrite policy, the CLI, CI, or plant a git hook that runs later on the host)
#   * pid namespace: when the command exits or is killed, every descendant dies too (setsid cannot escape)
# Usage: sandbox_ns.sh WORKDIR rw|ro "command"
# Not a security boundary against kernel exploits or same-uid ptrace of the host (no seccomp). Strength 3.
WD="$1"; MODE="$2"; CMD="$3"
STAGE=$(mktemp -d /dev/shm/aidlc-wd.XXXXXX) || exit 125
mount --bind "$WD" "$STAGE" 2>/dev/null
awk '{print $2}' /proc/self/mounts | while read -r m; do
  case "$m" in /proc|/proc/*|/sys|/sys/*|/dev|/dev/pts|/dev/shm|"$STAGE") continue;; esac
  mount -o remount,bind,ro "$m" 2>/dev/null
done
mount -t tmpfs -o size=1024m,mode=1777 tmpfs /tmp 2>/dev/null
[ -n "$HOME" ] && case "$HOME" in /tmp/*) mkdir -p "$HOME";; esac
mkdir -p "$WD" 2>/dev/null
mount --move "$STAGE" "$WD" 2>/dev/null
mount -t tmpfs -o size=256m,mode=1777 tmpfs /dev/shm 2>/dev/null
if [ "$MODE" = ro ]; then
  mount -o remount,bind,ro "$WD" 2>/dev/null
else
  for p in .aidlc/policy .aidlc/cli .aidlc/scripts .aidlc/agents .aidlc/CONSTITUTION.md .aidlc/framework.lock \
           .claude/settings.json .github/workflows .github/CODEOWNERS .git/hooks .git/config; do
    [ -e "$WD/$p" ] || continue
    mount --bind "$WD/$p" "$WD/$p" 2>/dev/null && mount -o remount,bind,ro "$WD/$p" 2>/dev/null
  done
fi
# mask harness secrets that live inside the workdir (session-token key, ledger key, data salt, local secrets)
for s in .aidlc.local/identity.key .aidlc.local/ledger.key .aidlc.local/data-salt; do
  [ -f "$WD/$s" ] && mount --bind /dev/null "$WD/$s" 2>/dev/null
done
[ -d "$WD/.aidlc.local/secrets" ] && mount -t tmpfs -o size=1k,mode=0500 tmpfs "$WD/.aidlc.local/secrets" 2>/dev/null
# self-check: refuse to run if the host is still writable (fail closed)
if touch /.aidlc-ns-probe 2>/dev/null; then rm -f /.aidlc-ns-probe; echo "aidlc-ns: host filesystem still writable; refusing" >&2; exit 125; fi
cd "$WD" || exit 125
exec sh -c "$CMD"

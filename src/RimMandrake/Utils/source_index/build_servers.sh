#!/bin/bash
# Build our two RimSage servers: one clone of RimSage per game build, each with that build's defs and decompiled
# Assembly-CSharp imported. An import is a full snapshot into the clone's own dist/, so two builds are two clones.
#
# Usage: build_servers.sh [<1.6 game root> <1.7 game root>]
# Needs: bun (~/.bun/bin/bun), ripgrep on PATH for search_source, the decompiled folders from decompile.sh, and the
#        RimSage clone at ~/checkout/RimSage (https://github.com/realloon/RimSage, MIT).
# Writes: ~/checkout/RimSage16 and ~/checkout/RimSage17 (each with dist/ and node_modules/). Prints each import's line.
# The .mcp.json entries rimsage16 and rimsage17 run "${HOME}/.bun/bin/bun run ${HOME}/checkout/RimSage1x/src/stdio.ts".
set -u
G16=${1:-/mnt/d/ClaudeWork/backups/rimworld-1.6.4871-rev590-archsmall-2026-12-03/RimWorld}
G17=${2:-"/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld"}
BUN=${BUN:-$HOME/.bun/bin/bun}
root=$(python3 ~/dev/Lodestar/bin/lib/agent_storage.py) || { echo "agent storage root unknown" >&2; exit 2; }
SRC="$root/build/rimworld-source"
build() { # name game-root version
  local dir="$HOME/checkout/$1"
  if [ ! -d "$dir/.git" ]; then
    git clone -q "$HOME/checkout/RimSage" "$dir" || return 2
    git -C "$dir" remote set-url origin https://github.com/realloon/RimSage.git
  fi
  echo "== $1 at $(git -C "$dir" rev-parse --short HEAD)"
  (cd "$dir" && "$BUN" install --frozen-lockfile >/dev/null 2>&1 || "$BUN" install) || return 2
  (cd "$dir" && "$BUN" run import:defs "$2") || return 2
  (cd "$dir" && "$BUN" run import:csharp "$SRC/$3/Assembly-CSharp") || return 2
  (cd "$dir" && "$BUN" run build) || return 2
  echo "   Version.txt: $(cat "$dir/dist/Version.txt")"
}
rc=0
build RimSage16 "$G16" 1.6.4871 || rc=$?
build RimSage17 "$G17" 1.7.5028 || rc=$?
exit $rc

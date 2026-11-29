#!/bin/bash
# pool_on_root.sh - move SteveDesktop's run-clone pool (~/rm/runs/clones) off the 80 GiB ~/rm disk onto / (the WSL volume,
# 926 GB free on 2026-11-29). RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS. Rerunnable.
# Run in SteveDesktop's WSL as mandrake (uses sudo), with no run in the pool: `./pipe off all` and
# `./pipe stop <unit> --at-easy-spot` first (RUNBOOK "The run-clone pool lives on /").
#   1. refuses while a detached unit is active or a process works in the pool (its cwd there)
#   2. moves every clone to /home/mandrake/rm-pool/clones (mv across disks: copy, then remove the source)
#   3. makes the emptied ~/rm/runs/clones immutable, so a missing bind fails a run's clone instead of splitting the pool
#   4. installs rm-ssd-mount.sh (it binds the pool after it mounts ~/rm) and restarts rm-ssd-mount.service to bind now
# Every path that names ~/rm/runs/clones stays true: the bind keeps the path, only the disk under it changes.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
POOL=/home/mandrake/rm/runs/clones
SRC=/home/mandrake/rm-pool/clones
if mountpoint -q "$POOL"; then
    echo "already bound: $POOL is $(findmnt -n -o SOURCE --mountpoint "$POOL")"
else
    live=$(systemctl --user list-units --state=active --no-legend --plain 'rm-detached-*' | awk '{print $1}')
    [ -z "$live" ] || { echo "REFUSED: detached units are active (stop them at an easy spot first):"; echo "$live"; exit 2; }
    busy=""
    for p in /proc/[0-9]*; do
        c=$(readlink "$p/cwd" 2>/dev/null) || continue
        case "$c" in "$POOL"|"$POOL"/*) busy="$busy ${p#/proc/}:$c";; esac
    done
    [ -z "$busy" ] || { echo "REFUSED: processes work in the pool:$busy"; exit 2; }
    mkdir -p "$SRC"
    [ "$(stat -c %d "$SRC")" != "$(stat -c %d /home/mandrake/rm)" ] || { echo "REFUSED: $SRC is on the ~/rm disk"; exit 3; }
    shopt -s nullglob dotglob
    for c in "$POOL"/*; do
        echo "moving $(basename "$c") ($(du -sh "$c" | cut -f1))"
        mv "$c" "$SRC"/
    done
    shopt -u dotglob
    [ -z "$(ls -A "$POOL")" ] || { echo "REFUSED: $POOL is not empty after the move"; ls -A "$POOL"; exit 3; }
    sudo chattr +i "$POOL"
fi
sudo install -m 0755 "$H/rm-ssd-mount.sh" /usr/local/sbin/rm-ssd-mount.sh
sudo systemctl restart rm-ssd-mount.service
for i in $(seq 1 30); do mountpoint -q "$POOL" && break; sleep 1; done
mountpoint -q "$POOL" || { echo "FAILED: $POOL is not bound; journalctl -u rm-ssd-mount.service"; exit 4; }
n=0; for c in "$POOL"/*; do [ -d "$c/.git" ] && n=$((n + 1)); done
echo "bound: $POOL is $(findmnt -n -o SOURCE --mountpoint "$POOL"), $n clone(s), $(df -h --output=avail "$POOL" | tail -1 | tr -d ' ') free"

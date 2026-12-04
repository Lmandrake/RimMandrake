#!/bin/bash
# logs17_phase.sh <phase>: one phase of the two-game 1.7 log proof, run under that phase's game lock (game_lock.py run
# aims the environment at the held game). p1 Steve1 up+map, p2 Steve2 up+map, p3 drive Steve1, p4 drive Steve2 + readings.
set -o pipefail
cd /mnt/d/ClaudeWork/scratch/logs17/clone || exit 2
G=${RM_GAME_INSTANCE:-a}
source infrastructure/stevedesktop/testcentre_env.sh
[ "$G" = b ] && { export RM_GAME_INSTANCE=b; eval "$(python3 src/RimMandrake/Utils/game_instance.py env b)"; }
S="/mnt/c/Users/sjlewis/AppData/LocalLow/Ludeon Studios/RimWorld by Ludeon Studios"; B=/mnt/d/ClaudeWork/rimmandrake/instances/b
P=$(wslpath -w /mnt/d/ClaudeWork/scratch/logs17/steve/proof_logs.py)
show() {
  echo "== $1 game=$G $(date -u +%FT%TZ)"; python3 src/RimMandrake/Utils/log_route.py status
  for f in "$S/Logs.a/Player.log" "$S/Logs.a/Player-prev.log" "$B/Logs/Player.log" "$B/Logs/Player-prev.log"; do
    [ -f "$f" ] || { echo "absent  $f"; continue; }
    echo "$(TZ=UTC0 stat -c '%y %s' "$f" | cut -c1-19,36-) $f ports=[$(grep -a -o 'RimBridge\].*on port *[0-9]*' "$f" | grep -o '[0-9]*$' | sort -u | tr '\n' ' ')] tokenlines=$(grep -a -c 'Bridge token:' "$f") instances_b=$(grep -a -c 'instances.b' "$f") lines=$(wc -l < "$f")"
  done
}
case "$1" in
  p1|p2)
    show "$1-start"
    infrastructure/stevedesktop/rw_game.sh down; echo "down rc=$?"
    RW_UP_WAIT_S=3600 infrastructure/stevedesktop/rw_game.sh up --wait 2>&1 | tail -4; echo "up rc=$?"
    show "$1-up"
    python.exe "$P" map "$1-$G" 2>&1 | grep PROOF
    show "$1-map" ;;
  p3|p4)
    python.exe "$P" drive "$1-$G" 2>&1 | grep PROOF
    show "$1-end"
    A="$S/Logs.a/Player.log"; BL="$B/Logs/Player.log"
    echo "READINGS Steve1 log: 5174=$(grep -a -c 'on port 5174' "$A") token=$(grep -a -c 'Bridge token:' "$A") 5175=$(grep -a -c 'on port 5175' "$A") instances_b=$(grep -a -c 'instances.b' "$A") | Steve2 log: 5175=$(grep -a -c 'on port 5175' "$BL") 5174=$(grep -a -c 'on port 5174' "$BL") token=$(grep -a -c 'Bridge token:' "$BL")" ;;
esac

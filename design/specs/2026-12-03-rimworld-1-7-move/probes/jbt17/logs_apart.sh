#!/bin/bash
# logs_apart.sh <tag>: where each Steve game's Player.log and saves are, and whose port line each log holds.
A="/mnt/c/Users/sjlewis/AppData/LocalLow/Ludeon Studios/RimWorld by Ludeon Studios"; B=/mnt/d/ClaudeWork/rimmandrake/instances/b
echo "== $1 $(date -u +%FT%TZ)"
for f in "$A/Player.log" "$A/Logs/Player.log" "$A/Logs/Player-prev.log" "$B/Player.log" "$B/Logs/Player.log" "$B/Logs/Player-prev.log"; do
  [ -f "$f" ] || { echo "absent  $f"; continue; }
  echo "$(TZ=UTC0 stat -c '%y %s' "$f" | cut -c1-19,36-) $f ports=[$(grep -a -o 'RimBridge\].*on port *[0-9]*' "$f" | grep -o '[0-9]*$' | tr '\n' ' ')] savedata=[$(grep -a -o -i 'savedatafolder[^ ]*' "$f" | head -1)] JBT17=[$(grep -a -o 'JBT17_probe[_b]*' "$f" | sort -u | tr '\n' ' ')]"
done
echo "saves A: $(ls "$A/Saves" 2>/dev/null | grep -i jbt17 | tr '\n' ' ')"; echo "saves B: $(ls "$B/Saves" 2>/dev/null | grep -i jbt17 | tr '\n' ' ')"
cd ~/rm/runner; source infrastructure/stevedesktop/testcentre_env.sh; infrastructure/stevedesktop/rw_game.sh status | head -2; RM_GAME_INSTANCE=b infrastructure/stevedesktop/rw_game.sh status | head -2

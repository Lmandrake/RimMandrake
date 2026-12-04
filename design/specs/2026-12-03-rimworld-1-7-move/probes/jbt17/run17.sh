#!/bin/bash
# run17.sh <a|b> <save>: game down, FRESH staged 1.7 companion installed, GSS small list composed, game up, probe17.py.
set -o pipefail
G="$1"; SAVE="$2"
source ~/rm/runner/infrastructure/stevedesktop/testcentre_env.sh
if [ "$G" = b ]; then cd ~/rm/runner_b; export RM_GAME_INSTANCE=b; eval "$(python3 src/RimMandrake/Utils/game_instance.py env b)"; else cd ~/rm/runner; fi
echo "== $G at $(git log --oneline -1) $(date -u +%FT%TZ)"
GD=$(python3 -c "import sys; sys.path.insert(0,'src/RimMandrake/Utils'); import game_instance as g; print(g.game_dir())")
echo "install: $GD  $(head -1 "$GD/Version.txt")"
infrastructure/stevedesktop/rw_game.sh down; echo "down rc=$?"
T="$GD/BridgeTools/JawaBench/JawaBench.BridgeTools.dll"
mkdir -p "$(dirname "$T")" && cp -f /mnt/d/RimTest/testq/companion/JawaBench.BridgeTools.dll "$T.part" && mv -f "$T.part" "$T"; echo "companion installed rc=$? sha256=$(sha256sum "$T" | cut -c1-16)"
export MODCHECK_SKIP_DEPLOY=1 MODCHECK_STALE_KEEP_COMPOSED=1 WSLENV=${WSLENV:+$WSLENV:}MODCHECK_SKIP_DEPLOY:MODCHECK_STALE_KEEP_COMPOSED
python.exe src/RimMandrake/Utils/modcheck/cli.py compose GimmeSomeSlack 2>&1 | tail -3; echo "compose rc=$?"
RW_UP_WAIT_S=1800 infrastructure/stevedesktop/rw_game.sh up --wait 2>&1 | tail -5; echo "up rc=$?"
export WSLENV=${WSLENV:+$WSLENV:}RM_GAME_A_LOGDIR/p; python.exe "$(wslpath -w ~/jbt17/probe17.py)" "$SAVE" 2>&1; echo "PROBE rc=$?"

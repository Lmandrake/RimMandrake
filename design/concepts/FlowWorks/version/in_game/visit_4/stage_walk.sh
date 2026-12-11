#!/usr/bin/env bash
# stage_walk.sh NAME OUT_WIN -- the labelled walk save of FlowWorks visit 4 (0.2.0, stage in_game), on the calm site.
# Run INSIDE save_guard with --current-slot none (the game holds a quicktest map, never loaded from a file):
#   python3 src/RimMandrake/Utils/save_guard.py run --current-slot none --target NAME -- bash <this> NAME OUT_WIN
# The calm site (RM_TestSite_calm_v3, 250x250) is copied to a disposable name AFTER save_guard's snapshot, and the copy is
# loaded, so a wrong-slot save_game write can only hit the copy (save_guard.py, KEEPER_SAVES_HARDEN_WRONG_SLOT_WRITES).
# A fresh quicktest map came up RM_TheRot on 2026-12-07 04:3x PST, which walk_map.py refuses (water draws wrong there).
set -o pipefail
NAME="$1"; OUT_WIN="$2"
SAVES="$(python3 -c "import sys; sys.path.insert(0,'src/RimMandrake/Utils'); from game_paths import SAVES; print(SAVES)")"
BASE="FW_WALKBASE_${NAME}"
cp -n "$SAVES/RM_TestSite_calm_v3.rws" "$SAVES/$BASE.rws" || exit 2
python.exe -u src/RimMandrake/FlowWorks/northstar/walk_map.py --load "$BASE" --out "$OUT_WIN" --save-name "$NAME" 2>&1 | tr -d '\r'
rc=${PIPESTATUS[0]}
rm -f "$SAVES/$BASE.rws"
exit $rc

#!/usr/bin/env bash
# rehearse.sh: copy the live control store (read-only) into a scratch folder, apply the noon plan to the COPY, and run
# every starter of work in its dry or plan mode against the copy. It never writes the live store, a live unit, a timer
# or a game. Page: design/specs/2026-12-02-noon-holds-off/runbook.md (section 2 and section 3).
#
#   design/specs/2026-12-02-noon-holds-off/rehearse.sh [<scratch dir>]       # default: a new mktemp folder
#
# What it does, in order:
#   1. sqlite3 backup of ~/.local/state/rimmandrake/control/control.db (opened mode=ro) into <dir>/control.db;
#      copies of the ticket lane and Dispatch state folders into <dir> (the dry ticks read them);
#   2. points every program at the copy (RM_CONTROL_DB, RM_LIST_DISPATCH_DIR, RM_MATURATION_DISPATCH_DIR) and puts a
#      shim first on PATH: systemd-run (except --scope, which runs an outcome check in the foreground), ssh, codex,
#      claude, agy and gemini log the call to <dir>/shim_calls.log and fail, so nothing can start;
#   3. applies the plan to the copy (the one-mod rule first, then the pauses, the holds, the mod switches and the item
#      switches of ITEMS_TO_LIFT); the owner hold lifts write the copy only (no ledger note);
#   4. runs the starters dry; each output is <dir>/out/<starter>.txt.
# The Claude start pause lives in src/RimMandrake/rimflow/list_dispatch.json, not in the store: the script turns it off
# in this clone's file and restores the file at the end (git checkout), so run it in a clean clone.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
R="${1:-$(mktemp -d -t noon-rehearsal-XXXX)}"
LIVE="$HOME/.local/state/rimmandrake/control/control.db"
STATE="${RM_DISPATCHER_STATE_LIVE:-/mnt/d/ClaudeWork/rimmandrake/dispatcher}"
mkdir -p "$R/out" "$R/shim"
cd "$REPO" || exit 2
if ! git diff --quiet -- src/RimMandrake/rimflow/list_dispatch.json; then
  echo "REFUSED: src/RimMandrake/rimflow/list_dispatch.json has local changes; run in a clean clone"; exit 2
fi
python3 - "$LIVE" "$R/control.db" <<'EOF' || exit 3
import pathlib, sqlite3, sys
src = sqlite3.connect(pathlib.Path(sys.argv[1]).as_uri() + "?mode=ro", uri=True)
dst = sqlite3.connect(sys.argv[2])
src.backup(dst)
dst.close(); src.close()
print("copied the live store (read-only) to", sys.argv[2])
EOF
cp -a "$STATE/maturation" "$R/maturation" 2>/dev/null || mkdir -p "$R/maturation"
cp -a "$STATE/list_dispatch" "$R/list_dispatch" 2>/dev/null || mkdir -p "$R/list_dispatch"
export RM_CONTROL_DB="$R/control.db" RM_CONTROL_SNAPSHOT_NO_AUTO=1
export RM_LIST_DISPATCH_DIR="$R/list_dispatch" RM_MATURATION_DISPATCH_DIR="$R/maturation"
cat > "$R/shim/systemd-run" <<EOS
#!/usr/bin/env bash
for a in "\$@"; do [ "\$a" = "--scope" ] && exec /usr/bin/systemd-run "\$@"; done
echo "\$(date -Is) REHEARSAL SHIM REFUSED: systemd-run \$*" >> "$R/shim_calls.log"; exit 97
EOS
for b in ssh codex claude agy gemini; do
  printf '#!/usr/bin/env bash\necho "$(date -Is) REHEARSAL SHIM REFUSED: %s $*" >> "%s/shim_calls.log"; exit 97\n' "$b" "$R" > "$R/shim/$b"
done
chmod +x "$R"/shim/*
export PATH="$R/shim:$PATH"
L=src/RimMandrake/rimflow
python3 -c "import sys; sys.path.insert(0,'$L'); import control as C; assert not C.is_live(), 'LIVE STORE'; print('store:', C.db_path())" || exit 9
WHY="noon rehearsal on a copy: his ruling of 9:28 AM PST 2026-12-02, only Ignition advances"
TEXT="His ruling of 9:28 AM PST 2026-12-02: only one mod advances at first, Ignition; no other game content; art is exempt and runs on its own schedule; all pipeline work runs on every machine with game access. A mod's game work waits until he or the Conductor adds the mod to the advancing list."
HOLDS="${HOLDS:-Cauldron Contagion FeverWood GelatinousSlime Graffiti LeaningScrub PyrelandsMechanics Stillsand}"
OFFS="${OFFS:-ColdStorage DirectSun FlowWorks GimmeSomeSlack Ignition MachineLooks PyrelandsMechanics WreckedMachines}"
ITEMS_TO_LIFT="${ITEMS_TO_LIFT:-}"
{
  ./pipe set mod_pipeline.advancing '["Ignition"]' --why "$WHY"
  ./pipe set ticket_lane.game_work_pause.advancing_mods '["Ignition"]' --why "$WHY"
  python3 $L/list_dispatch.py pause game on --why "$TEXT"
  python3 $L/list_dispatch.py pause off --why "$WHY"
  python3 $L/list_dispatch.py pause claude off --why "$WHY"
  ./pipe on stage:in_game --why "$WHY"
  for M in $HOLDS; do
    python3 -c "import sys; sys.path.insert(0,'$L'); import control as C; assert not C.is_live(); C.lift_owner('$M', per_ruling=C.CONDUCTOR_LIFT, why='$WHY'); print('lifted on the copy: $M')"
  done
  for M in $OFFS; do ./pipe on "$M" --why "$WHY"; done
  for I in $ITEMS_TO_LIFT; do ./pipe on "item:$I" --why "$WHY: its run has ended"; done
  ./pipe show
} > "$R/out/apply.txt" 2>&1
run() { local name=$1; shift; ( echo "\$ $*"; timeout 1500 "$@"; echo "rc=$?" ) > "$R/out/$name.txt" 2>&1; }
run mat_tick   python3 $L/maturation_dispatch.py tick &
run mat_next   python3 $L/maturation_dispatch.py next --within 30m &
run lane_tick  python3 $L/list_dispatch.py tick &
run offer      python3 $L/list_home.py offer &
run red        python3 $L/red_dispatch.py tick &
run codex      python3 $L/codex_lane.py status &
run gemini     python3 $L/gemini_worker.py select &
run router     python3 $L/work_router.py plan &
wait
for I in ${SEND_SAMPLES:-}; do
  run "send_$I" python3 $L/work_router.py send "$I" --provider codex --host Archmagi --dry-run
done
git checkout -- src/RimMandrake/rimflow/list_dispatch.json
echo "outputs: $R/out"; grep -h "would_launch\|WILL START" "$R/out/mat_tick.txt" "$R/out/mat_next.txt" | head -40

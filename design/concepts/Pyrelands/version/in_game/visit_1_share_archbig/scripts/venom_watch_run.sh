#!/bin/bash
# reload the site, then the flamefang_venom chain under venom_watch.py (ArchBig share run)
cd "$(dirname "$0")/../../../../../../.."
V=design/concepts/Pyrelands/version/in_game/visit_1_share_archbig; E=$V/evidence; TAG=${1:-watch}
export RM_GAME_INSTANCE=a RM_HOST_GUARD_GEN=1802 AGENT_SEAT=BENCH RM_BRIDGE_LINEAGE=pyre020v1_share_archbig VENOM_WATCH_LOG=$(wslpath -w $E)\\venom_watch_$TAG.jsonl
export WSLENV="$WSLENV:RM_GAME_INSTANCE:RM_HOST_GUARD_GEN:AGENT_SEAT:RM_BRIDGE_LINEAGE:VENOM_WATCH_LOG"
F="safe.directory\|dubious\|non-local\|add an exception"
python.exe src/RimMandrake/Pyrelands/northstar_site.py --site 1 --fingerprint 417df172fdb5e402 --tag v020v1small --reload-only --tile 190 --map-id 1 --out $E/site_reload.json 2>&1 | tr -d '\r' | grep -v "$F" > $E/reload_venom_$TAG.log || exit 3
python.exe $V/scripts/venom_watch.py run --mod Pyrelands --plan src/RimMandrake/Pyrelands/northstar_plan.py --no-record --chains flamefang_venom --out $E/pv1s_flamefang_venom_$TAG.json 2>&1 | tr -d '\r' | grep -v "$F" > $E/run_flamefang_venom_$TAG.log
exit ${PIPESTATUS[0]}

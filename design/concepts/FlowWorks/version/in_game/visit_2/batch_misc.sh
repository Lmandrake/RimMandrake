#!/bin/bash
# batch_misc.sh: the visit's checks that are neither a concept scene nor an extension chain, through run_row.py (visit 14's set, visit 1 paths)
cd "$(dirname "$0")/../../../../../.."
V=design/concepts/FlowWorks/version/in_game/visit_2
R="python3 $V/run_row.py"
N=src/RimMandrake/FlowWorks/northstar
site() { python.exe -u $V/load_site.py calm "$V/evidence/$1" | head -1 | cut -c1-120; }
for t in "$@"; do case $t in
 sc_ways_out) site calm_misc_ways.log; $R sc_ways_out --timeout 520 --site-log $V/evidence/calm_misc_ways.log 'verified=True' -- python.exe -u $N/live_session.py --only B0,B4 --no-owner-save --out-dir 'design\concepts\FlowWorks\version\in_game\visit_2\evidence\ls_b4' | head -1;;
 sc_pit_crowd) site calm_misc_crowd.log; $R sc_pit_crowd --timeout 520 --site-log $V/evidence/calm_misc_crowd.log 'verified=True' -- python.exe -u $N/pit_crowd_live.py --out OUT | head -1;;
 sc_hung_bridge) site calm_misc_hung.log; $R sc_hung_bridge --timeout 520 --site-log $V/evidence/calm_misc_hung.log 'verified=True' -- python.exe -u $N/suspension_bridge_proof.py OUT --only posts,under | head -1;;
 LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE) site calm_misc_sluice.log; $R LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE --timeout 300 --site-log $V/evidence/calm_misc_sluice.log 'verified=True' -- python.exe -u $N/live_sluice_panel_seal.py OUT | head -1;;
 sc_canal_fire) $R sc_canal_fire --timeout 520 -- python.exe -u $N/x10_canal_fire_live.py --out OUT | head -1;;
 sc_tar_sheet_fire) $R sc_tar_sheet_fire --timeout 520 -- python.exe -u $N/tar_sheet_fire_live.py --out OUT | head -1;;
 *) echo "UNKNOWN $t";;
esac; done

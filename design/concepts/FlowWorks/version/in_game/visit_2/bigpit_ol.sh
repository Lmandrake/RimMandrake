#!/bin/bash
# bigpit_ol.sh: OL_OWNER_LOOK_READS on evening_20261113 (visit 1's route): the calm site loaded and checked, big_pit_scene's
# BP0..BP6 series planned, staged, filled and verified, then owner_look_regressions.py --acts through run_row.py.
cd "$(dirname "$0")/../../../../../.."
V=design/concepts/FlowWorks/version/in_game/visit_2
B='design\concepts\FlowWorks\version\in_game\visit_2\evidence\bigpit'
mkdir -p $V/evidence/bigpit
python.exe -u $V/load_site.py calm "$V/evidence/bigpit_calm_site.log" 2>&1 | tr -d '\r' | head -1 | cut -c1-160
for s in plan stage fill verify; do
  python.exe -u src/RimMandrake/FlowWorks/northstar/big_pit_scene.py "$B" $s 2>&1 | tr -d '\r' | grep -E "^TOTALS" | sed "s/^/$s /"
done
python3 $V/run_row.py OL_OWNER_LOOK_READS --timeout 530 --tier evening_20261113 --site-log $V/evidence/bigpit_calm_site.log 'verified=True' -- python.exe -u src/RimMandrake/FlowWorks/northstar/owner_look_regressions.py "$B\\ol" --plan "$B\\scene_plan.json" --acts 2>&1 | head -12 | cut -c1-220

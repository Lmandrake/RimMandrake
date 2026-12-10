#!/bin/bash
# the driver's visual half (judge_cli.py) over each named result JSON of this visit: judge_all.sh <label>...
cd "$(dirname "$0")/../../../../../../.."
V=design/concepts/Pyrelands/version/in_game/visit_1
for l in "$@"; do
  timeout 1500 python3 src/RimMandrake/Utils/northstar_driver/judge_cli.py $V/evidence/pv1_$l.json --jobs 6 > $V/evidence/judge_$l.log 2>&1
  echo "JUDGED $l rc=$? $(date '+%T')" >> $V/evidence/judge.log
done

#!/bin/bash
# exp.sh <tag> <scene> [extra args...]: run one concept scene straight to evidence/<scene>_<tag>_<stamp>.json (an experiment
# or a planted reading, not a visit row) and print its rows
cd "$(dirname "$0")/../../../../../.."
E=design/concepts/FlowWorks/version/in_game/visit_1/evidence
tag=$1; scene=$2; shift 2
ts=$(date +%Y%m%dT%H%M%S); base=$E/${scene#scene_}_${tag}_$ts
timeout 520 python.exe -u src/RimMandrake/FlowWorks/northstar/concept_scenes.py --scene "$scene" --out "$(wslpath -w $base.json)" "$@" > $base.log 2>&1
echo "$scene $tag rc=$? -> $base.json"
python3 - "$base.json" <<'PY'
import json, sys
try:
    d = json.load(open(sys.argv[1]))
except Exception as e:
    print('  no json:', e); sys.exit()
for r in d.get('rows', []):
    print('  ', r['id'], r['status'], r['detail'][:330])
if d.get('error'): print('  ERR', str(d['error'])[:300])
PY

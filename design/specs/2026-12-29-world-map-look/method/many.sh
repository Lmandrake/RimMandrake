#!/bin/bash
# many.sh <Look> <view>...: composed views of one look, one at a time (JOBS=2: two) -> $WLOOK/out_<Look>_<view>.png and small copies /tmp/v_<Look>_<view>.jpg
HERE=$(cd "$(dirname "$0")" && pwd); cd "${WLOOK:?set WLOOK to the work folder of the world map looks}"; export PYTHONPATH="$HERE"; L=$1; shift
printf '%s\n' "$@" | xargs -P ${JOBS:-1} -I{} sh -c "/home/mandrake/.cache/wlook-venv/bin/python '$HERE/run.py' {} $L out_${L}_{}.png && python3 -c \"
from PIL import Image
Image.open('out_${L}_{}.png').resize((1900,1153)).save('/tmp/v_${L}_{}.jpg',quality=90)\""

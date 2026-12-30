#!/bin/bash
HERE=$(cd "$(dirname "$0")" && pwd); cd "${WLOOK:?set WLOOK to the work folder of the world map looks}"; export PYTHONPATH="$HERE"
for s in ${2:-fever red}; do /home/mandrake/.cache/wlook-venv/bin/python "$HERE/run.py" $s $1 out_$1_$s.png & done; wait
python3 -c "
from PIL import Image
for s in '${2:-fever red}'.split(): Image.open(f'out_$1_{s}.png').resize((1900,1153)).save(f'/tmp/v_$1_{s}.jpg',quality=90)"

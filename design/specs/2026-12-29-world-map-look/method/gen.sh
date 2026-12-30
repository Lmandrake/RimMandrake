#!/bin/bash
# gen.sh <key> <shot> <in.png> <out.png>
HERE=$(cd "$(dirname "$0")" && pwd); cd "${WLOOK:?set WLOOK to the work folder of the world map looks}"; export PYTHONPATH="$HERE"
P=$(python3 -c "
import sys;from prompts import *;from PIL import Image
w,h=Image.open('$3').size;print(KEEP.format(w=w,h=h)+L['$1'])")
python3 ~/dev/MandrakeWorkflows/skills/generating-images/scripts/codex_image.py edit --image "$3" --prompt "$P" --out "$4" --job-name "World look: $1 $2" --force > log_$1_$2.txt 2>&1; echo "$1 $2 rc=$?"

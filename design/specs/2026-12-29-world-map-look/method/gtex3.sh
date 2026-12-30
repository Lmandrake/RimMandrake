#!/bin/bash
# gtex.sh <style> <name>
HERE=$(cd "$(dirname "$0")" && pwd); cd "${WLOOK:?set WLOOK to the work folder of the world map looks}"; export PYTHONPATH="$HERE"
P=$(python3 -c "
from texprompts import *
print(SHEET3+S['$1'] if '$2'=='Sheet3' else SHEET2+S['$1'] if '$2'=='Sheet2' else SHEET+S['$1'] if '$2'=='Sheet' else BASE+(T2 if '$1'=='relief' else T)['$2']+' '+S['$1']+(OVER if '$2' in('FeverWood','Greentide') else ''))")
GPT_DOOR_IMAGE_MODEL=gpt-6.2-sol python3 ~/dev/MandrakeWorkflows/skills/generating-images/scripts/codex_image.py generate --prompt "$P" --out tex/$1_$2.png --job-name "World texture: $1 $2" --force > log_tex_$1_$2.txt 2>&1; echo "$1 $2 rc=$?"

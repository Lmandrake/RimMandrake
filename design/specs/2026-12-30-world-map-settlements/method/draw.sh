#!/bin/bash
# draw.sh <town|ground|seal> <name|0..2> [suffix]   one picture from the picture model, through the one Codex door
cd /mnt/d/ClaudeWork/art/world-map-settlements-2026-12-30/work
P=$(PYTHONPATH=../method python3 -c "
from prompts import *
k,n='$1','$2'
print(TOWN.format(d=D[n]) if k=='town' else (ground2(n) if n in G2 else ground(int(n))) if k=='ground' else seal(int(n)))")
case $1 in town) I="--image plan_$2.png --image style.png";; ground) I="--image style.png";; seal) I="--image emblems_$2.png";; esac
python3 ~/dev/MandrakeWorkflows/skills/generating-images/scripts/codex_image.py edit $I --prompt "$P" --out raw_$1_$2$3.png --job-name "World map settlements: $1 $2" --force > log_$1_$2$3.txt 2>&1; echo "$1 $2 rc=$?"

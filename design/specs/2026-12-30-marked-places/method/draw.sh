#!/bin/bash
# draw.sh sheet|spent|sarlacc <image> <out.png>   one sheet from the picture model, through the one Codex door
cd "$(dirname "$0")"
python3 ~/dev/MandrakeWorkflows/skills/generating-images/scripts/codex_image.py edit --image "$2" --prompt "$(python3 prompts.py "$1")" --out "$3" --job-name "World map: marked places, $1" --force

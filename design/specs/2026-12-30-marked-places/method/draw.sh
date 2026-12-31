#!/bin/bash
# draw.sh sheet|spent|sarlacc|kiln|again:<kind>,<kind>.. <image> <out.png>   one sheet from the picture model, through the one Codex door
prompt="$(python3 "$(dirname "$0")/prompts.py" "$1")" || exit 1
python3 ~/dev/MandrakeWorkflows/skills/generating-images/scripts/codex_image.py edit --image "$2" --prompt "$prompt" --out "$3" --job-name "World map: marked places, $1" --force

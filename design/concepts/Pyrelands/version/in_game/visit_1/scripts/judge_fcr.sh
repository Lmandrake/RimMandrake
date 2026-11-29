#!/bin/bash
# blind GPT judge of one fire_catches run's four captures: judge_fcr.sh <label>  -> evidence/judges/<label>.txt
cd "$(dirname "$0")/../../../../../../.."
V=design/concepts/Pyrelands/version/in_game/visit_1
M=$(grep -o 'D:\\\\ClaudeWork\\\\rimmandrake\\\\fire_catches\\\\[0-9_]*' $V/evidence/run_$1.log | head -1 | sed 's/\\\\/\//g;s/D:/\/mnt\/d/')
args=$(python3 -c "
import json;m=json.load(open('$M/manifest.json'));print(' '.join('-i /mnt/d/'+s['path'][3:].replace(chr(92),'/') for s in m['shots']))")
timeout 900 python3 src/RimMandrake/Utils/gpt_consult.py --lockdown --out $V/evidence/judges/$1.txt $args "Four captures of one part of a RimWorld map, in time order (frame 1 first, frame 4 last), taken about 1, 6, 12 and 24 game hours after one small fire was started in open grass. Judge only what you see. Question: do the frames show a grass fire that runs across the field as a narrow moving front (a line of flame) with a burned trail behind it? Answer NO if instead the fire floods the whole area at once, if it stands still in one place, or if it is scattered spot fires with no front. Reply exactly: VERDICT: YES or NO / CONFIDENCE: high|medium|low / FRAME NOTES: one line per frame / WHY: one or two sentences." 2>&1 | grep -m1 "VERDICT:"

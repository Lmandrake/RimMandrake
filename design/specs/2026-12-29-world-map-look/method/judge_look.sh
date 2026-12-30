#!/bin/bash
# judge_look.sh <Look> <painting key> <what the look is>: a judge that made none of the pictures compares the composed views with the painting -> judge_<Look>.md
HERE=$(cd "$(dirname "$0")" && pwd); R=$HERE/../../../..; I=${WLOOK:?set WLOOK}/../img; L=$1
cat > /tmp/jq_$L.txt <<Q
You did not make these pictures. They show the world map of a science-fiction desert-world video game. The owner says of the map today: "they look a bit cartoonish right now".
Picture 1 and 2 = the map TODAY, view A (forest) and view B (coast).
Picture 3 and 4 = the AIM: a painting of the look "$3", view A and view B.
Picture 5 and 6 = the look "$3" put together from real texture files as the game would draw them, view A and view B.
Picture 7 to 12 = six more places of the same planet in the same textures. They have a plain blue sea and no painting to compare with.
The marks with black outlines, the white map names, the dark panel and the sea are not part of the work: do not judge them. Two small islands and the sea ice are not drawn. Snow does not exist by the sea; the far night side has real ice (grey-white, and deep blue).
Answer in this form, short and concrete:
1. TEXTURES AGAINST THE AIM: does picture 5 and 6 keep the character of the painting (kind of light, material, calm, colour)? What differs most?
2. LESS CARTOONISH THAN TODAY: yes or no, with the reason.
3. NEIGHBOURS: name each pair of neighbouring lands in pictures 5 to 12 that a player could not tell apart at a glance, with the picture and the place.
4. REPEATS AND SEAMS: name each place where a pattern visibly repeats or a straight cut shows, with the picture and the place.
5. PLACES: do ruins, caves, pools and other small places read, and does one look wrong?
6. FAULTS: the worst three faults, each with picture, place and the repair. Say for each whether it BLOCKS (a player would call the map broken or ugly) or is POLISH.
7. VERDICT: PASS or FAIL. PASS = no fault blocks, the look is clearly less cartoonish than today, and it keeps the character of the aim.
Q
a=(); for p in $I/today_fever.jpg $I/today_red.jpg $I/paint_$2_fever.jpg $I/paint_$2_red.jpg $(for v in fever red cathedral rot sump night cauldron forge; do echo /tmp/v_${L}_$v.jpg; done); do a+=(-i "$p"); done
python3 $R/src/RimMandrake/Utils/picture_judge.py --prompt-file /tmp/jq_$L.txt "${a[@]}" --name "World map look $L" --out $HERE/judge_$L.md

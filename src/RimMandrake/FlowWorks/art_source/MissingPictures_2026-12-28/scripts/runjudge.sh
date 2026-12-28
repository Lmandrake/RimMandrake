#!/bin/bash
# runjudge.sh NAME "what they are" picture... (after A_family)
cd "$(dirname "$0")/judge" || exit
n=$1
what=$2
shift 2
{ cat ask.md && echo "$what"; } > "ask_$n.md" || exit

a=(-i A_family.png)
for p in "$@"; do a+=(-i "$p.png"); done
python3 /home/mandrake/rm/bench/src/RimMandrake/Utils/picture_judge.py --prompt-file "ask_$n.md" "${a[@]}" --out "ans_$n.md" > "log_$n.txt" 2>&1
rc=$?
echo "$n rc=$rc"
tail -1 "log_$n.txt"
if (( rc != 0 )); then exit "$rc"; fi
cat "ans_$n.md"

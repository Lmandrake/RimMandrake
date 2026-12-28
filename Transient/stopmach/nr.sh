#!/bin/bash
# nr.sh W FILE:line,line ... : +-W lines around
W=$1; shift; cd /home/mandrake/rm/runs/clones/RIMMANDRAKE_RIMMANDRAKE_STOP_THE_MACHINERY_THE_DIAGNOSIS.det/src/RimMandrake
for a in "$@"; do f=${a%%:*}; for l in $(echo ${a#*:}|tr , ' '); do echo "== $f:$l"; s=$((l-W)); [ $s -lt 1 ] && s=1; sed -n "${s},$((l+W))p" $f; done; done

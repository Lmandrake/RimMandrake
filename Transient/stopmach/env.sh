export S=/mnt/d/ClaudeWork/scratch/stopmach; export PYTHONPATH=$S; cd /home/mandrake/rm/runs/clones/RIMMANDRAKE_RIMMANDRAKE_STOP_THE_MACHINERY_THE_DIAGNOSIS.det; R=src/RimMandrake/rimflow; U=src/RimMandrake/Utils
cutf(){ python3 $S/cutf.py "$@"; }; rmf(){ python3 $S/rmf.py "$@"; }; rt(){ bash $S/rt2.sh "$@"; }
wip(){ git commit --no-verify -qm "WIP $1 (local only)" -- src .claude infrastructure design skills; }
ff(){ for x in "$@"; do echo "== $x"; grep -hE "^ *(FAIL|FAILED|not caught)|^[A-Za-z.]*Error|^ .*Error[:(]|line [0-9]+, in |NOT CAUGHT" /tmp/rt2/*selftest_$x.py.log | sed 's#.*/src/RimMandrake/##' | cut -c1-${W:-420} | awk '!s[$0]++' | head -${N:-14}; done; }
rr(){ local l=(); for x in "$@"; do if [ -f $R/selftest_$x.py ]; then l+=($R/selftest_$x.py); else l+=($(ls $U/selftest_$x.py)); fi; done; rt "${l[@]}" 2>&1 | grep -E "^== RED|^green" | sed 's#src/RimMandrake/##'; }

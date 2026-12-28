# f.sh test...: per red log: the failing lines
for t in "$@"; do f=$(ls /tmp/rt/*_selftest_$t.py.log 2>/dev/null | head -1); echo "=== $t"; grep -aE "FAIL|Error|^XX|line [0-9]+, in" $f | sed "s#/home/mandrake/rm/runs/clones/[^/]*/src/RimMandrake/##g; s/^ *File //" | tail -${L:-7} | command cut -c1-${C:-330}; done

# rt.sh [-j N] files... : run selftests in parallel, print only the reds with their last lines
J=6; [ "$1" = -j ] && { J=$2; shift 2; }
export RTD=${RTD:-/tmp/rt2};mkdir -p ${RTD:=/tmp/rt2}; rm -f $RTD/*.rc
printf '%s\n' "$@" | xargs -P $J -I{} sh -c 'n=$(echo {} | tr / _); timeout 900 python3 {} > $RTD/$n.log 2>&1; echo $? > $RTD/$n.rc'
g=0; for f in "$@"; do n=$(echo $f | tr / _); r=$(cat $RTD/$n.rc 2>/dev/null); if [ "$r" = 0 ]; then g=$((g+1)); else echo "== RED($r) $f"; grep -E "FAIL|Error|error:|XX" $RTD/$n.log | tail -${L:-4} | cut -c1-260; fi; done; echo "green $g of $#"

#!/bin/bash
# snapshot of the working tree as refs/backup/wip-<time>, no effect on index or tree
export GIT_INDEX_FILE=/tmp/snap.idx; cp .git/index $GIT_INDEX_FILE; git add -u . ; git add src design infrastructure 2>/dev/null
t=$(git write-tree); c=$(git commit-tree $t -p HEAD -m "wip snapshot"); git update-ref refs/backup/wip-$(date +%H%M) $c; echo $c; rm -f $GIT_INDEX_FILE

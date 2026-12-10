#!/bin/bash
export REPO=/home/mandrake/rm/runs/clones/RIMMANDRAKE_WIDEN_BACK_VIEWS_DRAWN_NARROWER_THAN_FRONT.det ROWS=/mnt/d/ClaudeWork/scratch/nsw/r1210/regen_rows.json WORK=/mnt/d/ClaudeWork/scratch/nsw/r1210/work
S=/mnt/d/ClaudeWork/scratch/nsw/r1210
python3 $S/nsw.py gen VulptexYoung --extra "A young crystal fox: from behind, its haunches and the base of its big crystal tail are as wide as the chest ruff in image 1; the tail hangs down behind, between the hind legs." > $S/gen_VulptexYoung.log 2>&1 &
python3 $S/nsw.py gen RM_SootgrazerYoung --extra "From behind, the rump and haunches are as broad and as tall as the shoulders seen from the front in image 1." > $S/gen_RM_SootgrazerYoung.log 2>&1 &
python3 $S/nsw.py gen RM_SullethVariant --extra "The head is lowered, grazing, so from behind we see mostly the rump; the hind legs stand as far apart as the forelegs in image 1." > $S/gen_RM_SullethVariant.log 2>&1 &
python3 $S/nsw.py gen RM_Fessu --extra "It is a thin flat crystal fish seen edge-on from directly behind: the tail fin points up and down, and the side fins spread as wide as in image 1." > $S/gen_RM_Fessu.log 2>&1 &
wait
tail -n 2 $S/gen_*.log

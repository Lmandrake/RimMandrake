# RIMMANDRAKE_FIX_IGNITION_SMOKE_SIX_FAULTS_BEFORE_HIS_SECOND_LOOK

## spec
The staging of his second look at Ignition 0.1.0 (item RIMMANDRAKE_STAGE_IGNITION_MIDDAY_SAVE_FOR_HIS_SECOND_LOOK)
found six faults of the smoke drawing at midday: no smoke on a paused fresh load; hard seams every 17 cells; full
grass smoke as one flat pink sheet; darker paints read as orange glow; a hard edge where two smoke kinds meet; tar
smoke as a faint brown stain. Repair them in one run, test first, then stage the second-look save again.

## verify
Each fault has a check that is red on the parent commit and green on the fix. One live scene on a free game, with a
fresh judge beside the game (`judge_beside.py`).

## criteria
The six checks are green on main; the save `IGNITION_0.1.0_SECOND_LOOK.rws` is staged again on the fixed build.

## refs
file: src/RimMandrake/Ignition/Source/Kernel/RM_SmokePaint.cs

## spec
Make the Pyrelands 0.2.0 walk ready on ArchSmall before the owner opens the save.
The order is the Conductor's brief for this item (detached launch, 2026-11-29).

1. Check that ArchSmall's Mods folder holds the walk build of Pyrelands (commit 720a3efbce, the small list).
2. Load `PYRELANDS_0.2.0_VISIT1_WALK_SIGNED.rws`; take and read one zoomed capture of each of the 16 creature pens.
3. Take and read one zoomed capture of each station 1 to 7; compare with the visit_1 walk evidence and the sign text.
4. Load `PYRELANDS_0.2.0_VISIT1_WALK_SIGNED_SMOKE.rws`; run the clock until the smoke fades in; the capture shows
   haze, the colonist in the open carries the breathing hediff, the colonist in the sealed room does not.
5. Load the walk savegame again, paused, camera at station 1, no hostile; release ArchSmall.
6. Write `design/concepts/Pyrelands/version/walk_stage.json`.

## verify
`python3 src/RimMandrake/Utils/walk_stage.py Pyrelands --game ArchSmall` reads READY (seen NOT READY at 4:15 PM PST
2026-11-29: no walk_stage.json). Each pen and station has one capture that was looked at, with a verdict.

## criteria
walk_stage.py reads READY; 16 pens and 7 stations have read captures; smoke shows in the companion savegame.

## refs
new: design/concepts/Pyrelands/version/walk_stage.json
file: design/concepts/Pyrelands/version/small_list.json

# RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_PEBBLES_UNDER_GRASS

## Problem
In Ignition's walk look arrival 1 run 6 (`design/concepts/Ignition/version/walk_brief/walk_look_arrival_1.json`, capture folder `/mnt/d/ClaudeWork/rimmandrake/showings/walk_look_Ignition_20261214_100813_rm_walk_look_ignition_1797271685`), pass 1 flagged a defect at Station 5 Incoming fire:

- Tile: `look/05_Incoming_fire/t03_x65_z64.png`, cells `73,67,4,3` (about `x75, z68`)
- Pass 1 claim: "faint stray dark ring outline on grass: A faint thin dark ring, about half a cell wide and with no fill, shows among the grass in the upper middle of the tile (about x75 z68). It looks like a stray outline drawn on the patch."

Forensic inspection of the save (`/mnt/d/ClaudeWork/rimmandrake/instances/b/Saves/IGNITION_0.2.0_WALK_REBUILT_20261214_101009.rws`) confirms zero Ignition things, marks, filth, or buildings exist at `(75, 68)` or anywhere in `x 73..77, z 66..70` — only `Plant_TallGrass` on vanilla `Soil`. A close crop of `look/05_Incoming_fire/t03_x65_z64.png` around `(75, 68)` shows a vanilla RimWorld `Soil` `TerrainScatter` pebble drawn below `LowPlant`, with grass blades covering its interior so only its rounded dark-rimmed pebble outline peeks through the tuft.

`src/RimMandrake/rimflow/walk_look.py` line 271 already calibrates the judge against vanilla terrain scatter pebbles "on bare soil, a pit floor or partly under a pipe", but does not yet mention pebbles partly under grass/plants whose blades cover the center and leave a faint rounded outline.

## Proposed fix
Extend the vanilla terrain scatter pebble calibration sentence in `src/RimMandrake/rimflow/walk_look.py` (and `design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md` + `src/RimMandrake/rimflow/selftest_walk_look.py`) to note that terrain scatter pebbles also appear partly under grass (`partly under grass`), where blades can cover the stone's middle so only a faint rounded rim outline shows.

## Acceptance test
`python3 src/RimMandrake/rimflow/selftest_walk_look.py` passes with a regression case verifying `walk_look.py` includes the `partly under grass` pebble calibration.

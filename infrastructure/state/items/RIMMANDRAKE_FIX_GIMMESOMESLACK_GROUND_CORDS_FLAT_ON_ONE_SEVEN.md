# RIMMANDRAKE_FIX_GIMMESOMESLACK_GROUND_CORDS_FLAT_ON_ONE_SEVEN

Found by `RIMMANDRAKE_EXPLORE_MODS_ON_ONE_SEVEN_PAST_ONE_MOD_RULE_JUDICIOUSLY` (probe 1,
`design/specs/2026-12-03-rimworld-1-7-move/probe_results.md`).

## spec
On RimWorld 1.7.5028, Gimme Some Slack's ground cords draw as flat dark lines. 1.6 drew rust flecks at walk station 1
and stripes at stations 15 and 39 of the 0.3.0 walk save. Overhead spans, poles, plugs, knots, sparks and switches
draw right on 1.7.

The far-zoom LOD material is ruled out: with the GSS `lod` setting off and the camera close (rootSize 9), station 1
still draws flat (Steve1, 2026-12-03).

Two theories are open:
- The strand texture gets `wrapMode = Repeat` after it loads (`src/RimMandrake/GimmeSomeSlack/Source/CordMaterials.cs`,
  lines 161, 180, 313 and 400). 1.7's Waylith sampler may ignore that late change. Then `u` past 1 (`RibbonInto` in
  `SectionLayer_RM_MessyCords.cs`) clamps to the edge column of the texture. [guess ~70%]
- The `v` axis lands on a flat row of the texture.

The station 15 close capture shows shading across the width of the cord and none along its length. That fits the first
theory. The fix must hold on 1.6 and on 1.7.

## verify
Load `GSS_030_WALK_17PROBE_NODBH` on a 1.7 game (Steve1 has it). That save is the 0.3.0 walk save with the Dubs Bad
Hygiene `Area_WaterClean` node removed, because Dubs Bad Hygiene is not installed on Steve1. Then run
`design/specs/2026-12-03-rimworld-1-7-move/probes/load1_a.py <Utils path> shots` under Windows `python.exe`, after
`. infrastructure/stevedesktop/testcentre_env.sh`. The script sets lod off and takes close captures of stations 1, 15
and 39. Take a warm-up capture first. Run the same captures on a 1.6 game.

## criteria
- On 1.7: rust flecks at station 1, and stripes at stations 15 and 39, as in the 1.6 walk captures. Today this check is
  red.
- On 1.6: the captures do not change.

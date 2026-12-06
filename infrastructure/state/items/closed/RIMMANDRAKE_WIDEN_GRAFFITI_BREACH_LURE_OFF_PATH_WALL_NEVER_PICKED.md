# RIMMANDRAKE_WIDEN_GRAFFITI_BREACH_LURE_OFF_PATH_WALL_NEVER_PICKED

Graffiti breach bias: a warning glyph on a wall away from the raiders' breach path is almost never picked (1 of 13 reads); the lure keeps vanilla's path-relative IsWorthBreachingBuilding gate

## refs
- bar `inv_breach_bias` ("Raiders bias toward breaching at a warning/taunt mark", `design/concepts/Graffiti/version/build_state.md`), check `sc_breach_pick_read` (`design/concepts/Graffiti/version/test_table.json`), scene contract in `design/concepts/Graffiti/scenes.json` (glyph "on its wall away from the straight path"; expect "bias on picks the glyph's wall").
- `src/RimMandrake/Graffiti/Source/BreachBiasHook.cs` (`FindEligibleBuildingNear`), probe `RM_GraffitiProof.BreachPick` in `src/RimMandrake/Graffiti/Source/RM_GraffitiProof_Bundle.cs`.
- Evidence (ArchSmall, graffiti_solo, deployed mod hash sha256:0742ae21.., build f87f4dfef3a): modcheck sheet `D:\ClaudeWork\scratch\graffiti_visit1_share\Graffiti_20261206T091923Z.json` (bias on (123,0,125), off (125,0,125), glyph wall (117,0,125)), and 13 direct reads on one fresh map with `breach_probe.py` in the same folder.

## spec
What was measured:
- Thirteen `BreachPick` reads on one map. The lure acted once: the pick was (118,0,125), the wall next to the glyph mark at (117,0,126). In the other twelve reads, the bias-on pick was vanilla's pick, which is random from read to read: (124..129, 0, 125). The bias-off pick was also random.
- Cause, read from the source: `FindEligibleBuildingNear` keeps vanilla's `BreachingUtility.IsWorthBreachingBuilding(grid, building)`. That test is relative to the breach path: a wall that is not on or beside the path is "not worth breaching". So a glyph on a wall 8 cells off the raiders' straight path does nothing unless the random path happens to pass beside it. The player sees a warning glyph that raiders ignore.

Two faults of the check, owed with the fix (class HARNESS):
- The criterion asks for the glyph's own wall (117,0,125). The hook picks the nearest eligible building among the nine cells around the mark (here (118,0,125)). The check must accept a building beside the mark.
- The control `BreachPick("noglyph")` throws on every call: `InvalidOperationException: Collection was modified` in vanilla `BreachingGrid.CustomTuning.SetupOffsetGrid`, which `CreateBreachPath` calls from `RM_GraffitiProof.Pick`. The `x` argument does not throw on the same map.
- Vanilla's pick is random between two `BreachingGrid`s. Read the bias-on and bias-off picks from the same grid, or decide by "beside the mark" against "not beside the mark", never by equality with a second random pick.

Acceptance test: `MODCHECK_KEEP_MODLIST=1 python.exe src/RimMandrake/Utils/modcheck/cli.py run Graffiti --chains scene_breach_pick_read` on the graffiti_solo list. It is red now (bias_on_picks_glyph_wall_off_plain FAIL). It must be green on the fix, with the check repaired as above, the bias-on pick beside the mark in each of 10 reads on one map, and the no-glyph control giving vanilla's pick.

Not done in the finding run: the fix. BreachBiasHook.cs is also read by `sc_settings` (`switch_breachBiasEnabled_off_stops_it`), which the visit's driver runs. The driver also holds validation.py and the probes for its batch repair. Which gate a lure may drop without sending raiders at a wall that they cannot reach needs the live breach AI, and raid tests are paused, so the fix must be shown by the pick read and by the reachable-sides count.

## verify
The acceptance test above, green, recorded as a row of the Graffiti in-game visit that runs it.

## criteria
- With the bias on, the breach pick lies beside a warning glyph on a room wall away from the straight breach path, in 10 of 10 reads on one map.
- With no glyph, the bias-on pick is vanilla's pick.
- The `noglyph` control reads without an exception.

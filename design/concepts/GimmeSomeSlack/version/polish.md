# Gimme Some Slack: Polish list

Polish improves play but is not part of passing. A record; nobody takes lines from it.

The list was emptied on 2026-11-24 by the owner's order (item RIMMANDRAKE_CLOSE_SLACK_VERSION_ALL_REAL_WORK_ONE_RUN_ONE_CONTEXT): each
line that a player would see went into 0.2.0 or was dropped with its reason, and each line that a player would not see was done or
deleted. The lines that were here are in git (the parent of this change) and in that item's closing note, with the state of each.

Lines written after that change:

- **Fresh read of 8c13ce0390, 2026-11-24** (not significant, nobody fixes these): poles that wait for their auto-link in one tick at
  x = 0, 1, 5, 6 wire as two pairs where the older rule made one chain; the stump a ship keeps of a snapped wire ignores a ship that
  lands turned; a battery that touches its run only through another battery does not take the run's look; with the cords master
  switch off the Futuristic switch's glow is not put out; at the Connected reach the look menu marks the run's look as current, for
  a lamp that wears its own look too.
  Read against the code of 2026-12-06: all five still hold (none were fixed in 0.3.0).
  **Two taken into 0.4.0 (2026-12-06, his scope answer `OWNER:1796542560437770675`) as work that adds no bar** (files 0.4.0 changes):
  `RM_MapComponent_Aerial.cs` auto-link queue (chain, not pairs) and `CompAerialAnchor.cs` `launchSnapped` (turned landing offset).
  The other three (`ConduitStyles.cs`, `SwitchLightDraw.cs`, `ConduitStylePicker.cs`) are in files 0.4.0 does not change and stay here.
- **Battery charge bar, 2026-11-24**: vanilla's yellow charge bar covers each look's gauge window (capture
  st34_battery_four_looks.png in the close-out showings folder); it reads as the battery's meter.
  **Taken into 0.3.0 (2026-11-30) as art work that adds no bar:** the painted gauge window lined up with the charge bar.
  risk: his words of 2026-12-04 (OWNER:1796525677039980973) call the vanilla bar itself horrible and put its re-think in
  Machine Looks. A redraw that fits the pictures to the vanilla bar may be thrown away when Machine Looks replaces the bar.
  Hold the gauge-window half of this pass until the Machine Looks design settles the indicator
  (`design/concepts/MachineLooks/record.json`, contradiction c_indicator_two_plans). The Modern depth half is not touched.
- **Art judge, 2026-11-24**: the Modern battery's north end face is a little shallower than its east front face; not visible at play
  zoom (infrastructure/state/delegated/2026-11-24/GSS_Close_Battery_SwitchUnlit.json).
  **Taken into 0.3.0 (2026-11-30) as art work that adds no bar**, with the gauge window above (one art pass on the battery).
- record: At station 47 the cord to pump (39,98) loops to the far corner even though the conduit at (39,97) is nearer.
- record: At station 48 restoring one span takes down the other cut span through the rejoin rule.
- **Span wire on RimWorld 1.7 (2026-12-04, item RIMMANDRAKE_FIX_GIMMESOMESLACK_GROUND_CORDS_FLAT_ON_ONE_SEVEN)**: the overhead span ribbon
  (`Aerial/RM_MapComponent_Aerial.cs` Ribbon, `Aerial/AerialMaterials.cs` Tiled) still runs u past 1 under wrapMode Repeat; 1.7's Map/Transparent
  clamps `_MainTex`, so on 1.7 a span shows its picture's last column. The span wire's grain is faint and the owner saw the spans as right on
  1.7. risk: a span or fallen-wire picture with bands would read flat on 1.7; cut that ribbon with Core/UvRun as the cords are.
  **Taken into 0.4.0 (2026-12-06, `OWNER:1796542560437770675`) as work that adds no bar** (still true at HEAD; 0.4.0 changes `RM_MapComponent_Aerial.cs`).
- **Modern live cut end (2026-12-04, same sitting)**: a live cut end of a non-orange Modern cord draws the orange `Styles/ExtCord/EndFrayed_Live`
  (no `Styles/ExtCord/<Colour>/EndFrayed_Live` picture, and `CordMaterials.cs` ColourSlots leaves FrayLive out); the same on 1.6, and his 0.3.0
  walk passed with it. Seen at station 3: a blue cord ending in an orange fray.
  **Taken into 0.4.0 (2026-12-06, `OWNER:1796542560437770675`) as work that adds no bar** (still true at HEAD; 0.4.0 changes `CordMaterials.cs` for shock-floor frayed ends).
- **Industrial pole's painted cable stubs (2026-12-04, RIMMANDRAKE_SEAT_SLACK_SPAN_ENDS_ON_POLE_INSULATORS)**: `Textures/RimMandrake/GimmeSomeSlack/Aerial/Styles/Industrial/AerialMast.png`
  (and its `AerialMastTop.png` crop) paints a black cable curling off each outer insulator cap to the picture's edge. The span ends now sit on
  the caps (PoleGeometryTable, T_SPAN_ENDS_ON_INSULATORS_OFFLINE), so a span that does not leave along a stub shows the stub as a second,
  dangling wire. risk: at station 39 a span that leaves the pole north or south draws beside a painted stub that leads nowhere; erase the
  stubs by `art install` with a judge (no keep mark on the pole pictures), then rerun `wire_pole_art.py` and the check.
  **Taken into 0.4.0 (2026-12-06, `OWNER:1796542560437770675`) as work that adds no bar** (still true at HEAD).
- version/exercises.json, the 24 entries whose `why` says "derived by narrow_exercises.py" (the 0.3.0 checks and ten support rows), risk: each lists every C# file its declared C# reaches by type names (about 73 of 73), by parts, so a change in any Harmony patch, map component or other entry type reruns them where a list read from the scene would not; a hand-read list replaces the derived one, then `narrow_exercises.py` narrows it again.
  **Taken into 0.4.0 (2026-12-06, `OWNER:1796542560437770675`) as work that adds no bar** (still 24 derived entries at HEAD; 0.4.0 updates `exercises.json`).
- `src/RimMandrake/GimmeSomeSlack/Source/Aerial/AerialMath.cs` OrderUnlink (blind cycle 1 of 0.4.0, judge-1796606538, fault RIMMANDRAKE_STOP_CUT_WIRE_UNLINK_REPOWERING_ITS_NETS), risk: with wire jobs on it turns a Cut span into Unlinking, which SpanCarriesPower reads true; only CompAerialAnchor.Unlink's `la.state == Up` guard keeps a cut wire from joining two nets again, and no test reads that guard (planted PF_G_CUT_SPAN_UNLINK_ORDERED survives). Fix: a Cut span is removed at once (lane-1 row L1_WIREJOB_UNLINK_CREATES_NO_POWER goes PASS).
- record: `src/RimMandrake/GimmeSomeSlack/Source/Aerial/AerialMath.cs` RetractExempt spares the retracting colonist only from its own pole's fallen wires; the far pole's half that RetractAll also removes is not exempt. The live retract run read 0 shocks (blind cycle 1 of 0.4.0).
- `design/concepts/GimmeSomeSlack/version/test_table.json` (bar `sc_electrified_liquid_live`, look LOOK-GimmeSomeSlack-repaired_check-1-470f33 @ 1b379d570381): The test table command for sc_electrified_liquid_live leaves out --electrified-liquid, and without it validation_aerial.py only prints help and returns 2 (validation_aerial.py:2934-2935), so it should match the reading command `validation_aerial.py --electrified-liquid`.
- `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` (bar `sc_electrified_liquid_live`, look LOOK-GimmeSomeSlack-repaired_check-1-470f33 @ 1b379d570381): The plant at validation_aerial.py:2532 turns off the electrifiedLiquidEnabled setting, which is coarser than a code fault; a second plant that skips one live tip's water fill would test the flood-fill path more narrowly.
- `src/RimMandrake/GimmeSomeSlack/northstar/selftest_gss_fallen_kink_port.py` (bar `sc_fallen_wire_curve_look`, look LOOK-GimmeSomeSlack-repaired_check-1-e0e693 @ 0be66767aff0): The self-test keys the C# readings by point count (CSHARP = {141: 40.0, 264: 41.3, 297: 47.0}), so if two wires ever had the same count they would be mixed up; keying by wire order or a wire id would be safer.
- `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` (bar `sc_shock_floor_live`, look LOOK-GimmeSomeSlack-repaired_check-2-a7dc66 @ be46e21b967d): SF1 records batBefore/batAfter but no row checks that the battery drained, so the docstring's 'zapped with battery drain' isn't tested by any row.
- `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` (bar `sc_shock_floor_live`, look LOOK-GimmeSomeSlack-repaired_check-2-a7dc66 @ be46e21b967d): The red command for each bar has no --out, but the green command does; using the same command shape for both readings would make them easier to compare.
- `design/concepts/GimmeSomeSlack/version/test_table.json` (bar `sc_ignition_wind_sway_live`, look LOOK-GimmeSomeSlack-repaired_check-1-7c1ced @ 07f640de4460): The test table command omits --ignition-wind, so run as written validation_aerial.py prints help and returns 2; it should read 'validation_aerial.py --ignition-wind' to match the repair readings.
- `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` (bar `sc_ignition_wind_sway_live`, look LOOK-GimmeSomeSlack-repaired_check-1-7c1ced @ 07f640de4460): main() returns 1 for both FAIL and UNMEASURED, so the red reading's rc 1 cannot by itself show that the swayoff plant was caught by IW1_lean_follows_ignition_bearing FAIL and not by an UNMEASURED site row; save or quote the red run's rows JSON beside the rc.
- `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` (bar `sc_shock_floor_live`, look LOOK-GimmeSomeSlack-repaired_check-1-f4b7b6 @ be46e21b967d): SF1_dead_floor_harmless and SF1_unpowered_floor_harmless compare total zapstats shocks across all sources, so they should also check that the zap came from a shock floor.
- `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` (bar `sc_wire_jobs_live`, look LOOK-GimmeSomeSlack-repaired_check-1-f4b7b6 @ be46e21b967d): The wire-jobs run warns of 238-338 separate jawa/mod_settings_fields and 89-139 jawa/safe_advance calls, which the bridge says should be batched.
- `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` (bar `sc_lone_pole_broken_wires`, look LOOK-GimmeSomeSlack-repaired_check-1-3c4deb @ 55676d825245): The module docstring (lines 32 and 40) still says the scripted `--wire-clicks severed` and `--wire-clicks lone` scenes are UNRUN, but they have now run (red and green logs exist), so the note should name the run and its logs.
- `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` (bar `sc_severed_pole_clicks`, look LOOK-GimmeSomeSlack-repaired_check-1-3c4deb @ 55676d825245): Add a wire_click_settings row to the log that says which wireWorkIsJob value was in force, so a reader can tell a planted run from a repaired run without the env var.
- `design/concepts/GimmeSomeSlack/version/test_table.json` (bar `sc_shock_floor_live`, look LOOK-GimmeSomeSlack-repaired_check-1-fc868d @ e9f19c834b14): The test_table entry for sc_shock_floor_live gives the command `validation_aerial.py --electrified-liquid`, which runs EL1 rather than the repaired SF1 rows, so change it to `--shock-floor` to match the argparse help and the readings.
- `evidence/sc_shock_floor_live__red__0__sf1_red_PF_G_DEAD_FLOOR_ZAPS_alone.log` (bar `sc_shock_floor_live`, look LOOK-GimmeSomeSlack-repaired_check-1-fc868d @ e9f19c834b14): The red run ended in `PermissionError: [Errno 13] Permission denied: 'D:\ClaudeWork\scratch\gss_v1_q'` because --out pointed at a directory, so its exit code mixes the crash with the FAIL row; rerun red with a file path for --out so the nonzero exit comes from the FAIL row alone.
- `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` (bar `sc_wire_jobs_live`, look LOOK-GimmeSomeSlack-repaired_check-1-2aafb7 @ be46e21b967d): The red run used a combined build with six plants, so the cut-span row's FAIL is pinned to PF_G_CUT_SPAN_UNLINK_ORDERED only by what the row checks; a red run with that single plant would make the link certain.
- `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` (bar `fallen_wire_curves_onto_ground`, look LOOK-GimmeSomeSlack-live_game-1-ea744b @ 10d38b7ee3a8): Add a state read to the fallen_wires scene that lists each fallen strand's drawn ground points next to its RebuildContacts cells, so the live look can show the shock cells match the drawn cells instead of relying on the shared GroundCells code path alone.
- `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` (bar `fallen_wire_curves_onto_ground`, look LOOK-GimmeSomeSlack-live_game-1-c2df10 @ 10d38b7ee3a8): The live 'fallen_wires' state read lists only things (walls, battery, masts, rubble), not each lay's touchdown, points and AerialMath.GroundCells contact cells, so the 'shock cells are the drawn cells' half can't be seen in the live evidence and has to be inferred from the source; add the AerialProbe lay dump (AerialProbe.cs:449-460) to the scene's state reads.
- `src/RimMandrake/GimmeSomeSlack/Source/Aerial/RM_MapComponent_Aerial.cs` (bar `fallen_wire_curves_onto_ground`, look LOOK-GimmeSomeSlack-live_game-1-c2df10 @ 10d38b7ee3a8): A live wire's writhing tail is drawn bent away from lay.Pts by up to WireWhipAmp each frame (DrawFallenTails), while the shock contacts come from the still lay, so check that the whip can't carry the drawn tip into a cell that isn't a contact cell.
- `src/RimMandrake/GimmeSomeSlack/northstar/scene_rows.py` (bar `wall_lamp_takes_looks`, look LOOK-GimmeSomeSlack-live_game-1-61b91b @ 10d38b7ee3a8): Give the wall-lamp scene a power source so that the capture shows the lamps lit and without the no-power bolt covering each lamp's art, because the bolt nearly hides the thin Futuristic lamp.
- `src/RimMandrake/GimmeSomeSlack/Source/Aerial/Graphic_WallLampLook.cs` (bar `wall_lamp_takes_looks`, look LOOK-GimmeSomeSlack-live_game-1-35e1af @ 8a408c55c028): The Graphic read for a wall lamp prints as the base 'Multi(initPath=...)' string, so a state read cannot tell the mod's Graphic_WallLampLook from a plain Graphic_Multi; a ToString override naming the class would make live reads show which graphic is drawing.

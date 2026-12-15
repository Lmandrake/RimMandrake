# The keeper check: does a saved scene hold its scene? Version 0.1.0

Item: RIMMANDRAKE_A_STANDING_SAVED_MAP_PER_LIVE_SCENE_AND_A (the Conductor's order of 2026-12-14, on the user's rulings
of that day on saved test maps).
Code: `src/RimMandrake/Utils/keeper_check.py`; `jawa/game_condition` set_aside and put_back (`JawaBenchEventTools.cs`); the staging guard in
`design/RimMandrake/gss_scene_sitting_2026-12-14/stage_keeper.py`, `design/RimMandrake/scene_sitting_tools/ds_observer.py`
and `design/RimMandrake/scene_sitting_tools/ls_observer.py`; the camera reader of `src/RimMandrake/Utils/sitting_step.py`;
the condition element of `src/RimMandrake/Utils/save_scan.py`.
Tests: `src/RimMandrake/Utils/selftest_keeper_check.py`, `design/RimMandrake/gss_scene_sitting_2026-12-14/test_scene_sitting.py`,
`design/RimMandrake/scene_sitting_tools/selftest_ds_observer.py`, `src/RimMandrake/Utils/selftest_sitting_step.py`
(t_test_the_camera_is_the_current_maps_never_the_first_maps), `src/RimMandrake/Utils/selftest_range_saves.py`
(test_quiet_scan_counts_each_class_with_a_place, now on 1.7's `activeConditions`).
The first reading: `design/RimMandrake/keeper_check_2026-12-14.md`.

Offline simulation: yes for the decider, the contract, the reading of a save's bytes and the staging guard (planted save
files and a fake bridge decide them). No for a live load: the live reading is proved on a real game only (Explosive
Knockback, Steve1, 2026-12-14: 44 of 44 saves agree with the offline reading).

## What a save must hold

The scene's keeper contract is `design/concepts/<Mod>/version/keeper_contracts.json`:

```
{"schema": 1, "mod": "<Mod>", "scenes": {"<scene key>": {
   "cast":   [{"def": "Human", "faction": "player", "count": 2}],          faction: player | hostile | none | any
   "stages": [{"def": "SolarGenerator", "count": 3}],                       faction any unless named
   "rect":   [x, z, w, h]  or  "around_cast"   (with "pad": cells, default 6),
   "declared": [{"kind": "fire", "why": "the scene's own tar fire"}]}}}    site_watch's declarations
```

A save takes the contract of the longest scene key that its name is or ends with (`_` + key). The answers, one line per
save:

- **HOLDS**: the contract is declared, the cast and each staged thing stand on the current map, the camera cell the save
  keeps for the current map is on that map and inside the rect, and the quiet reading names no undeclared interferer.
- **EMPTY**: what is missing, each part named. With no contract, a current map with nothing of the player's (no player
  pawn, no player building) is EMPTY: no scene places nothing.
- **DIRTY**: the quiet reading (`site_watch.judge`, the one decider) names an undeclared interferer, with its map and cell.
- **UNDECLARED**: the scene declares no contract, or no cast or no rect. A finding against the scene's contract, never a
  pass.
- **COULD NOT LOOK**: the save, the current map or the quiet reading could not be read. Never zero and never EMPTY.

EMPTY outranks DIRTY in the answer; the line names both.

The camera is the current map's `rememberedCameraPos`. RimWorld writes the current map's camera there every frame
(`CameraDriver.Update`), so the saved bytes hold the camera the save loads with. The first map's camera is another map's.

The storyteller switch is the running game's (`DebugSettings`, never saved): the live reading names it as a note, and it
decides nothing about the save.

## Promises

- **test_holds_when_cast_things_camera_and_quiet_all_read**, **test_empty_names_each_missing_cast_thing_and_the_camera_off_the_map**,
  **test_dirty_names_an_undeclared_hostile_with_its_place**, **test_a_file_that_cannot_be_read_could_not_look_never_empty**:
  the four answers on planted saves.
- **test_no_contract_is_a_finding_against_the_scene_and_never_holds**, **test_a_contract_without_rect_or_cast_is_a_finding**,
  **test_with_no_contract_nothing_of_the_players_on_the_current_map_is_empty**, **test_with_no_contract_a_hostile_is_still_dirty**.
- **test_the_camera_is_read_from_the_current_map_never_the_first**, with the same fix in `sitting_step.save_camera`
  (t_test_the_camera_is_the_current_maps_never_the_first_maps). Danger: the stepper sent the camera to the green room's
  (120, 139), off the 120-cell scene map of the Direct Sun keepers (2026-12-14).
- **test_a_hostile_on_any_map_and_a_hostile_lord_are_dirty**; **test_a_hostile_building_is_a_threat_only_when_it_can_act**
  (the live census's rule, `JawaBenchVitals.IsThreatStructure`: a turret, a pawn spawner, a dormancy comp, a condition
  causer, or a building of a non-humanlike faction; a hostile tribe's battery cannot act);
  **test_a_fire_a_downed_colonist_and_a_queued_incident_are_dirty**; **test_a_saved_game_condition_is_dirty** (RimWorld
  1.7 writes `gameConditionManager/activeConditions`; `save_scan.py` read `conditions` and counted no condition before
  this change); **test_a_declared_hostile_is_no_interferer**; **test_the_storyteller_switch_is_the_sessions_not_the_saves**.
- **test_live_reading_is_judged_by_the_same_decider**: the live reading loads the save and reads the same parts through
  the bridge; it never runs the clock. **test_live_reading_with_an_unread_census_could_not_look**.
  `check --live` refuses a save whose mods the running game lacks (COULD NOT LOOK with the list), as `sitting_step.load` does.
- **test_a_malformed_contract_refuses**, **test_committed_contracts_are_well_formed**.

## The staging guard

A keeper is named for its scene only when it can be the scene:

- **Saved only after the scene has placed its cast.** Before a START keeper, one `jawa/list_pawns` read of the current map
  (`keeper_check.not_placed`): the declared cast, or with no contract a player pawn. Not yet: nothing is saved.
  `stage_keeper.py` asks again at the next clock advance; `ds_observer.py` asks again at the first advance after the next
  placing call, never at every advance. Tests: test_start_keeper_waits_until_the_scene_has_placed_its_cast,
  test_keeper_waits_until_the_cast_stands_on_the_current_map (it fails on the observer before this change: that observer
  saved at the first advance after a terrain call, with no colonist on the map).
- **Refused when it reads EMPTY or DIRTY.** After the save, `keeper_check.guard` waits for the written file (60 s, as
  `validation_core._wait_saved`) and checks it. EMPTY or DIRTY renames it `REFUSED_<ANSWER>_<name>.rws`, a name that no
  keeper prefix (`sitting_step.save_prefixes`) matches, so no tool loads it as the scene; the KEEPER line carries the
  check's line. EMPTY tries again at a later advance; DIRTY does not (waiting clears no interferer). Tests:
  test_a_dirty_start_keeper_is_renamed_aside_and_not_retried, test_name_or_refuse_keeps_a_save_that_holds_and_renames_empty_or_dirty_aside,
  test_guard_waits_for_the_file_then_refuses_an_empty_keeper, test_a_refused_name_is_no_keeper_of_any_mod.
- `ls_observer.py` saves after the range has staged the bay; it runs the same `guard` after its save. Its own run is not
  tested offline (it runs range_live's rehearse at import); the guard it calls is.
- **Saved with no forced weather.** The three tools save through one function, `keeper_check.save_keeper`. It reads the
  calm profile (`jawa/calm_profile`). When the tool can arm the profile again, the profile leaves for the save, as the
  range leaves it before its own save (`range_live` `save`). `ds_observer.py` arms it again by
  `scene_modcheck.RangeBridge.rearm_quiet` (the route of the chain's reload), and `ls_observer.py` by the range driver's
  `quiet(scene)`. `stage_keeper.py` drives Gimme Some Slack's drivers, which arm no profile, so a profile that another tool
  armed stays armed. Then every `WeatherController` still in force is set aside (`jawa/game_condition set_aside`: the same
  objects held off their managers, nothing ended; it refuses a running game). This covers the forced weather that nobody
  owns: the calm test site `RM_TestSite_calm_v3` holds one from tick 1, and the profile's re-arm after a load adds its
  own beside the one the save carried in (a Direct Sun keeper held 11). After the written file is checked, the conditions
  are put back (`put_back`) and the profile is armed again, also when the save broke. The range session's
  `range_quiet_down` mark stands while the profile is down, so the range's renewal does not read the gap as an expired
  profile. A companion without the action is said in the KEEPER line (`COULD NOT SET ASIDE`), and the guard reads the save
  as it is. Danger: 108 keepers of 2026-12-14 read DIRTY only by a forced weather. Tests:
  test_a_keeper_is_saved_with_no_forced_weather_and_the_calm_armed_again,
  test_put_back_and_the_calm_arm_run_when_the_save_breaks,
  test_a_calm_the_tool_cannot_arm_again_stays_armed_and_its_weather_is_still_set_aside,
  test_a_companion_without_set_aside_is_said_and_the_keeper_is_refused_dirty,
  test_each_sitting_tool_saves_its_keeper_without_forced_weather (red before this change: each tool's keeper read DIRTY).

Enforced by: `src/RimMandrake/Utils/selftest_keeper_check.py` and the two staging-tool tests named above.

## Life cycle and what does not survive

`check` reads saves in place (this machine's games) or over ssh (the other machine's), keeps no copy and writes nothing but
`--out`. `--live` claims the game through `game_lock`, loads each save, and releases the game at the end. A renamed
refused keeper stays in the saves folder for a person to look at; nothing deletes it.

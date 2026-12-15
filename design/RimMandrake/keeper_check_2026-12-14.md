# The keeper saves of seven mods, checked on 2026-12-14

Line `RIMMANDRAKE_A_STANDING_SAVED_MAP_PER_LIVE_SCENE_AND_A`, seat BENCH, SteveDesktop, 22:45 to 23:25 PST. This record
measures the user's prediction that the saved maps hold many violations. The tool is
`python3 src/RimMandrake/Utils/keeper_check.py check <Mod> --remote` (page:
`design/specs/2026-12-14-keeper-check/boundary.md`). It read the START keeper saves (`SITTING_<Mod>_*`,
`GSS_SITTING_*`, without `_AFTER`) in the saves folders of Steve1, Steve2 and Steve3, and of ArchBig and ArchSmall over ssh.
The reading of all 203 saves took about 3 minutes. No save was changed.

No scene of any mod declares a keeper contract (no `keeper_contracts.json` exists), so no save can read HOLDS. What
decides each answer below needs no contract: an undeclared interferer on any map (DIRTY), and a current map with nothing
of the player's on it, or a camera off the current map (EMPTY).

## The table

| mod | saves | HOLDS | EMPTY | DIRTY | UNDECLARED | COULD NOT LOOK | dirty by a hostile, fire or downed colonist | dirty only by a saved game condition | of those, only by the calm profile's forced Clear weather |
|---|---|---|---|---|---|---|---|---|---|
| GimmeSomeSlack | 31 | 0 | 0 | 27 | 4 | 0 | 6 | 21 | 21 |
| DirectSun | 19 | 0 | 19 | 0 | 0 | 0 | 17 | 2 | 2 |
| ExplosiveKnockback | 44 | 0 | 0 | 44 | 0 | 0 | 35 | 9 | 9 |
| Ignition | 13 | 0 | 0 | 13 | 0 | 0 | 0 | 13 | 0 |
| FlowWorks | 61 | 0 | 0 | 61 | 0 | 0 | 5 | 56 | 56 |
| Pyrelands | 29 | 0 | 0 | 29 | 0 | 0 | 9 | 20 | 20 |
| LeaningScrub | 6 | 0 | 0 | 6 | 0 | 0 | 6 | 0 | 0 |
| all | 203 | 0 | 19 | 180 | 4 | 0 | 78 | 121 | 108 |

The interferer columns count saves, each once, and include the 19 EMPTY Direct Sun saves (an EMPTY save is DIRTY too when
the line names an interferer).

What the interferers are:

- **Direct Sun, 19 EMPTY.** At the moment of each keeper the current map is the scene's own fresh 120 x 120 map, and it
  holds no colonist and no building of the player: the keeper was taken at the first clock advance after a placing call,
  before the scene placed its cast. Example `SITTING_DirectSun_1_ds_mountain_camp_and_light_panels_in_shade`: the current
  map (tile 35579, the scene's tile) holds no player thing, and the save holds 10 maps, nine of them from earlier scenes
  and never dropped. 17 of the 19 also hold hostile insects from map generation (Megascarab, Megaspider, Spelopede, Locust,
  a hive lord), and 6 hold downed colonists on the green room (map 0).
- **Explosive Knockback, 35 of 44** hold a sleeping mechanoid lord on map 0 (RM_CathedralRoach, RM_LivingBolt,
  Mech_Cyclops, `LordJob_SleepThenAssaultColony`): the same 35 that the sitting measured. 10 hold fires, 1 a downed
  colonist, and 19 Ignition's `RM_SmokySky`.
- **Leaning Scrub, 6 of 6** hold fleshbeast and mechanoid lords (Fingerspike, Toughspike, RM_HullBolt) on maps 0, 13 and 14.
- **Gimme Some Slack, 6** hold mechanoid or fleshbeast groups on map 0.
- **Pyrelands, 9**: fires in 8 (Pyrelands' scenes may stage fire as their subject; with no contract a fire is undeclared)
  and a manhunter RM_Flamefang in 1.
- **Flow Works, 5**: hostile tribal pawns in 3 (`sc_hole_prison` holds two downed ones, maybe its own prisoners: a contract
  would declare them), a downed colonist in 1 and 2 fires in 1.
- **Ignition, 13 of 13** hold The Rot's permanent `RM_SheenExposureLock` condition (its carrier hediff acts on pawns).
- **A forced Clear weather (`WeatherController`, permanent) is saved in 108 saves where it is the only interferer, and in
  more beside other interferers.** Its three sources are under "The faults this found" below. The range drops it before its own save (`range_live` `save`: "A
  forced-weather condition is scribed into the map. Leave it out of the fixture"); the sitting tools save mid-run with the
  calm armed, so their keepers keep it. After a load no driver owns it, so the live census reads it as a breach (Explosive
  Knockback on Steve1).

The 4 UNDECLARED (Gimme Some Slack) are saves where nothing decides without a contract: a player thing is on the current
map, the camera is on it, and no interferer stands.

## Live against the bytes (Explosive Knockback, Steve1)

`keeper_check.py check ExplosiveKnockback --live --game Steve1` loaded all 44 saves on the mod's small list (27 mods,
tier `explosiveknockback_visit`, after `maturation.py game-repair` (419 s) and a launch (78 s)): 264 s, 6 s a save. All 44
read DIRTY in both readings. 39 of 44 agree on the interferer kinds too (the live census calls the sleeping mechanoids
`dormant`, the bytes `hostile`: one family). 5 differ on fire only: in 4 the bytes hold small fires (size 0.3) that the
live census after the load did not list, and in 1 the live census listed a fire that the bytes do not hold. Why: `unknown`
(not read). The live reading also saw the storyteller on in every loaded save: that is the running game's switch, not the
save's, and is printed as a note.

## The faults this found, and what was done

- **The stepper's camera was the first map's.** `sitting_step.save_camera` read the first `rememberedCameraPos` in the
  file: the green room's (120, 139), off the 120-cell scene map of the Direct Sun keepers. Fixed: it reads the current
  map's (`keeper_check.save_camera`), with a test.
- **The quiet scan counted no game condition.** `save_scan.py` read `gameConditionManager/conditions`; RimWorld 1.7 writes
  `activeConditions`. Fixed, with its fixture.
- **Windows Python on SteveDesktop read game a's saves folder under the wrong Windows user.** `game_instance.USERS_ROOT`
  was the WSL spelling only. Fixed; read back under both interpreters.
- **The sitting tools saved a keeper before its scene was placed and named any save.** Fixed: they save only when the cast
  stands on the current map, and rename an EMPTY or DIRTY keeper `REFUSED_<ANSWER>_<name>`.
- **The sitting tools saved a forced weather into each keeper.** Fixed by `keeper_check.save_keeper` (line
  `RIMMANDRAKE_SITTING_TOOLS_TAKE_THE_CALM_PROFILE_OFF_BEFORE`): the calm profile leaves for the save, and every
  `WeatherController` still in force is set aside for it. The calm profile was not the only source. A read of the
  `startTick` of each saved WeatherController on SteveDesktop (2026-12-15) shows three sources: the calm profile's own;
  one that the loaded base save carried in (the calm test site `RM_TestSite_calm_v3` holds one from tick 1, so each Gimme
  Some Slack keeper and each Flow Works keeper on that site has it, and Gimme Some Slack's drivers arm no calm profile at
  all); and the profile's re-arm after a load, which adds its own beside the one the save carried in (a Direct Sun keeper
  held 11, a Leaning Scrub keeper 16). So the column "only by the calm profile's forced Clear weather" above counts saves
  dirty only by a forced Clear weather, of any of these sources.

## Direct Sun: how its scenes can stand on saved maps

Measured:

- **The sun is fixed on this world.** A tile's sun elevation E is a pure function of the tile (`tile_in_band`: E = 90
  minus the arc from the tile to the substellar point). `scene_sun_stands_still` read E still across 64,200 ticks (PASS,
  2026-12-14). So a saved map keeps its sun band for good.
- **The scenes ask for about 20 kinds of map** (sun band x biome x hilliness x air limit; counted from the `map_at` and
  `stage_massif_and_ridge` calls of `src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py`). 11 are flat: Desert
  at high, high and 20 C or less, low, mid and lee sun; IceSheet at mid sun and -10 C or less; RM_Greentide high;
  TemperateForest high, mid and lee; RM_TheForge mid. About 10 are mountainous: Desert mid, band-low, low, high and
  gentle, the camp's low, mid-hottest and upper-hottest tiles, IceSheet cold, and RM_LongShade pinned (E 35 to 55).
- **The 18 scenes made 34 maps** in the sitting of 2026-12-14 (1 to 5 a scene).
- **Map making is not where the time goes.** The saves, loads and map generations summed to about 125 s of about 7,300 s
  over the 18 scenes; the clock is 86 to 98% of each scene (4,380 to 64,200 ticks a scene). A saved map buys one fixed
  map, so a verdict that changed with the map (`scene_sun_by_height` failed 1 run in 9 on one build) reads the same map
  each time. It does not buy speed.
- **A scene changes its map.** It clears a 70 x 70 arena, builds a massif, walls, tents and crops. A low sun's shade is
  long: the massif band is 14 x cot E - 5 cells, 56 at E 13 and 83 at E 9, on a 120-cell map.

The answer: **each scene keeps its own staged start as its standing save** (its map or maps, after staging, with its cast
placed and the map's own hostiles cleared, checked by `keeper_check`). Each later run loads that save and reads. This
is the general rule of the standing saves, applied to Direct Sun. One shared map per sun band does not work: at low sun
one bay's massif shades the next bay across the map, and each scene rebuilds the ground it stands on.

**Not built: the parts that nobody has measured.**

1. No Direct Sun chain splits its staging from its reading (`selftest_direct_sun_range.py`: "no chain marks a start").
   A scene that stages two bands in turn (cover high then low; the camp's four tiles) needs one start per band, so 18
   chains become about 34 starts. Whether each chain's staging can run before any of its reads is not read.
2. Whether the map's own hostiles (17 of 19 keepers hold map-generation insects) can be cleared before the save without
   changing the scene's ground is not measured. `jawa/destroy_bulk` is the skill's mitigation; it is not tried here.
3. The sitting tools' forced-weather residue (above) must go first, or every Direct Sun keeper reads DIRTY.

**The design question for the user:** Direct Sun's scenes can stand on saved maps as one saved start per scene and band
(about 34 saves of about 5 MB each, each loaded in 5 to 9 s), and that splits each of the 18 chains into a stage and a
read. The other way is to keep generating a fresh map per run and accept that a verdict can change with the map (1 run in
9 for `scene_sun_by_height`). The first costs a rewrite of the 18 chains and their live proof, and buys a fixed map. It
buys no speed, because the clock is 86 to 98% of each scene. Do you want the Direct Sun chains split into saved starts?

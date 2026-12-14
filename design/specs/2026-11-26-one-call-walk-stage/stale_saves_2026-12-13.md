# Saves that name a class the source no longer holds (census of 2026-12-13, 22:00-22:30 PST)

Line: `RIMMANDRAKE_WALK_STAGING_LOADS_NO_SAVE_THAT_NAMES_A_CLASS`. Instrument: `src/RimMandrake/Utils/save_classes.py`
(the classes of ours a save names, read against every C# class under `src/` at 31416c8227, with the two load-time
type maps our source hands the game: RUT_ to RM_ and Ninefold to Rites).

## The cause of the Pyrelands NOT READY

The walk look of 2026-12-13 21:27 PST (ArchBig) ended NOT READY on
`SaveableFromNode ... <li Class="RimMandrake.EnvironmentalHazards.RM_MapComponent_ThresholdSmokeColumn" /> (tick 677500)`.
The rebuild ran `northstar_site.py --reload-only --tag v020v1small`, which loads
`NS_Pyrelands_site_1_417df172fdb5_v020v1small.rws` (saved 2026-11-29, `ticksGame` 677500, no `mandrake.rm.ignition` in
its header). That save names the class 1 time; Ignition 0.2.0 removed the class at dbb3ca19ed (2026-12-06). The deeper
fault: `design/concepts/Pyrelands/version/walk_stage.json` still named the 0.2.0 walk after Pyrelands 0.3.0 made its own
walk save (`PYRELANDS_0.3.0_VISIT2_WALK_SIGNED`, visit 2, 2026-12-13 17:09 PST). The file now names the 0.3.0 save and
rebuilds from `NS_Pyrelands_site_1_417df172fdb5_v030walk` (CLEAN, 234 classes of ours).

## Counts

| machine | saves read | ABSENT | CLEAN | COULD NOT READ |
|---|---|---|---|---|
| Archmagi (ArchBig's Saves, instances b and c) | 1039 | 469 | 570 | 0 |
| SteveDesktop (Steve1's Saves, instances b and c) | 1076 | 110 | 966 | 0 |

Of the 579 ABSENT saves, 451 are named by no current code or config (`src/**/*.py|*.cs`, the walk configs, the test site
registry, current in-game scripts): nothing loads them, and they stay. 18 are the canonical start saves
(`CANONICAL_ASHKARR_START_*`, Archmagi): protected, never touched; a decision for the Conductor
(`RIMMANDRAKE_DECIDE_CANONICAL_SAVES_THAT_NAME_REMOVED_CLASSES`). The rest are named somewhere; most of those names
sit in older scripts or records that no pipeline runs today.

The classes most named: `RM_MapComponent_ThresholdSmokeColumn` (572 saves), `Pyrelands.MapComponent_RM_FoamPath` (245),
`Pyrelands.MapComponent_PyrelandsAshfall` (151), `ColdStorage.GameComponent_ColdStorage` and
`ColdStorage.MapComponent_StorageClimate` (139 each; the class moved to `RimMandrake.StarWars.ColdStorage`).

## Saves that a mod in the Maturation Pipeline loads today

| save | who loads it | ABSENT on | state |
|---|---|---|---|
| `NS_Pyrelands_site_1_417df172fdb5_v020v1small`, `PYRELANDS_0.2.0_VISIT1_WALK_SIGNED` | the Pyrelands walk staging (until this line) | ArchBig, ArchSmall | REPAIRED: walk_stage.json names the 0.3.0 walk save and its v030walk base, both CLEAN |
| `RM_Stage_<Game>_dense` | the Ignition walk rebuild (`dense.dense_save`) | ArchSmall, Steve1, Steve2 (ArchBig's is CLEAN) | the rebuild now stops at decide on those games, naming the save; remake: `RIMMANDRAKE_REBUILD_IGNITION_S_STAGE_MAP_AND_WALK_SAVE_ON` |
| `GSS_030_WALK_REBUILT_20261201_074844` | `walk_second_look_030.json` (GSS 0.3.0's second look; GSS is at 0.4.0) | all copies | stays: no current pipeline runs the 0.3.0 second look; if run, decide now stops naming it |
| `RM_Stage_<Game>_settlement` | scene library stage maps | ArchBig, ArchSmall, Steve1, Steve2 | `RIMMANDRAKE_REMAKE_STALE_SCENE_FIXTURES_ON_THE_CURRENT_BUILD` |
| `RM_Stage_ExplosiveKnockback` | Explosive Knockback proof scenes | ArchBig, ArchSmall (Steve's copies are CLEAN) | same item |
| `RM_TestSite_river_v3` (FlowWorks `--site river`), `RM_TestSite_leaningscrub_v3` (LeaningScrub) | `test_site_saves.load_site` | every copy | same item |

The scene and site loaders (`scene.py`, `test_site_saves.load_site`) do not read a `SaveableFromNode` exception as a
failed load: the game drops the unknown component and the site's read-back still verifies. These fixtures do not stop a
run today. Each load logs one exception that a visit must explain as a strange thing. `RM_TestSite_calm_v3` and
`NS_Pyrelands_site_1_417df172fdb5_v030` (the registered sites FlowWorks' walk and Pyrelands load) are CLEAN.

# The offline stage check, the fixed cast and the gate that holds a game for them, version 0.1.0

Line: RIMMANDRAKE_FIND_ALL_STAGING_FAULTS_IN_ONE_PASS_OFFLINE_FIRST (the Conductor's order of 2026-12-13, about 4:45 PM PST).
Code: `src/RimMandrake/Utils/stage_check.py`, `src/RimMandrake/Utils/scene_cast.py`, `src/RimMandrake/Utils/scene_names.py`
(`stage`, `story=`), `src/RimMandrake/rimflow/report_cards.py` (`stage_check`, `stage_on_card`, `read_states`, `reread_met`,
`live_gate`). Data: `infrastructure/state/dumps/stage_check/facts.json.gz` (built by `stage_check.py facts` from the def dump
captured 2026-11-27T16:32:44Z). Records: `design/concepts/<Mod>/version/stage_check.json`.
Tests: `src/RimMandrake/Utils/selftest_stage_check.py` (its `main()` runs each promise below, the two of the scene library
and the report cards through their own files: `selftest_scene_library.py`, `src/RimMandrake/rimflow/selftest_report_cards.py`).
The one-pass rehearsal is on `../2026-12-10-quiet-range/boundary.md`, One pass finds every fault.

Offline simulation: yes. This check is the offline reading of every live scene: it reads each scene source against the def
data, the bridge tool catalogue and the scene library with no game, in seconds (LeaningScrub, 55 sources: 4.5 to 7 s). It
does not run a scene: what a scene computes at run time (a plant named from a def extension, a cell from map geometry, a
reply's shape) and what the engine does are not seen, and need the game or a dry run that this version does not have.

## Why the report cards let LeaningScrub take a game

The rule "offline first" stood on the cards, and nothing read the scenes offline. The live gate (`report_cards.live_gate`)
opened on the Offline build and Blind challenge cards and a landed live plan. The Offline build card's exit reads the
mod-built reading, a loadable game build and the certificate of the mod's offline checks; the Blind challenge card was moved
on by the Conductor at 2026-12-13 00:52 PST. No card read a scene against the game's data: each scene module's selftest runs
on a hand-written fake that answers as its author assumed, so a cut def, an argument outside a tool's range, an alias the
library refuses and a random cast all pass offline. LeaningScrub visit 1 then spent 47 rehearsals on Steve1 (from 02:45 PST)
finding them one at a time, with 0 verdict rows.

The check that makes the rule true: the Offline build card now reads the offline stage check of the build of now (the
gate runs it when the written record is of another build), and the live gate refuses while the check is RED or cannot
be read. A fast add, which waits for no card, is held by the check
itself. Every live path of a mod (`range_live.py rehearse|visit|plant-fire`, the in-game dispatch, `saved_family_look`,
`prior_save_acquisition`) reads `live_gate`.

## Promises

- **test_never_run_then_green_then_stale_then_red**: `stage_check.py read <Mod> --no-run` reads GREEN only when the written
  record is GREEN and its fingerprint is the build of now. The fingerprint covers the scene sources, the check program and its
  library inputs (scene_cast, scene_names, game_defs), the def facts, the def index, the Cherry Picker SHIP list, the bridge
  C# and schema record, the mod's range.json, test_table.json and small_list.json, and the Defs and Patches XML of every
  local mod the small list loads. A changed source reads STALE; a red record reads RED with its first faults; no record
  reads NOT RUN. Danger: a green check of an older build lets a game be taken for a scene it never read.
- **test_a_record_of_another_build_runs_the_check_now_and_keeps_it**: the gate's read (`read`, run_now) never refuses for
  a stale or absent record: the check of the build of now runs there (seconds) and its record is kept outside the repo
  (`rmpaths` scratch, `stage_check/<Mod>.json`), so the next read of that build takes about 1 s. A red build reads RED. A
  change to a shared input (the bridge C#, the def index) changes every mod's fingerprint; the gate then runs each mod's
  check once instead of refusing every game.
- **test_a_mod_with_no_scene_could_not_look**: a mod with neither a range.json nor a test table reads COULD NOT LOOK, never
  GREEN. Danger: an empty source list is not a clean one.
- **test_a_range_mod_reads_its_range_modules_and_their_imports**: the scene sources are each range scene module, the
  range's preparation module, each repo file that an in-game (stage 6) check of the test table names (its script and a
  `--plan` file), and every mod-owned file they import (`scene.scene_imports`). Library files (Utils/, rimflow/,
  bridgetools/) and selftests are not scene sources.
- **test_def_in_game_names_a_cut_or_absent_def_and_a_kind_whose_race_is_cut** (rule `def_in_game`): a def named where a def
  is read (a tool argument such as `kindDef=`, `jawa/pawn_gear def=`, a `**{'def': ...}` dict, `jobDef=`, `ops='Def:...'`,
  `jawa/get_defs defs=`, and a stage `kind=`, `thing=`, `stuff=`, `terrain=`) reads IN_GAME in `game_defs.py`, the one
  accessor after Cherry Picker. A PawnKindDef whose race ThingDef is cut reads as cut (PawnKindDef Cat stays while Cherry
  Picker cuts ThingDef Cat). Danger: Cherry Picker blocks uses of a cut def at run time (it refused plate armor's Wear on
  Steve1), and a scene that tests with a def the shipped game does not have tests something no player meets.
- **test_def_cut_literal_names_a_cut_kind_in_any_text** (rule `def_cut_literal`): any text that names only defs the game
  does not have (a cut kind in a tuple of kinds) is a fault.
- **test_a_retired_def_is_a_fault**: RETIRED (only a mod off the full list defines it) is a fault; UNMEASURED is a note. The def index was rebuilt on 2026-12-13 (`def_index_build.py`
  under Windows python.exe, full list eef8f70b4aaab12d): the index of 2026-12-03 lacked the Core row of defs that a mod
  since gone from the full list also defined, so 648 vanilla defs (BiomeDef Desert, ThingDef Plant_Grass, HediffDef Burn)
  read RETIRED; over 43,037 def keys the rebuild moved 648 RETIRED and 1 ABSENT to IN_GAME and moved none away from IN_GAME.
- **test_tool_rules** (rules `tool_unknown`, `tool_arg_unknown`, `tool_arg_range`): each bridge tool a scene calls is in the
  catalogue (the JawaBench C# `[Tool]` declarations, and the committed schema record for the others); each argument is one
  the tool takes (an argument whose name starts with `_` is transport); a literal argument stays inside the range that the
  tool's C# refuses outside (`if (x < lo || x > hi) return Fail`).
- **test_the_csharp_catalogue_reads_parameters_through_descriptions_and_ranges**: the parameter reader holds through descriptions with commas and brackets, a method that is not static, and a nullable
  parameter. Danger: an unknown argument is dropped unread by the bridge, so the scene stages something else than it asks.
- **test_def_field_unknown** (rule `def_field_unknown`): a `jawa/get_defs` field is a field of the def class (the def dump
  lists every field of each class, defaults included); when the defs are named at run time, a field that no def class has.
- **test_stage_args_refuses_a_list_cell_and_an_alias_built_from_a_negative_number** (rule `stage_args`): a stage argument
  that the scene library refuses (`scene_names._plan_stage`, run on the literal entry), a list where the library takes a
  tuple, and an alias that is not letters, digits and _. An alias built at run time (an f-string or a `+` chain) is read
  part by part, each computed part evaluated over the literal values its loop variables take (`str(dx)` over -1..1 is a
  fault; `str(dx+1)` is not).
- **test_plant_ground** (rule `plant_ground`): a plant that a scene sows by its literal name (`jawa/set_plants` ops, a
  `plantDef=` order, a stage `thing=`) gets the ground it needs from the scene itself: a PollutedOnly plant a
  `jawa/set_pollution` in the same file, a plant with a fertility minimum a laid terrain at least that fertile. A scene that
  lays ground named at run time gets a note, not a fault. Danger: a generated map's natural ground (rock, sand) refuses it.
- **test_cast_random** (rule `cast_random`): a raw `jawa/spawn_pawn` of a humanlike kind, or of a kind not known offline,
  is in a function that gives the fixed cast (`scene_cast.fix`, or `jawa/set_pawn_backstory`).
- **test_a_word_of_the_tool_is_no_def_and_kinds_are_read_through_a_loop**: kinds read from a loop over a literal tuple
  are known; `CLEAR` in `jawa/set_plants` ops is a word of the tool, not a def.
- **test_a_waiver_names_its_why_and_turns_the_fault_into_a_note**: a `# stage-check-ok: <why>` comment on the line or the
  line above turns that line's fault into a note that carries the why. A waiver states why the text is right as it stands
  (a negative control that asks for an absent def on purpose).
- **test_a_waiver_file_beside_the_mod_turns_a_matched_fault_into_a_note**: `design/concepts/<Mod>/version/stage_check_waivers.json`
  holds waivers `{file, rule, match, why}` for a source that must not be touched: a comment is a change to what a completed
  check reads, and reopens it. A fault of that rule in that file whose text holds `match` becomes a note with the why. A
  malformed file reads COULD NOT LOOK. The file is in the fingerprint.

### The fixed cast

- **a_humanlike_cast_is_the_fixed_cast** (`selftest_scene_library.py`): `s.stage` gives each humanlike cast pawn the fixed cast unless the entry says
  `story='random'`: the backstories UrbworldUrchin61 and Colonist97, age 30, and the removal of each trait while a work type
  stays disabled. The bridge's own read-back decides it (`jawa/set_pawn_backstory` answers the disabled work types after
  the change); a work type that stays disabled is a STAGING_FAULT that names it. An animal gets no backstory. A kind that
  the facts and our source do not know gets no fixed cast and a `could_not_look` line that says so.
- **test_the_fixed_backstories_disable_no_work_in_the_committed_facts**: both fixed backstories have `workDisables` None in
  the def dump.
- **test_humanlike_reads_the_facts**: `scene_cast.humanlike` answers True for Colonist, False for an animal and None for a
  kind that the facts and our source do not know.
- **test_fix_reads_back_and_removes_traits_while_work_stays_disabled**: a trait that disables work is removed
  and the read-back taken again; a gene or hediff that keeps work disabled is a CastFault. Limit: at most 8 trait removals.
  Danger: a trait that comes back would loop for ever; a pawn carries 1 to 3 traits from vanilla generation, so 8 is more
  than twice any measured pawn.

### The gate

- **the_offline_stage_check_holds_the_offline_card_and_the_live_gate** (`selftest_report_cards.py`): a complete Offline build card reads OPEN while the
  check reads RED (or STALE or NOT RUN, which the gate's read does not give: it runs the check), and COULD NOT LOOK while
  the check cannot be read; the live gate then refuses with the
  check's command first in its path to pass. A fast add with a check that is not GREEN is refused. Danger: a game taken for
  a scene that the offline check could have refused in seconds (LeaningScrub visit 1: 47 rehearsals).

## LeaningScrub visit 1, each fault in its SUMMARY, classed

"Found" means the check names it: on the LeaningScrub tree before the visit's repairs (parent of 297f228386, which landed
the repairs of rehearsals 1 to 46), or on a planted scene in `selftest_stage_check.py` for a form that never landed.
"Prevented" means the fixed cast makes it impossible for a cast staged by the library. "Offline, not found" names a fault
that a dry run could find but this check does not, and why. "Needs the game" says why no offline reading can see it.

| fault (SUMMARY) | class | offline stage check |
|---|---|---|
| `rimworld/get_game_info` carries no payload `success` | HARNESS | needs the game: a reply's shape |
| a bridge load reads the saved tick + 1 | HARNESS | needs the game: engine behaviour |
| `Map.FinalizeLoading` wipes filth under non-Standable things | HARNESS | needs the game: engine behaviour |
| `jawa/get_defs` answers `(no such field)` for `hidden` | HARNESS | found by `def_field_unknown` on a planted call; the visit's call is not in the tree |
| About.xml and a description promise cut bark-wardens | MOD | offline, by another check (`selftest_shipped_text_cuts.py`), not a scene |
| RM_Grellspine needs polluted ground, RM_Grellbush fertility 0.7 | SITE | offline, not found: the plant names come from the def extension at run time (`_lean_defs()`); `plant_ground` finds the literal form |
| a mech cast member has MechEnergy, not Food/Rest | HARNESS | offline, not found: the need list is chosen per cast member at run time |
| generated maps bring flight-capable wildlife | SITE | needs the game: map generation |
| the library takes cells and rects only as tuples; aliases only letters, digits and _ | HARNESS | found by `stage_args` (literal list, alias text) |
| a random cast colonist's backstory disables Hauling or Plants | HARNESS | prevented by the fixed cast; a raw spawn is found by `cast_random` |
| the battery power row has `isPowerTrader:false` and no output | HARNESS | needs the game: a comp's reply |
| the edge arm's map-edge cells are natural granite | SITE | offline, not found: the cells are computed at run time and the module lays Soil elsewhere |
| an ordered Sow answers false, adjacent-sow blocker | HARNESS | needs the game: job engine behaviour |
| `set_plants` refuses an occupied cell | HARNESS | offline, not found: cell occupancy at run time |
| a dead pawn's knife drops beside the corpse | HARNESS | needs the game: engine behaviour |
| `TryTakeOrderedJob` keeps a current Wait | HARNESS | needs the game: engine behaviour |
| a cast Colonist can be a teenager | HARNESS | prevented by the fixed cast (age 30) |
| the duplicate outer shell of walls | HARNESS | offline, not found: bay geometry at run time |
| `saved_range.stage` converts list cells | HARNESS | found by `stage_args` (the same fault as the tuple row) |
| `selftest_saved_range.main()` ran none of its TestCases | HARNESS | offline, by another check (a test runner), not a scene |
| `pen_pin` ticks 2,000,000 exceed 1..600,000 | HARNESS | found by `tool_arg_range` on the tree before the repairs (`ecology_range.py:146` and `:255`) |
| venomvine same-tile regeneration differs | (a reading) | not a fault |
| `jawa/thing_read` read only direct members | HARNESS | needs the game: a bridge capability, repaired in C# |
| 29 arm-eaters against 18 cages | HARNESS | offline, not found: a roster count the check does not make |
| 390 RM_Fuzz cells refused on Sand | SITE | offline, not found: the arm terrain is chosen at run time |
| Cherry Picker blocks `Apparel_PowerArmor` | SITE | found by `def_in_game` on the tree before the repairs (`ecology_range.py:192`) |
| the cut `Cat` (race cut) | SITE | found by `def_cut_literal` on the tree before the repairs (`ecology_range.py:32`, `:189`) |
| the cut `Gun_BoltActionRifle` | SITE | found by `def_in_game` on the tree before the repairs (`ripple_range.py:101`) |
| `Gun_HuntingRifle` is no ThingDef | HARNESS | found by `def_in_game` on a planted call (the guess never landed) |
| stall-forms cage aliases named by negative offsets | HARNESS | found by `stage_args` on the tree before the repairs (`stall_forms_range.py:90`; also `:102`, the wind walls over -12..12) |
| the ripple observer's backstory disabled Hunting | HARNESS | prevented by the fixed cast; a raw spawn is found by `cast_random` |
| the gate was stale; an orphan scene session | (process) | not a staging fault |
| a 99.7 s tick in the null run | MOD | needs the game: performance |
| the healthy-cast refusal named no pawn | HARNESS | needs the game: a refusal's words |
| a Camp with no colonist is removed by vanilla | SITE | needs the game: engine behaviour |
| the mod's hazards act between staging and reading | SITE | needs the game: hazards over time |

Of the 34 faults in that list (the reading and the process stops left out), the check finds 9 offline (5 on the tree
before the repairs, 4 on planted forms), the fixed cast prevents 3, 7 are offline in principle but need a dry run that
computes the run-time values, 2 belong to other offline checks, and 13 need the game.

The tree before the repairs also shows faults the visit had not reached: `check_rollbug.py` equips the cut `Gun_Revolver`,
`validation.py` calls `jawa/get_game_info` (no such tool; the tool is `rimworld/get_game_info`), spawns the cut `Sheep` and
gives no fixed cast to the colonists its `_spawn` makes.

## The run on the four mods of 2026-12-13

| mod | sources | found | repaired |
|---|---|---|---|
| LeaningScrub | 55 | 8 | `check_rollbug.py` Gun_Revolver to Bow_Recurve; `validation.py` `rimworld/get_game_info`, Sheep to Muffalo, the fixed cast in `_spawn`, the absent-def probe waived; `sweetline_range.py` the fixed cast on the Camp keeper |
| DirectSun | 4 | 12 (after the rule learned that `CLEAR` is a word of `set_plants` and reads kinds through a loop) | `live_direct_sun_scenes.py` and `live_tree_crowns.py`: the cut Plant_TreePine to Plant_TreeSnagroot (in the game, evergreen, the same 3.0 drawn size and temperatures); the cut Deer off the hot herds and the forest herd (Muffalo); the fixed cast on `live_direct_sun_angle.adult_colonist`; the animal herd spawn waived |
| Pyrelands | 2 | 0 | none |
| ExplosiveKnockback | 17 | 6 | none: each site waived in `design/concepts/ExplosiveKnockback/version/stage_check_waivers.json`, no source touched. The cut props (Squirrel, Gun_Revolver, Gun_Autopistol) staged and passed live in checks of a complete in-game card (Cherry Picker leaves a cut ThingDef in the DefDatabase), and the swap would reopen those checks for no change the player sees; the walk-colony soldiers are drafted at once and take no work. The Conductor may order the swap; it reruns sc_pawn_arc_bruise_sizes, sc_pawn_land_on_pawn_sizes, the lookup-sources scene and the walk-colony frames. |

All four read GREEN after the repairs. None of the repaired scenes has run in the game since: the DirectSun crown scene with
snagroot and the LeaningScrub keeper with the fixed cast are UNRUN.

## What the check does not do

It does not run a scene. A dry run that answers the staging tools from a paper map (terrain, pollution, cast) would find the
seven faults classed "offline, not found"; it is not built. It reads Cherry Picker's SHIP list for every mod, the list
every mod list loads (`modset_builder.CHERRY`); a def that a mod's own small list does not load is not checked.

# RIMMANDRAKE_CATCH_UTILITYCREATURES_TREE_MISS_BY_COLONIST_LOG

Correction to the filed title: the sitting made 21 full runs of `sc_command_yard`, not 26, and 15 of them traced the
tree actors, not 19. The title's count is wrong; the counts on this page are the measured ones.

## spec

The tree section of the UtilityCreatures live scene `sc_command_yard`
(`src/RimMandrake/UtilityCreatures/validation.py`, `_read_command_yard`, the loop that fills `done["fel"]` and
`done["col_cut"]`) failed in 2 of 21 full runs in the Test Pilot sitting of 2026-12-10 on ArchSmall (tier
`utilitycreatures_list`). The two failures have different signatures, and neither was caught under a job log of the
tree actors. Catch each one, name its cause, and repair the mod, the site or the scene.

The two failing moments:

- Run 4 (mod build 43ca46b63eb): the ordered feller's command ended at 750 ticks with give-up `TreesReserved`. Every
  oak of stand 1 was felled, so `clear_trees.fells_every_tree` passed, and `inv_exceptional_at_task.fell_half` read
  FAIL because a command that was given up has no finishing time. `JobGiver_RM_UtilityCommand` gives up with
  `TreesReserved` when another pawn holds the reservation of every tree left in the order
  (`src/RimMandrake/UtilityCreatures/Source/RM_JobGivers.cs`).
- Run f2 (the first-fix build before its commit, DLL md5 940ddaf4): `done["col_cut"]` stayed empty for the whole 60,000-tick
  loop. The scene read `clear_trees.wood_matches_colonist` and `inv_exceptional_at_task.fell_half` FAIL. A look after
  the run counted 4 `Plant_TreeOak` in the rectangle of stand 2. The colonist's cut took 2,500 to 3,750 ticks in the
  other 20 runs.

Theories, each with the reading that tests it:

- Run 4, the untrained feller's nature took a tree of stand 1. In run 10 both fellers start `RM_FellTreeAnimal` from
  `UC.JobGiver_RM_UtilityNature`, and the ordered feller starts its four trees at ticks 62, 370, 550 and 745. Reading:
  in a run that ends `TreesReserved`, the job log of the untrained feller (cast key `fel_u`) shows `RM_FellTreeAnimal`
  on an oak of stand 1 before tick 750.
- Run f2, an oak sapling stood in the rectangle of stand 2. The scene counts every `Plant_TreeOak` in the rectangle
  (`_things(... defname="Plant_TreeOak")`), and a feller's nature plants oak saplings where oaks grow
  (`RM_NatureActKind.FellerPlantSapling`). Reading: in a run with `col_cut` empty, the colonist's job log shows four
  `HarvestDesignated` jobs that succeeded, and the oaks left in the rectangle have thing ids that the staging did not
  make. A probe after run 44 (`e5.py`) found no oak in or round the stands, so this run does not show the theory.
- Run f2, the colonist did not work (a mental state, a need, a missing work type). Reading: the colonist's job log
  shows no `HarvestDesignated` job in 60,000 ticks, and names the jobs it took.

Record of the sitting (Archmagi, `D:\ClaudeWork\rimmandrake\scratch\uc_pilot\runs\`): `run_4.json`, `run_4.log`,
`run_f2.json`, `run_f2.log` (the two failures; only the digger was job-logged), `run_10.log` and later (the tree actors
job-logged: a colonist's lines carry its short name, for example `Hyf: StartJob [HarvestDesignated`). The trace
wrapper is `catch.py` in `D:\ClaudeWork\rimmandrake\scratch\uc_pilot\`; it switches the job log on for the cast keys
`colonist_cut`, `fel`, `fel_u` and `handler` at staging.

## verify

Run `sc_command_yard` under the job logs of the cast keys `colonist_cut`, `fel` and `fel_u` until one tree-section
failure shows, and read the three readings above from that run's log. The job-log switch is vanilla's debug action
"T: Toggle Job Logging"; it is lost at a save and load.

Acceptance test: none, the cause is not known. The failing moments are the two named above.

## criteria

- Each of the two signatures has a named cause with the job-log lines that show it, or a record of the runs made
  without a catch.
- A cause in the scene is repaired in the scene, and the repaired reading is shown on a run. A cause in the mod has a
  check that goes red for it.

## refs

file: src/RimMandrake/UtilityCreatures/validation.py
file: src/RimMandrake/UtilityCreatures/Source/RM_JobGivers.cs
tier: utilitycreatures_list

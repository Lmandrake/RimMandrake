# UtilityCreatures 0.1.0, blind challenge cycle 1

## Start time
2026-12-07T00:04:36Z (UTC), before any mod file was opened.

## Lane 1
Recorded blind, before any builder test, journal, evidence or test table was opened. Command:
`python3 design/concepts/UtilityCreatures/version/blind_challenge/cycle_1/lane1/run_lane1.py` (C# against the four
Verse-free kernel files, plus def checks in Python).

- 51 rows: 21 PASS, 1 FAIL, 4 INFO, 25 UNSETTLED (`not_kernel`, each naming one live bar) [measured].
- The three offline bars are PASS in lane 1: `inv_droid_orders` (defs_no_droid_takes_orders, button_follows_trainable),
  `inv_shovel_for_animals` (defs_digger_bare_handed), `inv_standing_area_or_queue` (command_record_fixed,
  command_record_random: 120 000 random steps with save round trips).
- FAIL `redrag_pit_after_give_up` (bars given_up, whole_utility): after a give-up mid-pit, the same footprint dragged
  again is refused whole ("cell is already at colonist dig depth"). Shrunk form: a 2-cell footprint with one cell at the
  colonist depth. The clearing does skip felled trees (`redrag_stand_after_give_up` PASS).
- INFO: at the bottom of the work-speed slider (0.25) the beast works slower than a skill-20 colonist; placeholder bear
  art and no roster patch (two_beasts waits for his species sittings, as the sheet says).

## Lane 2 reruns
- `lane2/reruns.jsonl`: 6 of 6 offline tests rerun, 6 match the recorded result and last line [measured]. The deciders
  of the three offline bars, `T_OUT_STAYS_OUT` and `T_ORDER_KERNEL`, PASS.
- After the fix, `rerun_relation.py --old 60bbe91` named T_NATURE_KERNEL, T_SETTINGS_SWITCHES and T_OUT_STAYS_OUT:
  `lane2/reruns_after_fix.jsonl`, 3 of 3 PASS (T_NATURE_KERNEL's last line now counts 46 checks, was 40: the six added).
  Every other decider keeps its `reruns.jsonl` row. The live scenes it also names have never run.
- Lane 1 after the fix: `lane2/lane1_rows_after_fix.jsonl`, same 21 PASS, 1 FAIL (`redrag_pit_after_give_up`,
  classed Polish), 4 INFO, 25 UNSETTLED [measured].

## Planted
`lane2/planted_faults.json`, run by `lane2/plant_faults.py` with a private `WINBUILD_ROOT`; `planted_results.jsonl`
ends `tree_clean_after: true` [measured].
- 15 planted: 7 in the kernels (5 order, 2 gizmo), 1 in the defs, 7 in game-side callers.
- Caught by a builder suite: 8 of 15 [measured]. Caught by blind lane 1 also: 9 of 15.
- Kernel and def plants: 7 of 8 caught by a builder suite. `PF_ORDER_ROLE_NONE_ACCEPTED` (the validator accepts a
  drag from a pawn of no utility role) was caught by lane 1 only. It is not reachable: only the two species carry the
  comp, which `T_OUT_STAYS_OUT` reads in defs and patches. Polish line on `version/polish.md`.
- Caller plants: 1 of 7 caught offline (`PF_CALLER_DIG_CHECKS_SHOVEL`, by `T_OUT_STAYS_OUT`). The other 6 (break not
  dropped, own job read as a break, giver ignores the commands switch, load forgets the command, own pit in the home
  area, pen ignored) are Verse-bound and are the live scenes' to catch at Stage 6. The load fault would also have
  survived the scenes as written: see the scene Problem below.

## Faults
`lane2/faults.json`: 2 Problems, 1 Polish.
- Problem, against mod, FIXED 9185afc: `RIMMANDRAKE_FIX_UTILITYCREATURES_REFILL_CHUNK_HALF_LEVEL_FREE`
  (R_REFILL_A_LEVEL, digger_nature, inv_digger_backfills). The digger's refill raised a full FlowWorks level from one
  stone chunk, and a colonist needs two. Found in lane 2, in the caller `JobDriver_RM_RefillPitAnimal`. The kernel was
  right.
- Problem, against scene, PENDING: `RIMMANDRAKE_REPAIR_UTILITYCREATURES_SCENES_LOAD_WHAT_THEY_SAVE`. sc_command_yard
  and sc_whole_season autosaved and never loaded. sc_command_yard never re-dragged the given-up pit. Two FlowWorks
  bridge calls passed `cells=` to one-cell tools, so the depth reads returned nothing and sc_left_to_nature staged no
  refill pit. The repair landed at 0c88b13. It is not shown both ways, because the scenes have never run on any game.
- Polish: `RIMMANDRAKE_POLISH_UTILITYCREATURES_PIT_REDRAG_SKIPS_DUG` (lane-1 FAIL `redrag_pit_after_give_up`). A
  re-drag of the whole half-dug footprint is refused, so the player drags only the undug cells. The bar holds; the
  ergonomics do not. Line on `version/polish.md`.

## Fixes
`lane2/fixes.jsonl`, unit `rm-detached-bench-rimmandrake-judge-utilitycreatures-blind-1796601813`.
- The refill Problem: test first at 6d479bb (red: `selftest_utilitycreatures_nature_kernel.py` rc 1, "never asks
  RM_NatureKernel.RefillRaisesLevel"). Fix at 9185afc (green: rc 0, 46 checks). The DLL is rebuilt with its .srchash.
  `maturation.py red-seen UtilityCreatures T_NATURE_KERNEL` is recorded on the fix-reversed plant. One fresh reader of
  this fix is owed.
- The fresh reader (`fresh_reader.py read --fix 9185afc`, sealed at
  `/mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/9185afcd2a1fe9f159658bfe84e6b9dd9b1d2da0/`): RM_NatureKernel.cs PASS.
  RM_JobDrivers.cs FIX: an own-pit dig whose cell joins the home area mid-job still cut. The reader repaired it at
  1cbb724 (a recheck before DeepenWithin, a selftest check) and flagged the file, so there is no third read. After
  that repair, T_NATURE_KERNEL, T_SETTINGS_SWITCHES and T_OUT_STAYS_OUT rerun PASS (`reruns_after_fix.jsonl`, at 06d96b8).
- The scene repair: 0c88b13 (validation.py), unrun.

## Steward's decisions enacted
None: the sealed file holds no decision for this cycle. The standing default applied.

## Tests edited
`tests_edited.json`: `Source/SelfTest/NatureKernelChecks.cs` (6 checks added), `selftest_utilitycreatures_nature_kernel.py`
(the refill wiring added), `validation.py` (the scene repairs). No assertion was removed or loosened.

## Unsettled
- 25 lane-1 `not_kernel` rows, each naming one bar that proves at Stage 6: the look and roster, real job timing,
  FlowWorks cells, real interruptions, real save and load, pens, signs and the settings page.
- `two_beasts` cannot pass until his species sittings: the art is a placeholder bear and no biome patch exists, as the
  sheet says.
- The scenes' other bridge calls are not checked against the tool signatures. Only the two FlowWorks calls were read.
- `code_review_status.py check` reads UNREADABLE on the changed files, because the locked bars' offline rows ran on
  older builds. The certificate (`maturation.py certificate UtilityCreatures --run`) is the steward's.

## Exit
offline_bars: {inv_droid_orders: green, inv_shovel_for_animals: green, inv_standing_area_or_queue: green}
problems_open: 1
exit_met: false

## Owed
- The scene Problem is open until the repaired scenes are seen FAIL on a plant and PASS on the build. That is their
  first live run (Stage 6). Item `RIMMANDRAKE_SHOW_UTILITYCREATURES_SCENE_REPAIRS_BOTH_WAYS_LIVE` (needs game-up); the
  plant is `PF_CALLER_LOAD_FORGETS_COMMAND`. The Conductor decides whether the version moves to Stage 6 with it.
- `lane2/fix_reviews.jsonl` is the steward's to write. The fresh reader's sealed verdict above is its evidence.

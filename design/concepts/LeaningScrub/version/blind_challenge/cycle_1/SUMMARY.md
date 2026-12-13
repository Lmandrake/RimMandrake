# LeaningScrub 0.1.0 — blind challenge, cycle 1

## Start time
2026-12-13T06:39:21Z (UTC), before any input was opened.

## Lane 1
Recorded blind (inputs: tree.json, sheet.md, plan.md, bars.md, VERSION.json, RM_LeaningScrubMod.cs, Defs/, the named
kernels). One departure from the input list: to place the INFO row E_FIXTURE_DEFS_SHIPPED I grepped `Source/*.cs`
(game code, not tests) for "bank". Command: `python3 lane1/run_lane1.py` (rows `lane1/lane1_rows.jsonl`).

- 126 rows: 29 PASS, 2 FAIL, 3 INFO, 92 UNSETTLED (91 `not_kernel` rows for game-side bars; 1 offline-bar row owed to
  lane 2) [measured].
- FAIL `R_GAPPED_SAMPLING_REFUSED` (route_observer): offences() accepts an agreeing trace and reference whose sampled
  cells skip interior cells (shrunk: cells (0,0),(-1,0),(-3,0)); the bar's false pass "Only endpoints hide the
  dangerous middle".
- FAIL `W_ISOLATED_ENDPOINT_AFTER_GAP` (witness_observer): after a witnessed act, an isolated unlinked trace of the
  same maker 196 cells away keeps the target and refreshes the pursuit (plan.md:89 "one isolated endpoint after a gap
  cannot").
- UNSETTLED `E_OBSERVER_ACCOUNTANT_NOT_IN_KERNEL` (economy_observer): the accountant is not in economy_fixture.py.
- INFO: witness pursuit drops at 601 not 600 ticks; the economy fixture names a def `RM_SweetlineFeltBank` that ships
  nowhere; the builder entry for the witness decider.

## Lane 2 reruns
- `lane2/rerun_offline.py --skip T_SELFTEST` reran 76 of the 77 offline tests (`lane2/reruns.jsonl`): 75 match their
  recorded verdict, 1 differs [measured]. The three offline deciders `sc_route_observer`, `sc_witness_observer`,
  `sc_economy_observer` PASS as recorded.
- `T_LINT_DEFS` FAIL (recorded PASS on an older build): 10 false ERRORs from the shared lint (see Faults). Repaired.
- After the fixes, `rerun_relation.py --old 6d0d569027` named 31 offline tests the fixes touch; with `T_LINT_DEFS` and
  `T_SELFTEST` (351 s) they were rerun into `lane2/reruns_after_fix.jsonl`: 32 of 32 PASS [measured].
  `sc_economy_observer` is untouched and keeps its `reruns.jsonl` PASS.

## Planted
- 19 faults (`lane2/planted_faults.json`): 4 in route_observer.py, 4 in witness_observer.py, 4 in the economy
  accountant and fixture, 1 in RM_SmotherKernel.cs, 5 in game-side callers (RM_MaterialFuel.cs, RM_EconomyCapture.cs,
  EnvironmentalHazards RM_WitnessEvidence.cs x2, RM_ExpeditionRoute.cs), 1 def misspelling for the lint repair.
- 14 of 19 caught (a new failing row) [measured]; baseline all green; `tree_clean_after: true`.
- `PF_ROUTE_ACCEPTS_AUTOMATIC_ON_HAZARD` survived the builder's decider and was caught only by lane 1: a Problem against
  the check, repaired.
- The 5 game-side faults survived every offline suite. Their bars prove at Stage 6: filed as one `Problem_stage6` item.

## Faults
`lane2/faults.json`, 7 records:
- Problem, against mod, FIXED c5c5e43071: `RIMMANDRAKE_REFUSE_ROUTE_OBSERVER_GAPPED_SAMPLING_SILENT_MIDDLE`
  (route_observer accepted a reference whose cells do not touch; cast tracks are sampled per run sample, not per cell).
- Problem, against mod, FIXED c5c5e43071: `RIMMANDRAKE_REFUSE_WITNESS_NAME_ACROSS_ISOLATED_TRAIL_END` (a far,
  unlinked trace kept the witnessed identity).
- Problem, against check, FIXED fa723b45d1: `RIMMANDRAKE_REPAIR_ROUTE_DECIDER_MISSES_AUTO_HAZARD_PERMIT`.
- Polish (pipeline defect), against check, FIXED c5c5e43071: `RIMMANDRAKE_REPAIR_DEFS_LINT_MULTI_NAME_FIELDS_FALSE_ERRORS`.
- Problem_stage6, DEFERRED_STAGE_6, item `RIMMANDRAKE_PLANT_LEANINGSCRUB_GAME_SIDE_FAULTS_AT_STAGE_SIX` (needs game-up).
- Polish, NOTED_FOR_CONDUCTOR: economy fixture names an unshipped bank def; witness pursuit drops at 601 not 600 ticks.

## Fixes
`lane2/fixes.jsonl`, each red then green by `lane2/red_green.py`:
- c5c5e43071 (mod): the two observer fixes, red on parent 6d0d569027 (rc 1), green on c5c5e43071 (rc 0), unit
  `rm-detached-bench-rimmandrake-judge-leaningscrub-blind-cyc-1797143865`. A fresh reader is owed for each.
- c5c5e43071 (check): lint repair, red on plant `PF_LINT_MISSPELLED_COMP_FIELD` (rc 1), green on the build (rc 0).
- fa723b45d1 (check): route decider repair, red on plant `PF_ROUTE_ACCEPTS_AUTOMATIC_ON_HAZARD` (rc 1), green (rc 0);
  the parent's decider stays green on that plant.
- `maturation.py red-seen` recorded for `sc_route_observer` and `sc_witness_observer`.
- After the fixes `lane2/lane1_rows_after_fix.jsonl`: 32 PASS, 3 INFO, 91 UNSETTLED (all `not_kernel`), 0 FAIL;
  `E_OBSERVER_ACCOUNTANT_NOT_IN_KERNEL` settled PASS against the shipped accountant.

## Steward's decisions enacted
None written for this cycle; the standing default held (bars judged as locked; nothing NOTED rests a verdict).

## Tests edited
`tests_edited.json`: selftest_route_observer.py, selftest_witness_observer.py (cases added only), new
src/RimMandrake/Utils/selftest_lint_mod_defs_declarators.py, and the T_LINT_DEFS instrument (lint_scarlands_defs.py,
lint_mod_defs.py).

## Unsettled
- 91 `not_kernel` rows: every bar whose logic is game-side, owed to Stage 6 by its live scene. None names an offline bar.
- Kernel rows covered 29 stage-6 bars partially (gates, clocks, conservation); their game-side remainders are Stage 6's.

## Exit
offline_bars: {route_observer: green, witness_observer: green, economy_observer: green}
problems_open: 0
problems_later_stage: 1
exit_met: true

## Owed
- The fresh read of mod fix c5c5e43071 ran on 2026-12-13 (Gemini, gemini-4-neon-high, session 2fa942e0; record
  `/mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/c5c5e430711c2daf550d2bebeb507ecab7405140/`). It read the two
  selftests as TEST GAP and repaired them at 86f16d73b4 (cases added only: endpoints-only and `ordered` gapped slices;
  witness gap anchored on maker_cell at trail range, contact age on follow, unlinked endpoint after an active trail).
  It did NOT read `route_observer.py` or `witness_observer.py`: both carry a FLAGGED mark on older bytes, and
  `fresh_reader.py` gives a flagged file no further read (`flag_kind` "older") [measured].
- So `lane2/fix_reviews.jsonl` is still unwritten. By the brief this run, the fixer's continuation, never writes it:
  the steward (the Conductor, reader `CONDUCTOR` by `maturation.review_state`) writes the one row per mod fix.
- After the reader's repair, `rerun_relation.py --old 86f16d73b4^` named 30 offline tests; all 30 rerun PASS, appended to
  `lane2/reruns_after_fix.jsonl` [measured]. `maturation.py certificate LeaningScrub --run` restamped the two stale
  deciders: certificate OK, 3 of 3 offline deciders green on this build and seen red [measured].
- Stage 6 owes `RIMMANDRAKE_PLANT_LEANINGSCRUB_GAME_SIDE_FAULTS_AT_STAGE_SIX` at its first visit.

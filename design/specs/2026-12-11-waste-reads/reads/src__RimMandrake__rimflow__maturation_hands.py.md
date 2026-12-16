# Whole waste read: maturation_hands.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 36.
Read all 772 lines at origin/main `8db6ce42e256d0950716f68268c51fbf8e72a617` on 2026-12-16 (07:00 to 07:18 PST),
by detached waste worker w8 on the Work Desktop. Source SHA256 before:
`9e6581cb44f4b3eb99b26a1b52af08ef4a1826217a06831388549608da62592a`; after the repair (794 lines):
`169296ee34998fdbafb056aa355d2083b3a6c42cf35fca76c1d507c38adc74cf`.

## Before the read

The file exists. Its newest clean records are `infrastructure/state/code_review/BENCH.jsonl` (2026-11-27 and
2026-11-28, cleanCount 3); its flags are `flags/BENCH.jsonl:179` (2026-12-02). No reads/ report and no clean record
dated after 2026-12-11 covered it, so the read was owed. The newest source commit was
`94c9425d257aa1e777348184e0b4777d15784469`.

## Recurring caller

`maturation_dispatch.py` tick calls `maturation_hands.observe` on every applied tick (`maturation_dispatch.py:11306`),
under `rm-maturation-dispatch.timer` (`OnUnitActiveSec=60s`). The queue's static chain also names
`rm-clone-return.timer` through `detached_helper.py` and `cli.py`. Readers of its output: `ops_watch.py:4705`
(`maturation.hand_acts_overdue`), `maturation_now.py:1411`. The live tick does not run on this Mac; counts below were
taken in a fixture tick, not on the live store.

## Measured findings

- **Repeated whole reads of the two act stores, wasteful, fixed.** One `observe` read `hand_acts.jsonl` 7 times and
  `hand_folds.jsonl` 6 times: once in `observe` before `collect`, once each in `_fold_named`, `_fold_tick_own`,
  `_fold_his_walk`, `_fold_his_words`, `_fold_conductor_acts`, and once more for the reading. Each of these is a whole
  parse of a store that only grows. Measured by wrapping `_lines` with a counter in a two-mod fixture tick
  (`reads_main`). The tick now reads each file once and keeps its copy equal to the file as it appends
  (`_add_fold`, and appended acts go into the same list). Reads 7 and 6 -> 1 and 1.
- **Repeated reads of the Workshop lane's books, wasteful, fixed.** `collect` called `lane_units` once for each mod
  with runs, and `_fold_tick_own` called it once more: 3 whole parses of `list_dispatch/state.json` in the two-mod
  fixture (in general mods-with-runs + 1). One tick now reads it once. 3 -> 1.

Test: `selftest_maturation_hands.py --only reads` (new section `reads`). On the old module, `reads 3` failed with
`{'hand_acts.jsonl': 7, 'hand_folds.jsonl': 6}` and `reads 4` failed with 3; on the new module both pass. `reads 1`
and `reads 2` check that the same four acts fold (lane run, named act, his walk verdict, reasoned Conductor move) and
the same reading (`recorded 7, open 3, overdue 3`) on both versions. The fix changes no returned value, so the file
is not flagged for it.

## Listed, not fixed

- **Growth with no bound (`unbounded-growth`), listed.** `hand_acts.jsonl` and `hand_folds.jsonl` are appended on
  each tick that sees a new act or fold and read whole on every 60 s tick; nothing trims or indexes them. Size now:
  COULD NOT LOOK (the live store is under the dispatcher state dir on the Linux side, `/mnt/d/...`, unreachable from
  this Mac worker). The last counted figure is 78 acts plus 10 time corrections
  (`design/specs/2026-12-06-pipeline-integration/measurement.md:190`). With one read per tick the cost now scales
  with the store once, not 13 times. No age limit is invented.
- **Ledger read for hand closes**: `model.read()` every `LEDGER_S` (600 s), 0.41 s for 118,884 events on this Mac;
  inside the tick scope it is shared with the tick's other readers (`model.py` `TS.kept`), so it is not counted as waste.

## Polish

- `CONDUCTOR_MIN_WORDS` and the word split in `_has_conductor_reason` copy `conductor_acts.MIN_WORDS` and
  `conductor_acts._words` (two deciders of one count). On four inputs both gave the same answer; no input where they
  differ was found, so this is polish, not a `duplicate-decider` Problem.
- The `list` CLI reads the acts file three times and `census_holds` reads each census whole: hand-run tools, polish.

## Other categories and what is NOT READ

Dead code: every function has a call site (searched `src` for each name); none found dead. Stale requirement: the
pre-2026-11-27 `at_fix` and `key_ts` reading still keys recorded ids and folds, so it is live. No elapsed-time saving
on the live tick is claimed: COULD NOT LOOK (no live store, no systemd here). Not read: `maturation_dispatch.py`,
`maturation_autonomy._road_back_ids`, `helper_checkpoint.known_items`, beyond their call shapes.

Tests before and after: `selftest_maturation_hands.py` all PASS (129 PASS lines before, 133 after);
`selftest_failed_before_reads`, `selftest_never_refuse_conductor`, `selftest_mod_live_count`,
`selftest_accept_mod_live_count`, `selftest_tick_page_own_unit`, `selftest_idle_upkeep_cadence`,
`selftest_maturation_dispatch_reads`, `selftest_live_kinds`, `selftest_maturation_idle_clock`,
`selftest_maturation_rescue`, `selftest_one_live_run_per_mod`, `selftest_pipeline_pause`, `Utils/selftest_tick_sweep`,
`Utils/selftest_needs_conductor` all green after. `selftest_effort_ladder` reads RED with one fail
(`ANTHROPIC_DEFAULT_FABLE_MODEL` unset on this Mac) on the old and the new module alike: pre-existing and unrelated.

# Whole waste read: declaration_check.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 77.
Read all 465 lines (21,842 bytes) at origin/main `75930e9125315136130282ffc2e6a600689c3046` on 2026-12-16
by detached waste worker w7 on the Work Desktop (macOS). Source SHA256 before the repair:
`dd7088ec660d12f8fee0104e2f233051aff7642ff5414097c268d689562f95f4`; after:
`34ccdc5b8bb419b390f6167337c46c94a74a7b073a4e9b07b4e8471e1c17323e`.

## Before the read

`git pull --rebase` succeeded; the file exists. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` (cleanCount 2, 2026-12-02), and a flag of
2026-12-04 stands in `infrastructure/state/code_review/flags/BENCH.jsonl` (module-scope scene statements).
No `reads/` report or clean record after 2026-12-11 covered the file, so the read was owed. This read does not
clear the flag. The source's newest commit before the read was `d862d979098a97de9e20ee67a8e9721d23d0c52f`.

## Recurring callers

- `rerun_relation.Relation.left_out` builds one `Evidence` per relation (lazily) and asks it for each live check
  whose shipped C# changed (`_left_out_touched`). The relation is built by `relate()` in `maturation_dispatch.py`
  (the `rm-maturation-dispatch.timer` tick), `judge_beside.py`, `conductor_assert.py`, `raid_pause.py` and
  `overmeasure.py`. That is the loop path that makes waste here significant. Static reading only: which timer
  firings reach `Evidence` was not measured (no systemd on the Mac).
- The queue's static chain: `rm-clone-return.timer` → `detached_helper.py` → `cli.py` → `tests_name_their_part.py`,
  which only prints this module's `--recall` command as advice (`FIND`); it does not import the module.
- `--mod M` and `--recall` are run by hand.

## Measured findings

- **Repeated symbol-name splitting, wasteful, fixed.** `scene_reach` split each symbol name (`name[key]`) with a
  regex inside its fixed-point loop, so every pass re-split every symbol not yet reached. Counted with a wrapped
  `re.match` over `DC.read(...)` at HEAD (whole reading of every live check), old code then new code:
  Pyrelands 188,392 → 32,141; Ignition 35,309 → 7,257; Gimme Some Slack 803,947 → 283,963;
  FlowWorks 716,327 → 110,599. The split is now taken once per symbol per call, into a local dictionary released
  on return; no cache or retained state was added. Wall time of one Pyrelands reading fell from 0.91 s to 0.33 s
  in one pair of runs (git reads dominate the rest and vary run to run; no daily saving is claimed).
  `t_scene_reach_splits_each_symbol_once` (a 41-symbol chain listed backwards) failed with 861 splits on the old
  code and passes with at most 41 on the new, with the same reached set.
- **Unused `kinds` parameter of `Evidence`, dead, polish.** `grep -rn "Evidence(" src` finds two callers
  (`rerun_relation.py:2420`, `selftest_declaration_check.py:293`); neither passes `kinds`. It costs nothing at run
  time, so it is listed and not deleted.

## Preserved results

The stdout and exit code of `declaration_check.py --mod M` and `--mod M --recall` were byte-identical before and
after for all five mods with an `exercises.json` (FlowWorks, GimmeSomeSlack, Graffiti, Ignition, Pyrelands); e.g.
Pyrelands recall 63 of 173, Ignition 53 of 590, FlowWorks 82 of 681.

## Tests before and after

- `python3 src/RimMandrake/rimflow/selftest_declaration_check.py`: 0 of 58 failed before; with the new test,
  1 of 60 failed on the old code (the new count check), 0 of 60 after the repair. The three planted mutations
  (`--mutate blind|naming|no_rerun`) still go red (32, 14 and 9 of 60 failed).
- `python3 src/RimMandrake/rimflow/selftest_tests_name_their_part.py`: 0 cases failed.
- `python3 src/RimMandrake/rimflow/selftest_rerun_relation.py`: 224 ok lines, then a traceback in
  `t_tick_frees_the_shared_store_after_each_mod` (`maturation_dispatch.sdir` → `os.makedirs` of the Linux state
  directory) on both the old and the new module, identically: pre-existing on this Mac, not caused by this change.

## Other categories and unknowns

No unbounded growth: the module writes nothing. No duplicate decider found: `live()` repeats the
`kind.startswith("live")` test that `rerun_relation.py` writes inline at three places (2402, 2456, 2529), with the
same answer on every input; this is polish. No stale requirement found. `recall()` rebuilds `left_out` per dropped
path by design (it measures each drop alone) and is hand-run.
NOT READ: `rerun_relation.py` itself (its own queue entry), the timer's real call rate of `Evidence`, and memory held
by `_idx` across a dispatch tick (COULD NOT LOOK on the Mac: no systemd, no live dispatch tick).

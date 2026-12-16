# Whole waste read: preflight.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 71.
Read all 463 lines (24,445 bytes) at origin/main `61b5a29239ae24af692338231667414210ffcdd2` on
2026-12-16 07:45–07:55 PST, on the Work Desktop (macOS), by detached waste worker w10.
Source SHA256 read: `0a852b285aa4ef852f9095eb6cd6e6f074a4444e903dcbadb9c525b3e9868484`; after the fixes:
`953eca366c90b151b3ae79514bf6ff57f3468b4124ca9b49ef66729136b053b0`.

## Before the read

No reads/ report covered this file. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3209` (2026-12-05); the later flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:481` remains debt. This historical waste read neither
clears the flag nor declares the component CLEAN.

## Recurring caller

`maturation_dispatch.preflight_worker` (the preflight unit, started by `maturation_dispatch` when a mod
reaches Stage 2) runs `preflight.py run MOD --write` in a pool clone. Queue timer chain:
`rm-clone-return.timer` → `detached_helper.py` → `cli.py` → `maturation_dispatch.py` → this file. The
path is a launch path, so a waste finding here is significant. Per-mod Stage 2 runs are rare (one per
version plus reruns); enabled timers and run cadence were not measured.

## Measured findings

All measurements ran this file in-process with `run_tests=False` (the offline tests a full run starts are
separate commands, their cost is theirs) against this clone's real concept folders and ledger.

- **One `git hash-object` per pin, wasteful, fixed.** `pins_current` started one git process for each pin
  in `bars.md`. Nine mods carry 9 pins, one carries 8. Counted with a wrapped `subprocess.run`: DirectSun
  10 subprocess starts per run, Pyrelands 9, LeaningScrub 9; after the fix 2, 1 and 1 (one git call hashes
  every present pin; an absent pin still reads `absent`). cProfile on DirectSun: the nine calls took
  0.120 s of a 0.245 s run. Wall time per run: DirectSun 0.47 s → 0.28 s, Pyrelands 0.54 s → 0.29 s.
- **Each live row re-reads its scene file, wasteful, fixed.** `entries_written` opened and read a scene
  file once per live row that names it. Counted from the test tables: GimmeSomeSlack 207 reads of 10 files,
  LeaningScrub 79 of 2, ExplosiveKnockback 69 of 15, Pyrelands 42 of 3 per run. Now each file is read once
  per run (a local dict, released when the run returns).
- **The ledger id set is built from whole shards held in memory, wasteful, fixed.** `ledger_ids` read each
  ledger file whole (`fh.read()`), then ran one regex over it. tracemalloc peak on this clone's ledger
  (events.jsonl 3.9 MB plus 20 shards, 63 MB; BENCH.jsonl 43 MB): 301.4 MB before, 1.7 MB after reading line
  by line. The id set is equal (13,542 ids). Time rose from 0.069 s to 0.086 s (measured once each, in-process).
  The ledger grows with every event; this read now costs memory in proportion to the id set, not to the shard.

## Tests and preserved results

New tests in `src/RimMandrake/rimflow/selftest_preflight.py`:
`t_pins_hash_in_one_git_call_and_scene_files_read_once` failed on the old code (3 git calls, 3 reads of one
scene file) and passes (1, 1); `t_ledger_ids_streams_each_shard` failed on the old code (15.7 MB peak on a
7.9 MB shard) and passes (27 KB peak). The full preflight records (without the `at` time) of DirectSun,
Pyrelands, LeaningScrub, GimmeSomeSlack, ExplosiveKnockback and Graffiti are identical between the old module
(loaded from `git show HEAD`) and the new one.

Commands, all green before and after: `python3 src/RimMandrake/rimflow/selftest_preflight.py`,
`selftest_preflight_unit.py`, `selftest_preflight_enforce.py`, `selftest_preflight_backtest_audit.py`.

## Other categories and unknowns

- Dead code: none found. Every check is reached from `preflight()`; `_polish_removed_ids`, `real`,
  `tests_of` and `_aslist` each have call sites in this file.
- Two deciders: `runnable_flags` defers to `maturation._table_runnable` rather than restating it; no
  second decider found.
- Unbounded growth: the file writes only `version/preflight.json`, overwritten each run. None.
- Stale requirement: the legacy `events.jsonl` read is still needed (`model.ledger_files`; commit
  `64ec286120`). None.
- `TN.whole_kind` is called up to three times per path per test (`parts_named`, `files_real`); its
  directory lookup is cached in `tests_name_their_part`, and the cProfile run shows no cost there. Polish.
- NOT READ: a full run with `run_tests=True` (the offline test commands), the pool-clone unit body on
  SteveDesktop (systemd; COULD NOT LOOK on macOS), and the real frequency of Stage 2 runs.

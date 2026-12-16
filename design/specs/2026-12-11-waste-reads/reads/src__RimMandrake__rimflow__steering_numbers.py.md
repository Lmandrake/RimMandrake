# Whole waste read: steering_numbers.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 145.
Read all 158 lines (8,442 bytes) at origin/main `e1466dbf121f612efa1fabdbfbadeac78bb72838` on
2026-12-16 by detached waste worker w4 on the Work Desktop (macOS). Source SHA256 before the read:
`930466b98034855e6c5b4190d89407bd46651fd5d387b237103025ed10c1588a`; after the repair:
`3053b43ba49585f20e2ee092d0177128832e7a183a3b47a7e35c519ba174e2af`.

## Before the read

The newest clean record of the source was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3810`
(2026-12-08); the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:574` (2026-12-08) remains debt.
No `reads/` report or clean record dated after 2026-12-11 covered this file. The source's newest commit was `fe886dc03f`.

## Recurring callers

- **Landing.** `src/RimMandrake/Utils/publish_tree_checks.json:62` runs `steering_numbers.py` as a tree check at
  `./publish` when any of its inputs changes; the input list holds every `src/RimMandrake/rimflow/roles/*.md`, so
  most role edits run it. The selftest `selftest_steering_numbers.py` also runs `check()` against the real tree.
- **Launch.** `detached_helper.py:2494,2503`, `role_launch.py:963` and `whole_jobs.py:734` import only
  `BRIEF_POINTER`; `gemini_worker.py:1876` strips it. Import cost is the module top level only (constants and
  regex text, no I/O). The queue's timer chain (`rm-clone-return.timer` → `detached_helper.py`) reaches this import.

## Measured findings

- **Setting patterns rebuilt for every line, wasteful, fixed.** `text_faults` built and searched one regex for each
  of the 381 declared settings (`control_settings.DECLARATIONS`) on every line: an `re.escape`, an f-string and a
  `re` module cache lookup for each name on each line. One `check()` on this
  tree read 1,306 instruction texts and made 1,933,194 `re.escape` calls (cProfile). The patterns are now compiled once
  per declaration set (`_declaration_patterns`, `lru_cache(maxsize=4)`): 432 `re.escape` calls per `check()`.
  Wall time of `python3 src/RimMandrake/rimflow/steering_numbers.py`, three runs each on this Mac:
  old 7.46 / 7.14 / 7.13 s, new 2.52 / 3.18 / 2.76 s. Output equal: per-file `text_faults` over every role page and
  the eight guiding documents, a synthetic text that hits 60 settings in five forms, and `check(guiding=True)`
  gave byte-identical results before and after. `test_declaration_patterns_built_once_per_set` failed on the old
  module (escape calls > the 10 names) and passes on the new one.
- **Each consumer source parsed twice, wasteful, listed.** `check()` runs `ast.parse` on each of the nine
  `CONSTANTS` files twice (`source_faults` and the string-constant walk) plus `report_cards.py` once: 19 parses.
  One parse of all nine took 0.25 s, so the second parse costs about 0.25 s per landing that runs the check.
  Not fixed: the saving is small next to the remaining cost, and `source_faults` takes text in its tests.
- **Remaining cost, listed.** After the fix, 1,953,490 `Pattern.search` calls (381 names × each line) take 1.8 s of
  the 2.45 s. One alternation regex would cut this, but its match multiplicity differs on a line that names two
  settings, which changes what the check reports; that is not a small change.

## Other categories

- Dead code: none found. `CHECK_GUIDING_DOCUMENTS` is a rollout switch reached by `--guiding` and pinned by
  `test_check_tree_and_guiding_switch`; `config_faults` branches each name a source file that the check reads.
- Unbounded growth: none; the file writes nothing.
- Two deciders: none found.
- Stale requirement: the `modledger.json` retired-key guard and the three config guards police retired numeric
  homes on purpose (boundary page `design/specs/2026-12-08-steering-numbers/boundary.md`); not stale.

## Tests before and after

`python3 src/RimMandrake/rimflow/selftest_steering_numbers.py` fails on this Mac before and after the change in
`t_store_change_reaches_next_call`: two errors, `selftest_steering_context.test_bundle_checkpoint_reads_store` and
`selftest_steering_retries.test_calibration_tries_read_store`, both `OSError: [Errno 30] Read-only file system: '/mnt'`.
The same two errors occur with the origin/main module and selftest. They are a Mac environment fault that the change did not cause.
The other 53 of its 55 cases pass. `t_brief_numbers_have_one_home` (now with the new case) and
`t_technical_numbers_stay_versioned` pass. `selftest_control_settings.py` passes.

## NOT READ

The `/mnt`-dependent cases are COULD NOT LOOK on macOS. Landing frequency (how often a landing runs this check per
day) was not measured, so no daily saving is claimed. The Linux seat's wall time was not measured.

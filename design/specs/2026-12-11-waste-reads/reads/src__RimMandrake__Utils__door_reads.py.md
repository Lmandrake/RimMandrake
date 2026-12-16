# Whole waste read: door_reads.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 66.
Read all 521 lines (27,470 bytes) at origin/main `5492531975a3e62e9fa2ee62ebe824c0aa832c4e` on
2026-12-16, by detached waste worker w10 on the Work Desktop (macOS). Source SHA256:
`f224b8a1a295c37c55e8a022a7f45304bf07db19fd1926c784b49a62d4aba879`. The newest source commit is
`1e76275ee5`. The queue measured 500 lines and 25,779 bytes; later commits added the record globs for
test tables and verdicts.

## Before the read

The newest clean record is `infrastructure/state/code_review/BENCH.jsonl` (2026-11-26). It is older than the
rule date. The later flag of 2026-11-28 in `code_review/flags/BENCH.jsonl` stays as debt. This read does not
clear the flag and does not declare the component CLEAN. No report in `reads/` covered this file.

## Recurring callers

- **Every landing:** `publish.py::_selected_pipeline` gives `pipeline_delta`, which calls `observed_input` once
  for each pipeline test that no earlier rule selects. The replay path `_touched_pipeline_checks` also calls
  `observed_input` once per previously checked test. The legacy path `narrow_by_reads` calls `tree_blobs` once and
  `relation` once per test. After each green pipeline check, the landing calls `keep` once.
- **Timer:** `rm-door-reads-refresh.timer` runs `door_reads_refresh.py`, which calls `tree_blobs` once and
  `freshness` once per test (`door_reads_refresh.py:207`, `:373`). `tip_check.py` reaches the same code.
- The queue's static chain (rm-clone-return.timer → detached_helper → guiding_prose → publish) is an import path.
  That chain does not call the store functions.

## Measured findings

- **One whole pass over the record store for each landing, wasteful, listed (not significant at the measured
  size).** For each test, `observed_input` reads and parses every kept record (up to `TREES` = 16 plus the legacy
  single file) and checks each changed path against each record. I built a synthetic store at the stated full
  size here: 370 tests × 16 records × 350 files each, 187,883,040 bytes on disk. That is larger than the "14 MB a
  set" in the `TREES` comment, so it is an upper bound. One `pipeline_delta`-shaped pass with 32 changed paths
  took 1.18 s wall time, and `is_record` ran 11,840 times. cProfile split it as follows: open plus `json.load`
  about 58%, `_intersection` about 37%. One landing pays about 1 s. Against the measured check-slot waits
  (1,377 s on 2026-12-04, ledger note on `RIMMANDRAKE_CHARGE_PUBLISH_ONLY_ITS_OWN_CHANGE_STALE_RECORDS_REFRESH_AT_TIP`),
  that is under 0.1%. No fix was made.
- **`is_record` filtering repeated per test, wasteful, polish.** `observed_input` filters `changed` and
  `names_changed` through `RECORD_GLOBS` again for each test, although the sets are the same on every pass. The
  measured cost is 0.028 s for 370 tests × 2 sets × 32 paths. The fix is to hoist the filter into
  `pipeline_delta`, but that changes the `observed_input` contract, and the saving is about 2% of the pass.
  Listed as polish; not fixed.
- **Legacy single-record file, stale-requirement candidate, listed.** `_path` and its read in `_documents` serve
  "the one-record-per-test store (before 2026-11-27): still read, never written". The format tuple
  `FORMATS = (2, 3, 4)` and the `format < 4` branches in `freshness` and `_intersection` keep older records
  readable. Whether any such file is left in the live store `/home/mandrake/rm/door-reads` on SteveDesktop:
  COULD NOT LOOK. The host `stevedesktop` does not resolve from this Mac, and Lodestar has no host record for it.
  Each missing legacy file costs one failed `open` per test per pass (370 per landing, inside the 1.18 s above).
  The code is deletable only after a store census shows no format-2/3 record and no single file. Until that
  census exists, this stays listed, with no deletion.

## Categories with no finding

- **Growth with no bound:** none. `keep` prunes to the newest `TREES` records per test after every write.
  Growth in the number of tests is not bounded by this file, but that number follows the pipeline test roster.
- **Dead code:** `observed_input(..., records=True)` is reached only by `selftest_door_record_files.py:102-103`.
  Its docstring names that selftest as the reason it exists, so it is a documented test path, not dead code.
  A search found no other unreached function.
- **Two deciders of one fact:** `relation` and `observed_input` both decide "does the change touch the test".
  They share `_intersection`; `relation` asks only the deciding record, and `observed_input` asks every record
  (the publish delta's documented widening). They are one decider with two scopes, not a duplicate.

## Tests

Before and after (no code changed): `python3 src/RimMandrake/Utils/selftest_door_reads.py` printed GREEN: 0 red;
`python3 src/RimMandrake/Utils/selftest_door_record_files.py` printed ALL PASS. The measuring script is under
the agent storage root `scratch/w66/measure.py`. It ran on the clone's module with a seeded synthetic store,
which it deleted afterwards.

## NOT READ

- The live store's size, record count, format mix and legacy files on SteveDesktop: COULD NOT LOOK (host
  unreachable from this Mac).
- The real per-landing elapsed time in `publish_door.jsonl`: not read. The 1.18 s is a synthetic upper bound
  measured on this Mac, not a live reading.
- The hook `door_reads_hook/sitecustomize.py` (queue position 135) and `door_reads_refresh.py` are separate
  queue entries and were not read whole here.

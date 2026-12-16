# Whole waste read: door_result_cache.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 31.
Read all 1,167 lines (46,428 bytes) at origin/main `8db6ce42e256d0950716f68268c51fbf8e72a617` on
2026-12-16 (origin/main was `07ec197718145b8072b6983d56c76fe90a0c1e06` at report time; the source's newest
commit `eb42cd94b989142df5d8ff540899ac7b5f7690a7` is unchanged). Source SHA256 read:
`c3a0a24db7e6c5ad8f57f2cea2d1a31c960ec56f60b3c606fc43aac8f7679d67`; after the repair:
`6982f6efc7b92b9a45854822f57d06e969309f69c322cca87620e0ac58534cd5`.

## Before the read

The newest clean records were `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` cleanCount 1 and 2,
both 2026-12-09, before the rule date; no `reads/` report and no later clean record covered the file. No flag
names this file. A detached worker on the Work Desktop (macOS) did the read; it held no game or bridge.

## Recurring caller

Every landing: `publish.py:_run_tree_checks` (line 3477) makes one `DoorResultCache` per tree check, and
`run_with_cache` is called once per whole-tree check on the top tree. `lookup` runs once per check, and a second
time when the check waited on a sibling's lease. The queue's static timer chain is
`rm-clone-return.timer` → `detached_helper.py` → `guiding_prose.py` → `publish.py`. The live store
`/home/mandrake/rm/door-result-cache/shadow.jsonl` on Archmagi holds 41,152 events from 2026-12-09 to now,
5,451 to 7,204 a day (MEASURED, read over `tailscale ssh` to `archmagi-wsl`): 24,025 uncacheable,
11,554 recorded, 4,455 shadow_agree, 1,102 miss_red, 16 shadow_disagree.

## Measured findings

- **Each input fingerprinted once per record, not once per lookup, wasteful, fixed.** `lookup` walks every
  green record of the `(test, args, platform)` bucket (up to `MAX_RECORDS_PER_BUCKET = 8`), and
  `_validate_manifest` fingerprinted (SHA-256 of the whole file) each input path again for each record, though
  the records of one check share nearly all inputs. Measured on Archmagi's live store (24 buckets, 179
  records), replaying one lookup per bucket against `/home/mandrake/rm/bench` with the recorded environment
  check left out (the publish environment cannot be rebuilt by hand): 10,943 file fingerprints of 1,406
  unique paths, 501.2 MB hashed for 63.6 MB of unique input, 1.47 s. With the repair the same replay took
  1,406 fingerprints, 63.6 MB hashed, 1.18 s. The repair is one dict of readings per `lookup`, keyed by
  kind and path and passed to `_validate_manifest`; it lives for one lookup only, so a later lookup reads
  every path again and no reading crosses a check. The hit-or-miss answer and its reason are unchanged.
  `t_lookup_fingerprints_each_input_once` (8 records differing in the last input) failed on the old code
  with 328 fingerprints for 41 inputs and passed on the new with 41; it also checks that a matching record
  still hits and that a later lookup sees a changed input. Promise added to
  `design/specs/2026-12-09-complete-input-key-reuse/boundary.md`.
- **Lease files grow with no bound, unbounded-growth, listed.** `KeyLease` writes `leases/<key>.lock` and
  `leases/<key>.json` for each distinct lease key; the key contains the git HEAD sha (`_tree_hint`), so every
  commit makes new files and nothing removes them. Archmagi: 81,682 files, 169 MB, 11,188 to 13,704 new
  files a day since 2026-12-10 (MEASURED by file date). SteveDesktop: 10,584 files, 22 MB. Nothing reads the
  directory whole (`lease_status` and `acquire` open one key's files), so the cost is disk and inodes only, not
  run time. Not fixed: deleting a `.lock` file another process may still `flock` breaks the lease's
  promise `concurrent_publishes_share_one_run` unless the deletion takes the lock first; an age limit is not
  this read's to invent. Listed for the lease's owner.
- **The shadow log grows with no bound, unbounded-growth, listed.** `_log_event` appends one line per check to
  `shadow.jsonl`; nothing trims it. Archmagi: 9.9 MB, about 6,000 lines a day; SteveDesktop: 1.4 MB.
  No pipeline code reads it (only the selftest calls `read_events`; the waste scan of 2026-12-14 read it by
  hand), so it costs no run time. Listed, not fixed: it is the evidence of shadow mode, and no age limit is
  invented here.
- **Large buckets, wasteful, polish.** The largest bucket file is 26.7 MB (8 records of
  `selftest_biome_twins_retired.py`, 12,435 inputs each); the 24 buckets hold 155 MB and loading all of them
  took 0.65 s on Archmagi. Each check loads only its own bucket, once or twice; the read is bounded by
  `MAX_RECORDS_PER_BUCKET` and `MAX_CACHE_ENTRIES`. No fix.

## Measured with no finding

- Every one of the 179 live records misses on `env_mismatch` when replayed with a hand environment, so the
  real-landing hit rate cannot be read here; the log's 4,455 shadow_agree rows show records do match in
  publish. Not a finding.
- `runner_version()` reads three source files once per `DoorResultCache`, that is once per tree-check pass:
  bounded and small. `_prune_buckets` scans `records/` (24 entries) after each store: small.
- `lease_status` is called only by the selftest. It is the documented inspection door of the lease
  (`dead_lease_worker_reads_miss_not_green`), so it is not dead code.

## Tests

Before: `python3 src/RimMandrake/Utils/selftest_door_result_cache.py` rc 0, 57 ok lines, 0 failed.
After: rc 0, 63 ok lines, 0 failed; `run_selftests.py --only src/RimMandrake/Utils/selftest_door_result_cache.py`
GREEN, 6.8 s (not contained: no cgroup v2 on macOS).

## NOT READ

- Run time on SteveDesktop's store: not replayed (sizes only).
- The real publish environment: the live replay left the recorded environment check out, so a real-landing
  lookup stops at `env_mismatch` sooner or later than the replay did. The fingerprint counts are for lookups
  that get past the environment check.
- `door_cache_tracer.py` and `sitecustomize.py` are other queue entries and were not read here.

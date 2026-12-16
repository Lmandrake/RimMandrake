# Whole waste read: maturation_rescue.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 33.
Read all 877 lines (45,151 bytes) at origin/main `8db6ce42e256d0950716f68268c51fbf8e72a617` on 2026-12-16,
by detached waste worker w5 on the Work Desktop (macOS). Source SHA256 before the repair:
`f058399fe7c1b455d18334fdd33b21ab2625fd2e9bbbe0c1027a9f412884f35c`; after:
`ba36c31207e33ecea905ee14a107d3445b3330924ec46f12695360746cbbc7af`.

## Before the read

`git pull --rebase` succeeded; the file exists. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1908` (2026-12-06), and the newest flag
`infrastructure/state/code_review/flags/BENCH.jsonl:478` (2026-12-06). Neither is dated after 2026-12-11, so
this read was owed. No reads/ report covered the file. The source's newest commit was
`ec1148e6527c0be04a2e45f7fc28928e63397cd3` (2026-12-07).

## Recurring caller

`rm-maturation-dispatch.timer` (every 60 s, `OnUnitActiveSec=60s`) runs `maturation_dispatch.py tick --apply`;
`maturation_dispatch._tick` calls `observe()` on each applied tick (`maturation_dispatch.py:11311`). `observe()`
calls `read_records()` once for each advancing mod that is not held. The queue's own timer chain
(`rm-clone-return.timer` through `cli.py` and `maturation_dispatch.py`) reaches only the import. The `scan`,
`status`, `list`, `outcome` and `rescue` commands are hand tools: polish only.

## Measured findings

All counts were taken in this clone against the real `design/concepts` tree and the 12 mods of
`infrastructure/state/control/snapshot.json` `advancing`, calling `read_records` with a counting git runner and a
counting `maturation.load`. This is the work of one tick before the hold filter: on Archmagi some of these mods may
be held, which lowers the count.

- **Stage record loaded three times per mod, wasteful, fixed.** `read_records`, `read_blind` and `read_ingame` each
  called `maturation.load(root, mod)`: 3 loads per mod, 36 per tick over the 12 advancing mods. They now share the
  record that `read_records` loaded: 1 load per mod, 12 per tick. `read_blind` and `read_ingame` keep their old
  call shapes (`rec=None` loads as before; `selftest_live_kinds.py` calls `read_ingame` directly). One load of all 12
  records measured 8.3 ms, so the saving is about 5.5 ms of a tick. It is significant only because it is on the
  60 s timer path. The new check `reader: read_records loads the stage record once and reads the same runs and
  rounds` failed on the old code (read 3) and passes on the new; the runs and rounds equal those of the earlier read
  of the same fixture.
- **`git log -p` per mod per tick, wasteful, listed (not fixed).** `read_nudges` starts one
  `git log --reverse -p --unified=0` over the mod's 14-day window for every advancing mod on every applied tick.
  Measured: 11 git calls (MachineLooks has no source paths), 47.98 MB of stdout in all, 8.7 s of git wall time,
  WreckedMachines alone 25.0 MB and 3.30 s. The answer can only change when a commit lands on the mod's paths or
  the 14-day window drops one. A cache keyed on the clone's HEAD and the window's start day would remove almost
  all of this cost. The fix is not small: it adds kept state between ticks, and it changes when C2 sees the history
  (a window edge moves each tick). It is listed for a worker that can measure the Linux tick (`own_cgroup.run`
  memory) and write the cache's page first.

## Preserved results and scope

`python3 src/RimMandrake/rimflow/selftest_maturation_rescue.py`: before the repair 87 PASS, 0 FAIL; with the new
check on the old code 88 checks, 1 FAIL; after the repair 88 checks, 0 FAIL.
`selftest_live_kinds.py` (calls `read_ingame` directly): PASS, 30 tests. `selftest_own_cgroup.py`: 0 of 51 failed.
`selftest_handoff_record_writers.py` fails 2 cases (`small_table1_writers_shadow_and_match_census`,
`a_live_writer_writes_no_old_line_off_the_conductor_live`) with `flock: command not found`, the same way on the
unchanged origin/main file: pre-existing, a macOS gap, not this change (lesson filed).

## Other categories and unknowns

- **Growth with no bound:** `rescue_proposals.jsonl` is appended once per proposal and read whole once per tick
  (`read_stats`). Its size and daily growth: COULD NOT LOOK. The Dispatch state dir is on Archmagi (`/mnt` paths;
  `sdir()` raised `Read-only file system: '/mnt'` here), and the host did not resolve from this Mac. Proposals are
  keyed once ever, so the file grows only with new evidence; no trim is proposed without a measurement.
- **Dead code, duplicate decider, stale requirement:** `_numbers` repeats `maturation.cycle_numbers` and
  `visit_numbers` in shape, but it is one listing helper over the same folders, not two deciders that can disagree;
  polish. The C5 criterion is retired, and its only code left is the `RETIRED` tally row, which `status` still reads
  for old proposals; not dead. No other finding met the evidence bar.
- **NOT READ:** a live tick on Archmagi (Linux memory and wall time under `own_cgroup`), the stats file, and the real
  hold set. No daily savings figure beyond the per-tick counts above is claimed.

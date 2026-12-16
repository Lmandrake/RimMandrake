# Whole waste read: waitalive.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 41.
Read all 813 lines (38,045 bytes) at origin/main `61f483b74d0de6ce8431f903145f857b98991033` on
2026-12-16 by detached waste worker w9 on the Work Desktop (macOS). Source SHA256 before the read:
`76c23f2eb1f1127f8770e5ac739d911002b4eaabebd034bab0a123aeafb4a69d` (newest source commit
`7228fdd9eb9d4c011994fd5b079a70f8f42025d9`); after the repair: `6e6c536046b2a83c532a7323c48317ad7c616d283fa5e6b2f3adfdbc336bf5cf`.

## Before the read

The only review record of the file is the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:11`
(2026-11-24: two fixed findings of name reuse). No clean record and no `reads/` report dated after 2026-12-11
covered it, so the read was owed. The flag stays; this read neither clears it nor declares the file CLEAN.

## Recurring callers

- Every detached run: `detached_helper.py` briefs each run to wrap its long commands in `waitalive.py run|attach`
  (one wait polls up to 55 min). The queue's static timer chain is `rm-clone-return.timer` →
  `rm-clone-return.service` → `detached_helper.py` → this file.
- `progress_guard.py` imports `waitalive.tree_cpu` and `CouldNotLook`; `publish.py`, `finish.py`, `role_launch.py`,
  `scratch_reap.py`, `door_cgroup.py`, `style_door.py` and `time_budget_lint.py` import `progress_guard`, so
  `tree_cpu` runs on landing and launch paths (Linux only; on darwin `progress_guard` reads `ps`).

## Measured findings

- **Job record and boot id re-read on every poll, wasteful, fixed.** `wait()` called `running(d)` once a poll; it
  re-read `job.json` and `/proc/sys/kernel/random/boot_id`, though `job.json` is written once by the supervisor
  and the boot id cannot change under a wait. A scripted 10 s wait of a live job (process table, clock and control
  store stubbed) took 51 polls and read `job.json` 53 times, `exit.json` 104 times and the boot id 52 times. After the
  repair (`lives(job, boot)` with the record and boot read once a wait) the same wait read `job.json` 1 time,
  `exit.json` 52 times and the boot id 1 time. A 55 min wait at the 2 s poll is about 1,650 polls, so about
  1,650 file opens of `job.json` and 1,650 of the boot id, and 1,650 of the doubled `exit.json` read, are saved per
  wait [count from the poll cadence, not a timed run]. `running()` stays for `take_folder`, `prune` and a wait with no
  job record. `t_a_wait_reads_the_job_record_once` failed on the old code (53/104/52) and passes on the new (1/52/1).
- **Each process's argv read twice a look, wasteful, fixed.** `Look.look` read `/proc/<pid>/cmdline` of every process
  of the job's tree in `publish_jobs` and again in the Windows-and-scene loop. With a 5-process tree one look read
  argv 10 times; now 5. `publish_jobs` takes the look's memoized reader (default `argv_of`, so its other behaviour is
  unchanged). `t_a_look_reads_each_argv_once` failed on the old code (10 reads) and passes on the new (5).

Both repairs keep every verdict path: the end, DIED, HUNG, COULD NOT LOOK, STOPPED and STILL RUNNING branches read the
same facts in the same order; only repeated reads of facts that cannot change within one wait or one look are gone.

## Other categories

- **Full `/proc` scan per look, listed, not changed.** `tree_of` reads `/proc/<pid>/stat` for every process on the
  machine each 2 s look (and twice on a look that finds a new publish worker). The count is the machine's process
  count per look; on this Mac there is no `/proc`, so the process count and time on Archmagi or SteveDesktop are
  COULD NOT LOOK. A narrower walk would need a children index the kernel gives only per task
  (`/proc/<pid>/task/*/children`), which misses re-parented session members; not a small fix.
- **`verdicts.jsonl` grows with no bound, listed.** Each wait appends one line to `<data root>/waitalive/verdicts.jsonl`;
  nothing trims it, but no code reads it (search of `src`, `infrastructure`, `skills` for `verdicts.jsonl` beside
  `waitalive`: only this file's docstring), so it is not read-whole growth. Size and daily additions on the Linux
  machines: COULD NOT LOOK from this Mac. `prune` keeps job folders 14 days; no age limit was invented here.
- **Dead code: none.** `tree_cpu` has one caller (`progress_guard._tree_cpu`); every other function has a call site
  in this file or its selftest.
- **Two deciders: none found.** `progress_guard._tree_cpu` decides tree CPU on darwin by `ps` and calls `tree_cpu` on
  Linux; the two do not run on the same machine.
- **Stale requirement: none found.** The WSL interop branch (`is_windows`, `win_name`) serves Archmagi's live games.

## Tests

`python3 src/RimMandrake/Utils/selftest_waitalive.py` before: PASS of the 3 portable tests and UNMEASURED for the
18 `/proc` promises (no `/proc` on darwin; pre-existing). After: PASS of 5 portable tests (the two new count tests run
without `/proc`), the same 18 `/proc` promises UNMEASURED. `python3 src/RimMandrake/Utils/selftest_progress_guard.py`:
PASS after.

## NOT READ

The 18 `/proc` promises of `selftest_waitalive.py` did not run on this Mac: a Linux run of the whole selftest after the
repair is owed and was not taken. The live elapsed time of one look, the machine's process count, and
`verdicts.jsonl`'s size on the Linux machines were not measured (COULD NOT LOOK: no `/proc`, no `/mnt`, no systemd here).
No daily saving in wall time is claimed.

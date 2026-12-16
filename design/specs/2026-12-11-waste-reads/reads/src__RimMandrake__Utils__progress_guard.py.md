# Whole waste read: progress_guard.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 152.
Read all 178 lines (7,181 bytes) at origin/main `c35865e3b600e434bda840c90e4c2ea1fbd80416` on
2026-12-16 by detached waste worker w9 on the Work Desktop (macOS). Source SHA256 before the fix:
`22bce97fcf2cbe9dc494e9b40ef4a32519629fc40b20de483d378c173590d023` (newest source commit
`ee5fb82bf19a6f72fb27609703638ff9f4bf8d4a`).

## Before the read

The source matched origin/main. The newest clean record was `infrastructure/state/code_review/BENCH.jsonl`,
2026-11-28 (the queue's old read); the flag of 2026-12-03 in `infrastructure/state/code_review/flags/BENCH.jsonl`
remains debt. No reads/ report or clean record after 2026-12-11 covered this file, so the read was owed.

## Recurring callers

- Landing: `publish.py` runs every door check through `progress_guard.run` (line 3605) and the files-from check (1646);
  `door_cgroup.py::run` uses `communicate` and `run`.
- Tests: `run_selftests.py` (line 546, 552) guards each selftest with `communicate`, so the nightly and every
  `--only` run pass through it once per test.
- Timer: the queue's chain `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` →
  `role_launch.py` (`kill_session`, line 2421–2439); also `scratch_reap.py` (du, find, prune) and `finish.py`.

## Measured findings

- **A CPU reading of the process tree while output already proves life, wasteful, fixed.** `communicate` read the tree's
  CPU time on every poll (`POLL_S` 2 s), even on a poll where a pipe had just grown, though one growth alone decides
  "alive". On macOS each reading is a `ps -S -axo` over every process: 92.8 ms a call (mean of 20, 1,186 processes,
  load average 40). On Linux it is a read of every `/proc/<pid>/stat` (COULD NOT LOOK here: no /proc on the Mac).
  A child writing every 0.25 s for 10 s took 5 tree readings before and 0 after; a silent 10 s child took 4 before
  and 4 after (the hang decision still reads CPU on every silent poll). The reading is now skipped only on a poll
  where output grew; the silence clock, the backstop and the could-not-look rule are unchanged.
  `t_a_writing_child_costs_no_cpu_reading` failed on the old code with 8 readings in 4 s of output, then passed with 0.
  New promise `a-writing-child-costs-no-cpu-reading` added to `design/specs/2026-11-24-progress-guard/boundary.md`.

## Other categories

- **Unbounded growth:** none. The guard keeps output chunks in memory only for the life of one child, which is its job
  (it returns the whole output); it writes no file.
- **Dead code:** none found. `_parse_ps_time`, `_tree_cpu`, `Hung`, `kill_session`, `run` and `communicate` each have
  callers (grep of `src` for `progress_guard`); the `days-` branch of `_parse_ps_time` serves ps output past 24 h CPU.
- **Two deciders of one fact:** the macOS `_tree_cpu` parallels `waitalive.tree_of` on Linux, but they read different
  platforms and never answer the same input, so this is not a duplicate decider. One difference is polish: macOS matches
  the job by process group, Linux by session; with `start_new_session=True` (every caller of `run`) these are equal.
- **Stale requirement:** none. The WSL evidence in the `SILENCE_S` budget comment still names a live danger page.

## Tests

`python3 src/RimMandrake/Utils/selftest_progress_guard.py`: before the fix 15 PASS, RESULT PASS; after it 16 PASS,
RESULT PASS on this Mac at load ~40.

## NOT READ

The Linux `/proc` path of the CPU reading was not run (COULD NOT LOOK on macOS). How many door checks and selftests
write output on most polls was not measured, so no daily saving is claimed; the saving is per writing poll, as above.
The timer chain is static reachability; whether `rm-clone-return.timer` is enabled was not measured.

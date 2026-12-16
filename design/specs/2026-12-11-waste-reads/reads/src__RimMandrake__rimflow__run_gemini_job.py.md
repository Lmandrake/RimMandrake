# Whole waste read: run_gemini_job.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 157.
Read all 147 lines (6,531 bytes) at origin/main `e56dcdcdf69191272e65ba58515f5c3c1c8d9fee` on
2026-12-16 by detached waste worker w6 on the Work Desktop (macOS). Source SHA256:
`5c0dccf4a914541cc6478501c71c3bbf72e063761e6ad41d532babb867b423e6`.

## Before the read

The file exists; its newest commit is `fe4bc94364` (2026-12-14, oversized agy prompts go to a file).
The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:370`, dated 2026-12-01,
before the rule date, so this read was owed. The later flag in `infrastructure/state/code_review/flags/BENCH.jsonl`
(2026-12-02, resumed round numbering) remains debt; this read neither clears it nor declares the file CLEAN.

## Callers

- Launch path: `whole_jobs.py:888,1030` imports the module and calls `run(job)` for a provider `gemini` whole job;
  `main()` is the systemd-run entry for one job.
- The queue's timer chain (`rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py return --all`
  → `job_clone_return.py`) reaches this file only as a string: `job_clone_return.py:61` and `whole_jobs.py:1093`
  match the script name in a unit description. No timer imports or runs this module. The timer path does no work here.
- The only loop is `run_rounds`, and each of its passes is one agy session that runs for minutes.

## Findings

Measured with a scripted 5-round job (`subprocess.run` replaced, each round adds one progress line, round 5 writes DONE.md):

- **Progress read twice per round, polish.** `count_lines(progress.md)` runs before and after each round:
  10 whole reads for 5 rounds. The `after` of one round equals the `before` of the next unless something else
  writes the file between rounds, so 4 of the 10 reads are repeats. Each read is of a small file, beside a
  multi-minute agy session. This is not significant, so the file was not changed.
- **rounds.jsonl growth, bounded.** The file grows by one line per round: 830 bytes for 5 rounds (about 166 bytes
  a round). `last_round` reads it once per `run`. The growth is bounded by the round count, which the stall stop
  and the whole-job hang guard limit. Not waste.
- **Dead code, polish.** The `state = "running"` initial value in `run_rounds` is never returned, because every exit
  sets state or returns. `GL.pool_of(model)` is computed in `run` and again in each round record. This is cosmetic
  and not significant.
- No duplicate decider and no retired requirement was found. The model check is delegated to `gemini_lane.usable_model`,
  the prompt spill to `agy_transport.prompt_argument`, and the clone return to `job_clone_return.finish_job`.

Significant findings: 0. Fixes: none.

## Tests

The source was unchanged, so the tests ran once on origin/main:
- `selftest_agy_prompt_fits_argv.py`: all green. `selftest_stop_hold.py`: ALL PASS.
- `selftest_conductor_jobs.py`: fails on macOS with `No such file or directory: '/proc/self/cgroup'`.
  `selftest_gemini_lane.py`: fails with `Read-only file system: '/mnt'`. Both failures are pre-existing
  platform failures on unchanged origin/main (Linux-only paths). On this machine they are COULD NOT LOOK, not a pass.

## NOT READ

- Real agy sessions, the live round durations, and the live rounds.jsonl sizes of past jobs on SteveDesktop/Archmagi
  were not measured (no agy run was started; macOS has no systemd units for these jobs).
- The imported modules (`job_clone_return`, `stop_hold`, `codex_lane.make_clone`, `agy_transport`) were read only at
  the call sites; each has its own queue entry.

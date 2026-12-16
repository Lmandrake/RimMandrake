# Whole waste read: selftest_cut_fetch.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 275.
Read all 253 lines (11,513 bytes) at origin/main `d631104812c3bda77df81ec279cf5afe24f3a7b8` on 2026-12-16,
on the Work Desktop (macOS), by detached waste worker w2. Source SHA256 before the fix:
`cbac2a8edb71a9d7a229b045157c07dab667f835a2cbb44044ba2c6922a0b978`; after:
`82511a3c118f78e49c8610a32c06e460b5fd1b70b001ff447c73deb90107e8a1`.

## Before the read

No reads/ report covered this file. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3214`, dated 2026-12-05, before the rule date; the queue
entry shows no flag and no timer chain. The newest commit on the source was `ffa6461093` (2026-12-05).

## Recurring caller

No timer runs this file (queue `timer_chain` is empty). It is a landing-path test:
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_cut_fetch.py.json` runs it at `./publish` whenever
`role_launch.py` or `seat_sync.py` changes. 47 origin/main commits touched those two inputs since 2026-12-06, 39 of
them since 2026-12-09 (`git log --since … | wc -l`). The test declares 12 s; the measured run was 31.5 s.

## Findings

- **One timed-out scene staged twice, wasteful, fixed.** `t_a_cut_judge_fetch_catches_up_outside_the_beat` called
  `t_a_cut_judge_fetch_kills_its_group` again to get its `(asked, repo)`. The call staged a second clone, a second
  2 s fetch timeout and a second kill, repeated four checks, and added one check of its own. Measured: that test took
  3.36 s of the run, and the run printed 9 `judge fetch:` lines where 5 decide everything. Now the first test keeps its
  scene in `JUDGE_SCENE`, and the second test reads it. The second test stages a scene only when run alone. A probe that
  counts timed-out `judge_sync` calls in `main()` read 2 on the old file (exit 1) and 1 on the new (exit 0). Every promise
  of `design/specs/2026-12-06-cut-fetch-kills-its-group/boundary.md` keeps its check. The catch-up check reads the same
  `asked == [repo]`.
- **Blind liveness reading on macOS, listed.** `grandchild_alive` reads `/proc/<pid>/stat`, and an `OSError` counts as
  "not alive". macOS has no `/proc` (`ls /proc`: no such file), so the four "leaves no live grandchild" checks read PASS
  without looking. The boundary page ACCEPTS only a process that runs on Linux, so this is out of scope there. A fix
  would change what the check reads, so it is not made here. A portable reading would be `os.kill(pid, 0)` plus a
  zombie check.
- **Grandchild start missed on macOS, listed.** On this Mac, `grandchild_pid`'s 5 s wait sometimes found no pid file.
  Run 1: both judge-fetch scenes, 4 FAIL. Later runs: `Git.ok` 2 FAIL, then 2 of 3 runs all passed. In one run,
  `t_caller_exception_kills_fetch_group` raised its own `AssertionError`. A direct probe saw `git fetch -q origin` with
  no refspec never start `uploadpack` within 3 s, while `fetch origin main` did. The cause was not found: COULD NOT LOOK
  further on this machine. The same failures occur on unchanged origin/main, so they are pre-existing. Archmagi (Linux)
  is the accepted platform; the file was not run there.

No dead code, duplicate decider or retired requirement met the evidence bar. The test writes nothing outside its
temp dir, which it removes, and it kills each grandchild it finds, so it adds no growth.

## Tests before and after

Commands: `python3 src/RimMandrake/rimflow/selftest_cut_fetch.py`, plus the scene-count probe described above
(not committed; scratch).
- Before, at the old source: 28 ok, 4 FAIL (judge fetch grandchild on macOS), 31.49 s real.
- After: 3 runs gave 2 FAIL (`Git.ok`, the pre-existing macOS miss), all passed, and all passed. One earlier run
  stopped on the pre-existing `AssertionError` in `t_caller_exception_kills_fetch_group`. The probe passed.

## NOT READ

- `role_launch.py`, `seat_sync.py` and `progress_guard.py`: only the functions this test calls were read.
- No run on Linux (Archmagi): the Linux pass/fail and timing of the changed file are UNMEASURED.
- The savings per landing on Linux were not measured. The 3.36 s is a macOS reading.

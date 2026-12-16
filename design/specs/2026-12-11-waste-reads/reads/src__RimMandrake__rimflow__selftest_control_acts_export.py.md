# Whole waste read: selftest_control_acts_export.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 232.
Read all 417 lines (18,945 bytes) at origin/main `c86c2278da38d411553796d9204b834883710dd4` on 2026-12-16
(about 10:20–10:45 PST), by a detached waste-read worker (w4) on the Work Desktop. Source SHA256 read:
`fdae57387258cb8cba92f183b84cd22b23491428cb6a42f19c94d25bdfd01158`; after the repair: `ccf998aa6ecd25b08939f3609dbd8d3b671ee271e0d21c7be068815765677c1b`.

## Before the read

No reads/ report and no clean code_review record dated after 2026-12-11 covered this file. The newest clean record
is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1473` (2026-12-05, the same SHA256 as read here). The
file is not flagged. Its newest commit is `b12c523af6`. The file under test, `control_acts_export.py`, had its own
read at position 123 (`reads/src__RimMandrake__rimflow__control_acts_export.py.md`); this read does not repeat it.

## Recurring caller

`./publish`: `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_control_acts_export.py.json` (recorded
1.6 s on Archmagi, 2026-11-15) runs the file whenever a landing touches its inputs (`control.py`, 41 commits on
origin/main since 2026-12-09; `control_settings.py`, 26). `acceptance/control_acts_export_breaks_accept.py` runs one
test in a fresh interpreter for each of its 11 breaks. No timer chain (queue.json `timer_chain: []`).

## Findings

- **Repeated fixture setup, wasteful, fixed.** `world()` built a bare origin and two clones with 11 git starts
  (init, clone x2, config x4, add, commit, push, pull) for each of the 11 tests, measured by wrapping
  `subprocess.run`. Five `world()` calls here took 1.25, 2.93, 3.43, 1.34 and 2.11 s; a `shutil.copytree` of the
  same folder took 0.137 s. Now `_git_template()` builds the git part once per run, with each clone's origin URL set
  to `../origin.git`, and each `world()` copies the folder. The store and its two acts are made new in each world, as
  before. The new test `t_worlds_copy_one_git_template` failed on the old setup (22 git starts for two worlds) and
  passes now (0). It also checks that the copies are separate: a push in one copied world leaves the other world's
  origin unchanged, and the peer pulls from its own origin.
  Measured, the 11 original tests run in one interpreter: 469 subprocess starts before, 361 after; wall time
  158.9 s and 116.8 s before, 81.3 s and 38.3 s after (alternating runs, load average 15–28). The whole file took 76 s
  before and 40.5 s and 55.1 s after. These times are far over the recorded 1.6 s because the machine was loaded;
  the start counts do not depend on load.
- **Polish.** `t_push_race_rebuilds` makes 132 starts (14.4 s here) because each peer commit is a real pull, commit
  and push: those starts are the race the test replays, so they stay.
- **Polish.** `t_reading_only_on_success` sleeps 0.05 s once so that an mtime can advance; this is one wait with a
  reason, not significant.

No dead code, duplicate decider or retired requirement met the evidence bar. `subject()` (`--subject <rev>`) has a
reachable caller: the repeat guard that `22764a36fe` names. All 11 tests are run by `main()` and named by the
acceptance check's breaks.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_control_acts_export.py`: PASS (11 tests, 76 s).
After: PASS (12 tests), two runs. `python3 src/RimMandrake/rimflow/acceptance/control_acts_export_breaks_accept.py`:
PASS, 11 of 11 breaks rejected by their named test.

## NOT READ

Archmagi's wall time for the repaired file (the 1.6 s row is from 2026-11-15): COULD NOT LOOK from this Mac. The
copied-template fixture on a Linux git: untested. `control_acts_export.py` itself was read at position 123.

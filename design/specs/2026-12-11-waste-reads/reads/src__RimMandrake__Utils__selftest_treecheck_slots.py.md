# Whole waste read: selftest_treecheck_slots.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 191.
Read all 1,856 lines (102,693 bytes) at origin/main `b8edb155a6cf02e95afd5858859cc364535cea74` on
2026-12-16 09:33-09:57 PST, on the Work Desktop (macOS), by detached waste worker w5. Source SHA256 read:
`39b092a6e07219d1efe432fb0ec0b98d63d7f01f780885ec5c47fedf290dfff7`; after the fix:
`f2530314af53344c3cc19775e7d54b41073a173ce3b036b156218300747c1f8d`.

## Before the read

The newest clean record of this file is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1204`, 2026-12-02
(cleanCount 3). The later flag at `infrastructure/state/code_review/flags/OPERATIONS.jsonl:3` (2026-12-04) remains debt.
No report in `reads/` covered this file. The read of position 43 (`treecheck_slots.py`) had read this selftest only
around its load cases.

## Recurring callers

- Landing: `src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_treecheck_slots.py.json` makes this a pipeline
  test of every `./publish` that changes `publish.py`, the boundary page `design/specs/2026-11-24-treecheck-slots/boundary.md`
  or `landed_content.py`. The record declares `"seconds": 15`.
- `selftest_publish_load_pace.py` imports this module and runs its load cases.
- queue.json gives no timer chain (`timer_chain: []`).

## Measured findings

- **A slot flag leaked from one case into the next ones, wasteful, fixed.** `t_a_waiter_reads_the_machine_count_at_each_report`
  read the held slot's name from `/proc/self/fd/<fd>`. On macOS (no `/proc`) that read raised in the waiter thread after
  `Gate.take` had set `RM_TREECHECK_SLOT_HELD` in this process and before `drop()` cleared it. Every later case then
  started its planted holders with the flag set, so those holders passed their gates without taking a slot. Measured by
  running the cases one at a time and diffing `os.environ` around each (scratch harness): after this case the
  environment gained `RM_TREECHECK_SLOT_HELD=<pid>`, and the next case crashed with "fixture did not queue the publish"
  after 54.2 s. With the flag cleared between cases, the same seven cases took 0.8 + 16.1 + 9.1 + 11.1 + 7.2 + 5.4 + 5.8 s,
  and only the first was red. Before the fix, two cases (`a-waiting-publish-whose-work-is-on-main-ends-clean`,
  `ordinary-waiters-still-move-beside-recovery`) each waited out a 50 s fixture budget (52.1 s and 51.0 s measured) and
  then crashed, and `at-most-one-recovery-publish-runs` read 2 recovery holders at once (holders that passed on the
  leaked flag). These were false reds: the code under test was not at fault.
  Fix, in the selftest only: the waiter names its slot by matching the fd's inode against the `slot.*` files, which works
  on Linux and macOS, and it drops the slot in a `finally`. Also, `main()` clears `RM_TREECHECK_SLOT_HELD` and
  `RM_PUBLISH_CHECK_SLOT_HELD` after each case, so no case passes a flag to the next one. What each check reads and every
  wait budget are unchanged.
  Whole file on macOS: before, 76 ok / 5 red in 221.0 s wall (`/usr/bin/time -l`); after, 85 ok / 1 red in 207.9 s wall.
  The new code fixes the 4 reds that the leak caused, and the 4 extra ok lines are checks that now run after their
  fixture no longer crashes. On Linux (`/proc` present) the waiter did not raise, so the leak did not happen on the
  measured cases there. Whether it happened anywhere on Linux: COULD NOT LOOK (no Linux host was run in this read).

The 1 red that remains, `a-wider-waiter-takes-a-slot-no-earlier-waiter-can-take`, is red the same way on unchanged
origin/main. It is pre-existing on macOS: `treecheck_slots.reach_of` reads `/proc/<pid>/environ` for an old waiter's
ticket and returns None without `/proc`. That is module behaviour on a host it does not serve, not a selftest fault, and
this read does not touch it.

## Listed, not fixed

- **Declared cost against measured cost, listed.** The pipeline-test record says 15 s. This read measured 207.9-221.0 s
  wall on macOS for the whole file. The slowest cases, timed one at a time, are 26.5 s (text publish), 24.3 s (limit run),
  18.7 s (one slot across both checks) and 17.0 s (wider waiter); 12 cases each start real `./publish` processes on
  fixture clones. The declared figure is not this read's to change: what reads `seconds` and what it schedules was not
  traced past `publish.py:1684` (form checks only). The Linux wall time: COULD NOT LOOK.
- **Dead compatibility fallbacks, polish.** 15 `getattr(P|TS, ...)` / `hasattr(P, ...)` fallbacks serve a `publish.py` with
  no `door_checks`, `CHECK_GATE` or `RECOVERY_LANE`, or a `treecheck_slots.py` with no `RECOVERY_DIR`, `checks_n`,
  `load_cap` or `load_over`. All seven names exist in the current modules (checked by import). These are test-only branches
  that the current code does not reach. They cost nothing at run time, so they are left.

## Other categories

- **Growth with no bound:** each run makes one `~/.cache/tcslots-*` folder and removes it at exit (`atexit` rmtree). One
  folder (3.5 MB, dated 2026-12-01 22:40) is left from an interrupted run. That is not growth on each run. None found.
- **Two deciders:** none found. The selftest's `events`/`max_overlap` read fixture logs only.
- **Stale requirement:** `OLD_TICKET` (empty tickets of the code before `reach_of`) is still read by `reach_of`'s
  empty-ticket branch, so it is still live.

## Tests

- `python3 src/RimMandrake/Utils/selftest_treecheck_slots.py` on macOS: before, 76 ok / 5 red; after, 85 ok / 1 red
  (the pre-existing `/proc/<pid>/environ` case).
- `python3 src/RimMandrake/Utils/selftest_publish_load_pace.py`: GREEN, 0 red, after the change.
- The 4 leak reds fail on the old file and pass on the new one in the same run order: that run is the test.

## What is NOT READ

`--mutants` (34 plants, each a whole run of about 200 s) was not run: the plants change `treecheck_slots.py`, not this
file's fixtures. No Linux run. `publish.py`'s use of the `seconds` field was not traced in full. No live publish, game
or bridge was touched.

# BOUNDARY: one "is this thing live?" test for every reaper, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/is_live.py`, and its callers: `src/RimMandrake/Utils/scratch_reap.py` (`ended_items`,
`stamp_of_closed_item`, `mention_blocks`, `Tree`, `fixture_dirs`, `runner_named`, `handed_over`),
`src/RimMandrake/Utils/selftest_own_dirs.py` (`proc_start`, `alive`) and `src/RimMandrake/rimflow/detached_helper.py`
(`_proc_state`, `_alive`). Item: `RIMMANDRAKE_CLEAN_ONE_LIVE_TEST_FOR_EVERY_REAPER`, written Fri 2026-12-11. Each
promise has a check of its name in `src/RimMandrake/Utils/selftest_is_live.py`.

## Why

- Class 2 of `design/specs/2026-12-02-brittle-tools-cleanup/record.md` (the Conductor's reading of 2026-12-09): a
  reaper or cleaner decides from the wrong signal. Each reaper read "is this still somebody's work?" its own way: from a
  stamp that a repack rewrites, from a ledger line whose item was done, from a folder name, from a path that a move
  left behind.
- Two cases of the class were still open on 2026-12-11:
  - A PROGRESS note on a done item named a finished clone, and `scratch_reap.py` refused the clone (1.4 GB for three
    days on SteveDesktop, 2026-12-04). The reaper did not ask whether the item that wrote the note was still open.
  - A self-test cut before its end left a temp folder with a half-made git state under a seat's tmp. The reaper read
    the folder's repo as a clone, could not bundle its unmerged index, and failed its run (alarm
    `OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ`, 2026-12-04). The folder's owner marker already said that its process was
    gone, but the reaper read owner markers only on folders with a known test name.
- Two readers of "is this process alive?" existed (`selftest_own_dirs.proc_start`/`alive` and
  `detached_helper._proc_state`/`_alive`), and two readers of "is this item done?" (`scratch_reap.ended_items` and the
  closed-prose test of `stamp_of_closed_item`).

## The one test

`is_live.py` reads three signals. Each signal reads one of three answers: `LIVE`, `NOT_LIVE`, `COULD_NOT_LOOK`.
`COULD_NOT_LOOK` is never `NOT_LIVE`: a reaper holds what it could not look at.

| signal | function | `NOT_LIVE` only when |
|---|---|---|
| owner item open | `item_state(item, last, items_dir)` | the item's prose is in `items/closed/`, or its last lifecycle event is a close, drop or supersede |
| process alive | `process_state(pid, start)` | no such pid, the pid is a zombie, or the pid now has another start time |
| last real work | `upkeep(top)` | (the paths that a read or a repack rewrites; a reaper ages a clone without them) |

`judge(*answers)` folds the answers that a reaper has: `LIVE` when any reads `LIVE`, else `COULD_NOT_LOOK` when any
reads so, else `NOT_LIVE`.

## ACCEPTS (the only inputs this is built for)

- **a-ledger-corpus.** The lines of the ledger shards and the files of `items/` and `items/closed/` of a seat clone, as
  `scratch_reap.corpus()` reads them.
- **a-local-pid.** A pid of this machine, with or without the start time that its owner recorded.
- **an-owner-marker.** A folder directly under `~/.seat-tmp/<SEAT>/` or under the `/tmp` backstop root that holds the
  `.selftest_own_dir` marker that `selftest_own_dirs.own_dir` writes.

## DOES NOT SURVIVE (not promised)

- **a-session-named-by-a-done-item.** A done item's ledger line that names a session dir in its text still pins the
  session for 7 days (the meaning of `selftest_scratch_reap_session_stamp.py`). Only a clone, whose work the reaper
  proves landed or bundles before it deletes, is freed by a done item.
- **a-handoff.** A handoff that names a clone still pins it for 7 days: a handoff has no item.
- **a-pid-of-another-machine.** A pid read on one machine says nothing on the other.

## PROMISES (each one is owed a test of the same name)

- **a-done-items-note-keeps-no-clone.** A note of the last 7 days on a done item (closed prose, or a last close in the
  ledger) that names a clone's path does not keep the clone. The same note on an open item keeps it, the same note on a
  done item keeps a session dir, and a note on an item that the corpus cannot place keeps the clone.
- **a-dead-tests-marked-dir-is-a-fixture.** A folder under a seat's tmp, of any name, whose owner marker names a
  process that is gone, is a fixture folder: no repo inside it is a clone row (so its unmerged index fails no run), and
  the fixture sweep removes it a day after its last change. The same folder whose owner lives is held, and an unmarked
  folder of the same name with a repo stays a clone row.
- **the-three-signals-read-three-answers.** `item_state`, `process_state` and `judge` give `LIVE`, `NOT_LIVE` and
  `COULD_NOT_LOOK` as the table says: a reused pid and a zombie read `NOT_LIVE`, an unreadable stat reads
  `COULD_NOT_LOOK`.
- **every-named-reaper-reads-one-live-test.** `scratch_reap.ended_items`, `selftest_own_dirs.alive` and
  `detached_helper._alive` decide through `is_live`: when `is_live` reads `NOT_LIVE`, each of them reads not live.

## The danger the limits guard

- No new limit. The 24 h TTL, the fixture sweep's day and the 7 days of a ledger mention are unchanged; this page moves
  only which signals they are read from.

## Offline simulation: yes

- The test builds a corpus in a temp tree shaped like the repo, real git repos (one with a merge conflict) under a temp
  root named `.seat-tmp`, a finished child process for a gone pid and an unreaped child for a zombie. Nothing of the
  live ledger, `/proc` of other runs or the real seat tmp is read.

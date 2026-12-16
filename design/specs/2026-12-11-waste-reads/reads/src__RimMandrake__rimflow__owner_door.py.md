# Whole waste read: owner_door.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 91.
Read all 412 lines (18,021 bytes) at origin/main `6f23fb3d5d82a574eb03502ef0f375dcb6a19678` on 2026-12-16,
08:00 to 08:15 PST, by detached waste worker w12 on the Work Desktop (macOS). Source SHA256 read:
`e236c62982ffee7b03a34cd191d36fa035104b4da3e5a42b5e0f841ed9eb7230`; after the fix:
`eb4766389e010b87d29dababfc1e1e46687f54958d0751119aae60127c251ba1`.

## Before the read

The file exists. The older evidence is the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:259`
(2026-12-03). No reads/ report and no clean record for this file dated after 2026-12-11 was found, so the read was owed.
The newest source commit was `740f1cb8785a8bad1c3ea5e8f85ab7ae8371504d`.

## Recurring callers

- **The Conductor window's Stop hook** (`run_end_wake.py::hook_main`), on every ended Conductor turn:
  `_door_ack` calls `ack_shown` and `spawn_ledger_if_owed`; the waiter then polls `pending_for` through
  `_door_watch` (asked again only when a door file's inode, size or mtime changes) and takes lines with `take_for`.
- **The Conductor role's headless launch** (`role_launch.py::_door_lines`, reached from the queue's timer chain
  `rm-clone-return.timer` → `detached_helper.py` → `role_launch.py`): one `unread_with_torn` per launch.
- `seat_restart.py wake` (`show_all`) and `wake_screen.py` (`unread_with_torn`): once per wake.
- `./door` / `owner_door.py say|unread|ack|ledger`: by hand, and the ledger pass that `say` spawns.

## Findings

- **Repeated store read on each Conductor Stop, wasteful, fixed.** `ack_shown` folded the inbox and the marks
  (`_folded`) and then read the marks file a second time, although the marks alone answer which lines shown to
  the session are not yet read. Measured by counting read-mode `open` calls on a temp door with three lines shown
  to one session: before, 1 inbox read + 2 marks reads; after, 1 marks read and no inbox read. The result
  (3 ids marked read) is unchanged. Both files are append-only and never trimmed by design (the page), so each
  avoided read is of a growing file. The new check
  `read-only-after-a-turn-printed-it (a Stop reads the marks once and the inbox not at all)` in
  `selftest_owner_door.py` failed on the old code (`['inbox.jsonl', 'marks.jsonl', 'marks.jsonl']`) and passes on
  the new. The mutant "a Stop reads lines shown to another session" was re-planted on the new text and still turns
  the checks red.
- **Other Stop-path reads, listed, not changed.** `spawn_ledger_if_owed` (same Stop) folds inbox and marks again
  (1 + 1 reads, measured); merging it with `ack_shown` would change the two functions' contract with
  `run_end_wake.py`, so it is not a small local fix. Per Stop the door now reads 1 inbox + 2 marks before the
  waiter starts, down from 2 inbox + 3 marks.
- **`unread()`, polish.** No production caller (search `grep -rn "\.unread(" src` matching the door: 0 outside
  `selftest_owner_door.py`; production readers use `unread_with_torn`). It is two lines and the selftest uses it,
  so it is not worth a touch.
- **Growth with no bound: COULD NOT LOOK.** `inbox.jsonl` and `marks.jsonl` are appended on every line and every
  Stop with a shown line, and read whole by each reader. The live door is under `/mnt/d/ClaudeWork/rimmandrake/dispatcher/owner_door`
  (`doorbell.DEFAULT_STATE`), which this Mac does not mount; the files' size and daily additions were not measured.
  The page makes both files append-only on purpose (no line lost), so a trim is a design change, not a waste fix.

No dead-code, duplicate-decider or retired-requirement finding met the evidence bar: every other function has a
production caller (counted by grep), and `LEDGERED_EVS`, `TestDoor` and `refuse_as_owner` each serve a live
promise of the page.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_owner_door.py` all passed; with the new check added it failed (1 failed).
After: `selftest_owner_door.py` all passed; `selftest_owner_door.py --mutants` exit 0; `selftest_run_end_wake_result.py`
PASS 74/74; `selftest_wake_screen.py` 0 failures. `selftest_messenger.py` has 1 failure
(`messenger-open-never-opens-under-test`: no PowerShell at `/mnt/c/...` on the Mac). It fails the same way with
origin/main's `owner_door.py`, so it is pre-existing and not caused by this change.

## NOT READ

The live door's file sizes and growth (no `/mnt/d` on this Mac). A live Conductor Stop hook was not run; the
counts come from the functions on a temp door. No time saving per Stop is claimed.

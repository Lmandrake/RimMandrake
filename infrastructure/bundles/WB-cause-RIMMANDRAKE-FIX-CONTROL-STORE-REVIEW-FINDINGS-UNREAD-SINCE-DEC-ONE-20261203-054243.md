# Work bundle WB-cause-RIMMANDRAKE-FIX-CONTROL-STORE-REVIEW-FINDINGS-UNREAD-SINCE-DEC-ONE-20261203-054243

Unit: the one control store (`design/specs/2026-11-29-one-control-store/boundary.md`), its restore.

## Members

| ticket | class | state |
|---|---|---|
| RIMMANDRAKE_FIX_STORE_RESTORE_LEAVES_SWITCHES_EMPTY_HOLDS_READ_NONE | REAL | closed at 78767ad897 (+8795c25399); fresh read repair 8d671c1060 |

## Group 1: the restore rebuilds the switches

- Red (parent): the published acts.jsonl (rev 569) restored read 0 held mods of 8 and 0 mod switches of 7 against
  the pushed snapshot; `t_the_restore_rebuilds_the_switches` red on the parent (restored switches []).
- Fix: `control._switch` writes the whole row (said, date, extra) into the off/hold act; `control_settings._replay`
  replays every switch writer (off, hold, on, lift, allow_design, scope stop, undo of an off or a stop, the migrated
  holds of a settings import) and refuses by line an act whose before is not the replayed row. Rows from acts written
  before this fix keep his words and day; their extra is left empty and named (stricter, never fewer holds).
- Real data after the fix: 8 of 8 held mods with his words and day, 7 of 7 mod switches; the extras that no act
  recorded (6 design allowances, DirectSun design_ok) are named by `restore`.
- Gemini worker: `_read_replica_owner_holds` reads `setting('owner_holds.mods')` only; its fixture lift acts now
  record the row the store writes.
- Evidence: `D:\ClaudeWork\scratch\store_restore_fix\` (red_before_fix.log, red_parent.log, red_parent_gw.log,
  after_fix.log, selftests.log).

## End

- Published 78767ad897 and 8795c25399. The fresh read of 8795c25399 is sealed. Its repair, 8d671c1060, makes the
  restore refuse a settings act whose after value is outside its declaration.
- A publish was refused at 851 of 850 line events (selftest_game_lock.py 'query work'). The fix moved the import
  prefix out of control.py. Filed RIMMANDRAKE_NAME_GAME_LOCK_QUERY_LINE_LIMIT_DANGER_AT_ITS_EDGE.

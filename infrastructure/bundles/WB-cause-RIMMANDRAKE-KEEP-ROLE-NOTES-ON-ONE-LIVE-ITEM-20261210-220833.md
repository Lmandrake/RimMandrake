# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261210-220833

System: cause:RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM. Members: 1. Worker seat BENCH, clone RIMMANDRAKE_FIX_TIP_CHECK_RED_C9AEBEF8.det.

## RIMMANDRAKE_FIX_TIP_CHECK_RED_C9AEBEF8

- Class: REAL. Read against the code on 2026-12-10: `python3 src/RimMandrake/Utils/selftest_static_game_state.py`
  printed 1/167 FAIL, UNREVIEWED static `Game rangeGame` in `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRangeTools.cs:15`
  (added by 39c11edb69, the quiet-range tool).
- Outcome check: the same command; shaped ab0963a381; seen red before the change.
- Group 1: read the field. `rangeGame` is itself the Current.Game guard (`RangeActive` pins only while
  `ReferenceEquals(rangeGame, Current.Game)`), so a reload's new Game reads unpinned. Listed in REVIEWED with that reason.
  No C# change: the only cost is that a strong reference holds the old Game until release or the next arm (test range only).
- Landed 58a3397c85 (167/167 PASS). Fresh reader (Codex) FIX on the scanner (a static field split across two lines
  escapes the scan); the reader repaired it at 4188d72768. On origin/main 3575ea6026: 168/168 PASS.
- Live: none owed (an offline census test).
- State: CLOSED at 58a3397c85. Bundle done.

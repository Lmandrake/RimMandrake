# Work Bundle WB-item-RIMMANDRAKE-BUILD-OWNER-MESSAGE-DOOR-CONDUCTOR-BUSY-OR-OVER-CONTEXT-20261203-164528

One member: `RIMMANDRAKE_BUILD_OWNER_MESSAGE_DOOR_CONDUCTOR_BUSY_OR_OVER_CONTEXT`. Class: REAL (a recorded failure on
2026-12-03: the Conductor window at 483k tokens closed in the middle of his questions).

## Group 1: the owner door (part 1) and the messenger (part 2). State: built, published, read live.

- Pages: `design/specs/2026-12-03-owner-message-door/boundary.md`, `design/specs/2026-12-03-owner-messenger-window/boundary.md`.
- Code: 140cee5c187, 1b1a043da90, af71712c8f2, ef1c4ee6b3e, 677f67abc3c, c04a8d06ef9 (origin/main).
- Red first: `selftest_owner_door.py` and `selftest_messenger.py` failed with no module, then on each fresh-read case;
  `--mutants` plants 10 and 6 faults, each red, the unmutated overlay green.
- Fresh read of 1b1a043da90: five FIX cases, fixed test first in ef1c4ee6b3e; the five files flagged. New-machinery
  read of 140cee5c187: one page fix (the argument limit), c04a8d06ef9.
- Live reading (L2, recorded): a door line written while the Conductor window worked was shown 0.1 s after that turn
  ended, and read at the next Stop; an idle window was woken in under 1 s. Evidence:
  `/mnt/d/ClaudeWork/scratch/owner_door/live/READING.md`.
- Left for the Conductor (owed, filed): `RIMMANDRAKE_SHOW_MESSENGER_WINDOW_OWNER_BEFORE_FIRST_SESSION`.
- Not run live: the Conductor quick run's `owner_door.py ack --log` (no quick run fell in this run; its selftest
  passes); a real OWNER line's ledger write and publish (its command path wrote a correct OWNER event once, by
  accident, which was stopped before it landed: lesson 20261203T170349Z).

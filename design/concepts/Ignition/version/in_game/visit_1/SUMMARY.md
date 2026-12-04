# Ignition 0.1.0, in-game acceptance visit 1 (ArchSmall)

Driver: rm-detached-bench-rimmandrake-drive-ignition-in-game-accep-1796403543, item
RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_ACCEPTANCE_VISIT_ONE. Started 2026-12-04 ~9:00 AM PST. Skeleton; filled as the visit runs.

## Why this visit runs every scenario

The brief counted 0 checks to run (17 carried PASS rows). The exit reader refused 15 of them: the scene verdict ledger
read ZERO, because the morning pass's runs name build shas that origin/main never held (local commits replayed by a
landing). So each of the 10 scenarios runs once more, on a published commit.

Pipeline repairs made first:
- `scene.py accept` refuses UNPUBLISHED when the starting commit is not on origin/main (test
  `t_unpublished_start_is_refused`, red before the fix, green after).
- 13 early rows of 2026-12-03 19:09 PST restamped `before_visit` 2 -> 1 (they were stamped while the early-look grid key
  made visit_1 read as driven; da189f22 fixed the stamp code, not the rows). Before the restamp they outranked every
  later row, and sc_breathing read FAIL from a stale row.

## Progress

(in progress)

## Owed cases

(in progress)

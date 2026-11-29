# WB-pipeline-read-utils-20261129-053347: state

Two fresh-reader tickets, 3 files. This worker read each file once, on origin/main bytes. It made none of the fixes that it read.

## Done

| ticket | outcome | commit |
|---|---|---|
| RIMMANDRAKE_READ_FIX_25EE9871F3_WITH_FRESH_EYES | `selftest_door_reads.py`: no broken promise. Test gap: `journalctl --root` and `--image` (named in `records-what-a-test-reads`) had no case. The cases were added: red on a planted fault (PATH_OPTS without them, 2 FAIL) and green on the real code. Then mark-clean | a4b2f0ba95 |
| RIMMANDRAKE_READ_FIX_D74B6EC45F_WITH_FRESH_EYES | `scene_world.py`, `scene.py`: nothing significant against the scene-library, watcher, deviation and scene-judge pages. The with-owner path (`lock_take` query pipe=not words, the WSL child `--with-owner`, the flyer gate in `game_lock.claim`) was read. `selftest_scene_lock_with_owner.py` is green, and so are the pages' registered tests (`check` CLEAN). Both files mark-clean | a7a15baffd |

## Found on the way, fixed in this run

- `design/specs/2026-11-28-visit-share-free-game/boundary.md` had no `Code:` line. Then `code_review_status.py check` read
  every file UNREADABLE (a fault of form). The page now has a `Code:` line (a4b2f0ba95).
- `selftest_visit_share.py` was red at the door as PRE-EXISTING (`the-share-brief-bounds-the-run`). It asserted the
  literal name ArchSmall, but on SteveDesktop the letter b is Steve2. This was a HARNESS fault. The test now asserts
  `game_names.show("b")`: red on a planted `share_lines` fault that drops the game, green on the real code
  (a7a15baffd). The lesson already exists: `infrastructure/state/lessons/20261127T071007Z-BENCH-selftest-that-asserts-game-s-display.md`.

## Live pass

None is owed. The read changed only tests and a page. No in-game check reads these.

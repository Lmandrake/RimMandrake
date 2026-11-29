# Polish: visit first (and other lines on maturation_autonomy.py from its fresh read of 2026-11-28)

- `src/RimMandrake/rimflow/maturation_autonomy.py` `walk_prep_tickets`: reads `VF.REPO`, not the tick's `root` as the
  other readers of `resolve`/`_route` do; a test must patch the module global (`selftest_visit_first.py` test 18).
- `src/RimMandrake/rimflow/maturation_autonomy.py` `chain_owed`: calls `h.get` on history entries without the
  `isinstance(h, dict)` guard that `coverage_stopped` has.
- `src/RimMandrake/rimflow/maturation_autonomy.py`: no blank lines between `releasable` and `LAUNCH` (style).
- not handled: `src/RimMandrake/rimflow/maturation_autonomy.py` `stop_tickets`: a coverage-stopped mod with an open road
  back still lists road-back items homed off the mod as fix tickets (rare combination).
- not handled: `src/RimMandrake/rimflow/maturation_autonomy.py` `_road_back`: at an offline stage, when every offline
  item cannot start but game-only items are open, it returns False, so the game-only exit is not considered (rare
  combination).
- not handled: `src/RimMandrake/rimflow/maturation_autonomy.py` `launch_brief`: the brief path is
  `<item>-<int(time.time())>.md`, so two launches of one item in the same second write one file (rare).

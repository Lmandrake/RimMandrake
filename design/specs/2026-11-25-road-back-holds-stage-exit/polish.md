# Polish beside design/specs/2026-11-25-road-back-holds-stage-exit/boundary.md

## (fresh read, WB-pipeline-read-utils-20261128-122158, 2026-11-28)
- `src/RimMandrake/rimflow/selftest_maturation_road_back_hold.py` the check of advance-writes-the-item-of-the-run-that-moves reads the source text `"item": move_item()`, not a move that `advance` wrote.

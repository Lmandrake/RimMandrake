# RIMMANDRAKE_GATE_HELPER_LAND_SH_RED_LINT_SLIPPED_PAST

A helper run that lands pipeline code with `src/RimMandrake/Utils/land.sh` skips the door checks of `./publish`. On
2026-11-27 commit 87693986ee landed two untagged time numbers in `src/RimMandrake/rimflow/lane_sweep.py` this way, and
the whole-tree time-budget lint then refused every publish until 4206877ef1.

## spec

- In a helper run (`RM_ROLE_UNIT` set), land.sh refuses a landing that changes a path that `pipeline_files` in
  `src/RimMandrake/Utils/pipeline_tests.json` matches (or an `inputs` glob of an `any_change` test), and names
  `./publish` and the matched paths. `./publish` runs the door checks for that path. land.sh does not grow a second
  door that can drift from the first.
- A landing that changes no such path lands as today. A landing outside a helper run lands as today.
- When land.sh cannot read the pipeline list of the landing tree, it says could not look and stops.

## verify

- `python3 src/RimMandrake/Utils/selftest_land.py` (cases: helper pipeline path refused, helper other path lands,
  non-helper pipeline path lands, unreadable list stops as could not look).

## criteria

- A1 L0: `python3 src/RimMandrake/Utils/selftest_land.py` reads ALL PASS; the helper-pipeline-path case is red on the
  parent of the fix.

## refs

file: src/RimMandrake/Utils/land.sh
new: src/RimMandrake/Utils/land_door.py
file: src/RimMandrake/Utils/selftest_land.py

# Boundary: a helper run lands no pipeline path through land.sh

Code: `door()` in `src/RimMandrake/Utils/land.sh`, and `src/RimMandrake/Utils/land_door.py`. Tests: each promise has a
test of its name in `src/RimMandrake/Utils/selftest_land_door.py`.

The failure, 2026-11-27: three builders in one clone blocked each other at `./publish`, and all three landed with
land.sh. Commit 87693986ee landed `src/RimMandrake/rimflow/lane_sweep.py` with two untagged time numbers. land.sh runs
no door check, so the whole-tree time-budget lint went red on origin/main and refused every publish until 4206877ef1.

Why a refusal and not the checks: `./publish` runs its door checks on a full checkout of the landing tree, under the
clone lock and a machine slot, and narrows them by the door-read records. A second copy of that door in land.sh would
drift from `publish.py`. So land.sh in a helper run refuses a pipeline path and names `./publish`, which is the door.

Offline simulation: no. This code is no state machine. The tests run the real land.sh on real git repos in a temp
folder.

## ACCEPTS (the only inputs this is built for)

- **a-helper-run.** A process with `RM_ROLE_UNIT` set and not empty. `detached_helper.py` sets it on every detached
  run, and each child of the run inherits it.
- **a-landing-tree-with-its-pipeline-list.** The tree that land.sh would push, with
  `src/RimMandrake/Utils/pipeline_tests.d/` (one file per row, read with git by `shared_lists.read_pipeline_tests_at`)
  in it, or without it.

## DOES NOT SURVIVE (not promised)

- **a-helper-that-unsets-its-marker.** A helper run that clears `RM_ROLE_UNIT` before it calls land.sh lands as a seat
  does. The marker is how the run is known; nothing else is read.
- **tree-checks-on-other-paths.** A helper landing of a path that is no pipeline path still skips the whole-tree checks
  of `publish_tree_checks.json`. Those checks guard every path; this page promises only the pipeline paths.

## LIMITS

- None of its own. land.sh's git calls and its push keep their own limits.

## PROMISES (each one is owed a test of the same name)

- **a-helper-landing-of-a-pipeline-path-is-refused-naming-publish.** In a helper run, when the landing tree changes a
  path that a `pipeline_files` glob matches, or that an `inputs` glob of an `any_change` test matches, land.sh exits 2
  and pushes nothing. The refusal names `./publish` and the matched paths. This holds in `-m` mode, for a listed folder
  that holds such a path, and in sha mode.
- **a-helper-landing-of-other-paths-lands-as-today.** In a helper run, a landing that changes no pipeline path lands as
  before. A landing tree with no pipeline list lands as before.
- **a-landing-outside-a-helper-run-lands-as-today.** With `RM_ROLE_UNIT` unset or empty, every landing lands as before.
  The program callers of land.sh (the seat tidy timer, the Maturation tick, the Designer stage, role_clones,
  conversations_land, transient_pin) land ledger shards, `conversations/`, pins and `design/concepts/<Mod>/` files,
  which are no pipeline paths (measured on 2026-11-28), so they land as before inside a helper run too.
- **an-unreadable-pipeline-list-is-could-not-look.** In a helper run, when the pipeline list of the landing tree cannot
  be read or parsed, or `land_door.py` cannot run, land.sh prints `COULD NOT LOOK`, exits 5 and pushes nothing. It
  never lands as if no path matched.
- **the-door-names-the-paths-publish-checks.** On the real `pipeline_tests.d`, `land_door.pipeline_hits` names the
  same paths as the two conditions of `publish.pipeline_checks`.

Later lists beside this page: `polish.md`; `next_version.md` (none yet).

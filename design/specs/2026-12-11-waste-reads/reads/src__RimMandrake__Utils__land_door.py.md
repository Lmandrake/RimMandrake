# Whole waste read: land_door.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 180.
Read all 59 lines (2,867 bytes) at origin/main `9a7746f8fcdc65f4c1084791698a3f09fd84a3f9` on
2026-12-16, on the Work Desktop (macOS) by detached waste worker w2. Source SHA256:
`2a4c7e103f17875a15df88b6cd5a0aae3e504bf66f339b93fdf34e01b78ab22e`.

## Before the read

The source's newest commit was `3894abbbe8` (2026-11-30). The queue's old read is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:22` (2026-12-01), which is before the
2026-12-11 waste-read method. No report under `reads/` covered this file, so the read was owed.

## Recurring callers

- Timer chain (queue.json): `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py`
  → `conversations_land.py` → `land.sh` → `land_door.py`. `land.sh` runs `door()` only when `RM_ROLE_UNIT`
  is set (a helper run), so the file runs once for each helper landing. It does not run for each timer firing.
- Import: `src/RimMandrake/rimflow/tweak.py:36,107` calls `land_door.pipeline_hits` once for each `./tweak`.
- Timer firing rate on SteveDesktop: COULD NOT LOOK from this Mac (no systemd). The share of firings that
  land: NOT READ.

## Measured findings

- **Cost for each landing, not waste.** A harness counted calls through `land_door._git`. Three runs of
  `main` on HEAD with 3 changed paths each made **3 git calls** (one `ls-tree` and two chunked `git show`s,
  in `shared_lists.read_pipeline_tests_at`). Wall times were 1.76 s, 4.14 s and 1.27 s on a loaded machine.
  A separate read of the list took 922 ms. The list has 506 `pipeline_files` globs and 82 `any_change`
  inputs across 585 tests. `pipeline_hits` over the 12 paths of HEAD~20..HEAD took 25 ms (2 hits). The
  shared_lists chunking already repaired the cost of one git call for each row (that module's docstring:
  1,093 calls and 42 s before). land_door adds no repeated work of its own: the list is read once and
  matched once. No fix.
- **Two deciders of one fact, listed, guarded.** `pipeline_hits` copies the two conditions of
  `publish.py::pipeline_scope` / `_any_change_hit` (publish.py:2195, 2330). publish uses `fnmatchcase`
  for `pipeline_files`, and land_door uses `fnmatch`. These are the same on POSIX: os.path.normcase does
  nothing there. They differ only on Windows, which runs no landing. The copy exists because publish.py is
  heavy to import in a helper. `selftest_land_door.py::t_the_door_names_the_paths_publish_checks` pins the
  two to the same answer over 7 paths (PASS). This is not a significant waste: the check runs on each
  landing, but a test keeps the two in agreement. Listed. No local fix, because a shared helper would mean
  editing publish.py, which is outside this file's scope.
- **`GIT_S = 120`.** The budget names its danger and its longest measured run (0.1 s). The longest run
  measured here was 4.1 s for the whole `main`, and each git call took well under that, so 120 s is still
  more than 10 times the longest run. Kept.
- Dead code, unbounded growth, a requirement that is gone: none found. All three exits (0, 3, 5) have a
  reader in `land.sh:64-68`.

## Tests

`python3 src/RimMandrake/Utils/selftest_land_door.py`: ALL PASS (5 promises). There was no change, so
no after run was needed. `selftest_land.py` was started too and ran longer than 120 s in the background;
its output reached ALL PASS for the land-door promises that it carries.

## NOT READ

The rate of helper landings each day on SteveDesktop (COULD NOT LOOK: no systemd on this Mac).
`shared_lists.py` beyond `read_pipeline_tests_at` (it has its own queue position).
`land.sh` beyond `door()`. No savings are claimed.

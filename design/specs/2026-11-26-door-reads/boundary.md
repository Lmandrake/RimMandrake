# BOUNDARY: the door runs only the pipeline tests whose last green run read a changed path, Design Version 0.1.0

Code: `src/RimMandrake/Utils/door_reads.py`, `src/RimMandrake/Utils/door_reads_hook/sitecustomize.py`, used by
`src/RimMandrake/Utils/publish.py` (`narrow_by_reads`, the record step in `_run_tree_checks`). Item:
`RIMMANDRAKE_UNJAM_PUBLISH_DOOR_LEDGER_WAITED_THIRTY_MINUTES`, written 2026-11-26. Each promise has a test of its
name in `src/RimMandrake/Utils/selftest_door_reads.py`.

Why: `CLAUDE.md` §After a change, only the checks that the change touches run again. The door picked pipeline tests by
their import closure (`publish.door_inputs`). Hub modules tie that closure to almost every pipeline file
(`role_launch` → `ops_watch` → `testq`; `control` → `detached_helper` → `guiding_prose` → `publish`), mostly through
imports inside functions that a test never calls. Measured on 2026-11-26: a change to `publish.py`, `maturation.py`
or `testq.py` selected 228 or 229 of the 243 tests, about 3640 s of test time. With one read record per test (a
hooked run of all 243 on f3db6b951b, 2026-11-26 4:05 PM PST; 242 green, one `ENOMEM` read of `/mnt/d` that is green
again), 187 records decide and 56 answer unknown (`git ls-files` 16, `git clone` 9, `systemctl` 7, others). Tests run
per change, the closure's against the records' (`evidence/narrow_measure.txt`, test time from a run on origin/main):
`publish.py` 228 → 102 (3638 s → 2556 s); `treecheck_slots.py` 228 → 96 (2542 s); `list_dispatch.py` 228 → 107
(3205 s); `maturation_dispatch.py` 228 → 131 (3419 s); `maturation.py` 229 → 158 (3502 s). The slowest tests read
most pipeline files, so the time falls less than the count.

## ACCEPTS (the only inputs this is built for)

- **pipeline-tests-run-by-the-door.** Python tests that `publish.py` runs from `pipeline_tests.d`, in a check tree
  that is a git work tree, with `RM_ROOT` naming the machine's state folder (`RM_ROOT/door-reads/`).
- **python-with-audit-hooks.** Python 3.8 or later; the hook uses `sys.addaudithook`.

## DOES NOT SURVIVE (not promised)

- **a-read-steered-by-data.** A record decides while the `.py` files the test ran are unchanged at the change's base.
  Data (ledger shards, items, mod records, configs) may move on main meanwhile. A test whose data steers it into code
  that its last run did not load can then be left out when that code changes. A pipeline test is built on fixtures,
  so this needs a test that reads live state (`live_excluded` holds the known ones). The machine's state is such data
  too: a `systemctl` query or `journalctl` reads no file of the tree, so it does not stop a record from deciding.
- **a-new-module-that-shadows-an-import.** The import system's own folder listings are not recorded. A new module that
  would shadow one the test imports from a later `sys.path` folder is not seen.
- **a-reader-that-is-not-python.** A non-Python child aimed at the tree (other than `git` with named paths, a `git
  ls-files` that lists only names, and a short list of programs that read no file) makes the record "unknown": the
  legacy selection keeps the import closure for it. The publish delta uses its observed reads and declared
  inputs, and the tip refresh covers blind records.
- **a-read-by-stat-only.** A test that only asks whether a repo file exists (`os.path.exists`, `os.stat`) and never
  opens it or lists its folder does not record that file. A change that adds or deletes only that file leaves the
  test out. No pipeline test was seen to do this (a census of `exists`/`isfile`/`stat` on repo paths, 2026-11-26).
- **a-record-on-a-shared-network-folder.** The record file takes one append per line from each process. On a folder
  whose appends interleave (`/mnt/d`, measured 2026-11-26), two lines can join into one false path, and both reads are
  lost. `publish.py` writes the record under its own `TMPDIR`, a local disk.
- **cost.** The hook adds about 7% to a test's time (`selftest_dispatch_pilot_holder.py`: 17.4 s to 18.7 s and
  13.4 s to 14.2 s, alternated, 2026-11-26, load 17).

## PROMISES (each one is owed a test of the same name)

- **records-what-a-test-reads.** Under the hook, a test's record holds the repo files that its Python processes
  open or import, in any thread (a hooked child's too, and `git show <rev>:<path>`), and the folders that they list. A
  child that reads only the machine's state adds nothing: `systemctl` with a query verb (`show`, `status`, `is-active`,
  `is-enabled`, `is-failed`, `list-units`, `list-timers`, `list-unit-files`) and `journalctl`, each with no argument
  that is a path (a `/`, or `--file`, `-D`, `--directory`, `--root`, `--image`). `waypoint machine` adds nothing too
  (Lodestar's `machine.py` asks it for this machine's name). Without `RM_DOOR_READS` the hook does nothing.
- **a-read-the-hook-cannot-see-is-unknown.** A Python child that drops or skips the hook, a git child that reads the
  tree as a whole (`status`, `clone`, `ls-files -s`, `ls-files --others`), and any other child aimed at the tree make
  the record answer "unknown", and so does a git child that takes its paths on its input (`cat-file --batch`,
  `hash-object --stdin-paths`), names the whole tree after `--` (nothing, or `.`), or takes a magic pathspec
  (`:(exclude)a.txt` reads every path but one). So does a `systemctl` with any other verb (`start` runs a unit, `link`
  reads a unit file) or a path argument, and a `waypoint` with any other argument. A git child in a subfolder reads its `-- paths`
  under that subfolder.
- **an-untouched-test-is-left-out.** With a record that decides, a change touches the test when it edits the test, a
  file that the test read, or a folder that the test listed. A file in a folder that is new inside a listed folder
  changes that listing too (a glob of `design/specs/*/boundary.md`, or a walk, finds it). Any other change leaves the
  test out.
- **a-folder-gains-an-entry-only-by-an-added-path.** A listed folder gains an entry only when the change adds or deletes
  a path in a folder that is new there; an edit to a file that exists adds no folder. The publish delta's
  `observed_input` reads every kept record, the one-record file of before 2026-11-27 too, and judges a gain against the
  names that the newest record listing that folder saw, so an older listing never makes a folder read as new (2026-12-15,
  Archmagi's door log of 12-03..12-16: 9,296 selections, 66,718 check-s, came from edits under folders that an old
  record's listing lacked).
- **a-listing-is-touched-only-by-a-path-it-gains-or-loses.** A `git ls-files` aimed at the tree with only the options
  that print names (`-z`, `-c`, `--cached`, `--full-name`, `--deduplicate`, `-t`, `-v`, `--error-unmatch`) records
  the listing of its pathspec (none or `.` is its folder; a path after `--` or bare; a glob by its literal head), not
  "unknown". A git child whose `--work-tree` or `--git-dir` aims at a folder outside the tree, or a `clone` whose
  arguments all lie outside the tree, lists and reads nothing of the tree, wherever it starts. A change touches that
  listing only when it adds or deletes a path under it; a rename is both. The door
  hands `relation` the added and deleted paths (`git diff --no-renames --name-status` against the base), and `relation`
  counts them as changed for every read too, so a test that read the old path of a rename runs (the door's change set,
  `git diff --name-only`, names only the new path). A caller that cannot tell counts every changed path as added. A record of format
  3 holds the listings; a door of format 2 reads it as "another format", so it never decides without them.
- **a-record-of-other-code-decides-nothing.** A record whose `.py` files differ at the change's base answers
  "unknown", and so do no record and a torn record. Data that moved on main does not stop a record from deciding.
- **a-tree-that-never-landed-hides-no-record.** A test keeps one record per distinct set of `.py` blobs that its green
  runs read, and the newest record whose `.py` blobs all match the base decides. So the green run of a publish whose
  tree never lands, or lands later, does not hide the record of the base's code (on 2026-11-27, 46 % of the door's
  selected runs were "another version", because each publish overwrote the one record of a test with its own tree's
  blobs: `design/specs/2026-11-26-slow-actions/publish_line.md`). The store keeps the newest `TREES` records of a test.
- **the-door-runs-only-the-tests-a-change-touches.** `publish.py` runs the pipeline tests with the hook and keeps the
  record of each green run. The default selection is specified in [the publish delta boundary](../2026-12-01-publish-door-delta/boundary.md).
  With legacy selection the door leaves out a test that its import closure names only when a record that decides
  shows the change untouched and no `inputs` glob of the test names a changed path. With no base to read, every
  test that the closure names runs, and the door says why.

  `pipeline_selection` infers settings dependencies from fixtures and excludes the fleet JSON paths in
  `settings_source.SETTINGS` from its import matches. The settings guard refuses a test that opens a fleet file.
  An explicit `inputs` glob still applies. See `one-setting-cover.md` for the slot change and its regression.

## LIMITS

- `TREES = 16` records per test (`door_reads.py`). Danger: a store that grows without end (a full set of records is
  14 MB, measured 2026-11-27, and about 100 publishes a day change code that tests read). Need: the line held 11
  publishes at once (4:05 PM PST 2026-11-27). A pruned record only makes its test run again.
- `keep` keeps the first 20 unknown reasons of a record (a display bound: one reason decides).

## PROOF

- The selftest is green on the fix. Five planted faults, each caught by the promise that it breaks
  (`evidence/plants.txt`): `relation` never answers touched; no `.py` check; the hook ignores children; `narrow`
  never leaves a test out; folder listings ignored.
- 2026-11-27, the fresh read (`RIMMANDRAKE_READ_DOOR_READS_FRESH_NOT_BY_ITS_WRITER`): six new checks, each red on the
  parent for its named reason and green on the fix: a new subfolder of a listed folder; `cat-file --batch`;
  `hash-object --stdin-paths`; an empty `--`; `-- .`; `-- paths` of a git child in a subfolder. The real records of
  `selftest_boundary_check.py` and `selftest_codex_lane.py` list `design/specs`, so a new spec folder read "not
  touched" before. Record format 2: a record parsed before the fix answers "unknown" until its test is green again.
- 2026-11-27, one record per tree (`RIMMANDRAKE_MEASURE_PUBLISH_SLOT_DANGER_BEFORE_ANY_CHANGE`):
  `t_a_tree_that_never_landed_hides_no_record` red on the parent (the base's record "ran another version of lib.py"
  after another tree's record was kept; no `TREES`), green on the fix. The one-record file of before
  (`<store>/<hash>.json`) is still read, after the per-tree records, and never written.
- 2026-11-28, `git ls-files` listings (`RIMMANDRAKE_NARROW_DOOR_UNSEEN_READS_SIXTY_EIGHT_RECORDS_TWENTY_KINDS`): on
  SteveDesktop's store, 18 of the 68 newest records with a read the hook cannot see had `git ls-files` first, and
  hooked runs of 5 of those 18 tests show a plain `git ls-files` in the tree. `t_a_listing_is_touched_only_by_a_path_it_gains_or_loses`
  red on the parent (`relation` took no `listed`; the record answered "git ls-files reads the tree as a whole"), green
  on the fix. Five planted faults, each red (`evidence/plants_ls_files.txt`): `relation` ignores the added and deleted
  paths; a listing never matches; a magic pathspec after `--` read as a file (a fault of before, found by this test:
  `git log -- ':(exclude)a.txt'` recorded a read of a file of that name and left the test out); `relation` does not
  count a rename's old path as changed; the door passes no deleted path. Acceptance: `acceptance_ls_files_listing.py` beside this page. Records
  of format 2 still decide; a plain `git ls-files` record answers "unknown" until its test is green once under the fix.
- 2026-11-28, the same item: `systemctl` queries and `journalctl` (10 of the 57 newest records with an unseen read had
  a `systemctl` child first, 2 `journalctl`; hooked runs of `selftest_pipeline_pause.py` and `selftest_lane_sweep.py`
  show only `systemctl --user show -p ActiveState --value <unit>`). The new checks of `records-what-a-test-reads` and
  `a-read-the-hook-cannot-see-is-unknown` red on the parent (the three query lines answered "a systemctl child aimed
  at the tree"), green on the fix; three planted faults each red (`evidence/plants_state_children.txt`).
- 2026-12-28, RIMMANDRAKE_RUN_WEEKLY_CRYSTALLIZE_2026W53: `waypoint machine`. On Archmagi 37 of the 170 newest records with
  an unseen read held "a waypoint child aimed at the tree" (Lodestar's `machine.py`, inherited folder), so those tests ran on
  every pipeline landing: 30 of the tip check's 94 check-hours of the week. For `selftest_seat_restart.py` (577 runs, 6.9 h) it
  was the only unseen read, and 15 of 284 landings touched a file that the test reads. Under the hook `waypoint machine`
  records no read of the tree. The new line of `records-what-a-test-reads` red on the parent, green on the fix; a planted
  fault (every `waypoint` call reads as state) turns `a-read-the-hook-cannot-see-is-unknown` red. A kept record answers
  "unknown" until its test is green once under the fix.

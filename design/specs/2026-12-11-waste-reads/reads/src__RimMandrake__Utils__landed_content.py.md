# Whole waste read: landed_content.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 150.
Read all 132 lines at origin/main `5238c365b9755951067fcbb93e31e0dc9c89d6b3` on 2026-12-16 by detached
waste worker w3 on the Work Desktop (macOS). Source SHA256:
`85c7ded690029901dd787e64b323a95bae3d5a7cfbd2ab9679d913a837e2a078`.

## Before the read

The file exists. Its newest commit is `26d3893877` (2026-12-04). The newest code_review records are
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` (clean, 2026-12-06, on the pipeline_files glob record)
and a BENCH record of 2026-12-04. No reads/ report or clean record dated after 2026-12-11 covers it, so this read was owed.

## Recurring callers

- `rm-publish-watchdog.timer` (`OnUnitInactiveSec=1min`) → `publish_watchdog.py::work_on_main` → `on_main`, once
  per live slot holder or waiter on each tick, after one origin fetch per tick.
- `./publish` (landing path) → `publish.py::work_on_main_look` → `on_main`, at each wait report of the slot and
  before each check batch while the publish waits.

## Measured cost

A spy on `subprocess.run` counted git calls per `on_main` look:
- In this clone, a synthetic head 5 commits behind origin/main changing 5 paths took 9 git calls and 0.30 s.
  The same head 40 commits behind, changing 31 paths, also took 9 calls and 0.31 s. The count does not grow with paths
  below `CHUNK` (400).
- In a toy repo with a diverged head whose union shard line is held upstream: 13 calls and 0.52 s. With a path that
  differs: 8 calls and 0.55 s.
The look runs only while a publish waits, so its cost bounds at one look per minute per waiter from the watchdog, plus
the publish's own looks. No cost of this file is wasteful at that rate.

## Findings

- **Two deciders of one fact, listed.** `appended_lines_held(ours, base, theirs)` repeats
  `publish.py::_owed_lines` (12 lines each); it answers `_owed_lines(ours, base, theirs) == b""`, and a torn line
  gives False in both. Its docstring names the twin. If one changes and the other does not, the watchdog and the
  ledger landing disagree about whether a shard line is landed. The repair moves one function to `landed_content.py`
  and makes `publish.py` import it. That change touches publish.py's landing code, so it is not made in this file's
  read.
- **Per-path base lookup, polish.** For each changed union shard whose blob differs, `_entries(work, base, [p])`
  costs one more `ls-tree` (1 call per such path; 1 in the toy case). Batching would save one call for each shard
  past the first. That saving is below the bar on a 1-minute timer.
- **`newest` names only the first `CHUNK` paths, polish.** `git log -1 -- changed[:CHUNK]` disregards paths after the
  first 400. The returned sha can then be older than the module docstring promises ("the newest commit on `main` that
  touches one of those paths"). The verdict does not change; only the reported sha can. A count of real heads with
  more than 400 changed paths was NOT READ.
- **Two ancestry calls on a diverged head, polish.** `merge-base --is-ancestor` then `merge-base` (1 extra call).

No dead code, unbounded growth or retired requirement was found. `Unseen`, `CHUNK` and `GIT_TIMEOUT_S` each have a
live use, and the timeout states its danger and evidence.

## Tests

No code changed, so the before and after runs are one run on unchanged origin/main:
- `python3 src/RimMandrake/rimflow/selftest_publish_watchdog.py`: RED, 2 red, both
  `a-publish-whose-work-is-on-main-is-ended-after-two-looks`. That test needs `/proc/<pid>/cwd` (`clone_of`), which
  macOS lacks. The failure exists already on origin/main. `on-main-uses-the-fetched-merge-base`, the direct test of
  this module, passed.
- `python3 src/RimMandrake/Utils/selftest_treecheck_slots.py`: RED, 5 red (slot and recovery fixtures; "no Linux cgroup
  v2 here"). `a-waiting-publish-whose-work-is-on-main-ends-clean` crashed with "fixture did not queue the publish".
  These failures also exist already on this Mac's origin/main.

## NOT READ

- The live watchdog's look count per day. The timer is systemd and `clone_of` reads `/proc`, neither of which exists
  on macOS: COULD NOT LOOK.
- How often a real publish changes more than 400 paths.
- The two selftests on Linux, where they are expected to run green.

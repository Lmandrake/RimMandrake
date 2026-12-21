# BOUNDARY: a launch never fails because a pool clone's checkout is incomplete, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/detached_helper.py` (`take_clone`, `move_half_made_aside`, `clone_holds_work`) and
`src/RimMandrake/Utils/scratch_clone.py` (`clone_unpushed`). Item
`RIMMANDRAKE_REPLACE_HALF_MADE_POOL_CLONE_LAUNCH_FAILED_THRICE`, written 2026-11-23. Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_take_clone_half_made.py` (real git, real ./sync; only scratch_clone is faked).

Why: on 2026-11-23 (11:12 to 11:16 PM PST) a pool clone whose first checkout died partway (HEAD set, 23,639 files missing,
no `./sync` at its root) made three launches in a row fail with `[Errno 2] No such file or directory: './sync'`, because
take_clone reused any pool directory that had a `.git`. A hand moved the clone aside.

## ACCEPTS (the only inputs this is built for)

- **a-pool-directory-for-an-item.** `<pool>/clones/<ITEM>.det` (or a resume's fresh name): absent, a whole clone, a clone with
  no `./sync` at its root, a directory with no `.git`, or an empty directory.

## DOES NOT SURVIVE (not promised)

- **a-clone-with-sync-but-otherwise-broken.** A clone that holds `.git` and `./sync` is reused as before; its `./sync` still
  decides (a failing sync still refuses the launch).
- **a-failed-fresh-clone.** If scratch_clone itself fails, the launch still fails with its output.

## PROMISES (each one is owed a test of the same name)

- **a-complete-clone-is-reused-unchanged.** A clone with `.git` and `./sync` is synced and reused: same directory, nothing
  moved, no new clone. Red on the base: never (must stay green).
- **a-half-made-clone-is-replaced-not-failed.** A clone with no `./sync` that holds no work (nothing but deleted files, no
  files at all, or only an empty `.git`) is DELETED (the user's order, 2026-12-20: "delete old things period don't just move
  aside"; no `.halfcheckout-` folder is left beside the pool or in retired-trees), a fresh clone is made at its place, and the
  returned line says so in one line. Red on the base: `FileNotFoundError: './sync'`; red on the move-aside base: a
  `<name>.halfcheckout-<time>` folder is left.
- **a-half-made-clone-holding-work-is-never-destroyed.** A clone with no `./sync` that holds a commit on no remote ref, a
  changed file or an untracked file is moved (whole, commit intact) to the agent storage root's retired-trees folder (or `<pool>/retired-trees` when that is on another filesystem), and a
  fresh clone is used. Only this case is kept; every other half-made clone is deleted. A deleted file is not work (HEAD still holds it); a git answer that cannot be read
  counts as work.
- **a-half-made-clone-is-never-copied-to-another-disk.** A half-made clone is set aside by a rename on its own filesystem, never
  by a file-by-file copy: when the retired-trees folder stands on another filesystem than the pool, a clone holding work is
  renamed into `<pool>/retired-trees/<name>.halfcheckout-<time>` (same disk, at once; the work stays whole, nothing is
  deleted), and the returned line names that folder. The measured case: on 2026-12-09, 9:22 to 9:27 PM PST, Archmagi, a launch
  cut off twice while its clone was made moved the half-made clone to `/mnt/d/ClaudeWork/retired-trees`; `shutil.move` fell
  from `os.rename` (`Errno 18`) to a copy of every file onto the slow disk, and that copy outlasted each 110 s retry, so no
  retry could finish. Red on the base: the clone lands in the other folder by a copy.
- **a-launch-says-what-it-does-before-a-slow-step.** `take_clone` prints one line to stderr before each step that can take long
  (setting a half-made clone aside, the `./sync` of a reused clone, the checkout of a fresh clone), so a launch that is cut
  off or waited on is never silent. Red on the base: nothing printed before the fresh clone is made.
- **a-directory-with-no-git-is-moved-aside-and-replaced.** A non-empty directory with no `.git` goes to retired-trees; an
  empty one is taken away; a fresh clone is made. Red on the base: scratch_clone refused "already exists".
- **a-stale-lock-file-never-blocks-a-launch.** A `.det.lock` file left by a dead holder never blocks (flock dies with its
  holder); the launch proceeds at once.
- **a-half-made-clone-holding-no-work-is-deleted-never-parked.** No clone that holds no work is moved aside, anywhere: an empty
  `.git` alone (what a test fixture leaves), a checkout of deletions with a read-only member, and a deleted-files checkout all
  leave no folder in the pool, `<pool>/retired-trees` or the agent storage root; one that holds work says `HOLDS WORK` and
  `KEPT` in its line. Red on the base: each is moved to a `.halfcheckout-` folder.
- **a-test-never-writes-the-real-retired-trees.** A test process (`test_process.under_test`: run_selftests.py's mark, a
  program named selftest*.py, or a child of one) that names no `RM_RETIRED_TREES` gets a temp folder of its own from
  `retired_trees_root`, never the agent storage root's retired-trees. The measured case: 2026-12-01..08, the `syncfail` case of
  `selftest_codex_review_fixes.py` gave take_clone a fake clone (an empty `.git`, no `./sync`), so it was half-made, and
  twelve `SOME_ITEM_TO_BUILD.det.halfcheckout-<time>` folders landed in the real retired-trees. Red on the base: the set-aside
  clone lands in the agent storage root's retired-trees.

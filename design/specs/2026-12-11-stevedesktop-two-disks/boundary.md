# BOUNDARY: SteveDesktop's two disks, a job type decides its disk, Design Version 0.1.0

Code: `src/RimMandrake/Utils/work_disk.py` (the one decider), and its readers: `scratch_clone.py` (pool roots, the disk
floor), `rimflow/detached_helper.py` (where a run's clone goes and where it is found), `rimflow/list_dispatch.py` and
`rimflow/work_router.py` (the refusal's words), `Utils/publish.py` (`door_env`: the checks' temp folder), `rimflow/job_clone_return.py` and
`rimflow/outside_reviewer_keeper.py` (a scratch clone's return). Line `RIMMANDRAKE_STEVEDESKTOP_TWO_DISKS_MEASURE_THEN_PLACE`, written Fri
2026-12-11. Each promise has a check of its name in `src/RimMandrake/Utils/selftest_work_disk.py`. The readings that
decided each job type: `measurements.md` beside this page.

## Why

- SteveDesktop has a fast disk, `~/rm` (80 GiB on the NVMe), and a large volume, `/` (1007 GB on the 14 TB hard disk).
  The pool's disk floor on the fast disk refused every new run there for a morning (2026-12-11), while `/` had 894 GB
  free. The router worded the refusal "no free Claude slots".
- The owner, about 10:33 AM PST 2026-12-11: "large Linux disk, test it, then enable only the job types on it that
  tolerate non-SSD placement ... so we stop having out of disk issues".

## The one place that decides

- `work_disk.root_for(kind)` is the only reader of the machine's placement. A kind is one of `KINDS`:
  - `helper`: the pool clone of a detached run that is no mod run (a slim clone, `detached_helper.clone_full` false);
  - `mod`: the pool clone of a mod run (a full clone: a build, a deploy, an in-game visit);
  - `scratch`: a worker's scratch trees (`scratch_clone.scratch_root()`, `~/rm/scratch`).
- The machine names its large volume in `RM_BIG_ROOT` and the kinds that live there in `RM_BIG_KINDS` (a comma list),
  both in `infrastructure/stevedesktop/testcentre_env.sh`. A machine with no `RM_BIG_ROOT` (Archmagi) has one root, and
  every kind reads the fast root, as before.
- The door's check trees were already on the large volume (`RM_TREECHECK_KEPT_ROOT`, 2026-12-03); they keep their own
  setting.

## ACCEPTS (the only inputs this is built for)

- **a-named-kind.** One of `KINDS`. Any other kind is an error by name, never a quiet default.
- **a-big-root-that-is-a-directory.** `RM_BIG_ROOT` names an existing directory on another filesystem than `~/rm`.
  A big root that is missing, or on the same filesystem as the fast root, places nothing there; the reading says why.

## DOES NOT SURVIVE (not promised)

- **a-clone-moved-by-hand.** A clone moved between the two roots by hand is found by its name in either root
  (`detached_helper.find_clone`), but its run record still names the old path.
- **the-big-root-full.** The large volume full: the floor refuses there, as on the fast disk. No job falls back to
  the other disk on its own: a fallback would put a mod run on the hard disk, which the readings refuse.

## PROMISES (each one is owed a test of the same name)

- **a-kind-on-the-big-list-goes-to-the-big-root.** With `RM_BIG_ROOT` and `helper` in `RM_BIG_KINDS`, a helper's
  clone path is under `<RM_BIG_ROOT>/runs/clones`, and a mod run's clone path stays under `~/rm/runs/clones`.
- **no-big-root-changes-nothing.** With no `RM_BIG_ROOT`, every kind reads the fast root.
- **an-unknown-kind-is-refused.** `root_for("tip")` raises, naming the kinds.
- **the-floor-reads-the-disk-the-clone-goes-to.** A new clone under the big root is admitted or refused by the free
  room of the big root's filesystem, less the largest clone in that root, less the floor; the fast disk's room does not
  enter it.
- **the-count-cap-counts-both-roots.** The pool's count cap (16) counts the clones of both roots.
- **a-clone-is-found-in-either-root.** A run's clone named `<ITEM>.det` is found in the root that holds it.
- **a-run-owns-its-clone-in-either-root.** `owns_clone` is true for a made clone in the big root, and the return step
  evicts it through that root's own store.
- **the-refusal-names-the-disk.** When the host's clone room is 0, the router's wait text is the host's disk-floor
  words, never "no free Claude slots".

- **a-scratch-clone-is-returned-from-either-root.** `work_disk.scratch_roots()` names both scratch folders (or
  `RM_SCRATCH_ROOT` alone when set), and the return of a Codex job clone (`job_clone_return.return_clone`) and of an
  outside reviewer's clone (`outside_reviewer_keeper`) accepts a clone under either.
- **a-check-writes-its-temp-files-on-the-fast-disk.** With `RM_CHECK_TMPDIR` set, every check that the door, the tip
  check or the nightly runs (`publish.door_env`) has that folder as its `TMPDIR`, made when missing; with it unset, the
  check keeps the seat's `TMPDIR`. SteveDesktop's seat temp (`~/.seat-tmp`, `claude_bounded.sh`) is on the hard disk,
  and one sqlite-heavy check took 4 to 6 times as long there (`measurements.md`).

## The danger the limits guard

- The floor (`RM_POOL_FLOOR_GB`, 12 GB) guards one disk filling mid-run, which breaks every run on that disk. Evidence:
  `testcentre_env.sh` (a 4.8 GB fresh check tree plus a 7 GB Saves backup in one clone). It now reads the disk that the
  new clone goes to; its value is unchanged on both disks.
- The count cap (16) guards clones that multiply unwatched (the owner's card of 2026-11-02, "8 workers, 16 clones /
  70 GB"). It now counts both roots, so the second root adds no clones past it.
- No limit is added.

## Offline simulation: yes

- The tests build two real pool roots in temporary directories and a fake filesystem reading (`root_free_bytes`) per
  root. Which disk a path is on is the only part read from the machine, and the tests patch only that.

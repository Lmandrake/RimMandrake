# BOUNDARY: SteveDesktop's hourly pool room reading, Design Version 0.1.0

Code: `infrastructure/stevedesktop/rm_ssd/rm_pool_room.py`, run by `infrastructure/stevedesktop/rm_ssd/rm-pool-room.service`
(hourly, `rm-pool-room.timer`). Items: `RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_EIGHTY_GIG`,
`RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS`. Each promise has a test of its name in
`src/RimMandrake/Utils/selftest_rm_pool_room.py`. The formula and the verdicts are in the file's docstring.

The reading says how many helper runs SteveDesktop's run-clone pool (`~/rm/runs/clones`, on the 80 GB NVMe disk) still
holds. It writes `~/.local/state/rm-ssd/pool_room.json` on every run and `pool_room_ok.json` only on ROOM, so a live
promise on that file breaks as soon as the disk cannot hold the target number of runs.

## ACCEPTS (the only inputs this is built for)

- **a-pool-folder-of-clones-and-locks.** Each folder in the pool is a clone, except a `*.lock` entry. A clone is slim
  when its sparse checkout is on (`core.sparseCheckout` true in its `.git/config`) and `.git/info/sparse-checkout`
  starts with `scratch_clone.SLIM_PATTERNS`.
- **the-floor-from-the-environment.** `RM_POOL_FLOOR_GB` (SteveDesktop's `testcentre_env.sh`, sourced by the service),
  else `slot_rules.json` `ops.disk_brake_free_gb`.

## DOES NOT SURVIVE (not promised)

- **a-clone-that-grows-after-the-reading.** The reading is one moment. A run that writes 7 GB of saves after it is not
  seen until the next hour.
- **a-kept-tree-of-another-name.** Only the slot trees (`rm-treecheck-kept-<n>`, `RM_TREECHECK_SLOTS` of them) are
  counted as owed. A text tree or another tree in the kept trees' folder is measured as used space only. A stale tree
  left in a folder the trees moved out of is not read at all: it takes free space and nothing names it.

## PROMISES (each one is owed a test of the same name)

- **the-media-a-slim-clone-leaves-out-are-scratch-clones.** `SLIM_MEDIA` and `SLIM_HEAD` equal `scratch_clone.py`'s.
- **the-floor-is-the-pools-floor.** The floor is `RM_POOL_FLOOR_GB`, else `slot_rules.json`'s. With neither, or a floor
  that is no number, the verdict is COULD_NOT_LOOK, with no count and no ok reading.
- **the-room-is-read-on-the-pools-disk.** Free space is read on the disk that holds the pool's folder. A check tree
  still owed on another disk takes none of it.
- **a-new-clone-counts-at-a-slim-clones-size.** Each new clone is counted at the smallest slim clone's size, the
  reserve for one full clone and each owed check tree are taken off the margin, and a lock is not a clone. ROOM writes the ok reading;
  SHORT and a disk under the floor write none. The owed check trees are the `RM_TREECHECK_SLOTS` slot trees (2 when
  unset) less those already there; the test pins that setting, so the machine's own (1 on SteveDesktop) never decides it.
- **a-pool-of-slim-clones-reserves-for-a-full-one.** The margin loses the largest clone or a kept check tree, whichever is larger:
  any run may take a full clone, and each later admission then subtracts it. Measured 2027-01-01 on Guardian: ROOM for 12 runs by
  a 2.7 GB clone at 10:20 AM, one full clone of 8.9 GB, and a refused launch at 10:42 AM under a reading that was still ROOM.
- **a-full-clone-never-sizes-a-new-clone.** A full clone never sizes a new clone, a full clone that kept the slim
  pattern file after `git sparse-checkout disable` included: a helper that takes a parked full warm spare makes it slim
  (`detached_helper.take_clone`). With no slim clone, the store's slim checkout sizes a new clone. Measured 2026-11-30 on
  SteveDesktop: three full warm spares (5.5 GB, sparse checkout off, the slim pattern file still there) read slim, a
  new clone was sized at 5.53 GB where a slim one is about 1.5 GB, and the pool read SHORT.
- **an-empty-pool-counts-by-the-stores-slim-checkout.** An empty pool is ROOM or SHORT by the store's slim checkout,
  never COULD_NOT_LOOK; room for 9.5 clones counts 9.
- **the-kept-trees-are-read-where-publish-keeps-them.** The kept trees' folder is `RM_TREECHECK_KEPT_ROOT` (as
  `publish.py kept_root` reads it), else `<disk>/treecheck-kept`; the reading names it in `kept_root`. Measured
  2026-12-04 on SteveDesktop: the trees moved to `~/rm-trees` on 2026-12-03, the reading still read
  `~/rm/treecheck-kept`, counted a stale 5.8 GB tree there and owed one more on the pool's disk.
- **owed-check-trees-are-reserved-at-a-full-checkout.** With no kept tree to size them by, each owed check tree is a
  full checkout of the store's HEAD.
- **no-size-to-count-by-is-could-not-look.** No slim clone and no readable store, or no pool folder: COULD_NOT_LOOK,
  never a count.

## LIMITS (each names the danger that it guards and the evidence)

- `DU_TIMEOUT_S` and `LS_TREE_TIMEOUT_S` in the file, each with its danger beside it (a call that never returns holds
  the oneshot unit, so no later hour runs). `is_slim`'s `git config` call uses `DU_TIMEOUT_S` for the same danger.
- `TARGET_RUNS = 10`, the owner's goal of 2026-11-25 for SteveDesktop's runs. Not a limit on work: it decides ROOM.

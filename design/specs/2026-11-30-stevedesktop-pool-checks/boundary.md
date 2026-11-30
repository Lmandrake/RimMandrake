# BOUNDARY: the outcome checks of SteveDesktop's run-clone pool, Design Version 0.1.0

Code: `infrastructure/stevedesktop/rm_ssd/pool_margin_check.py`. Item:
`RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS`. Each promise has a test of its name in
`src/RimMandrake/Utils/selftest_pool_margin_check.py`, which runs the checks against a fake `ssh`.

The checks run on Archmagi (the list_effect tick) and read SteveDesktop over ssh (`stevedesktop-wsl`). Each prints one
line and exits 0 holds, 1 fails, 5 could not look.

## ACCEPTS (the only inputs this is built for)

- **a-reachable-stevedesktop.** `ssh stevedesktop-wsl` with key login, and SteveDesktop's own files:
  `~/.local/state/rm-ssd/pool_room.json` (rm_pool_room.py), `~/rm/treecheck-kept`, `~/rm/bench`'s `scratch_clone.py`.

## DOES NOT SURVIVE (not promised)

- **a-command-that-fails-the-same-way-ssh-does.** A remote command that itself exits 255 reads as an unreachable
  machine: could not look, never a fail.
- **a-pool-folder-that-moved.** `run-after` counts a gone clone by its path: a clone that sat in the pool's folder is
  taken to have sat on the pool's disk, which the check reads as ~/rm's disk now. A run from the days when the folder
  was bound to another disk (2026-11-29, 7 AM to 11:40 AM PST) reads as on the NVMe.

## PROMISES (each one is owed a test of the same name)

- **room-holds-when-the-pool-holds-the-runs.** `room --runs N` holds when the last room reading holds N runs or more,
  and fails when it holds fewer.
- **room-could-not-look-on-a-stale-or-missing-reading.** A reading older than `ROOM_MAX_AGE_S`, a COULD_NOT_LOOK
  reading, or no reading file is could not look, never a pass or a fail.
- **trees-counts-the-kept-check-trees.** `trees --max N` counts the folders in `~/rm/treecheck-kept` (a `.lock` file is
  not a tree) and names them; more than N fails; no such folder is could not look.
- **margin-reads-a-pool-under-its-floor.** `scratch_clone.py pool` exits 1 on a breach and still prints its reading:
  `margin` reads that reading (a fail under the minimum), never could not look. On 2026-11-30 the item's check read
  COULD NOT LOOK for that reason.
- **run-after-counts-a-returned-clone.** `run-after --since T` holds when a run that started at or after T ended
  success and its clone sat in the pool's folder, also when that clone has been returned since (parked as `warm-*` or
  removed). A failed run, or a success whose clone was outside the pool, does not count. On 2026-11-30 the check read
  FAILS over 13 successful runs, because each clone had been returned.
- **an-unreachable-machine-is-could-not-look.** When ssh cannot reach the machine (exit 255), every check is could
  not look.

## LIMITS (each names the danger that it guards and the evidence)

- `SSH_TIMEOUT_S` in the file, with its danger beside it.
- `ROOM_MAX_AGE_S = 37000 s`: a dead rm-pool-room.timer leaves an old ROOM that would read as room now. The timer runs
  hourly (longest gap 3700 s), so this is 10 times that. The quick alarm for a dead timer is rm-deadman's 3 h live
  promise on `pool_room_ok.json`, not this check.

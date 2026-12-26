# BOUNDARY: SteveDesktop worker attest and deploy memo handle transient drvfs ENOMEM, Design Version 0.1.0

Code: `infrastructure/stevedesktop/worker.py` (`ENOMEM_WAITS`, `SHA256_CHUNK`, `_retry_enomem`, `_walk_files`, `_is_file_retry`, `sha256_file`, `Attempt.attest`), `infrastructure/stevedesktop/deploy_memo.py` (`ENOMEM_WAITS`, `_retry_enomem`, `_walk_topdown`, `game_sig`, `load`, `save`, `enabled`).
Item: `HARNESS_REPAIR_CAUSE_78CDF8FD`, written 2026-12-26. Each promise has a test of its name in `infrastructure/stevedesktop/selftest_steve_worker_attest_enomem.py`. This page covers only these parts of the files named; the rest of each file has its own pages or none.

The fault: on 2026-12-26, testq attempt `J20261226T013639Z-9187c1.a1` (`LeaningScrub` on `stevedesktop`) completed `deploy` (697 s, 276 files via `deploy_custom_mods.py`) and `load` (128 s, pid 59344, bridge up), then ran 84 s in `phase attest` and ended `INVALID/CRASH` with `OSError in phase attest: [Errno 12] Cannot allocate memory`. On `stevedesktop`, `/mnt/c` and `/mnt/d` are WSL2 9p `drvfs` mounts with `msize=65536`, and `dmesg` records active `page allocation failure: order:4` in `p9pdu_readf` while 19 GiB of pagecache is available. `deploy_custom_mods.py`, `deploy_index.py`, and `deploy_listing.py` already use unbuffered small reads and bounded `ENOMEM` retries. By contrast, `worker.py` read 1 MiB buffered blocks in `sha256_file` with no `ENOMEM` retry. `Attempt.attest` walked mod folders with `glob.glob` and `os.path.isfile`, both of which swallow `OSError` and truncate results. `Attempt.attest` also called `deploy_memo.game_sig` and `deploy_memo.save` with bare `os.walk`, `os.stat`, `open`, and `os.replace`.

## Offline simulation

Offline simulation: yes. Every file, directory, and memo operation runs against throwaway temporary directories with injected `OSError(errno.ENOMEM)` faults (and mocked `time.sleep`), verifying both transient recovery and fail-closed exhaustion offline. One live `testq` re-run on `stevedesktop` verifies the end-to-end `LeaningScrub` job at the published SHA.

## ACCEPTS (the only inputs this is built for)

- **drvfs-mod-tree.** Deployed mod folders under `Mods/` and `Config/ModsConfig.xml` on a local or WSL2 9p `drvfs` filesystem where individual `open`, `read`, `stat`, `scandir`, `write`, or `replace` syscalls may transiently fail with `OSError(errno.ENOMEM)`.
- **deploy-memo-path.** A `deploy_memo.json` file under `TESTQ_HOME` read by `deploy_memo.load` and atomically replaced by `deploy_memo.save`.

## DOES NOT SURVIVE (not promised)

- **persistent-enomem-beyond-waits.** An `ENOMEM` fault that outlasts all retries in `ENOMEM_WAITS` (`(0.5, 1, 2, 4, 8)`, 15.5 s total) fails closed: `sha256_file`, `_walk_files`, `_is_file_retry`, `Attempt.attest`, and `deploy_memo.save` propagate the `OSError`, and `deploy_memo.game_sig` returns `None` rather than hashing a partial tree.
- **non-enomem-oserror.** Any `OSError` whose `errno` is not `errno.ENOMEM` (such as `EACCES` or `EIO`) is never retried and propagates immediately.

## PROMISES (each one is owed a test of the same name)

- **sha256-file-waits-out-drvfs-enomem-and-fails-closed.** `worker.sha256_file` opens files unbuffered (`buffering=0`) and reads `SHA256_CHUNK` (16 KiB) chunks, retrying transient `errno.ENOMEM` on `open` and mid-file `read` without duplicating or skipping bytes. Persistent `ENOMEM` propagates after `ENOMEM_WAITS`, non-`ENOMEM` errors propagate on the first try with zero sleeps, and fault-free multi-chunk files match `hashlib.sha256` with zero sleeps.
- **attest-walks-and-hashes-through-transient-enomem-without-truncation.** `worker.Attempt.attest` walks mod folders with `_walk_files` (explicit `os.scandir` with `ENOMEM` retry, skipping dotfiles and missing roots) and checks `ModsConfig.xml` with `_is_file_retry`. Transient `ENOMEM` during `stat`, `scandir`, or file hashing recovers to the exact fault-free `dll_sha256`, `defs_sha256`, `files` count, and `modsconfig_sha256_prerun`. Persistent `ENOMEM` on a subdirectory `scandir`, mod root `stat`, or `ModsConfig.xml` `stat` raises `OSError` instead of silently recording a partial tree or `None`.
- **deploy-memo-survives-transient-enomem-and-refuses-partial-sig.** `deploy_memo.game_sig` walks top-down in sorted `os.walk` order with `ENOMEM` retry on `scandir` and `stat`. `deploy_memo.game_sig` returns the exact reference digest after transient `ENOMEM`, and returns `None` when `ENOMEM` persists so partial trees are never hashed. `deploy_memo.save` and `deploy_memo.load` retry transient `ENOMEM` on file write, replace, and read, while `deploy_memo.save` propagates persistent `ENOMEM`.

# BOUNDARY: borrowers keep no copy of what the object store holds, Design Version 0.2.0

Code: `dedupe`, `dedupe_targets`, `reaches_store` and `objects_dir` in `src/RimMandrake/Utils/scratch_clone.py`, run
hourly by `infrastructure/stevedesktop/rm_ssd/rm-pool-room.service` before the room reading. Item:
`RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_EIGHTY_GIG`, written 2026-11-26. `repack_store` in the same file, run by `sample` (rm-objstore.timer,
hourly), keeps the store's own packs few: item `RIMMANDRAKE_WIN_DISK_ROOM_ON_ARCHMAGI_FLOOR_HIT_ALL_DAY`, 2026-12-13. Each promise has a test of its
name in `src/RimMandrake/Utils/selftest_scratch_dedupe.py`.

## The failure

SteveDesktop's `~/rm` is an 80 GB disk. On 2026-11-26 its hourly room reading said SHORT (9 runs, not 10) at 3:33 AM,
9:33 AM, 10:33 AM and 12:33 PM PST, and the live promise broke. Two causes were measured:

- Copies of store objects. A clone that fetches while the store is behind origin keeps its own copy of what it
  fetched, and nothing packed it away: runner held 1.27 GB, runner_b 1.25 GB and bench 0.83 GB, all of it also in the
  store (`git repack -a -d -l` left 5, 11 and 6 MB, and `fsck --connectivity-only` stayed clean). The pool clones held
  0.2 to 0.9 GB each.
- The red re-run's trees in `./publish` (10.1 GB in one kept tree), fixed in
  `design/specs/2026-11-25-treecheck-kept-tree/boundary.md`.

## The design

- `dedupe` runs `git repack -a -d -l -q` in every borrower: each repo the sample scan finds with an alternates file
  (`scan_patterns`: the seat clones and the mirror under `RM`) and each pool clone. `-l` packs only the objects that no
  alternate holds, so the clone's own commits stay and its copies of store objects go.
- Only a repo whose alternates reach the store, directly or through another repo's alternates (bench borrows the
  mirror, which borrows the store), is repacked. Any other repo is skipped and named.
- The store sets `gc.pruneExpire=never` and `gc.auto=0` (`STORE_CONFIG`), so an object a borrower dropped stays
  readable there.
- Each run appends one record to `dedupe.jsonl` in the state folder: what it did, the bytes before and after, what it
  skipped and what failed. The command exits 1 when a repo failed, and the unit's `-` keeps the room reading running.

- **Durable clones share the store (0.2.0).** On 2026-12-26 eleven seat and role clones on Archmagi each held the same
  13 GB of history, and the root disk was under its 210 GB line. `share` makes such a clone borrow the store. Its order:
  1. it takes git's own maintenance lock in the clone and brings the store level;
  2. `anchor_store` gives a ref (`refs/keep/<sha>`) to each object of the store that no ref or reflog reaches;
  3. it hard-links the clone's packs aside and writes the alternates line;
  4. it runs the repack of `dedupe`;
  5. it compares every object that the clone read before with what it reads now, and runs `git fsck
     --connectivity-only`. When an object is missing or a command fails, the packs come back.
- **Why a repack in the store cannot drop what a clone needs.** `STORE_CONFIG` stops git's own pruning. `STORE_CONFIG` does not stop
  a hand's `git prune`, `git gc --prune=now` or `git repack -a -d`. Those commands drop only an object that no ref
  reaches, and after `anchor_store` no such object is in the store. The store gets new objects only by a fetch of
  origin's main, which never goes back. `dedupe` and the hourly pack call `anchor_store` before they drop a copy.
- **`-k` in every such repack (0.2.0).** An object that no ref of the clone reaches stays in the clone. The kept check
  trees of `./publish` borrow the seat clones and can read such an object.
- **After the share.** Each fetch leaves a copy in the clone. `clone_pack.pack` drops that copy with
  the repack of `dedupe`. `rm-clone-pack.timer` looks hourly, and packs at 6700 loose objects, 512 MB of loose objects or
  50 packs. `role_clones.py ensure` makes a new role clone as a borrower. The hourly `sample` checks each
  borrower, the role clones too.

## ACCEPTS (the only inputs this is built for)

- **a-store-that-never-prunes.** The store at `store_path()` with `STORE_CONFIG` applied.
- **borrowers-with-alternates.** Git repos whose `objects/info/alternates` names object folders.

## DOES NOT SURVIVE (not promised)

- **an-object-only-a-middle-repo-holds.** A borrower that reaches the store through another repo (bench, through the
  mirror) also drops the objects that middle repo holds. If the middle repo later drops one that no ref of its own
  reaches, the borrower cannot read it. The mirror's refs are origin's, and origin's history is never rewritten.

## PROMISES (each one is owed a test of the same name)

- **borrowers-keep-no-copy-of-the-store.** A seat clone, a pool clone and a clone that borrows the store through
  another repo drop the objects the store holds. Each still reads its whole history and its own commit, which the store
  lacks. A repo whose alternates do not reach the store is left as it is. A repo that git cannot repack is reported
  failed, and the others are still done. The command exits 1 when one failed, else 0.
- **a-borrower-waits-until-it-grew.** The hourly `dedupe` repacks a borrower only when it grew by `DEDUPE_GROWTH_MB`
  (500 MB) since its last repack, or since it was made when it has no record of one. When each one waits, the store is not read. Danger
  of repacking every hour: on Guardian it took 133 to 376 s an hour to free 0.1 to 0.5 GB (2026-12-27). Danger of
  waiting: the copies fill the disk, at most 500 MB and an hour's growth for each borrower.
- **a-durable-clone-shares-the-store-and-loses-nothing.** `share` drops the clone's copy of the history. The clone still
  reads every object that it read before, reached or not, also after a reflog expiry, `git repack -a -d`, `git prune
  --expire=now` and `git gc --prune=now` in the store. `clone_pack.pack` drops the copy that a later fetch leaves.
- **a-share-that-would-lose-an-object-is-put-back.** When the repack drops an object or fails, the packs come back, the
  clone reads everything, and `share` says why. The next `share` finishes one that was killed half-way.
- **a-share-leaves-alone-what-it-may-not-touch.** `share` changes nothing in a clone of another repo or a
  clone in which a git maintenance runs. The same holds for a clone that borrows from another place and for the store. The command exits 1.
- **every-durable-clone-borrows-and-is-checked.** The hourly borrower check looks at the seat clones and the role clones,
  and a new role clone is made as a borrower.
- **no-copy-goes-when-the-store-cannot-be-read.** When `anchor_store` cannot read the store, `dedupe` drops nothing and
  reports it failed.
- **the-store-keeps-every-object-in-few-packs.** `repack_store` rolls the store's small packs and loose objects into
  geometric packs (`git repack -d --geometric=2`), and every object stays, reachable or not. A second repack while one
  runs does nothing. The hourly `sample` runs it and records `repack_*` fields, or `repack_error`. Danger: each refresh
  and each clone's fetch writes one pack with its delta bases appended, and `gc.auto=0` packs nothing; on Archmagi
  2357 packs and 65,501 loose objects (54 GB) rolled into 2 packs (12 GB) on 2026-12-13.

## LIMITS

- `DEDUPE_TIMEOUT_S` (900 s per repo) is a hang guard; its danger and evidence are written beside it in
  `scratch_clone.py`.
- `REPACK_STORE_TIMEOUT_S` (600 s) and the pack window settings `REPACK_STORE_GIT` (to fit the unit's MemoryMax=1G):
  their dangers and measurements are written beside them in `scratch_clone.py`.

## DOES NOT SURVIVE (0.2.0)

- **a-lost-store.** When `store.git` is deleted or its disk is damaged, every borrower loses the shared history at once.
  Repair: copy the packs of `mirror.git`, which holds its own full copy, into `store.git/objects/pack/`, or run
  `scratch_clone.py init`. What a clone alone holds is in the clone.

## PROOF

- 2026-12-26, `share` of the idle clone `/home/mandrake/rm/archrunner` on Archmagi: 13.1 GB to 0.6 GB in 86 s, 970,921 objects all read, peak memory 1.7 GB.
  Planted faults: `anchor_store` that anchors nothing, and a repack without `-k`, each read red.

- 2026-11-26, the selftest: green; five planted faults (no `-l`, every repo taken as a borrower, direct alternates only,
  a failure not reported, pool clones not taken) each read red.
- SteveDesktop, 2026-11-26 12:40 to 12:52 PM PST: the seat clones by hand (3.35 GB freed), then one `dedupe` run over 7
  repos (94 s, 0.99 GB freed, none failed). `~/rm` went from 22 GB free at 12:34 to 37.9 GB at 12:52, with 4 pool clones
  standing.

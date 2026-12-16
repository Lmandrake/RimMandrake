# BOUNDARY: the tick keeps its own clone level, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/maturation_dispatch.py`, the functions `sync_clone`, `seat_sync`, `restore_deleted`,
`restore_stale` (with `history_blobs`), `stale_clone_line`,
`unlanded_ledger_mods`, and the not-a-prefix retry in `land_ledger`. Tests:
`src/RimMandrake/rimflow/selftest_dispatch_clone_sync.py` (real git against a local bare origin, with the real
`land.sh` and `seat_sync.py`). Item: `RIMMANDRAKE_UNSTICK_TICK_CLONE_TWO_LINES_BLOCK_EVERY_PULL`.

The incoming-path checks in `src/RimMandrake/Utils/seat_sync.py` are also covered here.
Offline simulation: real temporary Git repositories and an identity clean filter that counts unrelated file reads.

The tick's clone is `/home/mandrake/rm/dispatch`. Every pipeline timer runs from that clone. Before this page, two
routes moved it: the `git pull --ff-only` in `testq-tick.service`'s ExecStartPre, and the `seat_sync.py` that
`land.sh` runs after each landing from the clone. The ff-only pull refuses when a dirty file is also changed by an
incoming commit. So a DISPATCH line that a landing left behind blocked the pull each time origin appended to the same
shard, and the clone moved only when some other landing from it happened to run.

## ACCEPTS (the only inputs this is built for)

- **one-tick-at-a-time.** The applying tick runs under its state lock, so no second tick appends to the clone's
  DISPATCH shards while `sync_clone` runs. Other writers in the clone (ops_watch, ingest) land their own ledger shards
  through `land.sh`. `seat_sync` carries each dirty shard under a flock on that file, so an append that runs at the
  same time lands before or after the carry and is not lost.
- **shards-are-append-only.** `design/concepts/*/ledger/*.jsonl` is `merge=union` in `.gitattributes`, and every
  writer only appends. The views (`ledger/views/**`) are derived (`rm-derived`): a dirty view takes origin's bytes.

## DOES NOT SURVIVE (not handled)

- **a-real-overlap.** A dirty file that is not an append, holds bytes of its own, and that origin also changed:
  `seat_sync` refuses, says so, and the clone stays behind. The reading's `clone_sync` names the refusal, the journal prints it, and the
  `OPS_DISPATCH_CLONE_BEHIND_UNSTICK` alarm fires after 15 minutes.
- **a-landing-that-always-refuses.** A landing that origin refuses every time (a lint) is tried again on each tick, and
  each try says why in the reading. Nothing stops the retries.

## PROMISES (each one is owed a test of the same name)

- **sync-clone-checks-only-incoming-paths.** The sync plan and dirty carry preview inspect working-tree and index
  differences only for paths the incoming move can rewrite, in bounded literal path batches. An empty incoming
  set runs no dirty scan. The carry reads those paths afresh so an edit appended after planning is kept. Unrelated
  local edits remain untouched, and staged changes on incoming paths retain the same refusal/merge rules.
  This cuts repeated whole-tree reads in `sync_clone` without adding a cache or delaying a fetch.

- **land-ledger-lands-beside-a-peer-append.** A peer clone appended to a mod's DISPATCH shard on origin, and the tick's
  clone appended a line of its own without the peer's line. `land_ledger` brings the clone level (`seat_sync`), then
  lands. Both lines are on origin, and the clone is level with origin/main and clean after.
- **sync-clone-lands-unlanded-lines-and-moves.** The clone holds a DISPATCH line that no landing carried, and origin
  appended another line to the same file, so `git pull --ff-only` refuses. `sync_clone` keeps both lines in the clone,
  lands the clone's line, and leaves the clone level with origin/main and clean.
- **sync-clone-moves-past-a-dirty-view.** Nothing is unlanded, but a derived view in the clone is dirty and origin
  rewrites it, so `git pull --ff-only` refuses. `sync_clone` still moves the clone level with origin/main.
- **sync-clone-moves-past-a-deleted-file.** A tracked file is missing from the clone with nothing staged, and origin
  changes it, so `seat_sync` refuses ("no merge is defined"; the 2026-12-02 ring, 77 behind and 4 local commits ahead,
  so no ff-only pull could move it). `sync_clone` puts HEAD's file back (`restore_deleted`: a deletion holds no
  bytes), runs `seat_sync` again, and the clone is level with origin's bytes in the file. A dirty file that holds an
  edit of its own is never touched: `seat_sync` still refuses it and its bytes stay.
- **sync-clone-holds-before-it-fetches.** Before its `seat_sync` fetches, `sync_clone` writes `gc.auto=0` and
  `maintenance.auto=false` into the clone's own config (`clone_pack.hold`), so no git command of the tick starts
  git's automatic packing inside the tick's 1 GB unit. The packing runs in `rm-clone-pack.timer`
  (`design/specs/2026-11-27-timer-clone-packing/boundary.md`).
- **sync-clone-drops-a-stale-old-version.** Before the move, a dirty tracked file (modified, nothing staged, not a
  union-merged shard) whose bytes are an older committed version of the same path (one of its last 200 versions
  reachable from HEAD) gets HEAD's bytes back (`restore_stale`), and the move then gives it origin's. Such a file
  holds nothing of its own, but `seat_sync` carried it as an edit onto each new origin commit, so the timers ran old
  code: 2026-12-04 from about 6:35 PM PST, 17 files of the tick's clone, among them `outside_review_lander.py` at
  910d66d63d and `detached_helper.py` at 986c987a55 under a HEAD that held both later fixes. A dirty file whose bytes
  no commit holds keeps them. `restore_stale` returns `could_not_look` with the cause when git fails, and
  `sync_clone` prints it.
- **restore-stale-reads-history-once-in-its-own-cgroup.** `restore_stale` reads each dirty file's history with one
  `git log --raw` (`history_blobs`) through `own_cgroup.run`, so its git calls do not grow with the length of the
  file's history, and the pack pages that the log reads are not charged to the tick's 1G cgroup. Before, each dirty
  file cost one `git log` (237 MB peak RSS against the 11 GB pack of `~/rm/dispatch`, 2026-12-05) and one `rev-parse`
  per commit of its history, all inside the tick's cgroup.
- **restore-stale-leaves-the-verified-overlay.** In a runner clone (`verified_pointer.py`), a path that holds the
  overlay's bytes (`verified_pointer.laid_paths`) is the last-verified pointer's code, laid by design after each sync
  (the owner's card of 2026-12-04, "Land first, pointer guards"). `restore_stale` leaves it. Before, each tick read the
  13 overlaid paths of `~/rm/dispatch` as stale old versions, ran a history read for each, and put HEAD's unverified
  bytes back until the next sync laid the overlay again (Archmagi, 2026-12-05 1:45 AM PST).
- **restore-stale-leaves-unrecorded-pointer-code.** In a runner clone (`verified_pointer.is_runner`), any code path or
  held rules file whose working-tree bytes match the last-verified pointer's commit or the overlay record's pointer
  (`verified_pointer.pointer_code_paths`) is verified pointer code even when `rm-verified-overlay.json` is stale or
  missing that path (for example after a displaced-commit refusal or a kill between `_reset_worktree` and
  `overlay.apply()`). `restore_stale` leaves those paths untouched and returns `could_not_look` if the runner's pointer
  or overlay record cannot be read. A genuinely stale older version of a code path (neither pointer), or a non-code
  file, is still restored to HEAD. Incident: on 2026-12-09 06:51-06:53 AM PST on Archmagi, a displaced commit during
  `seat_sync` left `HEAD` at `0dffde806a` while `rm-verified-overlay.json` still named `3102b7af53`; the next tick's
  `restore_stale` overwrote `publish.py`, `seat_sync.py`, `selftest_test_budgets.py`, and `verified_pointer.py` with
  unverified `bf924e4eda` bytes, which then refused every sync and ledger publish for over 60 minutes.
- **restore-deleted-leaves-the-verified-overlay.** In a runner clone (`verified_pointer.is_runner`), `restore_deleted`
  leaves untouched any missing code path or held rules file in `verified_pointer.laid_paths` or
  `verified_pointer.pointer_code_paths`. That includes an unverified newly-added code file absent at the verified
  pointer. `restore_deleted` returns `could_not_look` if the runner's pointer or overlay record cannot be read. A
  missing file present at the pointer, or a missing non-code file, is still restored from HEAD.
- **restore-deleted-names-a-git-fault.** `restore_deleted` returns `probe_result.value` when git looked (`[]` when no
  missing file is put back) and `probe_result.could_not_look` with the cause when git fails (for example, a held
  `index.lock` or an unreadable git directory). `sync_clone` prints that `could_not_look` in its reading instead of
  reading the fault as zero missing files.
- **clock-restarts-when-the-clone-pulls-beside-a-local-commit.** The behind clock (`clone_reading`, fed by
  `clone_head` and `clone_counts`) restarts when the newest origin/main commit that the clone holds moves, also while
  the clone holds a commit of its own that is not pushed. Local commits alone do not restart it. Incident: on
  2026-12-10 the clone pulled 25 times in 25 minutes, read 17.8 minutes behind, and held every launch.
- **stale-clone-names-sync-cause.** When the tick holds launches because the clone is stale (`stale_clone`), both the
  Needs Conductor / journal `stale_clone` line (`stale_clone_line`) and each held mod's `stale_clone` `why` name the
  tick's `clone_sync` refusal (for example an overlay import mismatch) as the cause. When `clone_sync` is absent, no
  empty cause clause is added. Incident: on 2026-12-09 the dispatch clone stood behind for over 36 minutes on an
  overlay import mismatch while the `stale_clone` line named only the behind count
  (`RIMMANDRAKE_FIX_POINTER_OVERLAY_NEW_FILE_STALLS_DISPATCH_CLONE`).
- **sync-clone-survives-reset-lock-and-fetch-race.** When a runner clone moves under `verified_pointer` protected
  paths, `seat_sync._reset_worktree` retries transient `.git/index.lock` contention on `read-tree`, `reset --mixed`,
  and `update-index`. If `reset --mixed` still refuses before `HEAD` moves, `_reset_worktree` rolls back
  `read-tree -m -u`'s index and working-tree changes so no target blobs stay staged under the old `HEAD`.
  `seat_sync` also takes `publish-fetch.lock` and retries transient `incorrect old value provided` or
  `cannot lock ref` fetch races. Incident: on 2026-12-09 23:11:53 PST on Archmagi, a failed `reset --mixed` after
  `read-tree -m -u` left five `d56dcaeba2` files staged under `70648074da` and wedged `/home/mandrake/rm/dispatch`
  73 commits behind. At 23:43:33 PST an unlocked `git fetch` also refused on `incorrect old value provided`
  (`OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW`).

Later lists beside this page: `polish.md` and `next_version.md` (none yet).

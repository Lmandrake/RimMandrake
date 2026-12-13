# BOUNDARY: scratch reaper work grows only as the answer needs, Design Version 0.1.0

Code: `src/RimMandrake/Utils/scratch_reap.py` and `src/RimMandrake/Utils/orphan_bundles.py`.
Item: `RIMMANDRAKE_PROFILE_SCRATCH_REAPER_COST_DOUBLED_IN_A_WEEK`, written Sat 2026-12-12.
Each promise has a check of its name in `src/RimMandrake/Utils/selftest_scratch_reap_work_bounds.py`.

## Why

- Measured on Archmagi (`rm-scratch-reap.service` journal `Consumed` lines): runs took 5 to 7 CPU-minutes on 2026-12-07
  to 2026-12-09. By 2026-12-12 runs took 10 to 16 CPU-minutes over 18 to 47 wall minutes, hitting `MemoryHigh=2G` with
  348 to 630 MB swap peak.
- Profiled causes (2026-12-12):
  1. `orphan_bundles.py` re-judged all 236 bundles (182 UNLANDED, 48 UNJUDGED) every hour with no cross-pass cache.
     `orphan_bundles.py` read a 2.40 GB `real_untracked.tar` (172 PNGs from 2026-12-10) and ran `git hash-object` and
     full-history `git log` (450 to 678 MB RSS each) per file (328.5 s in `last_run.json`).
  2. `Borrows` walked ~6M inodes across `/home/mandrake` (344.6 s wall in `last_run.json`; `.seat-tmp` alone allocated
     1.9 GB of kernel dentry/inode slab; `/home/mandrake/rm` allocated 429 MB walking 4M git worktree files).
  3. `judge_all` (`find_clones`, `Tree`, `corpus`/`vocab`, `clone_state`) walked 510,689 directories (`806,073` lstats)
     and hashed every entry with SHA-256 when `signature()` was unused. `corpus()` loaded 83.3M chars (280 MiB UCS-4,
     871 MiB tracemalloc peak, 1.44 GB VmHWM) including 3,669 expired closed-item and handoff files, reloaded the whole
     corpus every 60 s in `Ctx.refresh()`, and `judge_clone()` ran `clone_state()` on already-held clones.
  4. `measure()` ran `du -s -B1 /home/mandrake/rm/scratch` twice (35 s and 1.8 GB cgroup memory peak each) for a
     reading that is not a sanity line. `pool_measures()` called `pool_reading(risk=False)` without `cached_sizes=True`,
     and `fixture_dirs()` ran 74,581 lstats via `glob.glob` four times per run.

## ACCEPTS (the only inputs this is built for)

- **a-reap-root-tree.** Clones, session dirs, fixtures and non-clone subdirs under `SCRATCH_REAP_ROOTS` and
  `SCRATCH_REAP_SCAN`, with a writable `SCRATCH_REAP_STATE` directory.
- **a-ledger-corpus.** Shards under `infrastructure/state/ledger/events/*.jsonl`, open/closed items, handoffs, and
  user systemd units as read by `scratch_reap.py`.
- **an-orphan-bundle-store.** Bundle directories under `RM_ORPHAN_BUNDLES` judged against `origin/main`.

## DOES NOT SURVIVE (not promised)

- **in-place-edits-inside-untouched-subtrees-of-old-non-clone-seat-tmp-dirs.** Skipping unchanged >24 h non-clone
  entries under `.seat-tmp/<SEAT>/` relies on the entry's `(st_ino, st_mtime_ns, st_ctime_ns)` staying unchanged. Any
  running process inside one is still caught by `Live._lenders()`, and real repos under `~/rm` are walked fresh each
  pass.

## PROMISES (each one is owed a test of the same name)

- **ledger-shards-read-once-per-pass.** Judging N folders across `Ctx.refresh()` cycles past `CORPUS_REFRESH_S` reads
  each unchanged `.jsonl` shard once, independent of N. Expired closed-item and handoff `.md` files are not opened, and
  a newly appended ledger mention still holds after refresh.
- **unchanged-folders-skipped-on-second-pass.** On a tree of N young clones, N young sessions, and N old non-clone
  subdirs under `.seat-tmp/<SEAT>/`, a second pass with nothing touched performs a constant count of whole-tree `Tree`
  walks and subdir descents. Aging a dirty and unpushed clone past TTL invalidates its cache entry, re-walks it,
  bundles and archives its unique work, and deletes it.
- **orphan-bundles-skip-unchanged-between-passes.** On a store of N UNLANDED and N UNJUDGED orphan bundles, a second
  pass runs a constant count of `git log` and tar reads. The constant count holds whenever `origin/main` left their
  unlanded paths untouched. Landing one bundle's file on `origin/main` re-judges and prunes only that bundle while
  keeping the rest.
- **already-held-clones-skip-git-state.** An old clone already refused by a hold (such as a live ledger mention or a
  borrower) is refused without calling `clone_state()`. An unheld old dirty clone still runs `clone_state()` and is
  judged `ARCHIVE`.

## The danger the limits guard

- No new limit that weakens deletion safety: the 24 h TTL, 7-day ledger mention window, borrower holds, live `/proc`
  checks, pin-and-recheck before `rmtree`, and bundle-before-delete protection are unchanged.

## Offline simulation: yes

- `src/RimMandrake/Utils/selftest_scratch_reap_work_bounds.py` builds temp git repos, a temp ledger corpus, a temp
  `.seat-tmp` tree of size N, and a temp orphan bundle store. The selftest counts file opens, `Tree` walks, and
  `git log` calls with zero reads of live state or `/proc`.

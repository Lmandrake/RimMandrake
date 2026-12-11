# Waste and rot read: `src/RimMandrake/Utils/ops_watch.py`, 2026-12-11

Job: `RIMMANDRAKE_READ_OPS_WATCH_PY_WHOLE_FOR_WASTE_AND_ROT`. Read whole (6,664 lines). No code changed.

**Units.** `rm-metronome-sense.service` (`metronome.py apart --phase sense`, timer 60 s after the last pass ends) runs
two families a pass (1,261 passes in 24 h; a full round is about 11 min). `rm-ops-reds.service` runs
`ops_watch.py rerun-reds` every 10 min (141 runs in 24 h).

**How measured.** *Live*: `collector_s` from `series/*.jsonl` and the units' CPU and memory lines in the user journal,
24 h to about 8:00 AM PST. *Sandbox*: the dispatch clone's code (byte-equal to the code read) run under `bwrap` with
every path read-only but a scratch copy of the store, control db and evidence; no filing; with `cProfile`,
`tracemalloc`, `os.wait4` and a `sys.addaudithook` count of opens and process starts.

## 1. What the program is for

1. Measure accounts, Codex, the Steve lane, testing, disk, timers, flow, process and queues into dated series.
2. Judge each reading against limits (flags), and file one fixed item per new alarm.
3. Publish `status.json` (read by the slot allocator) and `digest.md` / `digest_blind.md` (Operations, token-blind roles).
4. `rerun-reds`: rerun new nightly-red tests so a flake files nothing.

## Where one day goes (live)

| path | CPU s/day | wall median | memory peak median |
|---|---|---|---|
| all sense passes | 10,276 | 6.4 s | 485 MB |
| `disk`+`timers` pass (126) | **5,635 (55%)** | 18.1 s | **1,024 MB = `MemoryMax`** (CPU median 43 s) |
| `rerun-reds` (141) | 569 | 4.1 s | about 450 MB |

Largest collectors by summed wall, s/day: `disk` 1,739, `flow` 1,009 (2 runs a round), `wrapup` 753, `maturation` 406,
`steve` 383, `roles` 338, `queues` 321, `tokentalk` 277.

## 2. Findings

**wasteful: the disk family takes a full clone census every round.** Caller: sense `disk`+`timers`. 144 direct process
starts a pass, mostly one `git` per clone per question; about 22 s child CPU, of which `git status` 12.1 s (21 calls),
`rev-list` 4.2 s, `find` 2.9 s. `scratch_stranded` 9.6 s and `pool_reading` 5.2 s wall. Smallest fix: give the
censuses (pool, stranded, seat dirt) their own slower timer, as `seat-tidy` has, and carry the reading.

**wasteful: the stranded-clone check loads whole ledger shards out of git.** Caller: `c_disk` →
`scratch_clone.scratch_stranded` → `ledger_commit_on_mirror`. One pass made 13 `git cat-file blob` calls, **349 MB**,
one 39.8 MB blob 4 times. At the 556 MB traced Python peak, 318 MB was decoded `git` output (`scratch_reap.py:288`)
and 80 MB its re-encoding (`scratch_clone.py:1132`); process max RSS 685 to 784 MB. 12 of the 13 came from one clone, so the number follows what clones exist. Outside this file
(`fix: null`): compare blob ids first, and read each `(rev, path)` once. Each pass also reads the mirror's whole main
log (12 MB, `_main_prints`).

**wasteful: the ledger is read whole again and again** (65 MB on disk, 112,288 events; read 1.5 to 1.7 s, replay 1.3
to 1.5 s). About **750 whole reads a day** in the sense passes and 141 more in `rerun-reds`. Sites in section 3.

**unbounded-growth: the series files.** Caller: every pass, `run()` → `read_series` for all 20 families. 127 MB,
83,717 lines, parsed on **every** pass; only 20,651 lines (25%) are inside the `series_days` 8 window; plus 3.8 MB a
day; nothing trims; the 32 MB read cap per file allows 640 MB. It is 1.4 to 1.75 s wall of a 2.1 s cheap pass and
about 216 MB of memory held. A trimmed copy (31 MB) measured: CPU 0.73 → 0.32 s, wall 1.55 → 0.97 s, memory
216 → 171 MB. Smallest fix: drop rows older than `series_days` + 1 when appending; then keep only `(t, value)`, not
whole records.

**stale-requirement: `token_talk` measures nobody.** Caller: sense `v3`+`tokentalk`. The rules hold `"seats": []` and
`"roles": []` (`_seats_why`: "no seat is measured here"; the roles were retired). The collector still reads the whole
ledger, the git window and the role runs, and returns **0 points** (live records say `"points": {}`): 2.1 s CPU a run,
277 s wall a day. Its target, `run` key and `silent` limit can never fire. Smallest fix: delete `c_tokentalk`,
`tt_texts`, `tt_point` and the family; keep `tt_regex` (the blind digest uses it); fix `roles/operations.md` lines 216-217.

**stale-requirement: filing machinery for a 15 s beat that is gone.** Retired by
`design/specs/2026-11-23-sense-apart-from-beat/boundary.md` ("It was tight because sense ran inside the beat"); the
phase's limit is now a 1,300 s hang guard. `main()` still passes `held_detach=True`, so **every** alarm filing is
deferred (388 deferrals, 372 later filings, 15 failures in 7 d) to a second unit (`rm-ops-held-filer`, 403 starts in
7 d). 128 lines in `queue_filer`, `queued_notes`, `held_todo`, `spawn_held_filer`, `start_held_filer`,
`file_held_detached`, `file_held`. Smallest fix: `held_detach=False`, then delete; check their tests and pages first.

**wasteful: `rerun-reds` rebuilds an unchanged answer.** Caller: `rm-ops-reds.timer`. Each run reads and replays the
whole ledger (4.0 s CPU median, 569 s a day); 124 of 141 runs reported `0 group reading(s)`. Smallest fix: return
before `c_flow` when the night is unchanged, every group has a verdict and no nightly-red alarm is held.

**wasteful: the done queue is stat-ed whole.** Caller: `c_steve` → `done_jobs`. 1,966 files to find 209 records in the
7 d window: 3.0 s wall (0.37 s CPU) of the `steve` family's 2.6 s live median. Smallest fix: remember the files already
older than the window, as `newest_progress_mtime` does.

**duplicate-decider: three copies of the ledger in one program.** `c_flow` reads the dispatch clone's `origin/main`,
`c_process` the bench clone's working tree, `wrapup` the dispatch working tree. In one pass the first two gave
**112,288 and 112,295** events. Smallest fix: one reader; `c_process` takes `ctx["events"]` or `read_ledger(origin=…)`.

**dead.** `git ls-files` search of `src/`, `skills/`, `infrastructure/agents/`, `.claude/`, `design/specs/`:
`oldest_mtime` has no caller; `steve_release` (2) and `QUEUE_STALL_MIN` (1) have test callers only. Fix: delete.

**polish** (no finding on its number):
- `read_series("flow")` is parsed twice on every pass that does not measure `flow`.
- `load_rules` rewrites the 58 KB `rules_last_good.json` on every pass.
- `arena`, `plan` and `relentless` series (9 MB) are never read.
- The Augur Codex path never ran in 24 h: `ClaudeWork/augur/live/snapshot.json` is absent here (all 126 readings are rollout scans).
- The three `v3.*` points are UNMEASURED by design on every round.

## 3. How many times one run reads each store

**Ledger, whole**, by the pass that does it:

| pass | reads | call site |
|---|---|---|
| any pass with `flow` (2 a round) | 1 read + 1 replay | `c_flow` L2971, L2973 (`untriaged_reading` gets the events) |
| `flow`+`process` | 1 more | `c_process` L3198 `read_clone` (bench) |
| `v3`+`tokentalk` | 1 | `tt_texts` L3358 |
| `seats`+`roles` | 1 | `c_roles` L3552 |
| `queues`+`wrapup` | 1 read + 1 replay | `c_wrapup` L4097 → `wrapup.standing` → `World.doing_claims` (7 claim rows, read once) |
| `disk`+`timers` | 13 shard blobs, 349 MB | `scratch_clone.ledger_commit_on_mirror` |
| `rerun-reds` | 1 read + 1 replay | `rerun_reds` L1720 → `c_flow` |
| steward-silent fault only | 1 + 1 | `incident_unowned` L883 |
| a pass that files | COULD NOT LOOK (filing was off) | each `rimflow` child in `real_filer` |

**Other stores, per sense pass:** series, 20 files, 20 or 21 reads, 127 MB (`run()` L6320, L6339, L6378). In their own
pass only: `done/` 1 whole listing (L988; again at L1014 if every job was INVALID, at L1266 if a visit is older than
7 d); close evidence, 4,877 files, 72 MB (`c_evidence` L3464, 1.3 s); queue progress cache 1 MB (L4023); Dispatcher
journal tail 2 MB (L3650); git history, cached by head (`git_window`).

## 4. With one shared current-state index

The index that item `RIMMANDRAKE_DISPATCHER_TICK_READ_THE_HISTORY_ONCE_A_TICK_AND` landed (`ledger_index.py`, its
page `design/specs/2026-12-11-dispatch-tick-reads/boundary.md`; the item itself holds no notes) removes **nothing**
here: it keeps slim events for `maturation.py`'s questions (no item state, lease, claim, bridge or finding events) and
runs only inside a tick scope.

An index of **current item state** (open, state, lease, blocked, closed sha, close times, creation time, claimant),
kept from the ledger's new lines, would remove: the read and replay in `c_flow` (both passes), `rerun-reds`,
`incident_unowned` and `wrapup`. It would not serve `c_roles` (14 d of events), bridge hours (7 d of bridge events) or
the findings count (finding and spawn events); those need a kept event store. `tokentalk` needs no index: delete it.
The index does nothing for the series files, the disk census or the done queue.

## 5. The three fixes that save the most

1. **Disk census on its own slower timer, and no whole-shard blob reads.** Estimate about 2,800 CPU s a day if the
   censuses (about 75% of the sandbox pass's 30 CPU s) run every third round; the blob fix should take the pass off the
   1 GB cap (it now sits at `MemoryMax`, with 150 to 165 MB swapped on the heavy runs).
2. **One kept ledger state for every reader** (delete `tokentalk` and point `c_process` at one reader first). Estimate
   about 2,000 to 2,500 CPU s a day, from 252 × 3.1 s (`flow`), 127 × 5.5 s (`wrapup`), 126 × 1.3 to 1.6 s each
   (`process`, `roles`, `tokentalk`) and 141 × 3 s (`rerun-reds`).
3. **Trim the series files.** Measured 0.4 s CPU and 0.55 s wall a pass: about 500 CPU s and 700 wall s a day, and
   about 120 GB a day less file reading. Cheapest of the three.

## COULD NOT LOOK

- Why the `maturation`+`pager` pass peaks at 1,024 MB live (process RSS in the sandbox 255 MB; page cache from
  `journalctl` over a 3.9 GB journal is a guess, not read).
- The 13 s between the live disk pass's 43 CPU s and the sandbox's about 30 (writes fail in the sandbox).
- The SteveDesktop load and version ssh readings (skipped on a scratch store) and the cost of a real filing.

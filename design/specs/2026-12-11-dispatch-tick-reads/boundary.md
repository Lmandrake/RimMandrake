# BOUNDARY: What the Dispatch tick reads, and reads once (`tick_reads.py`, the tick's shared reads), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/tick_reads.py` (the instrument); `src/RimMandrake/rimflow/tick_scope.py` (the tick's
shared reads, and `across`: a value kept across ticks); `src/RimMandrake/rimflow/ledger_index.py` (the ledger's shards
read once, kept across ticks); and the calls into them: `src/RimMandrake/rimflow/model.py` (`read_clone`, `replay`,
`replay_clone`, `canonical_order`, `_interned`), `src/RimMandrake/rimflow/maturation.py` (`_shard_events`,
`_caused_by_from_index`, `ledger_ended`, `ledger_items_caused_by`, `ledger_needs`, `ledger_homes`,
`ledger_caused_by`, `ledger_live_endings`, `ledger_waits`, `ledger_titles`, `ledger_implemented`,
`_ledger_visit_causes`, `ledger_fold_ended`), `src/RimMandrake/rimflow/helper_checkpoint.py` (`known_items`),
`src/RimMandrake/rimflow/maturation_dispatch.py` (`tick`, `gather`, `_world_items`),
`src/RimMandrake/Utils/maturation_now.py` (`gather(tick=True)`, `_gather_tick`, `live_facts(tick=True)`),
`src/RimMandrake/rimflow/concept_tree.py` (`owner_lines`, `origin_shard_bytes`, `_text_lines`),
`src/RimMandrake/rimflow/conductor_assert.py` (`read_rows`), `src/RimMandrake/rimflow/brief_text.py` (`rule_bytes`),
`src/RimMandrake/Utils/modset_builder.py` (`_AboutsKept`), `src/RimMandrake/Utils/walk_twins.py` (`_read_save`),
`src/RimMandrake/rimflow/maturation.py` (`open_fix_set`, `walk_owed`), `maturation_autonomy._walk_owed` and
`src/RimMandrake/Utils/seat_sync.py` (`_reset_worktree`).
Tests: `src/RimMandrake/rimflow/selftest_tick_reads.py`.

Item (direct line): `RIMMANDRAKE_DISPATCHER_TICK_READ_THE_HISTORY_ONCE_A_TICK_AND`. The user, 2026-12-11: "Do a deep
dive in the dispatcher. Why in the world does it take 1GB of memory to do that job?"

Offline simulation: **yes**. The ledger questions, the shared read and replay, and the kept values are pure functions of
files: a throwaway ledger (synthetic events, or a frozen copy of the real ledger given with `--ledger`) decides every
branch with no live system, game, unit or model. The instrument itself runs a real dry tick and is read by hand; its
accounting (`Reads`) is tested offline.

## What was measured (Archmagi, a dry tick of origin/main 6d02cab88dc in a slim scratch clone, 2026-12-11 7:0x AM PST)

`python3 src/RimMandrake/rimflow/tick_reads.py`: wall 107.5 s warm (155.3 s on the first, cold run), peak traced
417.6 MB, 2,060 MB opened over 14,644 paths, 8 whole-ledger scans (the most-opened ledger file 24 times),
`model.replay` 5 calls (13.9 s), `model.read` and `model.read_clone` 5 calls. Of the wall, `maturation_dispatch.gather`
took 91.5 s: `maturation_now.gather` 42.2 s (of it the status page's trend 10.7 s, its restricted section 12.3 s, the
ledger read 9.8 s) and `add_ingame` 35.5 s (of it the small list's mod scan, 1,893 About.xml files, 13.9 s).

After (the same scratch clone with this change, Archmagi at a load average of about 15 on 14 cores, 2026-12-11 7:40
AM PST): wall 37.4 s on a warm run (56.0 s on the first run, which makes the kept values), peak traced 204.4 MB, 442 MB
opened, 1 whole-ledger read (`model.read`, once), `model.replay` once, `ticks.jsonl` and `publish_door.jsonl` not read
at all (only the page read them), FlowWorks' `conductor_asserted.jsonl` opened once (213 before). The wall moves with
the machine's load (42.7 s and 74.0 s on two later runs at the same load); the instrument prints the tick's CPU
seconds beside it.

## What the live tick spends beyond a dry tick (Archmagi, 2026-12-11 9:50 AM PST, code db497e0e31)

A dry tick in the live dispatch clone reads 31.3 s wall and 17.1 s CPU (profiled). Three live ticks of
`rm-maturation-dispatch.service` read 124.0 s, 101.8 s and 80.6 s wall at 19.8 s, 19.6 s and 14.9 s CPU. The rest of
the wall is in steps that only an applying tick runs. Each applying tick writes the seconds of its steps as `phase_s`
in its `ticks.jsonl` row and as one `tick seconds:` journal line (`maturation_dispatch._Phases`), so that split is read
from the unit, not estimated. A tick of an unstamped deployed mod folder took one drvfs stat per deployed file
(5.6 s for 564 files); the tick now keeps that folder's hash as its walk build stamp once, and every deploy apply removes
the stamp under its lock before it writes (`build_match.stamp_by_tick`, `deploy_invalidates`).

## The two readings and the reset that held the applying tick (Archmagi, 2026-12-11, about 11:00 PM to 11:20 PM PST)

Item (direct line): `RIMMANDRAKE_MEASURE_WHERE_THE_MATURATION_DISPATCH_TICK_SPENDS`. One dry tick under a profiler read
108.5 s wall and 26.7 s CPU. 51.4 s of the wall was `build_match.walk_build` hashing deployed mod folders over drvfs: five
calls, 44,081 `stat` calls. The calls came from `open_fix_set` (the reading of the visit before) and `walk_owed`, which
did not pass `deploy_stamp`. Five sampled live ticks showed the main process in `p9_client_rpc` (the drvfs wait) for up
to about 90 s a tick. The clone sync read up to 37.7 s: `git reset <commit> -- <protected paths>` on a fresh index
refreshed that index, which holds no stat data, so git hashed all of its 74,901 files (12.3 s and 16.9 s by hand,
against 0.08 s and 0.6 s with `--no-refresh`, the same tree written). Over 329 full ticks, the phases were: gather 49%
of the wall, decide and execute 31%, clone sync 18%. A tick that launched a run read 228 s against 114 s: a remote
launch is one `ssh` that the tick waits on (75.9 s in the one sampled). That wait is not changed here.

## What the tick reads of the status page's facts

`maturation_dispatch.gather` reads, of `maturation_now.gather`, each mod's `name`, `runs` and `boxes` (and the run
records the page read, for the visit-writer step). `gather(tick=True)` makes those as the page makes them and nothing
else: no held statements, owner's queue or owner's one view (the page's own unit writes the view, which its readers
take as fresh for 45 minutes), trend, restricted section, non-mod section, reactions, bundles, door time, concepts or
convergence. A live A/B on Archmagi (2026-12-11) gave the same names, runs and boxes for all 18 mods but the `wall_s`
of the live runs, which is the clock moving between the two reads.

## ACCEPTS (the only inputs this is built for)

- **The repo root of a clone** whose `infrastructure/state/ledger/` holds the frozen `events.jsonl` and the per-seat
  shards under `events/`, as `model.ledger_files()` lists them.
- **A dispatcher state directory** (`maturation_dispatch.sdir()`) that a dry tick reads and never writes.

## DOES NOT SURVIVE (not promised)

- **A ledger file edited in place by hand between two reads of one tick.** Inside one tick the ledger is read once, at
  its first question; an edit made during the tick is seen by the next tick, not this one. The shards are append-only
  (`ledger_lint.py` refuses any other edit at landing).
- **The instrument's wall under the tracemalloc pass.** Tracing slows the tick; the wall reported is the untraced
  pass's.
- **A ledger question asked of an id that holds a quote or a backslash.** The line scans found ids by a regex that
  stops at those characters; the index reads the parsed field. Item ids hold neither (`model.ITEM_RE`).
- **A file whose size and modification time stay the same while its bytes change.** A kept value is checked by size
  and time (an About.xml, a savegame, an unchanged ledger file); a changed ledger file is also checked by a hash of the
  bytes it was made from.

## LIMITS

- `tick_reads.CHILD_LIMIT_S` (3600 s) ends one pass of the instrument. Danger: a dry tick that never returns holds
  the instrument and any test that calls it, with no reading. Evidence: the longest pass measured was 155.3 s (the cold
  untraced pass, Archmagi, 2026-12-11), so the limit is over 10 times longer. A pass that meets the limit reads
  UNMEASURED, and the reading names the limit as its cause. No other new time limit, retry count or spend cap.
- `rm-maturation-dispatch.service` `MemoryMax` moves from 1G to 3G. Danger: one runaway tick fills the 28 GB WSL VM,
  and the kernel then kills seats and the bridge (an OOM kill of a 27 GB process is recorded in Archmagi's
  `.wslconfig`). Evidence for the change: 1G guarded nothing and broke ticks. In 14 days to 2026-12-11, 1,214 of
  16,891 ticks reached 1G (the cgroup counts page cache, and a tick read 2 GB of files), and 15 ticks failed with
  ENOMEM. A dry tick now reads 278 MB RSS, so 3G is over 10 times that.

## PROMISES (each one is owed a test of the same name)

- **instrument-counts-opens-and-scans.** `tick_reads.Reads.hook`, fed the interpreter's `open` audit events, counts each
  path opened for reading once per open and adds its size at that moment; an open for writing or appending is not
  counted. `Reads.ledger(files)` gives the count of whole-ledger scans as the opens of the least-opened ledger file.
- **ledger-questions-from-one-index.** Inside a
  tick scope, `maturation.ledger_ended`, `ledger_items_caused_by`, `ledger_needs`, `ledger_homes` and
  `ledger_caused_by`, `ledger_live_endings`, `ledger_waits`, `ledger_titles`, `ledger_implemented`,
  `_ledger_visit_causes` and `helper_checkpoint.known_items` give the same answers as the line scans they replace, for
  any set of ids, opening each shard once in the scope. Checked on a fixture ledger, and by hand (`--ledger`) on a
  frozen copy of the real ledger: 12,801 ids, all equal (SteveDesktop, 2026-12-11).
- **ledger-read-and-replayed-once.** Inside a tick
  scope, `model.read()` and `model.read_clone()` of the clone's own ledger parse its files once, and `model.replay` of
  that same event list folds once; each answer equals what the reads outside a scope give, in the same order
  (`canonical_order` collapses and orders as before). After `tick_scope.forget("ledger")` lets the events go,
  `model.replay_clone` gives the kept World with no read or fold. Outside a scope nothing is kept.
- **an-observed-fold-is-the-worlds-fold.** Inside a tick scope, `model.replay(events, observe=f)` of the shared event list
  folds with its observer (an observer needs its own fold) and keeps the World it made: a later `replay` or
  `replay_clone` of those events is given that World with no second fold (`list_dispatch`'s Openings observer).
- **kept-value-checked-against-its-source.** A
  value kept across ticks carries the size and modification time of every file it was made from; a file whose size
  or time changed makes the value again, and a value whose source cannot be checked is made again, never trusted. A
  ledger file that grew and whose old bytes hash the same has only its new lines parsed; one edited in place, or
  grown with its old bytes changed, is parsed whole; a kept record that cannot be read is made again.
- **kept-files-across-ticks.** A savegame reading (`tick_scope.across`, `walk_twins`) and an About.xml parse
  (`modset_builder`) unchanged since the last tick are not made again, and are made again when the file's size or time
  moved; outside a scope nothing is kept. Each caller of the kept asserted-checks record gets its own rows, and an
  appended record is read again in the same tick. A brief file's counted bytes are the same in a scope as outside it.
- **owner-lines-decoded-line-by-line.** `concept_tree.owner_lines` gives the lines that decoding the whole shard gave,
  with origin/main's copy read line by line only when the working tree's file does not begin with all of it.
- **tick-gathers-what-it-decides-on.** `maturation_now.gather(tick=True)` makes each mod's name, runs and boxes as the
  page's gather makes them, and none of the page's sections.
- **tick-exit-readings-use-the-deploy-stamp.** The tick's reading of the visit before (`open_fix_set`) and of the
  in-game checks owed before his walk (`walk_owed`) take the deployed folder's hash from its walk build stamp, as the
  visit's own exit reading does, and walk no deployed file. The readings that decide a pass still hash the files.
- **tick-sync-reset-reads-no-other-file.** A clone sync that keeps protected paths resets them in a fresh index without
  a refresh: it reads no tracked file that the move leaves alone.
- **a-stopped-count-makes-a-full-pass-at-most-every-ten-minutes.** While `mod_pipeline.mods_at_once` is 0, no mod's run is
  live in the control store and no act moved the store's revision, a tick makes a full pass at most every
  `STOPPED_FULL_EVERY_S` (600 s): the ticks between give the last reading with their own clock, and no pass asks for a page
  build (`rm-maturation-page.timer` builds it every 15 minutes). An act on the store, a due pause, or a count over 0 makes
  the next tick a full pass. A run's end is then recorded up to 600 s late. Evidence: 1,329 full passes, 24,949
  processor-seconds, and 315 page builds, 9,210 processor-seconds, on Archmagi in the 24 hours to 2026-12-27 1:25 PM PST.
  Test: `selftest_idle_upkeep_cadence.py` `t_stopped_count_makes_a_full_pass_every_ten_minutes`.
- **tick-decisions-unchanged.** On recorded inputs (the dispatcher selftest's fixture mods and a fixture ledger), the
  tick's `decisions` and `launched` are the same with the shared reads as without them (`RM_TICK_SCOPE=off`).

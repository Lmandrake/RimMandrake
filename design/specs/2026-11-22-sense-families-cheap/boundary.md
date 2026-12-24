# BOUNDARY: each sense family reads cheaply, and a family that stays unread raises an alarm, Design Version 0.1.0

Code: the sense pass of `src/RimMandrake/Utils/ops_watch.py` (`run --compose`: the blind reading, the kill stamp, the
alarm family's join, `git_window`, `c_process`, `c_tps`, `newest_progress_mtime`), the `--recent` read of
`src/RimMandrake/Utils/tps_record.py`, the day-folder skip of `readings` in
`src/RimMandrake/Utils/sim/csuite_codex_limits.py`, `epoch` in `src/RimMandrake/rimflow/role_use.py`, and
`World.doing_claims` in `src/RimMandrake/rimflow/wrapup.py`. Item: `RIMMANDRAKE_WATCH_OPS_SENSE_OVERRUN_MOST_FAMILIES_BLIND`,
written Sun 2026-11-22, 8:40 PM PST. Each promise has a test of its name in
`src/RimMandrake/Utils/selftest_ops_sense_blind.py`.

## The danger the limits guard

- **The sense kill (`metronome_phases.json` phase `sense`).** When this page was written it was 15 s, the sense
  phase's share of the 45 s beat: a pass past it pushed dispatch to the next beat (24 h to 2026-11-23 04:30Z: 10
  dispatch deferrals, each in a beat where sense ran its full 15 s). Since 2026-11-23 sense runs apart from the beat
  under a 120 s hang guard (`design/specs/2026-11-23-sense-apart-from-beat/boundary.md`).
- **Why the families overran it (measured 2026-11-22, each collector alone on a copy of the live store).** Not load
  alone: each slow family had its own large read. tps 9 s (`tps_record.py` read the whole 7-day TPS record, 145 files
  and 152 MB on `/mnt/c`, to judge 5 minutes). queues 8.4 s (each pass re-statted 4000 + 1728 + 1176 old names of the
  progress folders on `/mnt/d`). process 4.5 s and tokentalk 3.7 s (each ran its own 7-day `git log` over 8724
  commits). codex 3.5 to 4.5 s (a stat of 746 rollouts on `/mnt/c`). wrapup 3.7 s (one ledger read and replay per
  standing row). roles 3 s (621 000 `strptime` calls for about 39 000 stamps). The pass's own work was 0.85 s, and
  its series reads 0.6 s.
- **`PROGRESS_RESTAT` (250 old names a folder a pass).** It guards a progress file rewritten in place under an old
  name, which no listing shows. A miss can only make a queue read stalled while it moves (a loud alarm, never a silent
  one): a finish arrives as a new name, and each pass stats every new name.
- **`CODEX_LATE_WRITE_DAYS` (7 days).** A rollout lives in the day folder of its start. A day folder older than the
  lookback by more than this is not statted. It guards a session resumed days after its start. Measured
  2026-11-22: of 1497 rollouts on both sides, none was written more than 1 day after its folder's date.
- **`TPS_RECENT_SLACK_S` (600 s).** A segment last written before the verdict window, less this slack, holds no row of
  the window. The slack guards a clock step between Windows and WSL.
- **Why alarms file in the pass (2026-12-11).** On 2026-11-22 a filing took 17.7 s of wall time for one held alarm, more
  than the 15 s beat's sense limit, so the alarm pass moved its filings to a second unit (`rm-ops-held-filer`). Sense has
  run apart from the beat since 2026-11-23 under a 1,300 s hang guard, and the longest of 380 held filings in the 7 days
  to 2026-12-11 took 272 s (median 42 s). The second unit, its `file-held` command and its queue are gone; the alarm pass
  files its own alarms, notes and queued blocks, and `real_filer` still starts none that would not fit the pass's deadline.
- **The blind bound.** A family is blind when its newest series record is older than `compose_max_age_s` (the same
  bound past which its carried points read UNMEASURED). It guards the round robin's worst healthy round, so a family
  that is merely waiting for its turn never alarms.

## ACCEPTS (the only inputs this is built for)

- **the-beat-argv.** `ops_watch.py run --compose --file-alarms --metronome-gen N --family F [--family G]` from the
  metronome's sense phase, killed by SIGTERM (then SIGKILL) at the phase limit.
- **the-live-sources.** The seat clone `/home/mandrake/rm/bench` (git), the series and stores under the ops_watch
  folder, the TPS record folder, the Codex session trees and the queue folders. The shared ops ledger reader uses
  `/home/mandrake/rm/dispatch`'s local `refs/remotes/origin/main`, refreshed by `testq-tick`.

## DOES NOT SURVIVE (not promised)

- **a-box-at-load-45.** Every read is then about three times slower, and a pair of the slower families can still pass
  15 s. Then that family is blind for that turn, and the blind alarm names it once it stays unread past the bound.
- **a-kill-by-sigkill-alone.** A pass killed without SIGTERM leaves no kill line. Its family still counts as blind by
  age; only the stage is unknown.

## PROMISES (each one is owed a test of the same name)

- **a-family-left-unread-raises-the-blind-alarm.** A compose pass counts in `sense.families_blind` every family whose
  newest series record is older than the blind bound, and names each one. The alarm pass files it on one fixed item,
  `OPS_SENSE_FAMILY_READING_RESTORE_<twist>`. A family inside the bound does not count.
- **an-unreadable-series-is-not-blind.** A family whose series file cannot be read in a compose pass (any `OSError`
  but a missing file, e.g. `ENOMEM` on the 9p read of `/mnt/d`) is never counted blind and never reads "no record in
  the series window": `sense.families_blind` reads UNMEASURED, naming each such family with its error and the blind
  count of the rest, and the family's `._collector` point says its series could not be read. That family then carries
  its `._collector` point and none of its other points; the seats and disk families also carry their blind point
  (`seats.blind`, `disk.scratch_outside_blind`) as UNMEASURED. A missing series file is
  the empty set and still counts as blind. Item: `OPS_SENSE_FAMILY_READING_RESTORE_XAOE` (2026-11-24 8:18 AM PST, 5
  fresh families alarmed while the box returned `ENOMEM` on `/mnt/c` and `/mnt/d` reads).
- **a-failed-series-read-is-retried-never-an-alarm.** `read_series` reads again a read that fails with `ENOMEM`
  (`deploy_index._read_retry`), so one refused read gives the records. A read that still fails is "could not look":
  in a compose pass the carried `disk.scratch_outside_blind` and `seats.blind` read UNMEASURED with the cause, and no
  alarm opens. Those alarms open only on a reading that was read. Item: `OPS_SCRATCH_OUTSIDE_READING_RESTORE_WLTC`
  (2026-11-28T05:52:18Z, one `ENOMEM` read of `disk.jsonl` opened SCRATCH_OUTSIDE_BLIND). Guard:
  `src/RimMandrake/Utils/selftest_ops_watch_series_enomem.py`.
- **a-blind-familys-points-say-why.** The carried UNMEASURED points of a blind family say how many sense passes on it
  were killed since it last read, and the stage the last one was in.
- **a-killed-pass-leaves-its-stage.** SIGTERM to a `run --compose` pass appends one line to `sense_kills.jsonl` with its
  families, its stage and its seconds, and the pass exits non-zero.
- **the-alarm-family-joins-when-it-is-blind.** When the alarm family (flow) has no series record within the blind
  bound, a compose pass measures it too, so the alarms still run.
- **tps-reads-only-the-recent-segments.** `tps_record.py --recent` opens only the segments written within the window
  and its slack, and its summary of a fresh session equals the whole read's.
- **the-week-of-commits-is-read-once.** `git_window` reads only the commits since its cached head, and its answer
  equals a whole `git log` read. A head that does not descend from the cached head, a changed process regex or a
  changed record set (`RECORD_REGEX`) reads whole. process takes its commits from it.
- **the-share-counts-chosen-commits.** `process.share_24h` and `process.share_7d` are the share of chosen commits that
  touch process paths only (`process_regex`). A commit whose every file is a record a program writes (`RECORD_REGEX`
  in `ops_watch.py`: ledger shards, item prose, said, control, code-review state, conversations, the outside-reviewer
  log, a mod's ledger and stage records) counts on neither side; a record file beside other files is dropped and the
  rest decide. A window with no chosen commit reads UNMEASURED with the count it left out, never 100. Why: on
  2026-12-17 8406 of 11821 commits in 7 days were record-only and held the share at 91.5 (73.8 without them), so no run
  could move it. Guard: `src/RimMandrake/Utils/selftest_ops_watch_process_share_records.py`, run whole by this page's
  test.
- **the-share-target-waits-while-no-mod-may-run.** With `mod_pipeline.mods_at_once` at 0 the share is still read, but
  its point carries `na` with the cause: no target flag rises on it (`andon`), an alarm target on it reads clear
  (`target_state`), and the digest row says "target not applicable" with the cause, so nothing escalates. A setting
  that cannot be read leaves the target applicable and says why on the reading. Guard: the same selftest.
- **the-bridge-hours-count-every-door.** `process.bridge_h_24h` and `process.bridge_h_7d` are the hours in which at least
  one game of this machine was held, from the hold history beside each game's driver lock (`bridge_hours.py`), never from
  the ledger's `bridge` events, which `game_lock.py claim` and `run` do not write. A history that does not cover the
  window reads UNMEASURED with the game's name, never a low count. Why: on 2026-12-22 the ledger gave 20 h for a week in
  which the histories gave 109 h, and BRIDGE_LANE_LOW stood 72 h on it. Guard:
  `src/RimMandrake/Utils/selftest_bridge_hours.py` and `src/RimMandrake/Utils/selftest_ops_watch_process_one_ledger.py`.
- **few-old-progress-names-are-restatted.** A pass stats every new name in a progress folder and at most
  `PROGRESS_RESTAT` old ones; a rewrite in place under an old name is still seen once the cursor reaches it.
- **codex-skips-day-folders-past-the-lookback.** `readings(newer_than=…)` stats no rollout in a day folder older than
  the lookback by more than `CODEX_LATE_WRITE_DAYS`, and reads every rollout in a newer folder.
- **codex-reads-the-servers-own-percent.** `c_codex` reads the weekly percent that the Codex server states (asked by
  `account_resets.py` each 15 min, kept in its `series.jsonl`) beside the rollouts, and the newest one is the reading. A
  poll with no answer, another limit's meter and a row from the future are no reading. Why: a rollout is written only
  when Codex runs here, so an idle Codex read ESTIMATE 84 for 7.8 h on 2026-12-23 while the server said 85. Guard:
  `selftest_ops_sense_blind.py` and `selftest_ops_watch.py`.
- **the-alarm-pass-files-in-its-own-pass.** The compose pass that measures the alarm family files each crossing, note
  and queued block through the pass's filer, inside the pass's deadline, and the alarm is OPEN on its item when the pass
  ends. A filing the deadline leaves out stays PENDING (counted in `deferred_n`, no try) and the next alarm pass files it.
  Every other compose pass decides and files nothing, and no pass starts a second unit: there is no `file-held` command.
  Guard: `selftest_ops_sense_blind.py` (the production argv through `main`) and `selftest_ops_watch_deferred_filing.py`.
- **the-ledger-and-the-stamps-are-read-once.** `World.doing_claims` reads and replays the ledger once for a whole
  `standing()`, and `role_use.epoch` parses each stamp once, with the same answers as before.

Later lists beside this page: `polish.md`.

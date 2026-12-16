# Whole waste read: control_snapshot.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 84.
Read all 429 lines at origin/main `9ed72c9f23e1663a8d50cd35cdd4551136de160f` on 2026-12-16 (08:00 PST, Work
Desktop, detached worker w9). Source SHA256 read: `4853da0e42e80bf696195152c3770608e1f55ff64aad5730c2d5f6a7ebdfff3a`;
after the fix: `ec03dcedee2b4a103fc2ade20294f2e57cdcdfad4119206c80071336706daef0`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3555`, dated 2026-12-07,
before the 2026-12-11 rule date, so the read was still owed. No `reads/` report covered this file.

## Recurring callers

- `src/RimMandrake/Utils/systemd/rm-control-snapshot.timer` (every 1 min) → `rm-control-snapshot.service` →
  `control_snapshot.py push` → `build()`. This timer path makes `build()` significant.
- `notify_act` runs `push` after each live act on Archmagi.
- Reader side on SteveDesktop: `control.py`, `control_settings.py`, `one_mod_rule.py`, `work_router.py`,
  `account_plan.py`, `blind_core.py`, `control_acts_export.py`, `testq/testq.py`, `testq/pipeline_admit.py`,
  `testq/steve_lane_sweep.py` call `read_copy` / `snapshot_*` / `check_fresh`.
- `Utils/work_desktop_door.sh` calls `build()`.

## Measured findings

- **Two SQL statements per declared setting in each build, wasteful, fixed.** `build()` loads every settings row
  with one query. It then called `S._stored(decl, conn)` for each declared setting. `_stored` runs its own
  `sqlite_master` probe and a `SELECT value FROM settings WHERE name=?`, which repeats the query that had already
  loaded the row. Measurement: a SQLite trace callback on the store restored from `infrastructure/state/control/acts.jsonl`
  (1,207 acts, 384 settings rows, 17 switches, 381 declarations) counted 768 statements per build: 380 `sqlite_master`
  and 379 `settings`. After the fix, `_from_rows` decodes from the rows already loaded: 12 statements per build.
  Aliases and `owner_holds.mods` resolve as before. The copy minus its two send-time fields hashed to
  `3d56e4f4…bd26` before and after. Mean wall time over 50 builds fell from 4.43 ms to 3.72 ms on this Mac. That is
  1,080 builds a day on the 1-minute timer, about 816,000 fewer statements a day. The saving is in CPU, not in
  seconds the timer waits for (the ssh send dominates: 29.98 s measured longest on 2026-12-04, per the file's
  budget comment). The statement count grew with each new declaration, and the fix stops that growth.
  `t_build_reads_each_settings_row_once` failed on the old code (772 statements on the seeded test store) and
  passed on the new code (12 or fewer). It also checks that every declared value equals the per-row `_stored` read.

## Other categories (no finding met the evidence bar)

- Dead code: every public function has callers outside the file (grep -w over `src/`: `snapshot_setting` 1,
  `snapshot_settings` 19, `snapshot_holds` 2, `snapshot_advancing` 4, `check_fresh` 10, `notify_act` 10,
  `write_local` 9). None found.
- Duplicate decider, polish: `build()` makes `owner_holds` from the switches table and drops rows whose `until` has
  passed. `S._owner_holds_from_switches` makes the `owner_holds.mods` setting from the same rows with no `until`
  filter. The two give different answers only for an owner-layer switch with a past `until`. The restored store holds
  no such row, and no record shows a divergence, so this is polish.
- `build()` runs five queries over `switches` (17 rows). This is polish because the cost is fixed and small.
- Reader side: each `snapshot_*` call re-reads and re-parses the whole copy unless a `doc` is passed. A caller loop
  on SteveDesktop that reads several settings separately would read the copy more than once. Per-run call counts
  on SteveDesktop: COULD NOT LOOK (the readers run on SteveDesktop, which this Mac did not reach in this job).
- Unbounded growth: `snapshot_push.json` and the copy are overwritten whole on each push, not appended. None found.
- Stale requirement: the docstring says Archmagi pushes. No retirement of that route was found. None found.

## Tests

- `selftest_control_snapshot_rows.py`: 4 tests passed before the change. The new fifth test failed on the old code
  and passed on the new code, with all 5 passing.
- Passed after the change: `selftest_control_copy.py`, `selftest_control_settings.py` (46),
  `selftest_one_mod_rule.py`, `selftest_temporary_stop.py` (16), `selftest_gemini_worker_control_copy.py`.
- `selftest_control.py` gave the same 20 FAILED summary on the old and new source. This is pre-existing on macOS
  (no `systemctl`, store-lock races in its kill tests). The fix did not cause it.

## NOT READ

- The ssh send path was not run (`push` was never run; no host was contacted). The time of a live push and the SteveDesktop reader
  loops were not measured.
- No live control store was read. The measurements ran on a store rebuilt from the acts log in scratch.

# Whole waste read: machine_line.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 69.
Read all 474 lines (25,095 bytes) at origin/main `cb9f7e021a95662fa7604c74672fdafd5887ecf7` on 2026-12-16;
the source is unchanged at origin/main `222b012721ca26fe571ecab46f9d8a8cb80d2ba5`. Source SHA256:
`6a7eb324ba50e40b5c370a01ce75b93bb6e066cb6466e7a59c49b915c71f043f`.
Read by a detached waste worker on the Work Desktop (macOS).

## Before the read

The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` cleanCount 4, 2026-12-08,
before the rule date. The flag of 2026-12-08 in `infrastructure/state/code_review/flags/BENCH.jsonl` (non-finite
thresholds) remains debt. This read does not clear that flag or declare the component CLEAN. No `reads/` report
covered this file. The file's newest commit is `14e742ef51` (the disk-stall weight).

## Recurring callers

The queue's static chain is `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` (`hand_hold`,
`read_local`, `per_cpu_text`). The busier recurring callers found by import search:

- `list_dispatch.load_now` → `loadavg()`, once each tick of `rm-list-dispatch.timer` (`OnUnitActiveSec=60s`), and
  `REMOTE_CMD`/`parse` for each remote host.
- `maturation_dispatch` → `read_local`/`over_line` on its tick (`rm-maturation-dispatch.timer`).
- `ops_watch` → `read_local`, `REMOTE_CMD`, `parse`, `smooth`, `sustained_over`.
- `work_starters` names `machine_line.loadavg` as the load-line reader of 8 other starters (red dispatch, quiet scan,
  left-open, stop-resume, crystallize, follow-through, tip rescue).
- `treecheck_slots` (`over_line`, `alarm_line_of`) on each `./publish`, and `account_plan.launch_gate` → `loadavg()`
  on each launch.

## Findings and measurements

- **Windows read on the timer path, bounded by the cache, no finding.** A successful machine reading is cached for
  `CACHE_S` = 30 s in `machine_load.json`. With a fresh cache, 1,000 calls of `machine_loadavg` took 34.6 ms and made
  0 Windows reads. The PowerShell counter read (4.1 s and 4.4 s measured on 2026-12-10, per the file's own budget
  comment) runs at most once each 30 s while Windows answers, so a 60 s tick pays for it at most once.
- **Failed Windows read is not cached, listed, not fixed.** When the Windows read fails, `_note_stand_in` writes the
  cause but leaves `source`/`at` unchanged, so the next caller tries again. Measured here with the live code (the
  PowerShell path does not exist on this Mac): 20 calls made 20 spawn attempts and 20 cache writes. 100 calls took
  211.5 ms. On WSL, a PowerShell that hangs costs up to `WIN_READ_S` = 45 s for each caller until Windows answers. This
  is the documented design ("the next caller reads again"), and a cache of the failure would change what the launch
  gate reads during an outage. That change is not small, so it is listed and not made. How often Windows fails on
  Archmagi or SteveDesktop: COULD NOT LOOK (no WSL, no `/mnt/c` on this machine).
- **Repeated settings path, polish.** `lane_cfg` repeats the open, parse and object check of `_load_json_file` for the
  default path (lines 102–105 against 88–93). The duplicate is 4 lines and reads the file once for each call either
  way, so no repeated read is wasted. `alarm_line_of` and `sustained_over` each import `control` and call
  `lane_cfg()` when `cfg` is None, and `sustained_over` then passes that `cfg` on, so it reads once. No double read.
- **Dead code: none.** Each public name has a reader outside the file and its tests (import search over `src/`).
  `_win_line`, `_read_windows` and `_note_stand_in` are private helpers that this file calls. `_pressure_pct` is called
  by `parse` and the WSL probes.
- **Two deciders of one fact: none found.** The launch line has one decider (`line_of`), and `over_line` and
  `hand_hold` both use it. The alarm line has one decider (`alarm_line_of`). `max(load1, load5)` is written in
  `over_line`, `hand_hold` and `_loads`. It is the same rule written three times in one file, not two deciders that can
  disagree. Polish.
- **Growth with no bound: none.** `machine_load.json` is replaced whole on each write (`os.replace`), at most one
  record of fixed keys. The `.tmp` file names carry the pid and are replaced or left only when a write fails.
- **Requirement that is gone: none found.** The `"wsl"` source branch of `parse` serves hosts that print no Windows
  line. That still happens whenever Windows cannot be read, so the branch is live.

## Tests

Before (no change was made, so there is no after): `selftest_machine_load_whole.py` 35 ok / 0 fail;
`selftest_load_per_cpu.py` ALL 9 PASSED; `selftest_detached_load_hold.py` PASS 0 failures;
`Utils/selftest_ops_watch_machine_load.py` PASS 0 failures; `selftest_live_read_guard.py` 19 ok / 0 fail.
`Utils/selftest_treecheck_slots.py` 76 ok / 6 fail on the unchanged clone. The failures are slot-waiter timing cases
(`a-wider-waiter-takes-a-slot-no-earlier-waiter-can-take`, `a-waiter-reads-the-machine-count-at-each-report`, …). They
are pre-existing on this Mac, not caused by this file, and were not investigated in this read.

## NOT READ

- The live cadence of Windows read failures on WSL hosts, and the real cost of a hung PowerShell: COULD NOT LOOK on
  macOS.
- `doorbell.state_dir`, `probe_result`, `test_process.refuse_live_read` and `control_settings` were read only where
  this file calls them.
- No live tick was traced with `tick_reads.py` (it needs the live dispatcher directory of a WSL host).

Fixes: none.

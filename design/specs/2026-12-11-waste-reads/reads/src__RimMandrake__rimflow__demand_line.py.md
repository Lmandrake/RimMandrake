# Whole waste read: demand_line.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 39.
Read all 926 lines (40,367 bytes) at origin/main `8db6ce42e256d0950716f68268c51fbf8e72a617` on
2026-12-16 by detached waste worker w11 on the Work Desktop. Source SHA256 read:
`817c151bd21eb28dc70d01c4b160e10d6dc2cba747261320a0852b9b9550ed58`; after the repair:
`98f7a654824c224f6695c867830dced75aa9705c1f2ef26bfb1106ca531b7fe1`.

## Before the read

The file existed at origin/main. No `reads/` report covered it. The newest review evidence was the flag
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:62` (2026-12-08, the codex-exclusive art fix
`f899d54cbd`); no clean record of this source after 2026-12-11 exists. The flag remains debt; this
historical waste read neither clears it nor declares the component CLEAN. Newest source commit:
`132b7f7ffc` (2026-12-13).

## Recurring caller

`src/RimMandrake/Utils/systemd/account-plan.timer` (`OnCalendar=*:0/5`) runs `account_plan.py pass` →
`tick` → `DL.timed_pass(...)` (`account_plan.py:3394`) on each pass that is not dry: up to 288 passes a day.
`./acct status` calls `status_lines` + `read_demand`; `./acct demand` calls `read_demand` / `build_demand_line`;
`mod_live_count.py:152` reads `demand_line.json` through `read_demand` on the same timer pass.
Enabled timers on the Linux machines were not measured here (macOS: no systemd) — COULD NOT LOOK.

## Findings

- **The account readings merged twice in one timed pass, wasteful, fixed.** `timed_pass` called
  `_account_readings` to find stale meters, then `build_demand_line` called it again on the same plan, frame,
  snapshot and `now`. Each merge, for each Antigravity pool with no `burn_h` in frame or snapshot
  (`agy`, `agy claude+gpt`), calls `gemini_lane.history_burn`, which reads `agy_readings.jsonl` whole
  (`gemini_lane._history_lines(path)` with no tail). Counted with call-counting wrappers on a fixture pass:
  2 merges and 4 history reads before, 1 merge and 2 history reads after. `build_demand_line` now takes an
  optional `readings` argument; `timed_pass` passes its own merge; every other caller is unchanged (None merges
  as before). The reading is equal to the one a fresh merge gives (asserted). The saving is small: one merge
  measured 0.023 ms on the fixture, and one `history_burn` on this machine's 18-line, 2,878-byte history
  measured 0.80 ms; the history is trimmed at 8 days (`gemini_lane.HISTORY_KEEP_S`), so it is bounded.
  Test: `t_timed_pass_reads_the_meters_once` failed on the old code (3 merges, 6 history reads for a pass plus
  one direct build), passes on the new (2 and 4). Promise added to
  `design/specs/2026-12-07-one-decider/demand_line_boundary.md`.
- **Unused `import time`, dead, fixed.** `grep -n "\btime\b"` found the import and no use; removed.
- **`stale_meters` runs twice a pass, polish.** `timed_pass` and `build_demand_line` each compute it from the
  same readings (2 calls a pass, counted). It is a loop over about six accounts with no I/O; not worth a touch.

## Other categories and unknowns

- Two deciders: the four staleness and freshness limits restate values from `account_usage.STALE_AFTER`
  (45 min), `codex_lane.PROBE_SPACING_S` (3600) and `account_plan.NOTICE_FRESH_S` (1200) as literals. All
  three match today (checked by grep); no input gives a different answer, so no finding. A change to one source
  would not follow here: polish.
- Growth: `demand_line.json` is rewritten whole each pass (no append); `last_refresh` is keyed by account
  (bounded by the account count). No unbounded growth found.
- Dead code: every public function has a call site (grep over `src`); `week_not_started` has one caller.
- Stale requirement: none found.
- NOT READ / COULD NOT LOOK: the live refreshers (`account_usage.poll`, `agent_runner.codex_probe`,
  `gemini_lane.read_augur_pools`) were not run; `work_router.collect` cost on a timer pass was not measured
  (it is outside this file); enabled timers and the size of the Linux machines' `agy_readings.jsonl`.

## Tests before and after

Before (unchanged origin/main): `selftest_demand_line.py` 8 PASS, `selftest_accept_demand_line.py` 6 PASS,
`Utils/selftest_account_plan.py` 0 FAIL, `selftest_gemini_level_reading.py` PASS. After: 9 PASS, 6 PASS,
0 FAIL, PASS. `selftest_work_router.py` fails with rc=1 on the `**Routes** · COULD NOT LOOK for all sources · 1
recorded live or ended today` assertion both on unchanged origin/main and with the repair: pre-existing,
not caused by this change.

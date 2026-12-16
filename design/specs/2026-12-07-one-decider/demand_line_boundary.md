# BOUNDARY: the demand line for the account plan

Item `RIMMANDRAKE_SHOW_ACCOUNT_PLAN_THE_WAITING_WORK`. Design: `design.md` sections 6.5 and 9 beside this page, and
`tickets.md` section `RIMMANDRAKE_SHOW_ACCOUNT_PLAN_THE_WAITING_WORK`.

Code: `src/RimMandrake/rimflow/demand_line.py` (`build_demand_line`, `expiring_allowance`, `stale_meters`,
`refresh_stale_meters`, `timed_pass`, `read_demand`, `format_demand`, `status_lines`, `main`),
`src/RimMandrake/Utils/account_plan.py` (`demand` subcommand, `status_text`, `tick`, `PAGE`).
Read only: `src/RimMandrake/rimflow/work_router.py` (`collect`, `plan`).
Tests: `src/RimMandrake/rimflow/selftest_demand_line.py` (unit promises),
`src/RimMandrake/rimflow/selftest_accept_demand_line.py` (acceptance scenarios).

## ACCEPTS

- **A router snapshot** (`work_router.collect()` output or a fake snapshot dict in tests): `accounts`, `offers`,
  `waits`, `whole_jobs`, `machines`, `lanes`, `route_marks`, `errors`.
- **An account plan and frame** (`account_plan.plan_in_force()` and `account_plan.gather()` or test fakes): account
  kinds, active steps, leave lines, reset-day rules, burn rates and meter readings.
- **Commands**: `./acct demand [--json]` (reads and prints the demand line written by the timed pass), `./acct status`
  (prints two summary lines from the demand line: waiting work per account and expiring allowance per account),
  `python3 src/RimMandrake/rimflow/demand_line.py pass [--dry-run] [--json]` (runs one timed pass).
- **Switch**: None. The demand line is advisory only and changes no account plan revision, leave line or switch.

## DOES NOT SURVIVE (not promised)

- **Automatic plan edits or account switches from demand.** Demand informs the Conductor and the user; it never calls
  `account_plan.commit`, `control.txn`, or `claude-account`.
- **Live Codex or Claude meter calls inside `./acct status` or `./acct demand`.** Both read the persisted
  `demand_line.json` (or pure in-memory plan and frame data) without invoking slow sources or subprocesses. Only a
  timed pass (`demand_line.py pass` or `account_plan.py pass`) asks for stale meter refreshes.
- **A broken refresher curing a down provider.** A failed refresh records `ok: false` and its cause, and respects
  `REFRESH_SPACING_S` so a failing probe does not spam every 5-minute pass.

## PROMISES

- **demand_line_lists_each_wait_with_its_end_event.** Every waiting job in the router snapshot (unplaced plan rows,
  recorded lane waits, and queued whole jobs) appears in the demand line with its job id, `reason`, `age_s`,
  `end_event`, and `exclusive_account` (set only when one single account can take the job). Per-account
  `waiting_exclusive` counts only waiting jobs exclusive to that account. A provider mark without the user's words that
  the router places on another provider (`work_router.stale_order`) is not waiting and is not counted.
- **expiring_allowance_is_computed_from_rate_and_reset.** For each account with a measured remaining percentage, a
  measured future reset time, and a measured burn rate, `expiring_unused_pts` equals
  `max(0.0, max(0.0, left - line_at_reset) - rate_pct_h * hours_to_reset)` rounded to one decimal place (never
  negative; never counting allowance below the account's leave line at reset).
- **demand_never_changes_the_plan.** Building the demand line, running a timed pass, printing `./acct demand`, and
  printing `./acct status` never modify `control.db`, the account plan revision, `history.jsonl`, or the decision
  returned by `account_plan.decide`, even under heavy waiting demand on one account.
- **stale_meter_is_refreshed_without_ready_work.** During a timed pass, any account whose meter reading is stale
  (flagged stale, `ESTIMATE`/`STALE`/`RESET PASSED`, or older than its staleness threshold) asks for a fresh meter
  reading even when zero jobs are ready or waiting. A fresh `MEASURED` reading asks for no refresh.
- **missing_meter_is_could_not_look.** When an account's meter is missing, unreadable, unmeasured, or lacks a reset
  time or burn rate, its expiring allowance reads `COULD NOT LOOK` (`expiring_unused_pts` is `None`), never `0`.
  Readable accounts in the same pass still compute and print their real figures.
- **timed_pass_reads_the_meters_once.** One timed pass merges the account readings once and builds the demand
  line from that merge, so each Antigravity pool's history (`gemini_lane.history_burn`, a whole read of
  `agy_readings.jsonl`) is read once a pass. The reading equals the one a fresh merge of the same inputs gives.

## LIMITS

- **CLAUDE_METER_STALE_MIN = 45.0** (45 minutes; matches `account_usage.STALE_AFTER = 45 * 60`, three missed 15-minute
  polls). Danger of a shorter threshold: spurious polls between normal 15-minute timer beats. Danger of a longer
  threshold: stale Claude readings go unnoticed until an account nears its line.
- **METER_STALE_MIN = 120.0** (120 minutes for meter accounts such as `codex` and `agy`). Danger of a shorter
  threshold: frequent unnecessary `codex_probe` calls while idle. Danger of a longer threshold: `probe-empty`
  blindness (2026-12-01: Codex sat unprobed for 7.5 hours with no ready ticket; a 3-hour-old reading must trigger a
  refresh).
- **REFRESH_SPACING_S = 3600** (1 hour between refresh attempts on the same account; matches
  `codex_lane.PROBE_SPACING_S`). Danger: a broken meter probe that cures nothing would otherwise fire on every
  5-minute `account-plan.timer` pass.
- **DEMAND_FRESH_S = 1200** (20 minutes; matches `account_plan.NOTICE_FRESH_S`, four missed 5-minute passes). Older
  `demand_line.json` files are still printed with their age and flagged stale; nothing is refused.

## Offline simulation: yes

`selftest_accept_demand_line.py` and `selftest_demand_line.py` run the real `demand_line.py`, `account_plan.py`, and
`work_router.plan` code against a fake clock, temporary `control.db` (`RM_CONTROL_DB`), temporary `RM_ACCOUNT_PLAN_DIR`,
fake router snapshots, and fake meter refreshers. No live state is read or written and no real subprocess or LLM call
runs.

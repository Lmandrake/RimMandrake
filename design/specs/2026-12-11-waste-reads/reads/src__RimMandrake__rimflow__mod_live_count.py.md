# Whole waste read: mod_live_count.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 30.
Read all 1,097 lines (47,281 bytes) at origin/main `8db6ce42e256d0950716f68268c51fbf8e72a617` on
2026-12-16 between 07:00 and 07:07 PST, by a detached waste worker on the Work Desktop (macOS).
Source SHA256 as read: `1adb35472a359303f2ad832783692516588e8a08a25c120c5404c5aec7372787`
(unchanged at origin/main `2f311833413b57ae7d25bf8bb95345f74599038f`); after the repair below:
`c2e1a63fb2fa4c29daea677f9cee667c8b55e0dc30b36740cf411816d34e8b48` (1,092 lines).

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:4028`, 2026-12-10.
The later flag at `infrastructure/state/code_review/flags/BENCH.jsonl:664` (2026-12-11, the 15-second reset
rounding) remains debt; this historical waste read neither clears the flag nor declares the component CLEAN.
No `reads/` report or clean record dated after 2026-12-11 covered the file. The source's newest commit was
`d10fe0a3b6646314a5c9bd4336610e272150e9f9`.

## Recurring callers

- `account-plan.timer` (`OnCalendar=*:0/5`) runs `account_plan.tick`, which calls `MLC.timed_pass` once per pass
  after `publish_state` (`src/RimMandrake/Utils/account_plan.py:3397-3405`). The queue's static chain via
  `rm-clone-return.timer` → `detached_helper.py` → `account_plan.py` is the same import.
- `maturation_dispatch.resolve_effective_max_live` (each dispatcher tick) calls `read_live_count` and
  `effective_max_live` (`src/RimMandrake/rimflow/maturation_dispatch.py:324-347`).
- `./acct status` and `./acct live-count` (by hand) call `status_line`, `read_live_count`, `format_live_count`.

## Findings

- **Dead parameters, dead, fixed.** Three arguments had no caller in the repo, no command and no document:
  `_read_maturation_reading(mat_dir=...)`, `demand_summary(reading_stale_s=...)` and
  `effective_max_live(fresh_s=...)`. Search: `grep -rnE "mat_dir=|reading_stale_s=|_read_maturation_reading\(.+\)" src`
  and `grep -rnE "effective_max_live\(" src | grep fresh_s` returned nothing outside the definitions; the boundary
  page `design/specs/2026-12-07-one-decider/mod_live_count_boundary.md` names none of them. Each was deleted and its
  module constant (`READING_STALE_S`, `LIVE_COUNT_FRESH_S`) read in place; the `mat_dir` branch (4 lines) went with it.
  Output is unchanged: the parameters' defaults were those constants. Removing dead code marks the file clean, it does
  not flag it (`code_review.md` §Waste and rot).
- **Control-store reads in one timed pass, measured, polish.** `timed_pass` → `compute_live_count` opens the control
  store five times through `_read_store_setting` (three `ticket_lane.*` lines, `mod_pipeline.auto_max_live_ceiling`,
  `mod_pipeline.max_live`). Measured on a store restored from `acts.jsonl` (rev 1204): 5 `control_settings.setting`
  calls, 8.4 ms for all five, once per 5-minute pass. One snapshot read would answer all five, but the saving is
  under 10 ms per pass; not a Problem.
- **Repeated frame parsing, measured, polish.** One `compute_live_count` on the selftest frame calls
  `AP.readings_of` 4 times and `AP.frame_env` 2 times (counted by wrapping both). `readings_of` costs 0.003 ms on that
  frame and the whole computation 0.09 ms; not a Problem.
- **ssh per remote host, listed for scale.** `gather_machine_loads` starts one ssh per remote host in
  `list_dispatch.json` (shipped: one, SteveDesktop) on each timed pass. One call per host is the minimum; not waste.
  Its elapsed time on the real host is COULD NOT LOOK: this worker did not run a live ssh to SteveDesktop.

No unbounded growth: `mod_live_count.json` is rewritten whole (`AP.write_atomic`), never appended. No duplicate
decider: the auto-switch read `_read_auto_enabled_opt` and `maturation_dispatch.read_auto_max_live` both read the same
setting through `control_settings.setting` and give the same answer on every input (empty on `SettingMissing`,
could-not-look otherwise); it is a second copy of a three-line reader, polish. No stale requirement found: the non-Claude
unit prefixes and the `agy claude+gpt` account name still have live producers (`demand_line.py:172,274`).

## Tests before and after

Before (unchanged source) and after the repair, all green:
`python3 src/RimMandrake/rimflow/selftest_mod_live_count.py` (12 unit tests),
`python3 src/RimMandrake/rimflow/selftest_accept_mod_live_count.py` (7 scenarios),
`python3 src/RimMandrake/rimflow/selftest_load_per_cpu.py` (9),
`selftest_mod_blind_provider.py`, `selftest_mod_in_game_provider.py`,
`python3 src/RimMandrake/Utils/selftest_deadman_check.py` (0 failures).
A dead-code removal owes no new failing test; the existing tests stay green and the search shows no reference left.

## NOT READ

The live ssh elapsed time of `list_dispatch.host_load` on SteveDesktop, and a real `account-plan.timer` pass on
Archmagi (no systemd or `/proc` on this Mac): COULD NOT LOOK. The callers `account_plan.py`, `maturation_dispatch.py`
and `list_dispatch.py` were read only at their call sites. Model or account behaviour was not exercised.

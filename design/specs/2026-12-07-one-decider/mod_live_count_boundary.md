# BOUNDARY: the account manager sets the Maturation Pipeline's live-run count

Item `RIMMANDRAKE_SET_LIVE_RUN_COUNT_FROM_SUPPLY_AND_DEMAND`. Design: `design.md` sections 6.5 and 9 beside this
page, and `demand_line_boundary.md`.

Code: `src/RimMandrake/rimflow/mod_live_count.py` (`supply_capacity`, `load_capacity`, `demand_summary`,
`compute_live_count`, `read_live_count`, `timed_pass`, `effective_max_live`, `status_line`, `format_live_count`,
`main`), `src/RimMandrake/Utils/account_plan.py` (`tick`, `status_text`, `live-count` subcommand),
`src/RimMandrake/rimflow/maturation_dispatch.py` (`read_auto_max_live`, `resolve_effective_max_live`, `tick`),
`src/RimMandrake/rimflow/control_settings.py` (`mod-auto-max-live` migration step: `mod_pipeline.auto_max_live`,
`mod_pipeline.auto_max_live_ceiling`).
Read only: `src/RimMandrake/rimflow/maturation_hands.py` (`observe`), `src/RimMandrake/rimflow/demand_line.py`
(`read_demand`), `src/RimMandrake/rimflow/machine_line.py` (`line_of`, `alarm_line_of`).
Tests: `src/RimMandrake/rimflow/selftest_mod_live_count.py` (unit promises),
`src/RimMandrake/rimflow/selftest_accept_mod_live_count.py` (acceptance scenarios).

## ACCEPTS

- **Account supply** (`account_plan.plan_in_force()`, `account_plan.gather()`, `account_plan.decide()`,
  `account_plan.burn_mode()`): the live Claude account's remaining percentage, leave line in force, warning zone,
  5-hour short-window closure, Burn Mode state and target burn rate, other ready Claude accounts (`can_now`), and
  time until the next Claude account reset/refill.
- **Machine load** (`frame["load"]`, `frame["ncpu"]`, `ticket_lane.machine_load_per_core`,
  `ticket_lane.alarm_load_per_core`, `ticket_lane.load_per_run`, and current live Claude mod runs): headroom under
  the machine launch line (`machine_load_per_core * ncpu`) divided by `load_per_run`, plus the live Claude mod runs
  already reflected in the measured load.
- **Waiting work** (`maturation_dispatch`'s `reading.json` and `demand_line.json`): live Claude runs on advancing
  mods (`maturation_live`, excluding Codex/Gemini units), advancing mods waiting for a Claude slot
  (`maturation_waiting`: `slots_full` or runnable owed work), and waiting non-mod Claude jobs in `demand_line.json`
  (`other_claude_waiting`).
- **Control-store switch and ceiling**: `mod_pipeline.auto_max_live` (boolean, shipped `true`; off with
  `./pipe set mod_pipeline.auto_max_live false --why "<reason>"`), `mod_pipeline.auto_max_live_ceiling` (int in
  `1..12`, shipped `4`), and static fallback `mod_pipeline.max_live`.
- **Commands**: `./acct live-count [--json]` (reads and prints `mod_live_count.json`), `./acct status` (prints one
  `MOD LIVE COUNT:` summary line without calling slow sources), and
  `python3 src/RimMandrake/rimflow/mod_live_count.py pass [--dry-run] [--json]` (runs one computation pass).

## DOES NOT SURVIVE (not promised)

- **Mutating `control.db` or the account plan from the timed pass.** The account manager writes `mod_live_count.json`
  atomically beside `burn_mode.json` and `demand_line.json`; it never writes `mod_pipeline.max_live` in `control.db`,
  never commits an account plan revision, and never triggers a `settings_edit` hand act in `maturation_hands.py`.
- **Killing live runs when `max_live` drops.** Lowering `max_live` only gates new launches (`slots_full`); live runs
  finish naturally (account-end stops stay the actuator's responsibility).
- **Overriding an explicit zero `mod_pipeline.max_live` in `control.db`.** If an operator sets
  `mod_pipeline.max_live = 0`, effective `max_live` stays `0` even while `mod_pipeline.auto_max_live` is `true`.
- **Raising on an unmeasured input.** An unreadable or stale account meter returns `COULD NOT LOOK` (`max_live: None`)
  unless machine load already requires `0`; unreadable load or stale maturation demand never raises above static
  `mod_pipeline.max_live`.
- **Live slow probes inside `./acct status` or `./acct live-count`.** Both read persisted `mod_live_count.json` (or
  pure in-memory frame data) and never invoke slow probes or subprocesses.

## PROMISES

- **supply_cap_follows_account_runway_and_gate.** When the account decision is `soft`, `stop`, `stopped`, or `switch`,
  or the 5-hour short window is exhausted, or usable points above the leave line are `<= 0`, `supply_capacity` returns
  `cap = 0`. In the warning zone it returns `cap = 1`. On an open measured account it computes sustainable concurrent
  slots from usable Claude pool points, time to next Claude refill (or Burn Mode `target_burn_pct_h` when Burn Mode is
  `on`), `DEFAULT_RUN_BURN_PCT_H`, and `MIN_PTS_PER_SLOT`, clamped to `[1, ceiling]`. On an unmeasured live meter it
  returns `status = "COULD NOT LOOK"` and `cap = None`.
- **load_cap_bounds_slots_by_machine_headroom.** When machine load is at or above the launch line
  (`machine_load_per_core * ncpu`) or alarm line, `load_capacity` returns `cap = 0`. Below the launch line it returns
  `min(ceiling, live_mod_runs + floor((launch_line - load) / load_per_run))`. When load, core count, or launch line is
  unreadable it returns `status = "COULD NOT LOOK"` and `cap = None`, and `compute_live_count` never raises above
  `fallback_max_live`.
- **demand_counts_live_plus_waiting_claude_mod_work.** `demand_summary` counts live Claude runs on advancing mods
  (excluding Codex and Gemini units) plus advancing mods waiting for a Claude slot (`slots_full` or runnable owed
  work). The summary yields `demand_slots = max(1, maturation_live + maturation_waiting)`, keeping one ready slot available when
  supply and load allow. When `reading.json` is absent or stale past `READING_STALE_S`, `demand_summary` returns
  `status = "COULD NOT LOOK"` and `compute_live_count` never raises above `fallback_max_live`.
- **auto_max_live_never_mutates_plan_or_triggers_hand_act.** Running `mod_live_count.timed_pass` and applying dynamic
  effective `max_live` across multiple values in `maturation_dispatch.tick` never modifies `control.db`, never changes
  the account plan revision, and leaves `shipped["max_live"]` untouched so `maturation_hands.observe` records zero
  `settings_edit` hand acts for automatic adjustments while still detecting genuine hand edits to `control.db`.
- **switch_off_or_stale_reading_falls_back_to_static.** With `mod_pipeline.auto_max_live = false`, or when
  `mod_live_count.json` is missing, malformed, older than `LIVE_COUNT_FRESH_S`, stamped more than `FUTURE_SKEW_S`
  ahead, or holds `max_live = None` (`COULD NOT LOOK`), `effective_max_live` falls back to static
  `mod_pipeline.max_live`. An explicit static `mod_pipeline.max_live = 0` always yields `0`.
- **status_and_live_count_read_no_slow_source.** `./acct status` prints one `MOD LIVE COUNT:` line from persisted
  state and `./acct live-count [--json]` prints the breakdown without calling slow sources or changing the plan.

## LIMITS

- **DEFAULT_RUN_BURN_PCT_H = 0.5** (weekly percentage points per hour per concurrent Claude mod run). Danger of a lower
  value: over-estimating slot supply and burning into the leave line too fast; danger of a higher value: throttling
  available allowance while mods wait. Evidence: measured 2026-12-06/07 (`control.db` act rev 751: steven 70% to 69%
  over 2 h 15 min with one Opus run live, about 0.5 points per hour per run).
- **MIN_PTS_PER_SLOT = 2.0** (minimum usable weekly percentage points above the leave line per concurrent slot).
  Danger of a lower value: opening 3 to 4 parallel runs when only 1 to 2 percentage points remain before a switch or
  drain, wasting prompt cache. Evidence: matches `account_plan.numbers.entry_margin_pct = 2%` (card 2026-10-28).
- **LIVE_COUNT_FRESH_S = 1200** (20 minutes; four missed 5-minute `account-plan.timer` passes). Danger of a longer
  window: a stopped account-plan timer leaves an obsolete high or zero live-run count binding indefinitely. Evidence:
  matches `account_plan.NOTICE_FRESH_S` and `demand_line.DEMAND_FRESH_S`.
- **FUTURE_SKEW_S = 300** (5 minutes). Danger: a corrupt future-stamped file treated as forever fresh. Evidence:
  matches `account_plan.py` notice freshness forward-skew check.
- **READING_STALE_S = 600** (10 minutes; ten missed 1-minute `rm-maturation-dispatch.timer` ticks). Danger: reading
  stopped maturation demand as current and raising slots on stale state. Evidence: matches
  `quiet_scan.reading_max_age_s = 600`.
- **mod_pipeline.auto_max_live_ceiling = 4** (control store, bounds `1..12`). Danger: unbounded auto-sizing opening
  too many concurrent Claude mod runs on 14 cores. Evidence: historical ceiling of 4 across 2026-11-15 to 2026-12-07;
  10 runs at load 50 on 14 cores caused false timing reds on 2026-11-23 (`control_settings.py` declaration for
  `mod_pipeline.max_live`).

## Offline simulation: yes

`selftest_mod_live_count.py` and `selftest_accept_mod_live_count.py` run the real `mod_live_count.py`,
`account_plan.py`, `maturation_dispatch.py`, `maturation_hands.py`, and `control_settings.py` code against a fake
clock, temporary `control.db` (`RM_CONTROL_DB`), temporary `RM_ACCOUNT_PLAN_DIR`, temporary
`RM_MATURATION_DISPATCH_DIR`, and fake frames/facts/readings. No live state is read or written and no real subprocess,
game, or LLM call runs.

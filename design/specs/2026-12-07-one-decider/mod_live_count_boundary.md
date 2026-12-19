# BOUNDARY: the account manager sets the Maturation Pipeline's live-run count

Item `RIMMANDRAKE_SET_LIVE_RUN_COUNT_FROM_SUPPLY_AND_DEMAND`. Design: `design.md` sections 6.5 and 9 beside this
page, and `demand_line_boundary.md`.

Code: `src/RimMandrake/rimflow/mod_live_count.py` (`supply_capacity`, `pool_points`, `load_capacity`,
`fleet_load_capacity`, `gather_machine_loads`, `demand_summary`, `compute_live_count`, `read_live_count`, `timed_pass`,
`effective_max_live`, `status_line`, `format_live_count`, `main`), `src/RimMandrake/Utils/account_plan.py` (`tick`,
`status_text`, `live-count` subcommand), `src/RimMandrake/rimflow/maturation_dispatch.py` (`read_auto_max_live`,
`resolve_effective_max_live`, `tick`), `src/RimMandrake/rimflow/control_settings.py` (`mod-auto-max-live` migration
step: `mod_pipeline.auto_max_live`, `mod_pipeline.auto_max_live_ceiling`).
Read only: `src/RimMandrake/rimflow/maturation_hands.py` (`observe`), `src/RimMandrake/rimflow/demand_line.py`
(`read_demand`), `src/RimMandrake/rimflow/machine_line.py` (`per_cpu`, `per_cpu_text`, `lane_cfg`),
`src/RimMandrake/rimflow/list_dispatch.py` (`host_load`).
Tests: `src/RimMandrake/rimflow/selftest_mod_live_count.py` (unit promises),
`src/RimMandrake/rimflow/selftest_load_per_cpu.py` (multi-machine load room and load-per-CPU formatting, also run from
`selftest_mod_live_count.py`), `src/RimMandrake/rimflow/selftest_accept_mod_live_count.py` (acceptance scenarios).

## ACCEPTS

- **Account supply** (`account_plan.plan_in_force()`, `account_plan.gather()`, `account_plan.decide()`,
  `account_plan.burn_mode()`, `account_plan.rule_of()`): the live Claude account's remaining percentage, leave line in
  force, warning zone, 5-hour short-window closure, Burn Mode state and target burn rate; and, for every Claude account
  of the plan, its level (measured, or an estimate read as a ceiling), the leave line that the plan's own rule gives
  at the moment before its reset, and its reset time.
- **Machine load** (`frame["machine_loads"]` or local `frame["load"]` and `frame["ncpu"]`,
  `ticket_lane.machine_load_per_core`, `ticket_lane.alarm_load_per_core`, `ticket_lane.load_per_run`, and live Claude
  mod runs): per-machine headroom under each host's launch line (`machine_load_per_core * ncpu`) divided by
  `load_per_run`, summed across readable Claude-capable hosts (`Archmagi` plus `list_dispatch.json` hosts read by
  `gather_machine_loads`), plus live Claude mod runs already reflected in load.
- **Waiting work** (`maturation_dispatch`'s `reading.json` and `demand_line.json`): live Claude runs on advancing
  mods (`maturation_live`, excluding Codex/Gemini units), advancing mods waiting for a Claude slot
  (`maturation_waiting`: `slots_full` or runnable owed work `build`, `certificate`, `hand step`, `ready to advance`,
  `cycle`, `resume`, `run`, or `fix`, excluding `live` rows, zero-token or non-Claude `launch` rows with
  `cap_tokens == 0`, non-Claude routes via `steward_provider` for steward owed work `hand step`, `ready to advance`,
  or `fix`, or via `build_provider`, `blind_provider`, or `in_game_provider` for stage work when
  `decision != "slots_full"`, and non-waiting classes such as `waiting` mods outside `mod_pipeline.mods_at_once`), and
  waiting non-mod Claude jobs in `demand_line.json` (`other_claude_waiting`).
- **Control-store switch and ceiling**: `mod_pipeline.auto_max_live` (boolean, shipped `true`; off with
  `./pipe set mod_pipeline.auto_max_live false --why "<reason>"`), `mod_pipeline.auto_max_live_ceiling` (int in
  `1..12`, shipped `4`), and static fallback `mod_pipeline.max_live`.
- **Commands**: `./acct live-count [--json]` (reads and prints `mod_live_count.json`), `./acct status` (prints one
  `MOD LIVE COUNT:` summary line without calling slow sources),
  `python3 src/RimMandrake/rimflow/mod_live_count.py pass [--dry-run] [--json]` (runs one computation pass), and
  `python3 src/RimMandrake/rimflow/mod_live_count.py show [--json]` (prints persisted `mod_live_count.json`).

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
- **Live slow probes inside `./acct status` or `./acct live-count`.** `./acct live-count`, `mod_live_count.read_live_count`,
  and `mod_live_count.status_line` read persisted `mod_live_count.json`, `control.db`, and in-memory frame data with no
  slow probes or subprocesses. `./acct status` calls `account_plan.gather(now, slow=False)` (which reads local switcher
  and systemd state when `RM_ACCOUNT_PLAN_FRAME` is unset) and never invokes `slow=True` meter probes or remote SSH
  `gather_machine_loads`.

## PROMISES

- **supply_cap_follows_account_runway_and_gate.** When the account decision is in `account_plan.REFUSES` (`soft`,
  `stop`, `stopped`, `switch`, or `hold`), or the 5-hour short window is exhausted, or usable points above the leave
  line are `<= 0`, `supply_capacity` returns `cap = 0`. In the warning zone it returns `cap = 1`. On an open measured
  account it takes the pool rate (see `supply_counts_the_whole_claude_pool`), or the larger of that rate and
  `target_burn_pct_h` when Burn Mode is `on`. `supply_capacity` divides that rate by `DEFAULT_RUN_BURN_PCT_H`, bounds
  by `MIN_PTS_PER_SLOT`, and clamps to `[1, ceiling]`. On an unmeasured live meter it returns
  `status = "COULD NOT LOOK"` and `cap = None`. These gates and the warning zone stay as they were; only the pool below
  them changed.
- **supply_counts_the_whole_claude_pool.** The pool holds every Claude account that a step of the account plan uses
  before its reset. Each account counts at the points above its leave line at its reset (`account_plan.week_ahead`):
  level minus the line from `rule_of` right before reset (a line schedule ends at its last value), else the standing
  line. A measured account counts at its measured level. An estimate or stale reading acts as a ceiling because usage
  only rises inside a week. When `age_min` is at most `ESTIMATE_FRESH_MIN`, the estimate counts in full (100% of its
  points above its line). When `age_min` is over `ESTIMATE_FRESH_MIN` and at most `ESTIMATE_MAX_AGE_H`, the estimate
  counts `ESTIMATE_COUNT_PCT` of its points. When `age_min` is missing or over `ESTIMATE_MAX_AGE_H`, or no reset time
  exists, or reset passed with no new reading, the account counts nothing. An account that no step uses, or that has no
  reset time, counts nothing and is named with its reason. The rate is the largest, over the accounts in the order of
  their resets, of the cumulative points divided by the hours to that reset (the points of an account are due at its
  reset; the allocator's own pool pacing, `account_plan.pool_pace`, has the same shape). `can_now` no longer decides
  what counts: the account plan decides what it will use. The reported `why` names every account in the pool with its
  points and basis, and every account left out with its reason.
- **codex_gemini_agy_are_not_in_the_count.** Only Claude accounts (`kind` `claude`) enter the pool; Codex, Gemini and
  agy are not Claude runs and are never counted.
- **load_cap_bounds_slots_by_machine_headroom.** When machine load is at or above the launch line
  (`machine_load_per_core * ncpu`) or alarm line, `load_capacity` returns `cap = 0`. Below the launch line it returns
  `min(ceiling, live_mod_runs + floor((launch_line - load) / load_per_run))`. When load, core count, or launch line is
  unreadable it returns `status = "COULD NOT LOOK"` and `cap = None`, and `compute_live_count` never raises above
  `fallback_max_live`.
- **load_room_counts_each_machine_separately.** `fleet_load_capacity` runs `load_capacity` on each machine that can take a
  Claude run (`frame["machine_loads"]`: Archmagi from the frame, the hosts of `list_dispatch.json` read over ssh by
  `gather_machine_loads` in the timed pass; a frame with no `machine_loads` counts the local machine alone). A machine
  under its own launch line gives `floor((launch_line - load) / load_per_run)` more runs; a machine at or over its line
  gives none; a machine whose load cannot be read gives none and is named COULD NOT LOOK in the line. `cap =
  min(ceiling, live_mod_runs + the sum of the rooms)`; every readable machine over its line, with none having room, is
  `cap = 0`; no readable machine is COULD NOT LOOK. Test: `selftest_mod_live_count.py` (runs the tests of `selftest_load_per_cpu.py`).
- **load_lines_state_load_per_cpu_first.** Every line a person reads about machine load states load divided by the CPU
  count (two decimals, 1.00 = every CPU busy) first, then the raw load and the CPU count in brackets
  (`machine_line.per_cpu_text`). Stored fields keep their meaning; `load_per_cpu` is stored beside `load` and `ncpu`.
  Test: `selftest_mod_live_count.py` (runs the tests of `selftest_load_per_cpu.py`).
- **demand_counts_live_plus_waiting_claude_mod_work.** `demand_summary` counts live Claude runs on advancing mods
  (excluding Codex and Gemini units) plus advancing mods waiting for a Claude slot (`slots_full` or runnable owed
  work: `build`, `certificate`, `hand step`, `ready to advance`, `cycle`, `resume`, `run`, or `fix`). For `launched`
  or `would_launch` rows carrying a numeric `launch["cap_tokens"]`, positive `cap_tokens` counts as a Claude slot and
  `cap_tokens == 0` (zero-token acts, deploy units, certificate reruns, and non-Claude whole jobs) does not. Non-Claude
  routes (`steward_provider` in `gemini` or `codex` for `hand step`, `ready to advance`, or `fix`; `build_provider`,
  `blind_provider`, or `in_game_provider` in `gemini` or `codex` for stage work when `decision != "slots_full"`), and
  non-waiting rows (including `decision = "live"` rows and `waiting` mods outside `mod_pipeline.mods_at_once` with
  `klass = "planned"`) do not count in `maturation_waiting`. The summary yields
  `demand_slots = max(1, maturation_live + maturation_waiting)`, keeping one ready slot available when supply and load
  allow. When `reading.json` is absent, lacks a numeric timestamp, is older than `READING_STALE_S`, or is future-skewed
  past `FUTURE_SKEW_S`, `demand_summary` returns `status = "COULD NOT LOOK"` and `compute_live_count` never raises above
  `fallback_max_live`.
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
- **ESTIMATE_COUNT_PCT = 50** (percent of an estimated account's points above its line that the pool counts).
  Danger: the plan burns into a leave line on a wrong estimate. A higher share counts points that may be gone (the
  account used by another machine since the reading); a lower share leaves the points to expire (the forecast's `points
  erased` stays high). Evidence: lukas was MEASURED at 0% used every 15 minutes from 20:45 to 22:30 on 2026-12-09 after its
  reset, then carried as an ESTIMATE when its vault token expired (`series.jsonl`); the same account ended the week
  before at 99% used, so something else spends on it. The share is a decision, not a measurement. It is safe to be wrong
  because the count is read again every pass (`account-plan.timer`, 5 minutes): a measured reading replaces the estimate
  at once, and the account gates (stop, switch, warning zone) read the real meter of the live account, never this count.
- **ESTIMATE_FRESH_MIN = 75** (minutes; an estimate this young counts in full, not at `ESTIMATE_COUNT_PCT`).
  Danger: points that another machine spent since the reading are counted; in 75 minutes that is a few points of an
  account's week, and the count is read again every pass. Evidence for the rule: `account_usage.py` warms a dormant
  account's token at most once an hour and polls every 15 minutes, so each dormant account reads ESTIMATE for up to
  45 minutes of an hour with nothing wrong. At the half count the run cap fell 3 to 2 on 2026-12-11 at 11:00 PM PST
  (steven an estimate) and at 11:40 PM PST (lukas an estimate). Three mods read `slots_full` while ArchBig stood free.
- **ESTIMATE_MAX_AGE_H = 12** (hours; an estimate older than this counts nothing). Danger: a figure that has not been
  read for days counted as supply. Evidence: a vault token lives 8 hours (`expiresAt` of lukas, 2026-12-09) and the warm
  of an account that is dormant runs at most once an hour, so a figure older than one full token life plus a missed warm
  is a failure of the reader, not a quiet account.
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

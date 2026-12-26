# BOUNDARY: useful reserve work before an allowance reset

Code: `src/RimMandrake/rimflow/reserve_work.py`, `src/RimMandrake/rimflow/work_router.py` (reserve routes),
`src/RimMandrake/rimflow/list_dispatch.py` (applied tick),
`src/RimMandrake/rimflow/list_home.py` (offer gate),
`src/RimMandrake/rimflow/dispatcher.py` (incident standing reader),
`src/RimMandrake/rimflow/control_settings.py`
(the list's typed store row), `src/RimMandrake/rimflow/alarm_routes.json` (Operations receiver).
Tests: `src/RimMandrake/rimflow/selftest_reserve_work.py`.

## ACCEPTS

`router.reserve_work` in the control store: enabled, max_queued, stalled_s, and
entries with stable keys, tasks, source globs and provider restrictions. The seed
is `src/RimMandrake/rimflow/reserve_work_seed.json`; runtime reads only the store.
The Conductor maintains source selections with `./pipe set router.reserve_work`.
Burn Mode is the account plan's reading, for each account, that allowance would expire
unused at its coming reset (`burn_mode.json`, state `on`). The account
plan owns Burn Mode, leave lines, meter freshness and reset windows.
An applied Workshop tick instantiates ordinary ledger jobs before reading offers.
Dry ticks, status and router previews do not instantiate jobs or signal incidents.

## DOES NOT SURVIVE

Reserve work has no permission to cross an account line, bypass a stop, take a
game, or request a user review pile. A reserve job starts only on the account
whose allowance expires. Empty source selections are dormant generators, printed as such. Trials, art, calibration and transcript
work start only after the Conductor supplies concrete suitable inputs. `reserve_work.py`
adds no trial runner, art workflow or second account policy.

## PROMISES

- **standing_list_generates_small_deduplicated_jobs.** Each selected source revision
  and entry has one stable job ID across passes and reset windows. The queue and
  each entry obey the store's bounds. Each job names its source and a small task,
  can be stopped midway, and uses the normal ledger, ticket home (`rimflow home`), offer, claim and result
  contract. A crash between recording an intent and filing retries the same ID.
  A job that no run claimed by the end of its reset window is dropped, and its
  source revision is not filed again.
- **burn_mode_starts_only_on_its_pool_after_ready_work.** Only an account
  whose fresh Burn Mode reading is `on`, with usable capacity, generates jobs. Normal ready work on that account
  goes first; a ticket that the last Workshop tick (`list_dispatch.py`) refuses (`LANE_REFUSES`) is not ready work.
  Refused rows include held or waiting rows (also waiting for the live bundle of its home, a larger bundle, a free live
  game, or a bridge pool or provider). Refused rows also include rows blocked by a missing spend cap, a climb conflict,
  or a bundle handoff park, and rows that wait for `rimflow shape <ID> --enter` or `list_dispatch.py clear`.
  A ticket that waits only for room stays ready work. Existing reserve offers
  park when Burn Mode ends, `router.reserve_work` has `enabled` false, `router.binds`
  is off, or normal work can use the same account. Routing checks the account again
  at each start that asks the router (`step3_every_start_asks_the_router.md`) and
  for each bundled member.
  The Workshop lane starts a Claude reserve job only on the machine that the work router's
  plan (`work_router.py plan`) named, else the job waits
  (`selftest_router_binds.t_a_reserve_job_starts_only_on_the_machine_of_its_expiring_account`).
- **stalled_reserve_work_rings_operations.** When `stalled_s` passes with no new job
  filed and no recorded job progress, the pass signals Operations. The signal needs an
  eligible source and an account whose measured allowance would expire unused. The signal names the
  account, reset and actual blocker. A Temporary Stop that holds Codex for this kind of job
  (`work_router.codex_stop_for`) is no stall: the pass files no Codex job, signals nothing and names the stop as
  the blocker, and `stalled_s` counts from the end of the stop. Repeated
  signals share one incident; recovery stops the signal and the normal incident
  standing reading closes it after `sustain_min` of `src/RimMandrake/rimflow/alarm_routes.json`.
  A missing or stale record of the reserve pass (`reserve_work.json`) or Burn Mode reading cannot clear an incident. A new window can ring again. A meter fall alone is
  never recorded as job progress. Missing readings do not assert recovery.
- **preview_and_unmeasured_inputs_do_not_mutate.** Dry runs write no ledger, state
  or alarm. Missing, stale, off or past-reset Burn Mode starts no job. Unreadable
  configuration or state reports COULD NOT LOOK and starts nothing. Existing
  ordinary jobs retain their normal routes.

## LIMITS AND SWITCH

`max_queued` and each entry's `max_queued` prevent unattended generators growing
an unlimited queue or parallel reads of one source. The seed allows two total
and one per entry: small units can land without a review backlog. `stalled_s`
starts at 1200 seconds, two normal ten-minute Workshop ticks, to distinguish
one observation from a missing next job. All are store values, changeable
without publication. A Burn Mode reading is fresh for
`NOTICE_FRESH_S` of `src/RimMandrake/Utils/account_plan.py`.
Turn off with `./pipe set router.reserve_work <JSON with enabled=false> --why <reason>`.
Enforced by: `reserve_work.py`, `work_router.py`, `list_home.py`.

## Offline simulation: yes

Temporary source trees, ledger fakes, clocks, state, control databases and incident
journals exercise the real generator, router and Operations incident fold. No
provider, game, bridge, live ledger or live incident journal is used by the tests.

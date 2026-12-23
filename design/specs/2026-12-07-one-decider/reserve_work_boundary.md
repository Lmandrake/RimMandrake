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
The account plan owns Burn Mode, leave lines, meter freshness and reset windows.
An applied Workshop tick instantiates ordinary ledger jobs before reading offers.
Dry ticks, status and router previews do not instantiate jobs or signal incidents.

## DOES NOT SURVIVE

Reserve work has no permission to cross an account line, start on another pool,
bypass a stop, take a game, or request a user review pile. Empty source selections
are dormant generators, printed as such. Trials, art, calibration and transcript
work start only after the Conductor supplies concrete suitable inputs. This item
adds no trial runner, art workflow or second account policy.

## PROMISES

- **standing_list_generates_small_deduplicated_jobs.** Each selected source revision
  and entry has one stable job ID across passes and reset windows. The queue and
  each entry obey the store's bounds. Each job names its source and a small task,
  can be stopped midway, and uses the normal ledger, home, offer, claim and result
  contract. A crash between recording an intent and filing retries the same ID.
- **burn_mode_starts_only_on_its_pool_after_ready_work.** Only fresh, measured on
  windows with usable capacity generate jobs. Normal ready work on that pool
  goes first; a ticket that the ticket lane's last reading refuses (held, waiting)
  is not ready work. Existing reserve offers park when Burn Mode ends, the switch goes
  off, the router stops binding, or normal work can use the same pool. Routing
  checks the account again, including step-3 starts and bundled members.
  The Workshop lane starts a Claude reserve job only on the machine that the plan named, else the job waits
  (`selftest_router_binds.t_a_reserve_job_starts_only_on_the_machine_of_its_expiring_account`).
- **stalled_reserve_work_rings_operations.** After stalled_s without admission or recorded job progress, eligible sources
  with positive measured risk signal Operations. The signal names the pool, reset and actual blocker. Repeated
  signals share one incident; recovery stops the signal and the normal incident
  standing reading closes it after normal sustain time. A missing or stale
  reserve reading cannot clear an incident. A new window can ring again. A meter fall alone is
  never recorded as job progress. Missing readings do not assert recovery.
- **preview_and_unmeasured_inputs_do_not_mutate.** Dry runs write no ledger, state
  or alarm. Missing, stale, off or past-reset Burn Mode starts no job. Unreadable
  configuration or state reports COULD NOT LOOK and starts nothing. Existing
  ordinary jobs retain their normal routes.

## LIMITS AND SWITCH

`max_queued` and each entry's `max_queued` prevent unattended generators growing
an unlimited queue or parallel reads of one source. The seed allows two total
and one per entry: small units can land without a review backlog. `stalled_s`
starts at 1200 seconds, two normal ten-minute Workshop beats, to distinguish
one observation from a missing next admission. All are store values, changeable
without publication. Burn Mode freshness uses the account plan notice freshness.
Turn off with `./pipe set router.reserve_work <JSON with enabled=false> --why <reason>`.
Enforced by: `reserve_work.py`, `work_router.py`, `list_home.py`.

## Offline simulation: yes

Temporary source trees, ledger fakes, clocks, state, control databases and incident
journals exercise the real generator, router and Operations incident fold. No
provider, game, bridge, live ledger or live incident journal is used by the tests.

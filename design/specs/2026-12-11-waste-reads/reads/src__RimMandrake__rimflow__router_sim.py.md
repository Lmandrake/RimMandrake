# Whole waste read: router_sim.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 211.
Read all 657 lines (31,402 bytes) at origin/main `195d81b2b70bdfaa95097e5949f929d99b18b740` on
2026-12-16 by detached waste worker w9 on the Work Desktop. Source SHA256:
`50cc74b54682a3f2cef3bac04cfc5ed593a71c636dbcbeaaf0e27705d39f1703`.

## Before the read

The source's newest commit was `6a9f83ff50` (2026-12-13, Steve3 added to the game map). The older clean
record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3572` (2026-12-07); the flag recorded one
minute later (duplicate no-start receipt reconciliation) remains debt; this read neither clears it nor declares
the component CLEAN. No `reads/` report or later clean record covered this file.

## Callers

The queue records no timer chain, and a search found none: no `.timer` or `.service` file names
`router_sim`. The recurring caller is the landing: `pipeline_tests.d/tests/rimflow.selftest_router_sim.py.json`
runs `selftest_router_sim.py` at `./publish` whenever any of its inputs change (`*router*.py`, `control.py`,
`codex_lane.py`, `list_dispatch.py`, `account_*.py` and others). Those inputs had 160 commits on origin/main
since 2026-12-09 [measured, `git log --since=2026-12-09 --format=%h -- <inputs> | wc -l`]. Other importers,
all tests or acceptance checks: `selftest_router_binds.py`, `selftest_dispatch_filed_lane_hold.py`,
`acceptance/open_gemini_sonnet_portfolio_accept.py`. `main()` hands `day` to `router_day.py` by `execv`.

## Measured findings

- **Store settings re-read for each scenario, wasteful, listed (not fixed).** `Simulation.__init__` (line 69)
  calls `list_dispatch.load_cfg()`, which opens the control store about 13 times (`overlay_step` x3,
  `setting`, `read_snapshot`) for one dictionary. The selftest builds 1,769 Simulations and makes 1,771
  `load_cfg` calls, 1,750 of them in `t_adversarial_events_are_reproducible` (330 pairs + 512 seeds, each
  replayed twice) [measured, call counter around the real function]. One `load_cfg` costs 4.91 ms and one
  `Simulation()` 3.99 ms on this Mac; a deep copy of the loaded dictionary costs 0.026 ms [measured, 200-call
  means, temp control store]. Wall time of the whole selftest: 33.9 s and 29.8 s as is, 25.2 s and 27.0 s with
  `load_cfg` read once per process and deep-copied per Simulation, all 9 tests green both ways [measured,
  two alternating runs each under `RM_UNDER_SELFTEST=1`; the runs are noisy]. So about 3–8 s of each landing
  that touches a router input. Not fixed: a per-process cache changes what each scenario reads from the store
  (a test that changes a store setting between two replays would see the old value), and the brief says a fix
  that changes what a check reads is not small. Smallest fix, for whoever owns the selftest: pass one loaded
  cfg into `replay`/`Simulation` from the adversarial loop (`Simulation(epoch, cfg=deepcopy(base))`), leaving
  the default per-Simulation read for every other caller.
- **Outside this file, pointer only.** In the same profile, `control.connect` was entered 22,921 times
  (18.8 s cumulative under cProfile) and `sqlite3.Connection.close` cost 8.2 s; most opens come from the
  production `work_router.plan` and `machines_of` reading settings once per plan (1,750 plans). That cost
  belongs to `control.py`/`control_settings.py`/`work_router.py` and their own queue entries.
- **Dead state, dead, listed (polish).** `Attempt.end` (line 61) is written at line 535 (`a.end |= terminate`)
  and read nowhere: a search of `router_sim.py`, `router_day.py`, `selftest_router_sim.py`,
  `selftest_router_binds.py`, `selftest_dispatch_filed_lane_hold.py` and the acceptance check found no reader,
  and no case in `router_sim_cases.json` sets `"end": true` (0 matches; the selftest's adversarial `stop` order
  does). So the `--end` token that `transport` parses from the real `control.host_stops` argv is checked by
  nothing. Two lines; Test 1 (worth the touch) not met for a test-only simulator. If anyone touches it, assert
  the flag in `t_stop_checks_each_machine` instead of deleting it, since the boundary page promises that a stop
  exercises the real fan-out.

The `block` event (line 291) has no use in `router_sim_cases.json` or the selftest [measured, grep count 0],
but it is a documented replay verb that keeps a dependency arriving late expressible; polish, not dead.
Some `file(...)` keyword fields (`role`, `effort`, `pipe_stop`) have no case setting them; they pass straight
through to `offer_rows` rows and are cheap; polish.

## No further findings

Growth with no bound: none. The simulator writes no file or store; `trace`, `decisions` and
`attempt_history` live for one replay. Duplicate decider: none found. The simulator calls the production
`R.plan`, `CL.plan`, `SC.check_facts`, `AP.can_use` and `C.host_stops`; its own `wait_reason`,
`capacity` and `account_gate` model the fake world's facts (claims, holds, the follower notice), as the boundary page's
**history_checkpoints_use_real_decisions** requires. `capacity` and `host_facts` both count live and built
attempts on a host in two scans of `self.attempts`; with one to three attempts per scenario this is
unmeasurable and polish. A retired requirement: none found.

## Tests

`python3 src/RimMandrake/rimflow/selftest_router_sim.py`: 9 tests, OK, 35.45 s, 52.8 MB peak RSS
(`/usr/bin/time -l`) on unchanged origin/main. No code changed, so no after run and no fresh read.

## NOT READ

`router_day.py`, `router_sim_cases.json` and `router_sim_dec1.json` were read only to search for callers and
field use. The production modules the simulator drives were not read; the cost of their store reads is
measured above only as it shows inside this selftest. No live router, timer or landing was timed; the
landing cost is inferred from the selftest's wall time on this Mac, not from a `./publish` log.

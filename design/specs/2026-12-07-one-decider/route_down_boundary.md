# BOUNDARY: mark a broken route down once with one alarm and a probe that reopens it

Item `RIMMANDRAKE_MARK_ROUTE_DOWN_ONCE_WITH_ONE_ALARM`. Design: `design.md` sections 3, 6.2, 6.3, 6.6 and 6.7 beside
this page, and `tickets.md` section `RIMMANDRAKE_MARK_ROUTE_DOWN_ONCE_WITH_ONE_ALARM`.

Code: `src/RimMandrake/rimflow/control.py` (`route_marks_enabled`, `classify_route_failure`, `mark_route_down`,
`route_marks`, `route_down_mark`, `clear_route_down`, `probe_route`, `probe_marked_routes`, `mark_run_unknown`,
`clear_run_unknown`, `cmd_routes`), `src/RimMandrake/rimflow/control_settings.py` (setting `router.route_marks`, step
`router-route-marks`), `src/RimMandrake/rimflow/gemini_lane.py` (`run`), `src/RimMandrake/rimflow/codex_lane.py`
(`claim_refusal`, `sync_host_results`, `desktop_awaiting_pass`, `retire_closed_unpicked`, `reconcile_routed`, `plan`,
`gemini_room`, `dispatch_queued`, `execute`, `settle_routed`, `step`, `work`), `src/RimMandrake/rimflow/work_router.py`
(`offer_rows`, `plan`, `collect`), `src/RimMandrake/rimflow/refusal_contract.py` (the present alarm path: `alarm`,
`clear`).
Tests: `src/RimMandrake/rimflow/selftest_route_down.py`, `src/RimMandrake/rimflow/selftest_accept_route_down.py`.

## ACCEPTS

- **A route**: `(machine, harness, account)` where `harness` is `claude`, `codex` or `agy` (`gemini` normalises to
  `agy`). Under the 2026-12-22 machine-name ruling (`game_names.machine_id`), `Guardian` normalises to stored machine
  `SteveDesktop` in `mark_route_down`, `route_down_mark`, `clear_route_down`, and `cmd_routes`, while human-facing
  text displays `Guardian` (`game_names.show_machine`).
- **Route failure causes** (the only reasons that set a mark):
  1. `missing_program`: the program of the harness (`agy`, `codex` or `claude`) is absent.
  2. `missing_signin`: the sign-in of the account is absent.
  3. `canary_failed`: the start canary of the harness did not refuse the planted refusal.
- **Switch**: `router.route_marks` (bool) in the control store (`./pipe settings router.route_marks`), shipped ON
  (`true`). Off (`./pipe set router.route_marks false --why "..."`): the lanes and router behave as before (no route
  marks set or read, no unknown-run transition or alarm).

## DOES NOT SURVIVE (not promised)

- **A failed work check or quota refusal.** Neither is a route fault; neither marks a route down.
- **A live remote SSH probe in offline tests.** Offline tests run the real `probe_marked_routes` and `probe_route`
  logic against fake runners, fake stat checks and a temporary control store; live remote SSH reachability is not
  simulated.
- **Automatic probing of a remote machine without an SSH door.** `probe_route` refuses to clear a marked route on a
  remote host with no `run_host.door` entry (such as `Work Desktop`) by probing the local machine; such a mark stays
  down until cleared explicitly (`./pipe routes clear`).

## PROMISES

- **first_route_failure_sets_one_mark.** The first start that fails for a route reason (`missing_program`,
  `missing_signin`, or `canary_failed`) writes one `down` mark for `(machine, harness, account)` in the control store.
  The mark records its cause, its time and its probe. A second failure on that already-marked route keeps the one mark
  and updates only its failure count and last-failure time.
- **marked_route_rings_one_alarm.** Marking a route down rings one alarm through the present alarm path
  (`refusal_contract.alarm`, subject `route_down:<machine>:<harness>:<account>`). A second failure on an already-marked
  route rings nothing.
- **work_failure_never_marks_a_route.** A job whose outcome check fails, a run that changes nothing, or an account
  quota refusal leaves the route open with no mark and no alarm.
- **a_failed_scratch_clone_never_marks_a_route.** A scratch-clone failure (a git error that says `No such file or
  directory` about a folder such as `.claude`) is a failure of the work place, not of the route: it never marks a
  route down and rings no alarm. The real words `[Errno 2] No such file or directory: 'agy'` still mark `agy` down.
  (Real records: two outside-review jobs of 2026-12-02 marked `missing_program` by the first landed classifier.)
- **plan_skips_a_marked_route.** `work_router.plan` gives no row to a marked route. A ticket with no provider order
  goes to another open route. A ticket ordered to the marked provider waits and shows the mark's cause (for example,
  `"agy program not found"`).
- **probe_clears_the_mark.** One cheap probe per harness (the program answers its version and its sign-in file is
  there, including per-account Claude vaults under `~/.claude-accounts/<account>/.credentials.json`; plus the canary
  when marked for `canary_failed`) runs on a spaced timed pass (`probe_marked_routes`). Local routes run directly,
  remote routes with an SSH door (`Guardian`/`SteveDesktop` via `run_host.door`) run over SSH (including remote
  `stop_hold.start_canary`), and remote routes with no SSH door never clear by probing locally. When the probe passes,
  the mark moves to `up`, the clearing is recorded in `acts` (`route_up`), and the route's alarm closes
  (`refusal_contract.clear`).
- **silence_never_kills_and_never_doubles.** A run that started and gives no sign of life (`sent_alive` returns `None`)
  becomes `unknown`, keeps its claim (`claim_refusal` stays truthy, `offer_rows`, `plan`, and `codex_lane.step`'s
  exception fallback start no second run even past a 45-minute lease), rings one alarm for that run
  (`unknown_run:<unit>`), and is never killed by silence alone. Later `Work Desktop` refinements keep the claim on
  unpicked sends. `sync_host_results` requeues a send whose job folder never reached `origin/main` after
  `DESKTOP_NO_FOLDER_S`. `desktop_awaiting_pass` delays `unknown` for `no_receipt` sends up to
  `DESKTOP_NO_PASS_ALARM_S`. `retire_closed_unpicked` retires unpicked `Work Desktop` items whose ledger ticket already
  closed and clears any open `unknown_run` alarm.

## LIMITS

- **ROUTE_PROBE_SPACING_S = 300** (5 minutes between probe attempts on the same marked route). Danger: a probe on each
  tick (60 s or faster) adds repeated process and SSH load to a machine that is already in trouble.
- **Probe command deadline**: uses `time_budget.CALL_S` (no separate per-probe timeout constant).

## Offline simulation: yes

`selftest_accept_route_down.py` and `selftest_route_down.py` run the real `control.py`, `gemini_lane.py`,
`codex_lane.py`, `work_router.py` and `refusal_contract.py` code. The tests use a fake clock, fake
launchers/runners/probes, a temporary control store (`RM_CONTROL_DB`) and a temporary alarm store (`RM_REFUSAL_DIR`).
No logic is copied. Live SSH reachability and live `agy`/`codex` invocations are not simulated.

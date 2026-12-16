# Whole waste read: effort.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 82.
Read all 439 lines (20,952 bytes) at origin/main `3ca82c9f20d5c20c4e13c99c73c1db51fbfeb511` on 2026-12-16
(08:11 PST), by detached waste worker w11 on the Work Desktop. Source SHA256 before the repair:
`0a9f13282b7bf5a3cc848909a59890634fded11cf49f99306ecdf9af7fec67de`.

## Before the read

The source matched origin/main. The queue's old read is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1249`
(2026-12-03); that record (cleanCount 2) is dated 2026-12-02, and the flag of 2026-12-04 in
`infrastructure/state/code_review/flags/BENCH.jsonl` remains debt. No `reads/` report and no clean record dated after
2026-12-11 covered this file, so the read was owed. This read neither clears the flag nor declares the file CLEAN.

## Recurring callers

The queue's timer chain is `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` → `effort.py`.
Every detached launch calls `detached_helper.effort_of` → `EF.level(model, effort, hard)` and `EF.effort_args`, which
read only module tables (no store read, no I/O). A grep of `src`, `infrastructure` and `skills` found 428 reference
lines and 70 import sites, among them `dispatcher.py`, `list_dispatch.py`, `work_router.py`, `left_open_continue.py`
(the climb), `role_launch.py`, `codex_lane.py`, `gemini_lane.py`, `claude_bounded.sh` and
`infrastructure/stevedesktop/claude_session.sh` (`effort.py level` as a subprocess on each launch).
The seat-window path (`window=`) is reached by `dispatcher.recover`, `seat_restart.relaunch_argv` and
`install_wt_seat_profiles.seat_effort`: a launch path, so waste there is significant.

## Measured findings

- **Repeated control-store read on a window launch, wasteful, fixed.** `level(model, window=W)` with no explicit
  level read the window's effort from the control store in `floor()`, then `checked()` called `floor()` again for the
  same window: two `seat_model.read_seat_effort` calls for one answer. Measured on a control store restored from
  `infrastructure/state/control/acts.jsonl`: 2 reads per `level(window=…)` for conductor, messenger and bench; one read
  averaged 4.35 ms over 50 calls, the whole call 4–12 ms. `level` now passes the floor it read to `checked` (a new
  optional `low` argument); an explicit level with a window still reads once, as before.
  `t_a_window_launch_reads_the_store_once` failed on the old code (4 reads for `level` + `effort_args`), then passed
  with 2 (one per call), with the same outputs `low` and `["--effort", "low"]`, and 1 read for an explicit level.
  Behaviour is unchanged: the floor that `checked` compares against is the same value read once.

## Tests before and after

- `python3 src/RimMandrake/rimflow/selftest_effort_ladder.py`: before, RED 1 (`the tile lines: Conductor medium,
  Messenger low, an Opus tile high`, `UnknownModel`: `ANTHROPIC_DEFAULT_FABLE_MODEL` is unset on this Mac). After, the
  same one failure and the new check green. The failure is pre-existing and environmental.
- `python3 src/RimMandrake/Utils/selftest_seat_model_from_store.py`: 18 failures before and after, the same lines
  (this Mac's paths and environment, e.g. the HESTIA tile under `/home/mandrake/rm/bench`). Pre-existing.
- `python3 src/RimMandrake/rimflow/selftest_judge_provider.py`: 1 error before (old module restored from git) and
  after, identical output except the run time. Pre-existing.
- `selftest_climb_for_stuck_runs.py` GREEN; `selftest_accept_climb_route.py` 5 of 5; `selftest_accept_router_model.py`
  6 of 6, after the repair.

## Other categories and unknowns

- **Dead code, listed, not removed.** `up()`, `model_up()` and `MODEL_UP` have no caller outside
  `selftest_effort_ladder.py` (grep of `src`, `infrastructure`, `skills` and the root commands): the climb in
  `left_open_continue.py` walks `RUNGS` since `af8d49453f` (2026-12-07). The constants `TOP` and `HARD` are read only
  inside this file. They are not removed: `design/specs/2026-11-25-effort-ladder/boundary.md` (promises
  `then-a-higher-model-fresh-from-the-note`, the LIMITS line on xhigh) and
  `design/specs/2026-12-11-role-models-in-store/boundary.md` (tier-defaults-and-routes) still name them, and
  `role_models.SEED_FILES` names `MODEL_UP`; deleting them is a page change, not a local repair. The `floors=`
  argument of `floor()` has no caller that passes it (`check_table(floors=…)` is a separate parameter, used by its test).
- **Two deciders of one fact, listed.** `tier()` accepts any id containing "opus" (`us.anthropic.claude-opus-5-5` →
  opus, level high), while `resolve_model("claude", "us.anthropic.claude-opus-5-5")` refuses it as unknown
  (measured). Both answer "which Claude model is this"; they agree on `opus`, `claude-opus-5-5` and the RUNGS names.
  Whether the strict refusal is intended is a design question for the router, not a local fix.
- **Wasteful work elsewhere: none met the bar.** `is_known_model` calls `resolve_model` once per provider and
  `valid_model_names` rebuilds the list only in error text; both are table walks of under ten entries.
  `effort.py level` as a subprocess costs 0.03–0.05 s wall (3 runs, `/usr/bin/time -p`); the module imports only
  `argparse`, `os`, `re` and `sys` at load.
- **Growth with no bound, stale requirement: none.** The file writes nothing.
- NOT READ / COULD NOT LOOK: the daily count of seat-window launches (no systemd or run records on this Mac), so no
  daily saving is claimed; the subprocess cost on SteveDesktop; a real launch was not exercised.

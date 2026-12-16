# Whole waste read: install_wt_seat_profiles.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 53.
Read all 564 lines (32,907 bytes) at origin/main `92de9bef8b4d3a37faaaacbada543defcc58f88f` on
2026-12-16, on the Work Desktop (macOS), detached worker w6. Source SHA256 before the read:
`bb97ade89f4df962f86f7f615ff3cc6a47c758e7b14553ab9e354803b37199be`; after the dead-code removal:
`ec0859a284409e57c7d9ae218a8e249596b317b63dc186a36953a926103d812d` (562 lines).

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`, dated 2026-12-02
(before the 2026-12-11 rule date). No `reads/` report covered the file. The flag at
`infrastructure/state/code_review/flags/BENCH.jsonl` (2026-12-03, the MESSENGER tile's missing home) remains debt;
this historical waste read neither clears the flag nor declares the component CLEAN. The source's newest commit was
`051f29e39b8892e7dfff568389d799606752b34c`.

## Callers

- **By hand:** the installer's `main()` (`--apply`, `--only`) is run by a person to rewrite the Windows Terminal
  profiles. Its waste, if any, is polish by the method.
- **Recurring path (the queue's timer chain):** `rimflow/seat_restart.py:146` imports this module at load time for
  `WAKE_PROMPT` and `RESTART_WAKE_PROMPT` (`FIRST_PROMPTS`). `dispatcher.py` imports `seat_restart`, and the
  metronome's dispatch phase runs the Dispatcher tick each beat; `seat_loop.sh` runs `seat_restart.py intile` on each
  tile relaunch. So every Dispatcher tick pays this module's import, not `main()`.
- **Tests:** `selftest_install_wt_seat_profiles.py`, `selftest_launch_fleet_tiles.py`,
  `selftest_seat_model_from_store.py`, `selftest_conductor_identity.py`, `selftest_seat_restart.py`,
  `selftest_effort_ladder.py`, `selftest_conductor_reset_mode.py` read `build`, `launch_line`, `session_name_for`,
  `tile_name_for`, `OWN_WAKE` and the prompt texts.

## Measured findings

- **Import cost on the Dispatcher tick, measured, listed (no local fix).** `python3 -X importtime -c "import
  dispatcher"` in `src/RimMandrake/rimflow`: the installer's cumulative import is 10.9 to 11.8 ms of a 52 to 90 ms
  dispatcher import (three runs). 6.5 to 9.3 ms of it is `model` (with `ledger_index` under it), which the installer
  imports at module load at line 256 for one tuple, `model.RETIRED_SEATS`, used only by `main()`. An import hook
  recorded the importers during `import dispatcher`: `model` was imported only by `install_wt_seat_profiles`, so on
  this path the installer is what loads `model`. With its other dependencies already loaded, the installer's own body
  costs 1.6 ms. `dispatcher.main()` imports `ledger_index` itself at its start, so the `ledger_index` share is paid
  anyway; the `model` body (about 1.5 to 2.2 ms self time) is the most a lazy import could save per tick. That is
  below anything a person or the beat's budget notices, and moving the import changes what `RETIRED` is at module
  level, which `selftest_retired_seat_literals.py` and the profile tests read. Listed, not fixed. The cleaner shape,
  if someone next extends `seat_restart`, is for the prompt texts to live in a small module that both files import;
  that is a two-file change and not this read's.
- **Repeated store reads in one `main()` run, measured, polish.** With a restored control store
  (`control_settings.restore` of `infrastructure/state/control/acts.jsonl`) and an empty settings file, one plan run
  over the 6 tiles called `seat_model` 10 times (6 in `build`, 4 in the summary loop), `seat_model.read_seat` 4 times
  and `restart_seats` 3 times, each of which called `dispatcher.load_schedule` once: 3 schedule loads where one answers
  for the run. The whole run took 36 ms. `main()` is run by hand, so by the method this is polish; no change made.
- **Dead code, fixed.** `import datetime` (line 81): no use in the file (`git grep -n datetime` on the file shows only
  the import; the one outside reference, `W.datetime` in
  `design/specs/2026-11-23-agent-work-to-code/census/ctx_turns.py:263`, is a `window` module bound to `W`, not this
  file). `ARTIST_STATE = rm_str("artpipe")` (line 108): `git grep -n ARTIST_STATE` finds only its own definition and
  comment; no caller, command or document reads it. Both deleted; the comment now names the artpipe folder in words.
  This removal changes nothing the code returns, so by the method it does not flag the file.
- **Stale docstring line, fixed.** The module docstring listed the profiles as `AGENT BENCH`, `HESTIA`, `EMERGENCY`,
  `Artist`, `Server`. Since `TILE_NAME` (owner 2026-10-29) the BENCH tile is named `CONDUCTOR`, and `MESSENGER`
  (2026-12-03) is the sixth entry in `SEATS`. The line now names `CONDUCTOR` (seat BENCH) and `MESSENGER`.

No duplicate-decider finding: `seat_effort`/`seat_restart.relaunch_argv` both pick the window level with the same
`seat.lower() in EF.WINDOWS` rule, but both call `effort` for the answer, and `relaunch_argv`'s comment names
`seat_effort`'s rule as its source. `session_name_for` and `tile_name_for` have identical bodies, but they name two
facts (the session label and the tab title) that the comment at line 287 says are kept equal on purpose; polish.
No unbounded growth: the file writes one settings file and one rolling backup and deletes the old timestamped backups.
`RETIRED` and `STALE_GUIDS` serve `--apply`'s removal of old profiles, which the FOUNDRY test exercises.

## Tests before and after

Commands, each run before and after the change in this clone:
`python3 src/RimMandrake/Utils/selftest_install_wt_seat_profiles.py` (OK, 0 failures, same rows),
`python3 src/RimMandrake/Utils/selftest_launch_fleet_tiles.py` (ALL PASS, same rows),
`python3 src/RimMandrake/rimflow/selftest_retired_seat_literals.py` (PASS, same rows).
`selftest_conductor_identity.py` fails before and after with `role_launch.UnknownModel` because
`ANTHROPIC_DEFAULT_FABLE_MODEL` is unset on this Mac; with it set, it reads ALL PASS. `selftest_seat_model_from_store.py`
fails 18 checks before and after with the same rows (timings aside): `pipe: REFUSED ... breaks
seat_windows.known_claude_models` on this Mac. Both are pre-existing and environment-bound, not caused by this change.

## NOT READ

The live Windows Terminal `settings.json`, the WSL seat clones and the systemd units are on the Windows machine:
COULD NOT LOOK from macOS (no `/mnt/c`, no systemd). The beat-by-beat Dispatcher tick count per day was not measured,
so no daily saving is claimed. `--apply` against the real profile file was not run.

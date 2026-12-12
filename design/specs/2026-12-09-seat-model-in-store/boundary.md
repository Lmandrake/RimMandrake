# BOUNDARY: each seat window's model and effort live in the control store, Design Version 0.1.0

Item `RIMMANDRAKE_SET_SEAT_MODEL_IN_STORE_NO_PUBLISH`. Synthesis: `design/specs/2026-12-09-tunables-census/synthesis.md`
(part of rank 10).

Code: `src/RimMandrake/rimflow/seat_model.py`, `src/RimMandrake/rimflow/control_settings.py` (step `seat-window-models`:
`seat_windows.conductor.model`, `seat_windows.conductor.effort`, `seat_windows.messenger.model`,
`seat_windows.messenger.effort`), `src/RimMandrake/rimflow/control.py` (`cmd_model`),
`src/RimMandrake/rimflow/seat_restart.py` (`relaunch_argv`), `src/RimMandrake/rimflow/dispatcher.py` (`load_schedule`,
`recover`), `src/RimMandrake/rimflow/effort.py` (`floor`), `src/RimMandrake/Utils/install_wt_seat_profiles.py`
(`seat_model`, `seat_effort`), `src/RimMandrake/Utils/messenger_loop.sh`, and `src/RimMandrake/Utils/seat_loop.sh`.
Tests: `src/RimMandrake/Utils/selftest_seat_model_from_store.py` (acceptance and unit promises).
Every other role's model and effort (the scheduled and launched roles and the `rm-*` agents) has its own page:
`design/specs/2026-12-11-role-models-in-store/boundary.md`; `./pipe model` lists both halves.

The owner, 2026-12-09: "I noticed it took a long time to change the model type for conductor. Is that also something we
might more easily turn into deterministic python scripts to make this doable in less than a second?"
Measured 2026-12-09 12:03 PM PST (commit `531f7fe89d7`): editing `dispatcher_schedule.json` and publishing took 2 min
16 s (17 s to find the line and about 2 min in `./publish`).

## ACCEPTS (the only inputs this route is built for)

- **named-seat-windows.** The two interactive seat windows: `conductor` (aliases `bench`, `BENCH`, `CONDUCTOR`,
  `seat:conductor`, `seat:bench`) and `messenger` (aliases `MESSENGER`, `seat:messenger`).
- **known-claude-models.** A Claude tier of `effort.py` (`fable`, `opus`, `sonnet`), a versioned Claude model id
  matching `effort._claude_known_entry` (for example `claude-fable-5-2`), or `default` (the seat's shipped default).
  Bare tier `fable` resolves to its full model id (`claude-fable-5-2`, or `ANTHROPIC_DEFAULT_FABLE_MODEL` when set) so a
  relaunch never passes bare `--model fable`. Haiku and unknown names are refused by name.
- **valid-cli-effort-levels.** Any effort level of `effort.LEVELS` (`low`, `medium`, `high`, `xhigh`, `max`), or
  `default` (the seat's shipped default: `medium` for Conductor, `low` for Messenger). Seat windows are named exceptions
  that may run at `low` or `medium` on any Claude tier.
- **one-command-surface.** `./pipe model <seat> <model> [effort] [--effort <effort>] --why "<reason>"` (and
  `./pipe model <seat> --effort <effort> --why "<reason>"`, and read-only `./pipe model <seat>`).

## DOES NOT SURVIVE (not promised)

- **live-running-windows.** A seat window already open keeps the model and effort it launched with until its next seat
  restart (or loop restart for Messenger). The command says so in its output.
- **non-seat-tiles.** Non-seat tiles (`HESTIA`, `EMERGENCY`, `SERVER`, `ARTIST`) and retired seats (`FOUNDRY`) are not
  stored in `seat_windows.*` and keep their existing tile or schedule behaviour.
- **offline-or-unreadable-store.** When the control store is missing, corrupt, or locked past the read timeout,
  `seat_restart.relaunch_argv` and `seat_model.read_seat` fail closed (`SettingUnreadable` / `Unreadable`) rather than
  launching on a stale hardcoded model.

## PROMISES (each one is owed a test of the same name)

- **seat-model-and-effort-live-in-control-store.** `seat_windows.conductor.model`, `seat_windows.conductor.effort`,
  `seat_windows.messenger.model`, and `seat_windows.messenger.effort` are declared in `control_settings.py` (step
  `seat-window-models`), seeded into a fixture store, and readable through `./pipe settings` and `seat_model.read_seat`
  (while `control_settings.py census` checks that `dispatcher_schedule.json` carries no unmoved `seats.BENCH.model`).
- **pipe-model-sets-seat-model-and-effort-fast-no-commit.** `./pipe model conductor <model> [effort] --why "..."` (as
  well as `--effort <lvl>`, the `bench` alias, `messenger`, and effort-only updates) updates the control store in under
  1 second, creates no git commit and leaves the working tree clean, prints the old and new values, and states that the
  value applies at the next seat restart; `./pipe undo <act> --why "..."` restores the prior value.
- **seat-restart-launch-line-carries-store-model-and-effort.** Changing Conductor's model or effort in a fixture control
  store immediately changes `--model` and `--effort` on `seat_restart.relaunch_argv("BENCH", cfg)` with no publish and
  in under 1 second, even when `cfg` carries an older model. Changing Messenger's model or effort in the store changes
  `seat_model.read_seat("messenger")`, `install_wt_seat_profiles.launch_line("MESSENGER")`, `messenger_loop.sh` launch
  arguments, and `dispatcher.recover` for store seats.
- **unknown-seat-model-or-effort-is-refused-by-name.** Banned or unknown models (`haiku`, typos), unknown effort levels,
  conflicting positional and `--effort` arguments, unknown `seat:<name>` targets, effort arguments on a mod pin, and
  writes without `--why` exit `REFUSED`, name the fault, and write nothing to the store.
- **unreadable-store-fails-closed-at-launch.** When the control store is missing or corrupt, `seat_model.read_seat` and
  `seat_restart.relaunch_argv("BENCH", cfg)` raise `SettingUnreadable` / `Unreadable` rather than silently falling back
  to a stale model.
- **mod-model-pins-and-non-seat-windows-stay-unchanged.** `./pipe model <Mod> fable|default --why "..."` still pins and
  lifts mod builder models in `mod_models`, `effort.level` keeps the high floor for non-window Opus and Sonnet launches
  and low for Fable helpers, and retired or non-store seats (`FOUNDRY` in `seat_restart.relaunch_argv`, `HESTIA` in
  `install_wt_seat_profiles`) keep their existing launch lines.

## LIMITS

- **Under 1 second per command.** `./pipe model <seat> ...` touches only SQLite (`control.db`) with no git, no build,
  and no `./publish`. Danger guarded: operator friction when switching Conductor or Messenger model/effort during
  account quota pressure (2 min 16 s measured on 2026-12-09 12:03 PM PST).

## Offline simulation: yes

Every promise is exercised offline against a throwaway SQLite fixture control store (`RM_CONTROL_DB`), a real subprocess
invocation of `./pipe model`, real `seat_restart.relaunch_argv`, real `dispatcher.load_schedule` / `recover`, real
`install_wt_seat_profiles.launch_line`, and real `messenger_loop.sh` against a stub binary. No live store, git history,
or Windows Terminal settings file is modified.

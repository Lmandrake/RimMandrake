# Waste read 302 (light): selftest_game_watch_tick.py

- source sha256: `7270079c82c469b0c833abf69227fd85a35cde425820d4e55359d711c0e9894c`
- origin/main sha at read time: `7e93607a15123a3b8ad05822e15b323ca2ab22ed`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: repo-wide grep
  for `selftest_game_watch_tick` under `src/` and `infrastructure/` found only the file itself,
  the two `pipeline_tests.d/tests` and `pipeline_tests.d/pipeline_files` manifest entries (data,
  not code readers), the existing lesson file, the ledger, and the outside-reviewer log. No `.py`
  file imports it; it is only ever invoked as a script.

## Findings

- No dead code found. All six imports (`contextlib`, `json`, `os`, `Path`, `tempfile`, `patch`)
  and the two local imports (`game_instance as GI`, `game_watcher as W`,
  `selftest_free_game_stopped.FreeGameStopped`) are used.
- Polish (not fixed, per light-pass rule): the two check functions
  `t_a_free_game_is_stopped_after_the_grace` and `t_idle_stop_holds_the_driver_lock` only call
  through to `FreeGameStopped(...).debug()` with no assertion of their own — a thin wrapper, not a
  waste finding, since the real checks live in `selftest_free_game_stopped.py`.

## Tests

- `RM_HOST=archmagi python3 selftest_game_watch_tick.py` (run from `src/RimMandrake/Utils`):
  6 of 8 checks PASS both before and after this read (no code changed). The 2 FAIL are
  `t_a_free_game_is_stopped_after_the_grace` and `t_idle_stop_holds_the_driver_lock` — pre-existing
  Mac host failures already explained in
  `infrastructure/state/lessons/20261216T165101Z-BENCH-mac-no-proc-selftest-game-watch.md`
  (no `/proc` on macOS breaks `host_guard.self_identity()`).

## NOT READ

- `game_watch_tick.py`, `game_watcher.py`, `game_instance.py`, `selftest_free_game_stopped.py` (the
  code under test) were not reviewed in this pass — only the selftest file itself.

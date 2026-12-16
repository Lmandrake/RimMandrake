# Whole waste read: game_watcher.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 140.
Read all 201 lines (9,206 bytes) at origin/main `a52bb89a5fac091e0c5b1cd670f07c6a0c670dbe` on
2026-12-16 by detached waste worker w5 on the Work Desktop (macOS). Source SHA256:
`f9b64397f97abce82428e0fcda3d5e3a2f98912ae6e1c049c7ac8f758b68732d`; newest source commit
`1f9fd97de2d8676e8e5db6dbfbda58b3d218408a`.

## Before the read

The file exists. The newest clean record for it is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`,
2026-12-05 (before the rule date); the later flag at `infrastructure/state/code_review/flags/BENCH.jsonl:1110`
(2026-12-15, scene admission cache repair) remains debt. No `reads/` report covered the file. The
2026-12-14 clean records name `selftest_game_watcher.py`, not this source, so they do not settle this read.

## Recurring callers

- `rm-game-watch.timer` (every 2 min) -> `game_watch_tick.py tick` -> `W.read(game)` once per instance per firing.
- Every scene admission: `scene.py::_require_game_health` -> `scene_world.RealWorld.game_health` ->
  `read_known` (about 690 runs in one DirectSun herd rehearse, per the `game_instance.py:469` comment).
- `game_instance.stop(broken=True)` -> `confirm` (a stop path, rare).
- The queue's static chain `rm-clone-return.timer` -> `detached_helper.py` -> `game_instance.py` reaches this file
  only through the lazy import inside `stop(broken=True)`.

## Findings

- **Full directory scan on the timer path, wasteful: polish, not significant.** `read` (the timer's call) opens
  every `hb_*.json` in the tps folder; only `read_known` reuses the known file. Measured on this Mac
  (APFS, 33 planted heartbeat files, 2,000 repetitions of `_heartbeat`): 2,369 us for the full scan, 52 us for
  the known file. On the 2-min timer that is about 2.4 ms per game per firing here; the file's own comment records
  0.12 s per read over the Windows drive on Steve1, i.e. at most 0.12 s per game every 120 s. The scene path, where
  the read repeats, already has the cache. The JawaBench writer prunes `hb_*.json` by a byte cap
  (`JawaBenchTpsWriter.cs:447`), so the folder is bounded. Listed only; no fix made.
- **Import cost, wasteful: none significant.** `python3 -X importtime` of the module: 28 to 70 ms cumulative
  (two runs), dominated by `game_instance` (12 ms) and stdlib; paid once per timer process.
- **Dead code: none found.** `record_dir`, `read`, `read_known`, `confirm`, `_same_episode`, `KNOWN_OK`, `BROKEN`
  and `main` each have a caller (grep over `src/`: game_watch_tick.py, scene.py, scene_world.py,
  game_instance.py, selftests; `main` is the documented `game_watcher.py <Game>` command in the live proof page).
- **Two deciders of one fact: listed, no divergent input shown.** Process identity from a heartbeat is decided
  here (`_heartbeat`: pid plus `procStartUtc` within `PROC_START_TOLERANCE_S`) and in
  `tps_record._same_process`, which also accepts a pid match when either start time is missing. The two answer
  different questions (this file refuses when it cannot tell; the observer treats an old heartbeat as the same
  process), and no record shows a wrong outcome from the difference. Not a Problem by the method's evidence bar.
- **Growth with no bound: none.** The module writes nothing.
- **A requirement that is gone: none found.** The thresholds cite the 2026-10-26 MapInitializing stall and the
  boundary page `design/specs/2026-11-23-bridge-v2-watcher/boundary.md`; no retirement line names them.

## Tests

No code changed. `python3 src/RimMandrake/Utils/selftest_game_watcher.py`: 12 checks passed.
`python3 src/RimMandrake/Utils/selftest_game_watch_tick.py`: 6 of 8 passed; `t_a_free_game_is_stopped_after_the_grace`
and `t_idle_stop_holds_the_driver_lock` fail with `stop: failed` on unchanged origin/main `a52bb89a5f`, so the failures
are pre-existing (likely a macOS stop-path difference; not investigated, not this file's read).

## NOT READ

The Steve1 and WSL timing of the full scan was not measured here (no Windows drive on this Mac): the 0.12 s figure is
the source comment's, not this read's. Live heartbeat folder sizes on the game machines: COULD NOT LOOK. Whether
`rm-game-watch.timer` is enabled on each machine: not measured (no systemd on macOS). The C# writer was not read.

# Whole waste read: game_watch_tick.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 126.
Read all 260 lines (10,749 bytes) at origin/main `2ab48c22584832244510f828a1f142774043f4f5` on
2026-12-16, by detached waste worker w2 on the Work Desktop (macOS). Source SHA256:
`5b3fa6632605f7b99bde50178a322ed99b2f93ccce1eb76ae639b31f73006798`.

## Before the read

The source matched origin/main after `git pull --rebase`. No `reads/` report covered this file. The newest clean
records that name it are `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:2375`, `:2422` and `:2803`, all dated
2026-12-05, before the rule date, so the read was still owed. The source's newest commit is `098e07cf8f`
(2026-12-02, the idle stop). Page: `design/specs/2026-11-24-game-watch-tick/boundary.md`.

## Recurring caller

`src/RimMandrake/Utils/systemd/rm-game-watch.timer` (`OnUnitActiveSec=2min`) starts `rm-game-watch.service`, which runs
`game_watch_tick.py tick`: 720 ticks a day, each looking at every game of `game_instance.instances()`. No other
module imports this file outside its two selftests (`selftest_game_watch_tick.py`, `selftest_free_game_stopped.py`).
Whether the timer is enabled on Archmagi or SteveDesktop: COULD NOT LOOK (no systemd and no tailnet route to them
from this Mac in this run).

## Findings

- **Full heartbeat-folder scan on every tick, wasteful, listed.** `tick` calls `game_watcher.read`, which opens every
  `hb_*.json` of the game's `JawaBench/tps` folder each time. `game_watcher.read_known` already exists and reuses the
  known process's file. It falls back to a full scan for any state outside `KNOWN_OK`, so broken states are still
  read the full way. Measured here with a fake folder and a counting `Path.open`: 33 files gives 33 opens per
  `read` against 1 per cached `read_known`; 200 files gives 200 against 1. At 33 files, 2 games and 720 ticks
  a day, that is 47,520 file opens a day against 1,440. `game_watcher.py` records a measured cost of 0.12 s per full
  read on Steve1. The folder's file count on Archmagi's games: COULD NOT LOOK. Not fixed. To fix it, the
  `(pid, start, file)` cache has to persist in `reading.json` across one-shot service runs. That adds state to the
  reading, and it changes which file a healthy look opens. The brief says not to make that kind of fix in a waste
  read, so it is reported here.
- **A stop that keeps failing repeats its signal and its Player.log copy every tick, growth with no bound, listed.**
  Measured with the selftest's faked world (a `frames_stopped` game, `games.stop` returning rc 1): 5 ticks over
  8 minutes made 5 stop attempts, 5 Conductor signals, 5 `stops.jsonl` rows and 5 kept Player.log copies. That
  rate is 30 a game-hour until the episode ends or someone acts. Retrying the stop is the safety behaviour, and the
  page promises one signal and one log copy per failed stop (`a-stop-is-reported`). The waste is the identical
  signal and the full log copy each time, not the retry. The size of a real Player.log on a hung game: COULD NOT
  LOOK (no Windows game from this Mac). Not fixed. Deduplicating the signal or the copy changes a promise on the
  page and what the Conductor is woken by. That is a design call for the page's owner.
- Polish only, not changed: `tick` computes `games.game_names.show(game)` twice on line 178. `stop` makes the folder
  on line 117 and `_record_stop` makes it again. `episode_age` computes `silent` on paths that do not use it.

The measured cost of a tick's own work is small. 50 healthy ticks with all reads faked took 0.8 ms each. The cost of
a real tick is the heartbeat-folder reads and `game_lock.query`, which this run could not time on a real game.

No dead code, no second decider of one fact, and no retired requirement met the method's evidence bar.
`STOP_AGE_S`, `IDLE_STOP_S` and `FRESH_S` each name their danger and evidence on the page's LIMITS. `stops.jsonl`
grows one row a stop. It is history and is not judged waste here (see the second finding for its per-tick rate in
a failing episode).

## Tests

No code changed, so the before and after runs are the same run.
`python3 src/RimMandrake/Utils/selftest_game_watch_tick.py`: 6 of 8 pass on unchanged origin/main `2ab48c2258` on
this Mac. `t_a_free_game_is_stopped_after_the_grace` and `t_idle_stop_holds_the_driver_lock` fail. Both delegate to
`selftest_free_game_stopped.py` (`python3 -m unittest selftest_free_game_stopped`: 5 of 7 fail the same way). The cause,
measured: `host_guard.self_identity()` returns `start=None` on macOS (no `/proc`). The watcher's own take therefore
fails `game_lock.in_my_tree`, and the fake taskkill's assert "the stop must hold ArchSmall's driver lock" fires. The
stop row then reads `outcome: failed`. These failures come from the host, not from a fault this read found. Lesson:
`infrastructure/state/lessons/20261216T165101Z-BENCH-mac-no-proc-selftest-game-watch.md`.
`python3 src/RimMandrake/Utils/selftest_game_watcher.py`: 12 checks pass.

## NOT READ

A real tick on a live game. The heartbeat-folder size and the real per-read time on Archmagi. A real Player.log size.
Whether the timer is enabled on any machine. The two idle-stop checks on WSL, where they are expected to pass:
UNMEASURED on this run. `game_watcher.py`, `game_instance.stop` and `host_guard.held` were read only where the tick
calls them, not as whole files.

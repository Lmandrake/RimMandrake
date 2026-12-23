# BOUNDARY: a SteveDesktop game that no job uses is stopped, Design Version 0.2.0

Code: `src/RimMandrake/Utils/testq/idle_stop.py`, and its caller in `testq.py` (`cmd_tick`, after `games_reading`);
`src/RimMandrake/Utils/game_instance.py` (`private_gb`, `sizes`); `src/RimMandrake/Utils/ops_watch.py` (`c_steve_sizes`). The
stop it sends passes through `rw_game.sh down` and `game_instance.py` (`bridge_refusal`, `own_take`).
Item: `RIMMANDRAKE_FIX_STEVEDESKTOP_TOP_WASTE_HE_SAID_END_THIS`. The owner's words (2026-11-25): "If you're not running
the live game, kill them for the memory and simplicity." Each promise has a test of its name in
`src/RimMandrake/Utils/testq/selftest_idle_stop.py`.

Version 0.2.0 (line `RIMMANDRAKE_SET_UP_STEVE4_A_FOURTH_GAME_ON_GUARDIAN_OPEN`, 2026-12-22) adds the swollen-game look: no
program read a game's private memory between jobs. Its tests are in `selftest_idle_stop.py`,
`src/RimMandrake/Utils/selftest_game_instance.py` (section "sizes") and `src/RimMandrake/Utils/selftest_steve_game_hold.py`.

A game is **in use** while the queue holds a running job on it, or any ready pending job. A game is **idle** from the
first tick that finds it not in use.

## ACCEPTS

- The queue's `running` and `pending` records, read by `testq.py`.
- The output and exit code of the game's own `rw_game.sh down` on SteveDesktop, over ssh.

## DOES NOT SURVIVE

- A game that something outside the queue starts while the tick reads it idle: the next stop asks `down` again, and
  `down` refuses while a holder (the bridge lock, a host guard) uses the game.
- A tick that cannot reach SteveDesktop: nothing is stopped, and the idle clock keeps running.

## PROMISES

- **a-game-in-use-is-never-stopped.** A running job on the game, or any ready pending job, clears its idle clock, and
  no stop is sent.
- **an-idle-game-is-stopped-after-the-idle-time.** After `IDLE_STOP_S` idle, the tick sends that game's own
  `rw_game.sh down` (Steve2 through its own clone and instance), once, and starts a new idle clock.
- **a-refused-stop-waits-and-is-named.** A `down` that refuses (a holder uses the game) is logged with its words and is
  not asked again before `RETRY_S`.
- **the-lanes-own-guard-does-not-refuse-its-stop.** `rw_game.sh down` takes its own RUNNER host guard, and the stop under
  that guard passes: `game_instance.bridge_refusal` passes a process that drives under the game's live take it inherited
  (`own_take`). A job's or a helper's live guard on the game still refuses the `down`. Measured 2026-11-26: 7 refusals and
  0 stops in `tick.log`, each one the script's own guard (RIMMANDRAKE_UNBLOCK_IDLE_STOP_OWN_RUNNER_REFUSES_SEVEN_TIMES).
- **the-next-job-starts-the-game.** No code here: the worker's load (`rw_game.sh init && up --wait`) starts a stopped
  game, as it does after every reboot.

- **a-swollen-game-is-looked-at-every-five-minutes-and-named.** The tick asks Guardian for each game's private memory and
  writes `QHOME/steve_game_sizes.json` (in `~/rm/dispatch`, the clone that a timer keeps on verified code): each game's size, or the cause when the look failed. A failed look is never a size.
- **a-held-swollen-game-is-reported-never-ended.** A game that anybody holds is only reported; the alarm
  `OPS_STEVE_GAME_SWOLLEN_RESTART` names it, and the holder restarts it between two jobs.
- **a-free-swollen-game-is-ended.** A game over the size that nobody holds, and that is the same process the look
  measured, is stopped through `game_instance.stop`. A game whose holder cannot be read is not ended.

## LIMITS

- `SWOLLEN_GB` 16 GB of private memory. Danger: one session took 23.9 GB on 2026-12-14 and grew 0.4 GB a minute; four
  such games leave Windows no memory, and all of the games slow or end. Evidence for 16: the games of 2026-12-22 held 3.3 to 3.7 GB,
  and the Dec 14 tier-list games 2.2 to 3.5 GB, so 16 is more than 4 times a normal game.
- `SIZE_EVERY_S` 5 min. Danger of a longer time: at 0.4 GB a minute, 5 min is 2 GB of growth.

- `IDLE_STOP_S` 30 min. Danger of a shorter time: the next job pays one cold start (262 s on Steve1,
  J20261125T200030Z-271675.a1, 2026-11-25). Evidence for 30 min: 18 of 458 gaps between jobs in the 7 days to
  2026-11-25 were longer than 30 min, and the 8 longer than 1 h held 51 game-hours (testq done records).
- `RETRY_S` 30 min. Danger: a `down` refused every minute while a helper drives the game.
- The ssh call's deadline is the `call` class of `time_budget.py`: a hung ssh would hold the tick.

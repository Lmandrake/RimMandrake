# BOUNDARY: the clock gate, the one owner of how much game time a live test spends, and the chunk advance through jawa/safe_advance (clockgate.py), Design Version 0.1.0

Code: `src/RimMandrake/Utils/modcheck/clockgate.py`. Tests of the same names:
`src/RimMandrake/Utils/modcheck/selftest_clockgate.py`. Item: `HARNESS_REPAIR_CAUSE_CD195767_2`.

The failure that wrote this page (testq job `J20261212T013227Z-85faf6`, Pyrelands on Steve1, 2026-12-12 UTC): the row
`blackrain_wash_vs_clear_patch` asked jawa/safe_advance for a 1500-tick chunk with a 150000 ms wait. The RimBridge SDK
ends every tool call at its 60000 ms operation window (safe_advance declares no `_rimBridgeTimeoutMs`). The chunk had
stepped 489 ticks at 60 s; the cut reply carried the bridge's game-state dict and no advance state. The harness raised it
as `safe_advance {...} after None of None tick(s)`, the chunk's own deadline never applied, and the game's advance was
left running with nobody to cancel it. The row read UNMEASURED with no cause a reader could act on.

The question: how does a live test move the game clock by an exact number of ticks, safely, whatever the game's speed?

Offline simulation: yes. The gate is pure over a `session` with `call(tool, **params)`; the selftest drives it with fake
bridges, one of which ends calls at the SDK's 60000 ms window and steps the game at a set rate on a fake clock.

## ACCEPTS

- **a-session.** Any object with `call(tool, **params) -> dict`; `tools` (a set) when the caller has a tool census,
  else one `jawa/safe_advance action=status` call decides whether the governed path exists.
- **a-chunk.** `advance_chunk(session, ticks, ..., timeout_ms=None)`: one chunk of at most `SAFE_CHUNK_MAX` ticks.
  Its deadline is `timeout_ms`, or `max(60000, ticks * 100)` ms (10 ticks per second; the run of the sighting stepped
  its 93 chunks at about 170 ticks per second).

## PROMISES

- **measured-ticks-charged.** `step()` charges the ticksGame delta it measured, never the ticks it requested, and
  records the overshoot.
- **refuses-before-spending.** A request over the remaining budget is refused before the clock moves.
- **governed-chunks.** With jawa/safe_advance present, game time moves in safe_advance chunks; without it, through the
  legacy `rimworld/step_game_ticks`; a stopped advance raises `GovernorStop`, a surprise abort and never a FAIL.
- **chunk-outlives-bridge-window.** A chunk slower than the SDK's 60000 ms window still finishes: the start call waits
  at most `START_WAIT_MS` (45000 ms), then `action=status` polls follow the same advance (the same `tickFrom`) until it
  ends. A chunk still running at its deadline is cancelled, and the `GovernorStop` names executed of requested, the
  wall seconds, the ticks per second, `stepMs` and the frames. The SDK's cut reply is read as "the advance may still
  run" (`window_cut`), never as a stop.
- **benign-stops-resume.** A stop by a downed wild animal, the test's own spawned fixture arriving, or a disturbance the
  row declared resumes for the rest of the chunk, and each resume leaves a note in `BENIGN_STOPS`; a colonist's or a
  critical actor's stop stands. A stop found by status polling carries no triggers, so it is never resumed.

## DOES NOT SURVIVE

- A game whose companion ends the advance itself: the companion stops a run after 4 x its start wait (180 s at
  `START_WAIT_MS`). A chunk of more than 1800 ticks that is slower than 180 s ends there as `aborted`, with the
  companion's reason, before the chunk's own deadline.

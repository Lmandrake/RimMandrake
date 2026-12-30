# Boundary: the live acts that sat inside the old pipeline

Code: `src/RimMandrake/rimflow/upkeep.py`, `src/RimMandrake/rimflow/clone_level.py`, `sizes` and `free_minutes` of
`src/RimMandrake/Utils/game_instance.py`, `hold` and `keep_held` of `src/RimMandrake/Utils/timers_guard.py`. Tests:
`src/RimMandrake/rimflow/selftest_upkeep.py`, `src/RimMandrake/Utils/selftest_game_instance.py` (section `sizes`),
`src/RimMandrake/Utils/selftest_timers_guard.py`. Version 0.1.0. The parts and their callers: `census.md`, beside this page.

## ACCEPTS

- **the-clone-that-every-timer-runs-from.** The dispatch clone (`/home/mandrake/rm/dispatch`).
- **the-control-store.** Its Temporary Stops, `pipe off` rows and pauses.
- **guardians-games.** The processes, private memory and holders of the games on Guardian, read there in one call.

## DOES NOT SURVIVE (not promised)

- **a-lost-record-of-free-time.** When `free_since.json` is lost, the free time of each game starts again.

## PROMISES

- **upkeep-does-the-live-acts.** Every second beat of the metronome, `upkeep.py` brings the dispatch clone level with
  origin/main, lifts a Temporary Stop at its age-out, lifts a `pipe off` at its end condition, and closes a pause at its end.
  Danger: with the Maturation tick gone, every timer would run old code, and a stop of the user's would never end.
- **upkeep-one-fault-never-costs-the-others.** Each act runs although another failed, and the reading names each fault.
- **upkeep-a-blind-clone-is-unmeasured.** A clone that cannot be read gives no distance, never "level".
- **upkeep-stops-an-idle-or-swollen-game.** Each 5 minutes, a Guardian game that nobody holds is stopped when it holds more
  than 16 GB of private memory, or when nobody has held it for 30 minutes. A held game is never stopped. Danger: idle and
  swollen games take the memory of the runs (his order of 2026-11-25: "If you're not running the live game, kill them for the
  memory and simplicity."). A look that failed is a fault with its cause, never "no game".
- **upkeep-starts-what-waits.** While the hand queue holds a launch, its drain starts at most each 2 minutes; a pass over the
  tickets starts each hour. Each runs in a unit of its own, so a long one never holds the beat. Danger: a launch that was
  refused for room never starts, and an alarm's ticket stays open after the alarm read clear.
- **upkeep-starts-the-pages-pass-apart.** Each 5 minutes `review_pages.py` starts in a unit of its own, and each pass looks at
  Archmagi's memory (`design/specs/2026-12-30-archmagi-upkeep/`).
- **a-held-timer-stays-off.** A held timer is disabled, and the guard puts it off again whatever started it, until its
  condition ends. Then the guard starts it. Danger: on 2026-12-25 a reboot started four timers that a plain stop had held.

Offline simulation: yes. Temporary folders and stand-in calls; no live timer, store, clone or game.

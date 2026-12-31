# Polish for the headless test games (no ticket; fix when the file is next touched)

- `src/RimMandrake/rimflow/game_lock.py` `release`, the forced path: `_far_stop` runs after the lock is free, while
  `nomad_boundary.md` §no-hold-no-game-on-the-mac says that a release stops the game before the lock is free. A claim in that
  gap can meet the stop of the forced release.

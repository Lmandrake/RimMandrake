# BOUNDARY: NomadH1, a headless game whose process runs on the user's laptop, Design Version 0.1.0

Code: `src/RimMandrake/Utils/nomad_game.py` (the whole file: it runs on Archmagi and sends commands to Nomad), `src/RimMandrake/rimflow/game_names.py` (`HEADLESS`,
`RUNS_ON`, `runs_on`), `src/RimMandrake/rimflow/game_lock.py` (`query`, `claim`, `release`, `run`),
`src/RimMandrake/Utils/game_instance.py` (`launch`, `stop`, `procs`, `prepare`),
`src/RimMandrake/Utils/rimbridge_client.py` (the connect error of a game that runs on another machine).
Item: `RIMMANDRAKE_MAKE_NOMADH1_A_CLAIMABLE_HEADLESS_TEST_GAME_LOCK`, 2026-12-23. The user, 2026-12-23 8:27 PM PST, asked
for test games on Nomad. The trial that measured the game: `NOMAD_TRIAL.md` beside this page. Each promise has a test of
its name in `src/RimMandrake/rimflow/selftest_nomad_game.py`.

NomadH1 is a game of Archmagi for every program: its letter is `j`, its bridge key `archmagi.j`, its port 5183, its folder
`<instances root>/j` on Archmagi with its lock, its log, its mods, its settings and its saves. Only the process runs on
Nomad: the container `nomadh1` in the Colima profile `rimtest`. A start copies the folder to Nomad; a stop copies the
settings and the saves back.

## THE WORDS

- **the keeper**: the one process on Archmagi for each start. The keeper holds one ssh connection to Nomad, which carries the
  bridge port, the log and a sign of life every 30 s.
- **the guard**: a small shell script on Nomad. The guard stops the container and the profile when the sign of life stays the same
  for 10 minutes. The time that the Mac sleeps does not count.

## ACCEPTS (the only inputs this is built for)

- **one-game-on-one-mac.** The one container `nomadh1` in the profile `rimtest` on the ssh host `nomad`.
- **claims-from-wsl-on-archmagi.** The start and the stop run under WSL Python on Archmagi. A bridge call works from WSL
  Python and from Windows Python.

## DOES NOT SURVIVE (not promised)

- **a-sitting-while-the-mac-sleeps.** The bridge connection ends when Nomad sleeps or changes its network. A run loses that
  sitting. The game may answer again when Nomad comes back within the guard's 10 minutes.
- **a-save-made-in-a-sitting-that-nomad-took-away.** A save or a setting that the game wrote is copied back at the stop. When
  Nomad does not answer at the stop, the copy on Archmagi stays as it was before the start.
- **a-file-name-in-another-letter-case.** The container's file system tells `Texture.png` from `texture.png`; Windows does not.
  A file that only NomadH1 does not find can be such a name.

## PROMISES (each one is owed a test of the same name)

- **nomadh1-is-claimed-by-name-and-never-by-any.** `claim`, `query`, `wait` and `release` take the name NomadH1 through the
  lock `<instances root>/j/DRIVER_LOCK.json`. No `--any` claim, no list of windowed games and no job of the test lane (`testq.py`) gets NomadH1.
- **a-nomad-that-does-not-answer-reads-could-not-look.** With NomadH1 free and Nomad away, `query NomadH1` says COULD NOT LOOK
  with exit 2, and `claim NomadH1` is refused with exit 2 and takes no lock. `query all` keeps the exit of the other games.
  Danger: a run waits on, or reports a failed test from, a laptop that is closed.
- **a-held-game-says-that-nomad-went-away.** While a run holds the game and the keeper has no connection, `query` still says
  HELD, and adds since when Nomad does not answer. `game_instance.py stop` and `pid` then say BLIND, never "not running".
- **a-start-needs-the-callers-own-hold.** `game_instance.py launch NomadH1` is refused when no live run holds the game, or when
  another run holds it. Danger: nothing would stop a game that nobody holds.
- **a-start-of-another-rimworld-version-is-refused.** `Version.txt` of NomadH1 must have the same first line as the install on
  Archmagi, which Steam updates. The refusal names the page that says how to get the new files.
- **a-start-copies-only-what-changed.** A start sends each file whose size or time differs, deletes each mod file that Archmagi
  no longer has, and sends no other file. The lock, the log and the bridge password never go into a listing or a message.
- **the-log-is-a-file-on-archmagi.** `<instances root>/j/Player.log` grows while the game runs, goes on at the right byte
  after a lost connection, and is whole after the stop.
- **a-stop-brings-back-what-the-game-wrote.** A stop copies back each setting and save that the game wrote, but never over a
  file that Archmagi changed after the start.
- **no-hold-no-game-on-the-mac.** A release stops the container and the profile before the lock is free. When the holder's
  process dies, the keeper does the same. When a release cannot reach Nomad, the lock is free all the same, and the line says
  that the guard stops the game.
- **the-guard-stops-the-game-when-archmagi-is-gone.** The guard stops the container and the profile when no sign of life comes.
  The guard of an earlier start leaves a later start alone. Danger: the game keeps up to 12 GB of the user's memory for nobody.
- **only-the-profile-rimtest-is-touched.** Every `colima` and `docker` command that this code sends to Nomad names the profile
  `rimtest`. Danger: the profile `default` holds the user's own tailscale container.

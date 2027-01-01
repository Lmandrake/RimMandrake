# BOUNDARY: NomadH1, NomadH2 and on, headless games whose processes run on the user's laptop, Design Version 0.2.0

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

NomadH2 is the same with the letter `k`, port 5184, the container `nomadh2` and the profile `rimtest2`, and so on: each game has
the next letter and port, and a virtual machine, a container, a keeper and a guard of its own. `game_names.HEADLESS` lists the
games. The user asked for as many as Nomad carries (2026-12-24); `NOMAD_TRIAL.md` §How many games Nomad carries has the readings.
The promises below say NomadH1 and hold for each of them.

## THE WORDS

- **the keeper**: the one process on Archmagi for each start. The keeper holds one ssh connection to Nomad, which carries the
  bridge port, the log and a sign of life every 30 s.
- **the guard**: a small shell script on Nomad. The guard stops the container and the profile when the sign of life stays the same
  for 10 minutes. The time that the Mac sleeps does not count.

## ACCEPTS (the only inputs this is built for)

- **the-games-of-one-mac.** The games of `game_names.HEADLESS` that `RUNS_ON` places on Nomad, on the ssh host `nomad`.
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
  lock `<instances root>/j/DRIVER_LOCK.json`. No plain `--any` claim, no list of windowed games and no job of the test lane (`testq.py`) gets NomadH1.
- **any-headless-takes-the-first-free-one.** `claim --any --list headless` and `wait --any --list headless` take the first free
  headless game of this machine whose install is complete, and name it. Danger: five runs waited for NomadH1 by its name.
- **each-game-on-nomad-has-a-machine-a-port-and-a-keeper-of-its-own.** No two games share a letter, a port, a profile, a container,
  a lease or a guard. The end of one, by a release or by its guard, leaves the others running. The first start of a game takes
  its files from a game that is up on Nomad; it reads that game's volume and changes nothing there. NomadH1 keeps the names of
  2026-12-23, because older copies of these tools still run it.
- **the-home-network-is-used-only-while-it-reaches-nomad.** A start asks Nomad for its address on the home network, and each later call
  goes there while that address takes a connection; the host key must be Nomad's all the same. When it fails, the same call goes
  the usual way of `ssh nomad`, and the address is forgotten until the next start. Danger: the usual way is a relay with 1 to 2 MB/s,
  so a deploy of 188 MB took 5 minutes; and a laptop that moved must not be missed.
- **an-installed-game-has-the-files-and-no-runs-work.** `nomad_game.py install NomadH2` makes the folder on Archmagi from NomadH1's:
  the game, the bridge and the Workshop mods, and no mod or save of a run. Again after an update, it brings the new files and
  leaves the deployed mods. A held game is refused.
- **a-nomad-that-does-not-answer-reads-could-not-look.** With NomadH1 free and Nomad away, `query NomadH1` says COULD NOT LOOK
  with exit 2, and `claim NomadH1` is refused with exit 2 and takes no lock. `query all` keeps the exit of the other games.
  Danger: a run waits on, or reports a failed test from, a laptop that is closed.
- **a-held-game-says-that-nomad-went-away.** While a run holds the game and the keeper has no connection, `query` still says
  HELD, and adds since when Nomad does not answer. `game_instance.py stop` and `pid` then say BLIND, never "not running".
- **a-game-that-its-run-restarts-is-never-called-away.** A run stops and starts its own game for minutes at a time, to load other
  mods. `query` and `nomad_game.py state` then say that its run stops or starts it now, never that Nomad does not answer.
  Danger: on 2026-12-31 three healthy games read "Nomad does not answer since 09:21", the time at which the ended connection had
  come up, and a worker was sent to repair them.
- **a-held-game-that-ended-says-so.** When the container of a held game ends and nobody stopped it, `query` and `state` say within
  one sign of life (30 s) that the game ended, and give the launch that starts it again. When Linux ended the game because its
  virtual machine had no memory left, they say that (NomadH1 three times on 2026-12-31, a run that made many maps). The hold stays the run's, and no program
  starts the game for the run: the run must know that its map is gone. A keeper that died is named as the cause too.
- **a-log-reader-that-ended-alone-is-opened-again.** When docker drops the reader of the log while the game runs, the keeper opens
  a new connection, and the log goes on at the right byte.
- **a-start-needs-the-callers-own-hold.** `game_instance.py launch NomadH1` is refused when no live run holds the game, or when
  another run holds it. Danger: nothing would stop a game that nobody holds.
- **a-start-of-another-rimworld-version-is-refused.** `Version.txt` of NomadH1 must have the same first line as the install on
  Archmagi, which Steam updates. The refusal names the page that says how to get the new files.
- **a-start-copies-only-what-changed.** A start sends each file whose size or time differs, deletes each mod file that Archmagi
  no longer has, and sends no other file. The lock, the log and the bridge password never go into a listing or a message.
- **a-scene-run-reads-its-trace-from-nomad.** `s.run` of the scene library gets the rows of its run from the container while the game
  plays, only what is new at each look, and into a temporary folder. A Nomad that does not answer is `COULD_NOT_LOOK`, never an
  empty trace. Danger: each recorded run on a Nomad game played its ticks and then faulted.
- **a-trace-of-an-earlier-sitting-is-never-sent.** A stop brings back the traces and log copies (`JawaBench/tps`) of its sitting. A
  start sends none and deletes none on Nomad, where the game deletes old ones by its own rule. Danger: each start sent all of
  them again, 2,035 MB for NomadH3 (2026-12-31): minutes with no bridge, on a disk of 12 GB.
- **a-full-disk-ends-the-launch-wait-with-its-cause.** While `launch --wait` waits, it reads the free room of the game's disk every 10 s
  and looks in the log for "No space left on device". A full disk ends the wait within a minute with exit 1, and the text gives the
  free room, the size of the texture cache and the repair. Danger: the log on a full disk cannot grow, so NomadH6 waited 14 minutes
  for a port line that could not come (2026-12-25).
- **a-start-with-little-room-deletes-the-texture-cache.** A start that finds less than 4 GB free on the game's disk deletes
  `/rw/save/TextureCache` before the copy, and its line says so. No save and no game file is deleted. The game makes the cache again.
- **a-start-on-a-full-disk-restarts-the-machine-and-goes-on.** A full disk refuses every new container, and the step that makes
  room runs in one. The start then stops the game's virtual machine and starts it, so its disk grows to the size in `VM`.
- **a-start-never-fills-the-disk.** A start sends nothing that `walk_port.py` set aside (`_WalkPortAside`), deletes the old files there
  before it sends the new ones, and leaves the oldest saves on Archmagi when game, saves and texture cache do not fit together on the
  disk; its line says how many, and a `touch` of a save sends it. Danger: the 12 GB of NomadH1 were full at a start and the copy
  failed (2027-01-01). No save is ever deleted on Archmagi.
- **a-full-disk-of-full-size-is-freed-from-outside-docker.** When no container can be made, the start deletes the texture cache through
  the virtual machine itself before it restarts it. Danger: a disk that already has the size in `VM` does not grow, so the restart
  alone freed nothing.
- **a-start-on-a-machine-with-no-docker-restarts-it-and-goes-on.** A virtual machine that booted with a full disk runs with no
  docker engine, so its state cannot be read. The start then stops that virtual machine and starts it, and says so. Danger:
  NomadH2 read "could not look" for 4.5 hours and no start could reach the step that grows its disk (2026-12-28).
- **the-log-is-a-file-on-archmagi.** `<instances root>/j/Player.log` grows while the game runs, goes on at the right byte
  after a lost connection, and is whole after the stop.
- **a-stop-brings-back-what-the-game-wrote.** A stop copies back each setting and save that the game wrote, but never over a
  file that Archmagi changed after the start.
- **no-hold-no-game-on-the-mac.** A release stops the container and the profile before the lock is free. When the holder's
  process dies, the keeper does the same. When a release cannot reach Nomad, the lock is free all the same, and the line says
  that the guard stops the game.
- **the-guard-stops-the-game-when-archmagi-is-gone.** The guard stops the container and the profile when no sign of life comes.
  The guard of an earlier start leaves a later start alone. Danger: the game keeps up to 5 GB of the user's memory for nobody.
- **only-the-profile-rimtest-is-touched.** Every `colima` and `docker` command that this code sends to Nomad names the game's own
  profile (`rimtest` for NomadH1); a first start also reads from another game's. Danger: the profile `default` holds the user's own tailscale container.

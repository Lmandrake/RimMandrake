# BOUNDARY: idle play, the filler of the idle headless games, Design Version 0.1.0

Code: `src/RimMandrake/Utils/idle_play/builds.py`, `src/RimMandrake/Utils/idle_play/owners.py`, `src/RimMandrake/Utils/idle_play/plan.py`,
`src/RimMandrake/Utils/idle_play/game.py`, `src/RimMandrake/Utils/idle_play/play.py`, `src/RimMandrake/Utils/idle_play/fill.py`.
Tests: `src/RimMandrake/Utils/selftest_idle_play.py`. Units: `src/RimMandrake/Utils/systemd/rm-idle-play.{service,timer}`.
Line: `RIMMANDRAKE_PLAY_ALL_FINISHED_MODS_TOGETHER_ON_IDLE_GAMES`.

It plays every finished mod for days on a headless game that nobody uses: each mod alone on its small list, then all of them on one
list, then the pairs that own one thing twice. It finds what breaks when the mods meet, before the user does. It makes no model
call, looks at no picture, changes no mod and tunes no number.

Offline simulation: yes. The plan, the load order, the log reading, the lock's rules and the pages are functions of records, and the tests
run them on small repositories and records. A play itself needs a live headless game; its evidence is the rows.

## Words

- A **cell** is one play that the plan wants: a kind, a list of builds, a biome and a number of days. Its key holds every folder and tree
  of the list, so a new build of a mod is a new cell and an old reading stays valid for its version.
- A **lane** is one unit that plays cells one after another on one game.

| kind of cell | list | days |
|---|---|---|
| without | each list of `alone` without its mod, before all others, on the temperate forest | 3 |
| alone | one finished mod with what it needs, on each home biome of its own (at most three), else the temperate forest | 10 |
| again | the same, once more, when the first play showed an error that is not a loading error | 10 |
| together | all finished mods, on `RM_Stillsand`, `RM_Greentide` and `RM_TheRot` | 10 |
| pair | two mods that own one thing twice, the heaviest pair first | 5 |
| part | a part of the whole list, halved again and again, for an error that no mod shows alone | up to the day of the error |

## ACCEPTS

- HanSolo builder runs in the git of `~/hansolo` with a `DONE` file now or earlier, and the mod folders of RimMandrake `origin/main`.
- The headless games `NomadH3` to `NomadH6` (files on Archmagi, process on Nomad) and `SteveH1`, `SteveH2` (Guardian), through
  `game_lock.py run` and HanSolo's frozen tools, whose client refuses an advance past 10 game days.
- `./pipe off family:idle_play` is the off switch.

## PROMISES

- **a-build-is-a-commit.** The program plays the files of the commit that held `DONE`. An edit in the live folder of a run never reaches a play.
- **together-plays-the-newest-copy.** Of a folder that several runs carry, the whole list has one copy: the shared engine run's for a
  shared folder, else the newest of the folder's own run and main, else the newest copy of all. The version says which is newest; the
  time of the last change decides only between equal versions.
- **the-load-order-keeps-what-the-mods-ask.** A mod loads after what it names. A ring of asks breaks only inside the ring. What mods ask of Baroque
  Biomes holds too: an empty mod with its id stands after its parts.
- **the-next-missing-cell-plays.** Each cell plays until it has one whole play, at most two tries. A play that was given back is no try.
- **a-fault-is-proved-twice.** A page of findings holds an error only when two plays of the same build show it, or the error comes while the
  list loads. An error that the list shows without the mod is never on it, and no page is written before that list has played.
- **a-page-reaches-its-run.** The page of a finished build lies in `outbox/findings/<Mod>.md` and in the inbox of the run that made it. A run has
  at most one unread page, and the same faults of the same build come once.
- **a-list-that-starts-no-game-is-a-reading.** A new game that fails is started again, up to eight times, because a fault may
  hang on what the first people drew; the row keeps the exceptions of the failed starts, and each counts as a fault. When all eight fail,
  the row says `NO NEW GAME` with the exception. That is no fault of the machine, and the cell is not played again.
- **the-mods-behind-a-shared-fault-are-found.** Halving the list ends at a smallest set that shows the error.
- **the-games-own-list-names-the-double-owners.** After a whole-list play, the pairs come from the Harmony list of the running game. The source
  says only what a patch does there.
- **the-twins-are-found-by-a-python-with-no-lxml.** HanSolo's `def_twins.py` runs in `/usr/bin/python3`, whatever Python the timer uses; a look that
  failed raises with its cause.
- **a-waiting-run-gets-the-game.** A lane asks the lock's queue at each game day's end, and gives the game back at that stop.
- **a-held-game-is-never-taken.** A lane starts only on a game of its two lists that nobody holds and nobody waits for.
- **the-game-goes-back-as-it-was.** At its end a lane puts back the game's own mod list and the mod folders that it had moved aside. When a lane
  died, the next one never writes the old list over one that another run has written since.
- **his-laptop-comes-first.** No further lane starts on Nomad at a 5-minute load of 10 or more, or with 15 GB of free disk or less, or beside another
  lane while the user is at the laptop. A lane that ends a play under one of these conditions stops.
- **no-play-passes-ten-days.** One colony plays at most 9.75 days and its timing, by the user's rule against long waits.
- **a-look-that-failed-says-so.** A laptop, a lock, a store or a machine that does not answer reads `COULD NOT LOOK`, the tick exits 1, and no lane starts.
- **only-new-rows-come-over.** A tick brings over the rows of Guardian that are not here yet, compressed, so its time does not grow with the rows
  already here. A file there that was begun anew comes whole, and a row whose line has not ended stays there.
- **both-machines-play-different-cells.** Guardian gets named cells, and they stay out of Archmagi's lanes for three hours or until their rows come.

## DOES NOT SURVIVE (not promised)

- **a look.** The builds have blank pictures of the same size, so nothing here says that a mod looks right.
- **a missing third-party mod.** A mod that the machine does not have is named in the row (`missing`), and what depends on it is not played.
- **a patch of a method whose type name the source does not name.** The row of `patches.json` says how many patched methods the game has and how many were read.
- **a rare fault.** One raid, one save and ten days show what comes often.

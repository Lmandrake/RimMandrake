# RIMMANDRAKE_PROVE_DONOR_MUTATOR_PORTS_LOAD_IN_RUNNING_GAME

Replaces `DONOR_MUTATORS_MIGRATE_TWENTY_TWO_CAME_HOME` (filed 2026-10-19 on the owner's words "Reproduce the
mutators into our own code, then proceed with deprecation of the donors."). Its code is built (1ceb1c7bebfa). Its two
owed criteria named work that is void today:

- A1 asked for a fresh DefDump with the shortHashes predicted in `port_table.md`, and A2 asked that a renamed copy of the
  canonical save load. Both served the save copy of 2026-10-19. The canonical start is now
  `ASHKARR_DEV_START_2026-10-21_REPAINT.rws` (`infrastructure/state/CANONICAL_SAVE.md`), R3 re-stamped, and a game that
  loaded the ports wrote R3. So R3 already carries the port names (RM_TarLakes, RM_MagmaticQuagmire, RM_QuicksandPits,
  RSW_Sarlacc, RSW_DeadSarlacc, read 2026-11-26).
- A2 also asked for a new map on a vent or tar tile. The vent ports reuse vanilla's layout and game conditions, so a
  map scene would test vanilla (the check's own `cheaper_why`).
- The old title said 20 mutators. The death pall port was dropped on 2026-10-19 (owner: "No death pall, freezing vents
  are ok."), so 19 mutators and 3 landmarks remain.

## spec

Run the built live check on a game whose loaded list holds `mandrake.rm.biomes` (EnvironmentalHazards, TheRot,
TheSump and Pyrelands are composed into it and have no package id of their own) and `mandrake.rsw.swbestiary`:

    python.exe src/RimMandrake/EnvironmentalHazards/live_retired_mutator_ports.py

with `RM_DATA_ROOT` set, under `python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "<what>" -- <command>`.
It reads the running game: every port of `design/RimMandrake/retired_mutators_port_map.json` resolves as its own type
(a vanilla control, TileMutatorDef/Caves, must resolve too), and the game's Player.log holds no
`Config error in <port>` line. Any free game will do (CLAUDE.md §There are several live games).

Predicted refusals, and their repair:
- the game runs a list without those two packages: exit 2 (COULD NOT LOOK). Load a small list that holds both. The
  check is not a mod's walk: no full list is needed.
- the game runs RimWorld 1.7: the check reads defs and a log, which 1.7 does not change for these types. The log's place
  moves on 1.7 (design/specs/2026-12-03-rimworld-1-7-move/strategy.md, about 50 files name the old Player.log place).
  The script takes its log from `rimbridge_client._player_log_candidates()` and prints `UNMEASURED: no Player.log of
  the running game found` when none is there. If that is the reading, repair the candidates in `rimbridge_client.py`
  for the 1.7 place, test first.

## criteria

Acceptance test: `python.exe src/RimMandrake/EnvironmentalHazards/live_retired_mutator_ports.py` exits 0 on a running
game that loads both packages. Exit 1 is a failure of the ports; exit 2 is no reading, never a pass.

## refs
file: src/RimMandrake/EnvironmentalHazards/live_retired_mutator_ports.py
file: design/RimMandrake/retired_mutators_port_map.json
file: design/RimMandrake/retired_mutators_port_2026-10-19.md

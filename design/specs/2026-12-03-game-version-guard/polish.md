# polish: the RimWorld version guard

Findings of the fresh read of ec9d4a97 (sealed 2026-12-04T01:30Z) that have no concrete case in ordinary operation
today. Each line names its risk. None is a ticket.

- `infrastructure/stevedesktop/rw_game.sh` `up`: risk: the version is read before `steam_up` starts Steam; a Steam that
  updates a 1.6 game in the seconds between would let the old exe name fail at Start-Process (no wrong version runs:
  1.7 has no RimWorldWin64.exe). Repeat `game_version.py refuse a` after `steam_up` when a 1.6 Steam-managed game exists
  again.
- `src/Directory.Build.props`: risk: a build given `/p:RimWorldExpectedVersion=<x>` (or that environment variable)
  chooses assemblies of `<x>` while `game_version.py` reads the file's element. Nothing passes it today; it is the hook
  the red reading of 2026-12-03 used.
- `src/RimMandrake/Utils/game_paths.py` `game_data`: risk: an install that reads the expected version but has no `Data`
  folder is returned as is (kept so that fake installs in tests read as before); a real install always has `Data`.
- `src/RimMandrake/Utils/stone_buildstats.py`: risk: `RM_RIMWORLD_DATA` set by hand to a 1.7 `Data` is read without the
  guard. The variable is a deliberate override.
- `src/RimMandrake/Utils/game_versions.json`: record: no test reads the shipped file; a test that pinned its lines would
  pin a ruling that the Conductor changes, so none is owed.
- `src/RimMandrake/Utils/selftest_game_version_guard.py`: risk: a game kept on another version is tested only through
  `game_version.py refuse`; `game_instance.launch` could ignore the per-game setting and the suite would stay green.
  Repair: run both ArchBig exception cases through the fake world's launch (fresh read of 8f73028b00, test gap).

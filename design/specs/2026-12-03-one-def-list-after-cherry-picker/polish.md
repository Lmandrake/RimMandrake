# Polish: one def list after Cherry Picker

- `src/RimMandrake/Utils/game_defs.py` read_ours: since 9b4a55ff, `def_index_build.file_defs` raises OSError on a file
  that cannot be read, and read_ours does not catch it, so `GameDefs.ask()` raises instead of answering UNMEASURED (the
  class promise: "a part that cannot be read makes every answer that needs it UNMEASURED"). risk: one broken link or
  locked XML under `src/<tier>/<Mod>/Defs` makes every accessor call (scene library, validate_patch, the lint) raise.
  A worked repair and its test (list the file, turn RETIRED or ABSENT into UNMEASURED with the file named; test
  `an-unreadable-mod-file-is-unmeasured`) was dropped as a conflict with 9b4a55ff; its patch is in the closing note of
  RIMMANDRAKE_REPAIR_STANDING_REDS_ON_MAIN_EVERY_PUBLISH_REREADS.

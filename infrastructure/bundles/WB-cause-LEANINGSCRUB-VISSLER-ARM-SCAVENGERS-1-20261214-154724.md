# WB-cause-LEANINGSCRUB-VISSLER-ARM-SCAVENGERS-1-20261214-154724

State: done. 1 member, 1 fixed.

- `HARNESS_REPAIR_CAUSE_8B4ECB27`: class HARNESS (REAL). testq J20261214T152616Z-a5ee84.a1 died INVALID/LOAD on
  `BLIND: cannot read the command line of game pid [43380]`: Steve3's graceful stop (15:31:44-54Z) left its closing game
  with an empty command line while Steve2's launch wait read the shared process list; Steve2's own game (pid 43004) ran on.
  Fix a388ea8eba + 94cea20754: `game_instance.games()` keeps the owner of each (pid, creation time) its process read;
  a never-read empty command line still blinds. Test `src/RimMandrake/Utils/selftest_game_instance_other_closing.py` red
  before, green after; mutants `closing_game_forgets_its_owner` and `unread_game_gets_any_owner` caught. Fresh read
  repair b0805ee157. Re-run J20261214T165029Z-32c086 at 94cea20754: DONE, 9 PASS, `retest.py passed` exit 0; negative
  control on the old job exit 1.
- No ticket: 93b3d59af1 gives testq stable cause keys for a game-list BLIND (`DELIVERY: game_list_blind`) and for a 1.7
  or named game that would not start (`game_would_not_start` read only RimWorldWin64); fresh read repair 16d54fcf99.

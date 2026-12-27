# WB-cause-LEANINGSCRUB-VISSLER-ARM-SCAVENGERS-1-20261227-053745

State: done. 1 member, 1 fixed.

- `HARNESS_REPAIR_CAUSE_0B3F6FA7`: class HARNESS (REAL). testq J20261227T032701Z-6f1069.a24 died INVALID/LOAD on
  `BLIND: cannot read the command line of game pid [79192]`: SteveH1's game was closing for a reload (its log header names
  pid 79192) while Steve1's `rw_game.sh up --wait` listed the games. Each look of `rw_game.sh` is a new process, so the
  memory added by `HARNESS_REPAIR_CAUSE_8B4ECB27` was empty. Fix: `game_instance._log_owner` reads the owner in the
  closing game's own RimWorld 1.7 log header (same pid, started at or after the process's creation). Test
  `src/RimMandrake/Utils/selftest_game_instance_other_closing.py`: 5 cases red before, green after; four new mutants in
  `selftest_second_game_mutants.py` caught. Landed 1c54a8e9e4 and 9333fc40fd; fresh read sealed, its repair
  70b4299cdf tightened three selftests. Re-run J20261227T060403Z-9628b2 at 70b4299cdf on Steve3: DONE, 8 PASS,
  `retest.py passed` exit 0; negative control on J20261227T032701Z-6f1069 exit 1. No game was seen closing during that
  re-run, so the log-header read itself is proven by the selftest and by a read of the real log of pid 79192 (owner h).

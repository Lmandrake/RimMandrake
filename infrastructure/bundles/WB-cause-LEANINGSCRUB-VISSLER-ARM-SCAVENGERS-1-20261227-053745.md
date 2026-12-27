# WB-cause-LEANINGSCRUB-VISSLER-ARM-SCAVENGERS-1-20261227-053745

State: fix landed, re-run owed. 1 member.

- `HARNESS_REPAIR_CAUSE_0B3F6FA7`: class HARNESS (REAL). testq J20261227T032701Z-6f1069.a24 died INVALID/LOAD on
  `BLIND: cannot read the command line of game pid [79192]`: SteveH1's game was closing for a reload (its log header names
  pid 79192) while Steve1's `rw_game.sh up --wait` listed the games. Each look of `rw_game.sh` is a new process, so the
  memory added by `HARNESS_REPAIR_CAUSE_8B4ECB27` was empty. Fix: `game_instance._log_owner` reads the owner in the
  closing game's own RimWorld 1.7 log header (same pid, started at or after the process's creation). Test
  `src/RimMandrake/Utils/selftest_game_instance_other_closing.py`: 5 cases red before, green after; four new mutants in
  `selftest_second_game_mutants.py` caught.

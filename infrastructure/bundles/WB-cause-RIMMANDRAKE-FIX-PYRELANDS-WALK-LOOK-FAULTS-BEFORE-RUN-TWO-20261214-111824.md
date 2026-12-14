# Work bundle WB-cause-RIMMANDRAKE-FIX-PYRELANDS-WALK-LOOK-FAULTS-BEFORE-RUN-TWO-20261214-111824 (cause:RIMMANDRAKE_FIX_PYRELANDS_WALK_LOOK_FAULTS_BEFORE_RUN_TWO)

## Members
- `RIMMANDRAKE_RECORD_PYRELANDS_WALK_LOOK_JUDGE_MISREADS`: class REAL. Both judge misreads recurred in the re-look on build cbf00b0ae5 (vanilla Fire "placeholder sticker icons" 3 of 3; furnace-beast and ashwallow "no outline, unlike the ullai" 2 of 3) and held the walk NOT READY. Split 9b188a698f.

## Outcome (2026-12-14)
- Facts verified: Pyrelands and Ignition patch no Fire graphic (Ignition Fire.cs drives vanilla Fire things); station 6 tile t10_x60_z62.png viewed: vanilla flames. art_judge_brief.md B1a: the ullai alone carries a medium black outline, by the user's pick of 2026-11-23.
- Fix 590a958abe05: walk_look.py BRIEF names the base game's fire as ordinary art (count and place stay the LOOK line's; a ring or caption on a fire stays a thing); selftest_walk_look.py case t_the_brief_names_the_base_games_fire red, then green; boundary promise the-brief-names-the-base-games-fire. Pyrelands walk_stage.json station 2 LOOK line names the ullai-only outline.
- Reading: re-judge of arrival 3 stations 2 and 6, 3 passes (/mnt/d/ClaudeWork/scratch/rimmandrake/rejudge_pyrelands_misreads_20261214/walk_look.md): both misreads 0 of 3. Station 6 real defects still named 3 of 3 on a build that holds abb151c2f7: about eleven fires in a grid instead of one spark, uneven fire sizes, and the ring plus "Started from an unknown cause" caption on one fire. These are in walk_look_arrival_3.json for the Pyrelands steward.
- Sealed fresh read: /mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/590a958abe0514bfec56e92df9dc4fe9e491e9e7 (Codex); one test gap, repaired by the reader in 63b49856e1.

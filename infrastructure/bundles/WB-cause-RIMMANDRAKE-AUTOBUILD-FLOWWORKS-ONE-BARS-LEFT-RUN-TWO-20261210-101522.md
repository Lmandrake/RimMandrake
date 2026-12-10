# WB-cause-RIMMANDRAKE-AUTOBUILD-FLOWWORKS-ONE-BARS-LEFT-RUN-TWO-20261210-101522

State: run 1 (2026-12-10 02:16 to 07:30 AM PST) ended LEFT OPEN on a dated wait (until 2026-12-17). 1 member, still
open: its work is a census run of days on Archmagi, and the record lands when that run ends.

- `RIMMANDRAKE_RUN_FLOWWORKS_MUTATION_CENSUS_ON_A_LONG_UNIT`: class REAL. Split recorded (66a1697f1b): part "census
  record landed whole" (the record exists, state READ, mode sites, not dirty, one plant for each game-side file) and
  part "each named file answered" (each UNGUARDED file is named in `next_version/README.md`). Both checks are red
  until the record lands.
  - The first census run (Archmagi user unit `rm-fw-mutation-census`, started 02:08 PST at 49d0ff8619) could name no
    UNGUARDED file: 7 of 145 baseline commands were blind, and `read_plant` turns every plant with a blind command
    into COULD NOT LOOK. Plant 1 had run 1.5 h. Stopped at about 04:45 PST.
  - Causes and fixes (landed f5a002c672; the fresh reader's repair a80f901e5f; e269ce77e0):
    - 4 test-table rows missed a file in `reads` (pit_travel_tags, northstar selftest, freeze_big_map, hose_port):
      added; the offline-art row reads the art ledger shards, with a `whole_why`.
    - 2 tests need git (`selftest_tank_art_edges.py` `git show <rev>:<png>`, `selftest_weir_looks.py` `git rev-parse
      --show-toplevel`): the census copy is now a git repository that reads the clone's objects (`borrow_git`).
    - `validation_v2.py --offline` passed the 3600 s guard in the copy on D:: its mock selftest hashed the whole mod
      61 times (214,624 file opens). Now it hashes once a process: 198 s to 45 s on ext4, over 3600 s to 171 s on
      D:, the same 3,478 row readings. Red run recorded (`red_seen.json`, PY_VALIDATION_V2_OFFLINE).
    - The census now stops at the baseline when any command is blind (test
      `a-blind-baseline-stops-the-census-before-any-plant`, red first), and cleans its copy on SIGTERM (seen live).
    - An ext4 copy was tried and measured, then dropped: from ext4, winbuild rsyncs its stage onto D: on each stock
      run (about 80 s against 8-12 s in place on Archmagi's D:).
  - The second census run: Archmagi user unit `rm-fw-mutation-census`, started 06:14 PST at f5a002c672, cwd
    `/home/mandrake/rm/scratch/BENCH-rm-detached-bench-rimmandrake-autobuild-flowworks-one-bars/fw-census`, log
    `/mnt/d/ClaudeWork/scratch/fw_plan/census_unit_2.log`. Its baseline read all 145 commands rc=0 (2,734 s); plant 1
    (`FlowWorksDebugActions.cs`) read RED. 250 plants at up to about 50 minutes each.
  - Next (on or after 2026-12-17): if the unit has ended, copy `design/concepts/FlowWorks/version/mutation_census.json`
    from that clone into a clone, land it, and answer each UNGUARDED file (a cheap per-tick offline test, or an owed
    line in `design/concepts/FlowWorks/version/next_version/README.md`); then close. If it still runs, wait again.
    If it died, the log's `  -> READING` lines name the plants already read: run the rest with `--file` and merge.

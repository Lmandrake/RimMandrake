# WB-machine-SteveDesktop-20261213-144741

Members: OPS_STEVE_DIAGNOSE_INVALID_SHARE_UKDG (1).

- Class: REAL. The alarm read real state: invalid_class.py over Archmagi's testq/done since 2026-12-12T14:50Z gave 5
  INVALID of 16 jobs (0.312), all DELIVERY (MEASURED 2026-12-13 14:5xZ).
- Cause one, already fixed: 4 `wsl_interop_invalid_arg` deaths (05:20Z to 07:50Z), before bed9aa84c0 (08:28Z) and
  0614ae894d (10:31Z). Both commits are on origin/main and in both runner clones. selftest_steve_worker_wsl_interop.py
  is green. No interop death since 08:30Z.
- Cause two, fixed in this run: Steve2 admission read Steve1's game copy of the companion. Over 16 days, both
  `companion_stale` deaths were Steve2 jobs: J20261207T154015Z-2600a4 and J20261213T105331Z-d6ef53. Live reading:
  Steve1's game embeds 2d826387914a, the hash that d6ef53 wanted. Steve2's game and the inbox embed be5d72fdfbfb.
  So `unready_at` found the job's companion on SteveDesktop and admitted the job to Steve2, where it died at deploy.
  Fix: `companion_stage.probe(host)` reads the inbox and that game's own copy (STEVE2_GAME for Steve2). `admit`
  probes for its host, and the cancel of a tied job whose companion left origin/main now covers both games.
  Test: selftest_companion_stage.py, 2 FAIL before the fix, green after. Each of two mutants (probe without host;
  the old Steve1-only gate) gives 2 FAIL.
- Split recorded (6dc0ef9f1e).

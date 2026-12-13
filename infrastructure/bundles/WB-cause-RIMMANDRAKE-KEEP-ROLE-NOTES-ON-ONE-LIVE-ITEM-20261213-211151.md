# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261213-211151

System: cause:RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM. Members: 3. Worker seat BENCH, clone RIMMANDRAKE_FIX_TIP_CHECK_RED_62815681.det.
Each test below was re-run at origin/main f2b9beaef5, and the fault was planted again to see the reported red.

## RIMMANDRAKE_FIX_TIP_CHECK_RED_62815681

- Class: ALREADY FIXED. The tip check read `src/RimMandrake/rimflow/selftest_demand_line.py` red at 75d02e3c2eee in the case
  t_demand_line_lists_each_wait_with_its_end_event. Cause: from b2583087e9 on, the router hands away the fixture's
  bare JOB_CODEX_1 mark, which has no provider_user.
- Fix on origin/main: ba2781e313 (the fixture carries provider_user).
- Readings: the 75d02e3c2eee version of the test, run on current code: rc=1, the same assert. The test at ba2781e313: rc=0. At f2b9beaef5: rc=0.
- State: CLOSED at ba2781e313 (ledger ed94fc2848).

## RIMMANDRAKE_FIX_TIP_CHECK_RED_C59495C5

- Class: ALREADY FIXED. The tip check read `src/RimMandrake/rimflow/selftest_footer_prose.py` red on "It is" in the `--provider` help text of cli.py.
- Fix on origin/main: 2c4af20a47.
- Readings: with 2c4af20a47's cli.py hunk reverse-applied, the test gives the reported 2 FAILs (rc=1). At f2b9beaef5: rc=0.
- State: CLOSED at 2c4af20a47 (ledger b7c55e2f48).

## RIMMANDRAKE_FIX_TIP_CHECK_RED_592D46C9

- Class: ALREADY FIXED. 4950b719bf (the fresh reader's repair of 297f228386) faked shot() names ending `.png` in
  `src/RimMandrake/LeaningScrub/selftest_ripple_range.py`, and the media classifier read them as media. The tip check ejected the repair at 0243879c97.
- Fix on origin/main: cee4e7b3e2. The LeaningScrub acceptance run restored the repair with the shot() names `'shot:'+label`.
- Readings: with shot() set back to `label+'.png'`, `selftest_certificate_media_entry.py` gives the reported FAIL (rc=1). At f2b9beaef5: rc=0, and `selftest_ripple_range.py` rc=0.
- State: CLOSED at cee4e7b3e2 (ledger b321a6c92c). Bundle done.

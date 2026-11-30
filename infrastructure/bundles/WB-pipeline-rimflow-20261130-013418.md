# WB-pipeline-rimflow-20261130-013418 (pipeline:rimflow onboarding)

- State: finished. No step is left.
- Step A: 1 member sorted. RIMMANDRAKE_FAKE_LOAD_IN_PROSE_SELFTEST_PUBLISH_UNDONE_TWICE was done already at 1e94851af0.
  The item is closed at that commit. The evidence: selftest_guiding_prose.py passes under a planted load of 50 on 18 cores,
  and fails with 16 failures when the two hunks of 1e94851af0 are reverse-applied.
- Steps B and C: no member was kept, so no check was written and no code changed.

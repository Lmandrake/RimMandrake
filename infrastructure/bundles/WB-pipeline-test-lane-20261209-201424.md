# WB-pipeline-test-lane-20261209-201424

State: held. 1 member, 0 closed, 1 fixed and held.

- `HARNESS_REPAIR_CAUSE_04403525`: class HARNESS (note 4b67657701). Home pipeline:test-lane, group testq-faults
  (fc12169001). Shaped aac3869d4b: one offline check (`HandoffRegressions.test_one_ash_one_smoke_harm_preserves_centre_colonists`,
  red today with the sighting's message) and one routed live part. Fixed at 809ff99022: one_ash_one_smoke_harm stages
  on an off-centre pad clear of living pawns and geysers and builds its shelter with build_batch + set_roof_batch, never
  make_empty_room (the Work Desktop job's patch, read and applied). Red 3 FAIL 2 ERROR before, 12 OK after; site,
  frames_subject, smoke_weather_live, self_contained selftests green; negative control retest.py passed
  J20261207T100741Z-90bd6a exits 1.
- Held by the owner's pause of Pyrelands (pipe act ct_000777, 2026-12-07 09:40 PST): `testq.py submit Pyrelands` is
  refused, and `fresh_reader.py read --fix 809ff99022` is refused (a launched run cannot carry the order itself).

Next: the Conductor launches a run with `detached_helper.py launch --ordered-fix "<why>"` for the fresh read, or lifts
the pause (`pipe on Pyrelands`); then submit the targeted re-run at 809ff99022 and run `retest.py passed <job>
HARNESS_REPAIR_CAUSE_04403525`.

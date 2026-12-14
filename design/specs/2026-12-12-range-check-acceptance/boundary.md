# Saved range proof for one recorded check

Code: `src/RimMandrake/Utils/scene_range.py`, `src/RimMandrake/Utils/range_live.py`, `src/RimMandrake/rimflow/report_cards.py`, `src/RimMandrake/Utils/selftest_range_check_acceptance.py`.
Tests: `src/RimMandrake/Utils/selftest_range_check_acceptance.py`.
Offline simulation: yes; actual pure rehearsal records and scripted gate transports cover these record decisions. No game or model runs.

## PROMISES
- **check_uses_its_own_bars**: a PASS early row still requires live authorization and every saved-range observation that decides that check. A different unread bar cannot erase a measured check; the global rehearsal remains INCOMPLETE. The actual table and landed plan define the check and its original scene/bar scope; unknown or unsupported checks refuse.
- **whole_fixture_stays_required**: individual check proof retains the current fingerprints of the selected scenes, confirmed unchanged saved file, measured loaded mod list, all original map identities, every required null affecting the selected scenes and all scenario attempts with measured times. SITE, UNRUN, PARTIAL, missing scenario or missing original fixture refuses.
- **whole_range_is_unchanged**: acceptance callers with no individual check still require complete observations. Visits use the separate fixture-purpose reading documented in `design/specs/2026-12-12-range-fixture-visits/boundary.md`. No filtered or rewritten COMPLETE record is created, and a check that reads an unmeasured bar still refuses.

The harm is a successful first-pass check becoming unrecordable merely because another bar requires an owner flight observation that the builder is forbidden to perform. The earlier global COMPLETE condition is our implementation rule; the owner's authorization, immutable pass, saved identity, null safety and individual locked bars remain binding.
Range: complete/incomplete/site/unrun/partial records; same/different check bars; unknown check; shared checks across scenes; stale fingerprint, changed save, missing mods, null/map/scenario/time defects. No mod verdict is inferred from the rehearsal reading.

- **test_check_gate_reads_every_deciding_scene**: a check reads the gates of every scene exercising its deciding bars;
  a dirty unrelated scene leaves the check open, a dirty deciding scene refuses. Game-wide errors still refuse all.
  Whole-range acceptance with no check retains all scenes and all complete observations.

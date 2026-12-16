# Waste read 316 (light): src/RimMandrake/bridgetools/selftest_stage_stations.py

- source sha256: 358a790be77b6ea15a735d929560b75c10f33b952460f616d6e38da642b9d65b
- origin/main sha (at pull): ce693943c9af7e5d8909ccb593db9fa300ae05fa
- file's own last commit: 0b884ef3bf
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: repo-wide grep for `selftest_stage_stations` outside this file and the two pipeline_tests.d registration JSONs turns up only a comment-only mention in `src/RimMandrake/Utils/selftest_scene_stage_station.py:4` ("the allocator's own: selftest_stage_stations.py") — not an import. No hit in `src/RimMandrake/Utils/systemd` or any `infrastructure/*/` code. It is driven only via `run_selftests.py` / the pipeline test registration (`pipeline_tests.d/tests/bridgetools.selftest_stage_stations.py.json`), not imported as a module.

## Findings

- No dead code. Checked: both imports (`os`, `sys`, `scene_stations as S`) are used; all 8 `CHECKS` functions and the 2 helpers (`refused`, `grown`) are each referenced; no unused constants or parameters.
- Polish (not fixed, per light-pass scope): none beyond what the 2026-12-12 outside bridge review (`infrastructure/agents/outside_review/bridge_code_review_2026-12-13/unit_reviews/py08/REPORT.md`) already covers for this file (it ran this selftest clean, 8/8, no Problem raised against it).

## Tests

- Ran before and after (no change made): `python3 src/RimMandrake/Utils/run_selftests.py --only src/RimMandrake/bridgetools/selftest_stage_stations.py` → PASS 1/1, GREEN.

## NOT READ

- `src/RimMandrake/Utils/scene_stations.py` (the allocator this selftest exercises) — out of scope for this ticket's one file.

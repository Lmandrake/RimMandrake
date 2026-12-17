# RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_EMBERS_AND_SOIL_SEAM

## Problem
In Ignition's walk look arrival 1 run 12 (`design/concepts/Ignition/version/walk_brief/walk_look_arrival_1.json`, capture folder `/mnt/d/ClaudeWork/rimmandrake/showings/walk_look_Ignition_20261216_150959_rm_walk_look_ignition_1797462591`, save `IGNITION_0.2.0_WALK_REBUILT_20261216_151251.rws`), two reported defects (one whole defect and the bare-soil half of a second defect) are judge errors on unmodified vanilla RimWorld rendering or normal live Ignition ember flights, not art bugs:

1. **Station 9 Fire-start marks [3 of 3 passes]** — tile `look/09_Fire-start_marks/t00_x121_z99.png` (cells `125,105,4,3`):
   - Judge claim: "stray glowing dot on lightning ember ring: A small bright pale-yellow glowing dot sticks to the bottom edge of the lightning ember ring, just above the 'Lit by lightning' label (left middle of the picture); the hot-blast ring has no such dot, so the two cause marks don't match."
   - Evidence from `RM_FireStartMark.png` and save XML (`IGNITION_0.2.0_WALK_REBUILT_20261216_151251.rws`, map 1 `200x200`, frozen tick `5107`):
     - `RM_FireStartMark` uses one single shared `Graphic_Single` texture (`Things/Misc/RM_FireStartMark.png`) across all causes (lightning, hot blast, order, device); the texture itself has zero yellow dot.
     - In `emberFlights` of the save XML, burning flame `Fire56061` at `(125, 104)` (one cell south of the lightning mark at `(125, 105)`) launched two live `Rise` embers (`kind=1`, `cause=lightning`): `serial=238` and `serial=239` (`src=(125, 104)`, `launched=5090`, `lands=5120`). At frozen tick `5107`, those two live rising ember sparks float visually above the bottom rim and centre of `(125, 105)`. The hot-blast mark at `(145, 105)` had no active flame directly south of it launching an ember at tick `5107`.
     - Per the owner's approved ember look (`bar:ember_look`, `RM_EmberShow`), rising pale-yellow ember sparks drifting over nearby flames and ground marks are ordinary live fire physics, never a defect in the ground mark texture.

2. **Station 1 Whole fire [3 of 3 passes, bare-soil grain component]** — tile `look/01_Whole_fire/t07_x149_z10.png` (cells `149,13,4,3`):
   - Judge claim: "The grey ash streak along z15 (upper left to middle of the picture) is split by a straight vertical seam at about x151.8: it is bright on the west side and suddenly fainter as a separate patch on the east side, and the soil grain changes along the same straight line, so the ash looks cut off rather than thinning out smoothly to the east."
   - Note: Ignition's own ash-cover section-boundary dirty flag (`HeatAshSky.cs` `FlushAshCover` `regenAdjacentSections`) and inter-cell `RM_AshCoverLook.ShapeBoundary` concavity were real mod defects and are fixed separately in `RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_THIRTEEN`. However, the vertical "soil grain changes along the same straight line" at `x = 151.8` extending across bare soil above and below the ash (`z = 14` and `z = 16`, where `ashDepth <= 0.024 < 0.03` so Ignition draws zero pixels) is an unmodified vanilla RimWorld terrain texture seam:
   - Evidence from vanilla Core `Soil.png` (`/mnt/d/ClaudeWork/rimmandrake/vanilla17/bundle_textures/ludeon.rimworld.core/textures/Terrain/Surfaces/Soil.png`, `1024x1024`, world-tiled every `16` cells = `64 px/cell`):
     - Template matching bare soil below the ash in `t07_x149_z10.png` against `Soil.png` yields normalized correlation `corr = 0.6299` with the vertical grain line landing at `soil_x = 499.3 / 1024` (`(151.8 / 16 mod 1) * 1024 = 499.2`, i.e. `world x = 16*k + 7.8`).
     - Vanilla `Soil.png` itself contains a faint built-in vertical grain seam near `soil_x ≈ 500 / 1024` that repeats every `16` cells across bare RimWorld soil.

## Proposed fix
Extend `BRIEF` in `src/RimMandrake/rimflow/walk_look.py` (and `design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md` + `src/RimMandrake/rimflow/selftest_walk_look.py`) to note two ordinary rendering facts:
1. Live fires near ground marks launch tiny pale-yellow rising ember sparks (`RM_EmberShow`) that pause mid-air over nearby cells or ground rings in a frozen save: a single tiny pale-yellow ember dot hovering near an active flame or ground mark is an in-flight ember, not a stray defect on the ground mark texture.
2. Vanilla `Terrain/Surfaces/Soil.png` tiles every `16` cells and carries a faint built-in vertical soil-grain line near `soil_x ≈ 500/1024` (`world x = 16*k + 7.8`) that continues through bare soil where no mod draws; do not report a bare-soil grain line that extends outside an ash or smoke patch as a mod seam.

## Acceptance test
`python3 src/RimMandrake/rimflow/selftest_walk_look.py` passes with regression cases checking that `walk_look.py`'s `BRIEF` covers live rising ember sparks pausing near active flames/ground marks and vanilla `Soil.png`'s built-in 16-cell vertical soil-grain seam (`soil_x ≈ 500/1024`).

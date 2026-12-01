# Painterly fountain liquid study (2026-11-30)

The images that this page names are not in git. `previews.py` and `judge_previews.py` in `src/RimMandrake/FlowWorks/art_source/Fountain/` build them again. The copies of 2026-11-30 (the 23 GIFs and the water comparison) are in `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_painterly_20261130\`; a name that starts `judge/` is a sheet of stills that `judge_previews.py` writes.

The earlier previews were motion mock-ups. This pass paints the existing streams, drops, and landings over the three approved stone designs. I compared the geometry of all 6,960 ticks across the 23 cases with the original tool. The positions, widths, timing, jet height, wind carry, clumping, and fire emitters match tick for tick.

## Review the previews

Open the water comparison (`fountain_painterly_before_after.png`) for the same moment on each stone design at 4×. Look under A's upper bowl, down C's steps, and over the front notch on all three. Stone detail is visible through the falling water. Then play the full-flow GIFs and judge the left panel at its native size, with a vanilla human beside the fountain. The right panel shows the same moment at 4×. The still strips keep the 64 px/cell pixels at the top, a nearest-neighbor enlargement in the middle, and the 256 px/cell view at the bottom.

For the flow gauge, compare the top jet on A and B as the supply climbs and sags. On C, watch the well and the width of the cascade. The gauge stills show off, climbing, full height, sagging, and backed up. For wind, watch the jet top and the right arc on B. The strong-wind spill carries past the basin.

## What changed in the paint

The ribbons now have a darker core and a soft lit flank. Thin falls carry several irregular, shifting highlights across a translucent film. Their edges fade and vary along the fall. The droplets use soft shaded profiles. Existing impacts paint small patches of foam, splats, and broken ripples. The basin paint uses the approved wet art's mask and some of its reflected light, with a darker center and lighter shallows near the stone. The stone PNGs are unchanged.

- **Water** is clear blue-grey with pale streaks, bright broken droplets, and foam at the strongest impacts.
- **Chemfuel** is thin and amber. The lit preview has bright, feathered flame tongues over the pool and along the arcs.
- **Tar** has a near-black body with narrow warm glints on the oozing ropes and hanging gobs. The lit pool has low orange tongues and heavier smoke.
- **Mucus** has a cloudy olive body, diffuse light over the clumps, and softer splats where it lands.
- **Ice** keeps the frozen stream shapes. The basin is pale with quiet cracks, and the lips carry short icicles.

The last two still reviews at different moments left the paint unchanged. At 64 px/cell, C's clear cascade can blend into pale stone and the finest airborne spray can disappear. The pool and smoke make burning tar readable. Its arc flames can look like scattered embers at that scale. The pieces-only comparison remains frothy where many droplets overlap. C retains a few late particles from the previous gauge cycle in the off still.

## Frame cost

`previews.py bench` measured 240 geometry frames per design and algorithm at full-flow water, and rasterized every tenth frame. All six quad counts match the original geometry. The pool pass is outside these moving-quad counts.

| Design | Ribbon + pieces quads, mean / max | Pieces-only quads, mean / max | Ribbon geometry, median ms | Ribbon Python raster, median ms |
| --- | ---: | ---: | ---: | ---: |
| A | 200.5 / 218 | 911.9 / 918 | 2.15 | 35.86 |
| B | 125.7 / 137 | 394.3 / 401 | 1.63 | 29.01 |
| C | 139.4 / 151 | 243.5 / 251 | 1.47 | 21.90 |

A game port can keep the existing ribbon, drop, ripple, flame, and puff quads. The added work is per-pixel color and alpha. A small shared RGBA atlas could hold the soft profiles, with scrolling UVs for the ribbons, standard alpha blending, and a masked basin texture for the depth and rim. The flat previews already blended fixed colors. The new look relies on graded coverage, narrower highlights, and correct draw order where translucent quads overlap. The offline NumPy/Pillow raster is a reference for the look. Game GPU time and overdraw remain unmeasured.

## Output files

The three frozen GIFs hold a single ice image for the loop. The other GIFs show the 4- or 12-second motion loop.

- Water comparison at tick 62 and 4×. `fountain_painterly_before_after.png`
- Timing and quad counts. `work/bench.json`, `work/preview_stats.json`
- Generated tile arrays for the existing `sheet` command are under `work/tiles/`.

| Case | Animation | Still strip |
| --- | --- | --- |
| `A_water_full` | `A_water_full.gif` | `judge/A_water_full_stills.png` |
| `B_water_full` | `B_water_full.gif` | `judge/B_water_full_stills.png` |
| `C_water_full` | `C_water_full.gif` | `judge/C_water_full_stills.png` |
| `A_water_full_piecesonly` | `A_water_full_piecesonly.gif` | `judge/A_water_full_piecesonly_stills.png` |
| `B_water_full_piecesonly` | `B_water_full_piecesonly.gif` | `judge/B_water_full_piecesonly_stills.png` |
| `C_water_full_piecesonly` | `C_water_full_piecesonly.gif` | `judge/C_water_full_piecesonly_stills.png` |
| `A_mucus_full` | `A_mucus_full.gif` | `judge/A_mucus_full_stills.png` |
| `B_mucus_full` | `B_mucus_full.gif` | `judge/B_mucus_full_stills.png` |
| `C_mucus_full` | `C_mucus_full.gif` | `judge/C_mucus_full_stills.png` |
| `A_tar_full` | `A_tar_full.gif` | `judge/A_tar_full_stills.png` |
| `B_tar_full` | `B_tar_full.gif` | `judge/B_tar_full_stills.png` |
| `C_tar_full` | `C_tar_full.gif` | `judge/C_tar_full_stills.png` |
| `A_water_gauge` | `A_water_gauge.gif` | `judge/A_water_gauge_stills.png` |
| `B_water_gauge` | `B_water_gauge.gif` | `judge/B_water_gauge_stills.png` |
| `C_water_gauge` | `C_water_gauge.gif` | `judge/C_water_gauge_stills.png` |
| `B_water_wind_light` | `B_water_wind_light.gif` | `judge/B_water_wind_light_stills.png` |
| `B_water_wind_moderate` | `B_water_wind_moderate.gif` | `judge/B_water_wind_moderate_stills.png` |
| `B_water_wind_strong` | `B_water_wind_strong.gif` | `judge/B_water_wind_strong_stills.png` |
| `A_water_frozen` | `A_water_frozen.gif` | `judge/A_water_frozen_stills.png` |
| `B_water_frozen` | `B_water_frozen.gif` | `judge/B_water_frozen_stills.png` |
| `C_water_frozen` | `C_water_frozen.gif` | `judge/C_water_frozen_stills.png` |
| `B_chemfuel_lit` | `B_chemfuel_lit.gif` | `judge/B_chemfuel_lit_stills.png` |
| `B_tar_lit` | `B_tar_lit.gif` | `judge/B_tar_lit_stills.png` |

The selftest checks deterministic frames, loop equality, zero flow, background transmission and edge breakup, the
basin's depth and landing marks, and stationary ice. The planted particle-pool fault still trips the purity check.
Its last line is `RESULT GREEN`.

# Carbon-freezing art: judge verdict (2026-12-02)

- Judge: claude-opus-5-5, a blind judge. It did not make this art.
- Clone: COLD_STORAGE_CARBONFREEZE_REDRAW_INTERIM_ART.det at commit 2d7877dd3c.
- Brief: `design/RimMandrake/art_judge_brief.md` at commit 9f723ada0c.
- Other rules applied:
  - `skills/generating-rimworld-sprites/references/building_camera_perspective.md` and `design/RimMandrake/building_camera_perspective_2026-10-14.md`;
  - `skills/generating-rimworld-sprites/SKILL.md` §No lit light in permanent object art;
  - `design/RimMandrake/standing_rulings.md` §The judge refuses flaws, not polish.
- Pictures judged: `D:\ClaudeWork\scratch\carbon_art\out\*.png`. This was one full inspection.

## Canon

`design/RimStarWars/canon_references/` has no entry for carbonite or carbon freezing. A search for "carbon" finds only two things: one line about the worrt that names a "Carbon Freeze" drink, and the DROIDS_INDEX row "Carbonite war droid". Each picture was therefore judged against its def description. Check A of the brief (canon) does not apply.

## Verdicts

| Picture | Verdict | Rule broken | Evidence |
|---|---|---|---|
| RSW_CarbonFreezingPress_south.png | REFUSED | C3 | The chamber's top ellipse is 68 by 196 px, a ratio of 0.35. |
| RSW_CarbonFreezingPress_east.png | REFUSED | C3 | The chamber's top ellipse is about 81 by 235 px, a ratio of 0.35. |
| RSW_CarbonFreezingPress_north.png | REFUSED | C3 | The chamber's top ellipse is 68 by 196 px, a ratio of 0.35. |
| RSW_CarboniteCharge.png | PASS | none | Sealed gas canister with a brass valve and a hazard band. |
| RSW_CarbonitePack_Meat.png | PASS | none | Red drumstick set in a carbonite slab. |
| RSW_CarbonitePack_Fish.png | PASS | none | Blue-silver fish set in the same slab. |
| RSW_CarbonitePack_Produce.png | PASS | none | Carrot, greens and a potato set in the same slab. |
| RSW_CarbonitePack_Meal.png | PASS | none | A bowl of stew set in the same slab. |
| RSW_BlastChilledCream.png | PASS | none | Metal tin of white whipped cream with a frosted rim. |
| RSW_CarbonBurntMeal.png | PASS | none | Metal pan of stew, charred at the edges, with a frosty grey sheen. |
| RSW_CarbonSteam.png | PASS | none | Soft white-blue puff; peak alpha 132; alpha 1 or less at the canvas edge. |

## The refusal: C3, on all three press facings

- **Rule quoted (C3):** "A building's south facing is drawn from the measured building camera (orthographic, ~35°; a round top is an ellipse 0.56 tall for its width)."
  - The camera reference adds: "For round things the 0.56 ellipse binds." It measured 0.56 ± 0.04 on 27 shipped buildings, with a full range of 0.48 to 0.64.
  - The source is the owner's rejection of off-camera machines: *"They should be from the same perspective used to look at machines and the wall."*
- **What I saw:** the round freezing chamber's top rim is an ellipse 0.35 tall for its width on every facing. That is a camera about 20° above the horizon, against about 35° for vanilla.
  - South, measured on the 512 px canvas: on column 256, the far rim's outer edge is at y≈146 and the near rim's outer edge at y≈214. On row 180, the outer wall runs from x≈156 to x≈352. That gives 68/196 = 0.35.
  - North: identical (146 to 214 on the same column).
  - East: the rim runs from y≈126 to y≈207, and the width is about 235 px. That gives about 0.35.
  - Every facing is far below the lowest value measured on any shipped building (0.48, Spaceports) and outside the validator's warning band (0.46 to 0.66).
  - The camera is also inconsistent within each picture. The plinth shows a steep lit top, with the front band at 29 % of the drawn depth (which is correct). The ring on top of it is seen from a much lower angle.
- **It is a broken promise, not polish.** The maker's own blockout (`D:\ClaudeWork\scratch\carbon_art\guide.py`) draws the ring at `rh = int(rw * 0.56)`. The edit drifted away from that guide, and nothing caught it.
- **What would pass:** the chamber's top rim is an ellipse between 0.48 and 0.64 tall for its width (0.56 is the target) on all three facings. Everything else stays as it is.
  - Everything else: plinth, console, pipes, the four clamp arms, the central platform disc, the palette and the dark, unlit screens.
- **Smallest repair:** re-run the three edits with the existing `guide_south.png`, `guide_east.png` and `guide_north.png` as image 1.
  - Tell the model to keep the ring's ellipse exactly as the guide draws it.
  - Measure the ring by hand as above. `validate_sprite.py --upright-cylinder` fits only the silhouette's top arc. Here the silhouette is the box, so that check cannot see an inset ring.
  - Do the three facings together so that they keep agreeing (C2).
  - The fix is attainable; its cost is one rerun of three edits.
- **The rule itself:** sound. It is measured from shipped art, and a 0.56 ring is drawable for this design, as the maker's own guide shows. The refusal was raised on the first look.

## Rules that passed

| Rule | What I found | Applies to |
|---|---|---|
| B1, painterly style | Painterly and in the vanilla style. | All pictures |
| B1a, no outlines | There is no heavy keyline. The only edge is a dark edge 1 to 2 px wide on the 256/512 canvas, the same as the vanilla ~2 px outline at 64 px/cell. | All pictures |
| B2, legible at 32 px/cell | Every picture reads as clear shapes apart from the floor colour. | All pictures |
| B3, matches its siblings | The four packs share one slab design and one scale. The facings share one palette. | Packs; press facings |
| B4, colour reads as material | The colours read as metal and carbonite, not paint. | All pictures |
| C1 and C2, facings | South shows the front, with the console at the work spot. North shows the back, with valves and an access hatch. East shows the left side, with the console turned to screen right. Mirroring east for west is safe: there is no text and no handed detail. | Press |
| C6, pipes | The pipes lie flat on the plinth top and show no open bore. | Press |
| D2, canvas size | Press: 512 px against a 384 px minimum. Items: 256 px against a 109 px minimum. | Press; items |
| D3, inside the footprint | South and north sit inside the middle 2/3 of the canvas. East slightly exceeds it (see Polish). | Press facings |
| D4, real alpha | Real alpha, no backdrop, no painted ground shadow. All corners have alpha 0. | All pictures |
| E2, our own art | `placeholder_detect.py file` reads "real" for all 11 pictures. For the steam fleck that check is blind (see Polish). I judged the fleck by eye: it is a single-colour texture with an alpha shape, which is the normal form for a fleck that the game tints. It is not a stand-in for a painted subject. | All pictures |
| No lit light in permanent object art | The console screens and switches are drawn dark and cold. No picture shows any glow, flame or lit lamp. No press facing has a single bright, saturated pixel. The charge, cream and burnt meal have no light. | Press facings; charge, cream, burnt meal |
| Packs told apart at game scale | Told apart by colour and shape at 64 px/cell (`gamescale.png`) and still at 32 px/cell (`judge\play32_x2.png`). | Four packs |

## Polish (one line each; blocks nothing)

- Polish: east press facing goes about 9 px left and 7 px right outside the footprint (about 0.05 cell) and is about 4 % larger than south. It could be lined up during the C3 rerun.
- Polish: on the east facing, the console reads as a tall post. On the south facing it is a low panel on the front band.
- Polish: the packs show the food in its natural colours, not as carbonite-grey relief. This is what lets them be told apart, so keep it. At 32 px/cell the meat and meal packs are the closest pair.
- Polish: the steam fleck is a smooth blob with no wisps. `placeholder_detect.py` counts only opaque pixels, so it returns "real" by default for any fully semi-transparent texture.
- Polish: a thin dark edge (1 to 2 px) runs round the icons and the press plinth. It is consistent with vanilla.

## Proposal (not a constraint, decides nothing)

- For a round part inset inside a box silhouette, the ellipse check should measure the part itself. `validate_sprite.py --upright-cylinder` fits the silhouette's top arc only. Here that is the box, so a 0.35 ring would pass it unseen.

## Evidence

All files are under `D:\ClaudeWork\scratch\carbon_art\judge\`:

- `press_sheet.png`: the press facings over the floor colour with the footprint box, and over a checkerboard.
- `south_full.png`: the south facing cropped at full resolution.
- `east_cabinet.png`: the east console, enlarged.
- `items_sheet.png`: the seven item icons over the floor colour.
- `steam.png`: the steam fleck over three grounds.
- `play32_x2.png`: everything at 32 px/cell, shown at 2x.
- `edges.png`: silhouette edges, enlarged.
- `stats.txt`: canvas size, alpha and bounding box of each picture.
- `placeholder.txt`: the output of `placeholder_detect.py`.

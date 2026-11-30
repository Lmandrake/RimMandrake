# FlowWorks fountain: the three designs as alternatives, their basins in one place (2026-11-29)

Item: `RIMMANDRAKE_ALIGN_THREE_FOUNTAIN_DESIGNS_BASINS_IN_ONE_PLACE`. FlowWorks 0.2.0 art (next version). Nothing is
installed: no fountain building exists yet in FlowWorks.

## His words (about 11:25 PM PST 2026-11-29)

> Accept all three options as alternatives for fountains, but make their basins at the same location in the graphic so they're aligned nicely.

He answered from the pick image `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\pick\flowworks_fountain_design_pick.png`.

## What the design says about the fountain

- A 1x1 building, drawSize 1 x 1.5 cells, drawOffset (0,0,0.25), shipped at 256 x 384 px; pale neutral stone, tinted by
  its stuff (`FOUNTAIN_LOOP_BUILD_PUMPS_ITS_OWN_RAIN`, now merged into `RIMMANDRAKE_BUILD_FLOWWORKS_FOUNTAIN_LOOP_ART_FOR_ZERO_TWO`).
- While Playing it draws its static picture (basin water painted) with 3 overlay frames of the moving water only
  (jet, curtains or arcs, spillway sheet), real alpha, registered on the same canvas, cycled `Graphic_Flicker`-style;
  Dry, Backed up or No water draws the dry picture only (`FOUNTAIN_ART_FINISH_WAITS_FOR_A_FAVOURITE`). The design
  states the water frames, so they are drawn here.

## The alignment, measured from alpha

`basin_measure.py` reads each picture's alpha (>= 128): outer width = the widest row; centre x = the mean mid-point of
the rows within 2 px of it; base line y = the bottom of the basin's lower rim, fitted in the flank columns (0.45 to 0.9
of the half-width from the centre), because the front spillway hides the rim's lowest point.

| design | picture | basin centre x | outer width | base line y |
|---|---|---|---|---|
| A | wet | 127.5 | 238 | 338.0 |
| A | dry | 127.6 | 238 | 337.9 |
| B | wet | 127.6 | 238 | 337.9 |
| B | dry | 127.7 | 238 | 338.0 |
| C | wet | 127.6 | 238 | 338.0 |
| C | dry | 127.7 | 238 | 337.9 |

Spread over the six pictures: centre x 0.2 px, width 0 px, base line 0.1 px (the bar was 2 px).
Before the alignment, the pictures that he saw read base line 358.0 (A), 366.0 (B) and 324.6 (C), and width 236 to 239.
The measure moves with a planted fault: B shifted 3 px right reads centre 130.6, shifted 3 px down reads base 340.9,
scaled 2.3 % reads width 243.

The water frames carry no basin. They register by construction: each frame is cut from its design's aligned wet picture
at the same pixels, and frame 1 over the wet picture reproduces it (mean colour difference 0.01 of 255).

## How each picture was made

- **Wet** (the static playing picture): his accepted picture (`../g7_raw/RM_Fountain_<X>_r2.png`), scaled under 1 %
  and shifted on the 1024 x 1536 master, premultiplied, then shipped with `art_source/Fountain/ship.py`. No redraw: each
  design is as he saw it.
- **Dry**: a Codex `$imagegen` edit of the aligned wet master (same stone, all water removed, the basin floor dry and
  stained), then put on the same basin alignment. One round each.
- **Water frames**: 3 per design, cut from the aligned wet master inside each stream (`streams.json`: the jets, A's three
  curtains, B's two arcs, C's cascade, and each front spillway and spill), and scrolled along the flow by a third of a
  12 px streak period per frame; the jets scroll up. Only water-coloured pixels move; the ends of each stream are feathered
  into the still picture under it.
- Script: `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/fountain_three_aligned/make.py`
  (`align`, `dry`, `dryalign`, `frames`, `ship`, `measure`). Its `work/` folder is derived and not committed.

## The pictures (all under `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/fountain_three_aligned/`)

| design | wet (static) | dry | water frames |
|---|---|---|---|
| A, tiered bowl | `RM_Fountain_A_wet.png` | `RM_Fountain_A_dry.png` | `RM_Fountain_A_water_f1.png`, `_f2`, `_f3` |
| B, spout pillar with two arcs | `RM_Fountain_B_wet.png` | `RM_Fountain_B_dry.png` | `RM_Fountain_B_water_f1.png`, `_f2`, `_f3` |
| C, cairn spring | `RM_Fountain_C_wet.png` | `RM_Fountain_C_dry.png` | `RM_Fountain_C_water_f1.png`, `_f2`, `_f3` |

The Codex dry raws are kept in `raw/`. The set's sheet files: `../flowworks_fountain_three_aligned.question.json` and
`../flowworks_fountain_three_aligned.references.json`; the pick labels: `pick_labels.json`.

## The judge's verdict

GPT through `judge.py` (a model that drew none of these), one call per design, against his words, the three pictures he
accepted, the alignment rows with the measured lines, `design/RimMandrake/art_judge_brief.md`, a true-scale panel beside
a vanilla human and the 32 px/cell play copy (`judge_three.py`; the panels are in `judge/`).

| design | wet | dry | water frames |
|---|---|---|---|
| A | KEEP | KEEP | KEEP |
| B | KEEP | KEEP | KEEP |
| C | KEEP | KEEP | KEEP |

All three calls said the basins read as aligned in centre, width and base line. No picture failed, so none was removed.
Records: `infrastructure/state/delegated/2026-11-29/flowworks_next_art_g7_three_aligned_A.json`, `_B.json`, `_C.json`.

## What waits

- The motion of the water frames was not judged: a still image cannot show it, and the judge said so. It is seen in game
  when the `RM_Fountain` building exists (next-version work, `RIMMANDRAKE_BUILD_FLOWWORKS_FOUNTAIN_LOOP_ART_FOR_ZERO_TWO`).
- The install (`art.py install`) waits for that building's def.
- The Conductor looks at the pick image before the owner sees it.

## The pick image

`D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\pick_redraw\flowworks_fountain_three_aligned_pick.png`:
one row with water, one row dry, the three designs side by side at one scale.

## Nits (no ticket)

- `validate_sprite.py --drawsize` takes one number, so a 1 x 1.5 drawSize cannot be given; and its reference check
  (bbox, aspect, origin against one reference) REJECTs any picture that is not a variant of that reference, so it cannot
  judge a dry picture, an overlay or another design. Its readings that apply here are clean: four clear corners and
  0.18 to 0.49 % fringe on every picture.
- The 256 x 384 pick shows no vanilla human for scale (as on the first fountain sheet); the judge had the scale panel.

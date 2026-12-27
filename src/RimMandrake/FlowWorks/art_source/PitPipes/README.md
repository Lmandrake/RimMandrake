# Pipe pieces for pit walls, the ground and three joins, in the four looks

All pieces are at 264 px a cell, the density of the shipped pipe tile. The pipe is 36 px thick in every piece.
`pieces/sizes.json` holds the anchors in cells. `scene.py` (`side`, `far`, `near`, `floor`) is the working example of the draw.

| look | pieces and `sizes.json` | paint | state |
|---|---|---|---|
| Scrapper (copper) | `pieces/` | `paint/` | approved by Mandrake, 2026-12-27; its files stay as they are |
| Industrial, Modern, Futuristic | `pieces/<Look>/` | `paint/<Look>/` | passed by a fresh judge; Mandrake has not seen them |

Each look has the same file names, canvases and anchors, so one draw serves all four. All of this page holds for each look.

## What differs between the looks

- **Thickness: none.** The Industrial, Modern and Futuristic atlases have 132 px a cell and a pipe of 18 px; copper has 264 and 36. Both are
  0.136 cell. The pieces are at 264 px a cell and 36 px in every look. The tools refuse an atlas with another thickness.
- **The cross and tee on the pit floor.** Copper's fitting reaches 0.20 cell from the middle, the other three reach 0.27 (`HUB` in `scene.py`).
  A floor crossing drawn smaller cuts off the dark bands of the Futuristic fitting.
- **Bends.** The side bends of the three looks are arcs of a circle between the same anchors. Copper keeps its tighter curve.
- **Modern** has `UniversalPipe_Straights.png`; its ends are the atlas straight's ends, so the pieces meet each variant.
- **Pumps.** `pump_south` fits the pump of each look; the four pumps have the same mouth to within 0.01 cell.

## How the pieces go together

The words: D is the wall's depth in cells of the model, `D = Wd(n) / 0.20`. Wd and Hd are the side and far wall widths of
FlowWorks 0.4.2 (`RM_PitLookMath`), n is the depth in notches of 0.5 m (2 m is n = 4). z is up on the screen.

| place | pieces, from the bank to the floor | anchor |
|---|---|---|
| west wall | `rim_side`, `run_side` (its length only), `foot_side` | the rim point lies at (0.10, 0.15) from the canvas's top left corner |
| east wall | the same three, mirrored left to right | the same, mirrored |
| far wall | `rim_far`, `run_far` (its length only), `foot_far` | each canvas is 0.40 wide, centred on the pipe, and overhangs its part by 0.10 at the top and at the bottom |
| near lip | `lip_near` | the canvas top lies 0.16 above the pit's south edge; the piece lies over the bank pipe and the floor run |
| pit floor | the shipped straight, corner, tee and cross, with `floor_shade` beneath | the shade lies 0.04 to the right of a north-south run, 0.04 below an east-west run |
| into the ground | `ground_W`, `ground_E`, `ground_N`, `ground_S` | one whole cell; the pipe enters at the middle of the edge that the letter names |
| pump, south mouth | `pump_south` | its bottom lies 0.10 above the south edge of the pump's cell; it covers the open mouth and leaves the bolted rim |

- **Floor drop.** The floor run of an east-west pipe lies `1.25 * Wd(n)` below the bank run (0.24 cell at 2 m, 0.42 at 10 m). This
  replaces `DropAt`. The slope of the wall run is then the same at each depth, so the two bends never change.
- **Length of the wall run.** Side wall: `0.320 * (D - 0.28)`, along (0.625, -0.781). Far wall: `Hd(n) - 0.12`. Crop or repeat the run, every
  second copy mirrored. Never squeeze it, and never stretch a bend.
- **Order of drawing.** Floor shade, floor run, the `_shade` pieces, wall run, foot bend, rim bend. At the near lip: the bank's
  pipe, the floor run, `lip_near_shade`, `lip_near`.
- **Soft ends.** Each bend fades out over 0.06 cell on top of the plain pipe, so the plain pipe must lie beneath it. The shader must be
  Transparent: Cutout brings the seams back.
- **Light.** Tint by vertex colour from 1 at the rim to the floor tone of 0.4.2 (`1 - 0.5 * FootDarkness`) at the foot. `lip_near` and
  its shade take no tint. `floor_shade` fades out over 0.14 cell at each end, 0.10 cell past the run.
- **At 10 m** the far wall with its foot bend is about 1.16 cells tall, so the draw reaches into the next square to the south.
- **Remove:** what FlowWorks 0.4.2 draws over the pipe at a pit wall: the thin black brackets, the square boxes at the bends, the gap at the near lip and the thin band at a floor crossing. The shipped cross and tee serve there.

## The joins

- Kept as shipped: straight, corner, tee, cross, end, tank, pump (west, east, north) and outlet.
- Replaced: `BuriedPipe_Collar`, whose pipe is thinner than the run (30 px against 36 px) and ends in a flat cut.
- Chemfuel adapter: its arms lie 0.103 cell below the middle of its cell. A `drawOffset` of (0, 0, 0.103) puts them on the pipe. The shipped
  `Joins/Scrapper/Flange` at each end covers the open brass mouth.
- Hose reel: the feed goes in beneath the base plate, whose middle lies 0.40 cell below the reel's centre. The feed of 0.4.2 aims at the centre,
  where the pipe runs into the frame. A soft shade lies on the last 0.16 cell of the pipe (`under` in `joins.py`).

## Make them again

`PITPIPES_LOOK` names the look (Scrapper when absent). `build_pieces.py` cuts the paint of that look into its pieces. For copper the colour
is the painter's. For the other looks the colour, outline and lines come from the shipped atlas, and only the wear comes from the paint. `shape_sheet.py` makes the shape sheet that the painter follows. `FW_MOD` names a copy of
FlowWorks 0.4.2 or later, and `PITPIPES_WORK` names the folder for pictures to look at.
A rebuild of copper's four ground pieces differs from the approved files by 1 level in 255. `scene.py 0 Soil new out.png` draws the pipe into the
ground; `looks.py` makes the sheet of the three looks. `selftest_pit_pipes.py` checks all four looks.

## The north-south pipe: a study, not in the pieces

`north.py` adds two cues to the approved copper on the far wall: a shade that slides away from the pipe as it drops, and light on both bends
(a lit shoulder, a darker wall run). Blind judges put both cues together first and the approved pipe last in 8 of 8 readings, each time with a
"clear" difference. The cost they named: the shade can read as a stain. Mandrake decides on `north.png`; no piece changes before that.

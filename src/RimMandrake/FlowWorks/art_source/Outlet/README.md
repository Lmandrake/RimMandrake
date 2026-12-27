# The pipe outlet (RM_Outlet) in the four looks

For the FlowWorks builder. The textures here are finished; no shipped mod file was changed by them. `<Look>/RM_Outlet_south.png`, `_north`, `_east`
and `_west` are 512 x 512, drawSize (1,1), `Graphic_Multi`. The facing is the side the mouth opens to. `Scrapper` is the approved brass set, byte
for byte as the mod ships it. The water intake in the same looks is in `../Intake/`.

A suggested home in the mod, after the pattern of the pump: `Textures/RimMandrake/FlowWorks/Outlet/<Look>/RM_Outlet_*.png` and
`Textures/RimMandrake/FlowWorks/Intake/<Look>/RM_PoolIntake.png`, each with its ThingStyleDef.

## The stub is the pump's own arm

In every look the back stub is the arm of that look's `RM_LiquidPump.png`, pixel for pixel, at the pump's place: the north arm in south, the south arm in
north, the west arm in east, that one mirrored in west. So a pipe meets the outlet as it meets the pump of the same look, and the cap table of
`PumpSouthSocket.cs` fits with the look's own row (Modern's flange is wider than the others). `cutout.py` prints the check: difference 0.

## Where the liquid leaves: one table for all four looks

Pixels of the 512 canvas, y down; cells from the cell's centre, x east, z north. No look needs a row of its own.

| facing | centre of the opening | in cells | on the picture | direction | layer of the stream |
|---|---|---|---|---|---|
| south | (256, 408) | (0, -0.30) | the black opening, table below | straight down | over the outlet, from inside the hole over its lower lip |
| north | (256, 84), hidden behind the flange | (0, +0.34) | the far lip ends at y 24 in the middle, at y 44 to 48 at x 202 and x 310 (Scrapper: 39) | straight up | under the outlet |
| east | (504, 254) | (+0.48, 0) | edge-on; the picture ends at x 505 | right, then it falls down the picture | under the outlet, or starting at x 504 |
| west | (8, 254) | (-0.48, 0) | the same, mirrored | left, then it falls | the same, starting at x 8 |

Measured black of the south opening (every pixel darker than 40): Industrial x 203 to 308, y 368 to 450; Modern x 206 to 307, y 365 to 447; Futuristic
x 204 to 308, y 367 to 449; Scrapper x 203 to 308, y 366 to 430 and brown throat below that to y 450.

## The north facing

This camera stands 35.7 degrees above the ground and looks north. The camera can never see into a level mouth that faces away: an opening shows only when it tilts more
than 54 degrees up. An upturned mouth with its black opening in view was drawn first, in all three looks. Three blind judges, one a look, each refused it: a
funnel that points at the sky, at odds with the level mouth of the other facings (`<Look>/judge_1_upturned_north.txt`). The north that is used is level.
Its lip stands further past the flange than in the brass set, so a bright crescent of the open end (bronze, steel, white ceramic) shows over the flange.
The same judge question passed it in all three looks (`<Look>/judge_2.txt`), as the weakest facing: sure of the direction 85 percent large, 65 to 70 at playing zoom, about 50
zoomed far out. While liquid runs, the stream shows the side.

## How it is made

1. `guide.py` renders the 3D model in each look's colours: `<Look>/guide.png` (the sheet) and `<Look>/guide_north.png`.
2. `draw.py <Look> <out.png>` and `draw.py --north <Look> <out.png>` make one Codex picture each; `<Look>/prompt.txt` and `prompt_north.txt` are what was sent. The
   north draw cuts the finished south and east references from `<Look>/raw.png` when needed. The
   chosen drawings are `<Look>/raw.png` (south and east are used, the upturned north is not) and `<Look>/raw_north.png`.
3. `cutout.py [Look ...]` lays each drawing on the place of the approved one, sets the pump's arm and writes the four textures. The script never writes `Scrapper`.
4. `sheet.py <out.png>` makes the sheet for the user; `sheet.py --judge <dir>` makes the pictures without names for a judge, who gets `judge.txt`.

`Scrapper/source/` holds the guides, drawings, prompts, scripts and judge's answers of the brass set as they were; its scripts run in a folder with a link `fw` to the mod folder,
the textures in `pieces/`, `raw_sheet.png` as `gen/sheet_2.png` and `raw_north.png` as `gen/north_2.png`. `compose.py <soil-reference.png>` takes the soil reference explicitly.
It uses the middle 3/4 of the pipe tile, as the game does. The older brass sheet `outlet.png` of 2026-12-27 used the whole tile, so its pipe is a quarter too thin. The textures were never touched by that fault.

## Not tested

Nothing here was seen in a game: no style def, no join, no stream, no blueprint.

# Where a hauling line meets each winch picture's drum

Mandrake's walk of 2026-12-12: "More thought needs to be given to where the drawn rope or cables or chains actually connect to the
winch." The game draws each hauling line from the leaf's tip, over its pulley on the frame, to the winch's drum. The drum of
each picture is in `DrawbridgeWinchDrums.Table` (`Source/RM_DrawbridgeMath.cs`). `DrawbridgeChecks`
(`Drawbridge_Ends_*`) sweeps the table over every look, facing and state.

## The measuring grid

- Each winch picture is 384 px square and is drawn 1.5 cells wide (`Graphic_Multi`, drawSize 1.5).
- Lay a 12 × 12 grid over the picture (32 px a square). x runs right from the left edge, y runs down from the top.
- For each picture and facing, read the drum's centre (x, y) and its radius r, all in grid units.
- `_south` and `_north` show the drum across its axis. The line leaves the drum's top.
- `_east` shows the drum end on, as a circle. The line leaves the rim at the tangent point that lies higher on screen, so it
  runs straight on toward its pulley. `_west` is `_east` mirrored.
- The values in the table were read by eye on the installed pictures on 2026-12-12.

## Rules for the redraw

These rules apply to `RIMMANDRAKE_REDRAW_DRAWBRIDGE_WINCHES_BARE_AND_PEGS_BY_STYLE`:

- Draw each drum bare: no rope, cable or chain painted coming off it. The game draws the line. Wound turns that stay on the
  drum are fine.
- Keep the drum where the table says, or change the table entry in the same landing.
- Keep the drum's top (`_south`, `_north`) and its upper rim (`_east`) clear of brackets, beams and motors. The line meets
  the drum there.
- A peg's ring is at 35% of its drawn height on a bollard peg, and at 80% on the steel clevis
  (`DrawbridgeArtPaths.BollardOrClevisRing`). Keep the ring at that height, with no rope stub painted on it.

## What the present pictures hide (2026-12-12)

| picture/facing | what covers the anchor |
|---|---|
| Steel/north, Steel_Futuristic/north, Steel_Industrial/north | baked chain piled on the drum's top |
| Steel/south, Steel_Futuristic/south, Steel_Industrial/south | baked chain hanging from the drum's front; the top is partly under the motor bracket or the hazard beam |
| Steel/east, Steel_Futuristic/east, Steel_Industrial/east | a baked chain wraps over the rim at the tangent and hangs off it |
| Steel_Modern/east | baked chains leave the drum to the right |
| Timber, Timber_Scrapper (all facings) | wound rope only; the anchor on top of the coil shows. The rope ends painted off the drum stay until the redraw |
| every peg | a baked rope stub at the top of the peg, above the ring |

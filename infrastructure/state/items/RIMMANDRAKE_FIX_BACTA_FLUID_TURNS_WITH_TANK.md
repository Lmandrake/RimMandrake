# RIMMANDRAKE_FIX_BACTA_FLUID_TURNS_WITH_TANK — the bacta fluid column turns with the tank and drains from the top

Found 2026-12-05 by the two art judges of BACTA_TANK_ART_1. Waits on the owner's game work pause (2026-12-02): Bacta is
not on the advancing list.

## refs
file: src/RimStarWars/Bacta/Source/CompBactaImmersion.cs
file: src/RimStarWars/Bacta/Defs/ThingDefs_Buildings/RSW_BactaTank.xml
def: ThingDef/RSW_BactaTank

## spec
`CompBactaImmersion.PostDraw` calls `GenDraw.DrawFillableBar` with `rotation = Rot4.North` and
`size = fluidBarSize` (0.55, 1.45). Read in RimSage: `DrawFillableBar` scales the filled quad along `size.x` and, for a
horizontal rotation, shifts it along world z. Two faults follow:
1. On an upright (north/south) tank the fluid level shrinks in width, not height.
2. `RSW_BactaTank` is `rotatable` with size (1,2): on an east/west tank the column still stands upright across the
   1-cell-tall body.
Fix: pass `Rot4.East` always; size `(fluidBarSize.y, fluidBarSize.x)` for a north/south tank, `(fluidBarSize.x,
fluidBarSize.y)` for an east/west tank (local x maps to world z, which fills bottom-up); rotate `fluidBarOffset` by
`parent.Rotation`. The tank body art since 2026-12-05 holds a 0.55x1.45-cell column in its glass, in every rotation.

## verify
Build with `winbuild.py`, deploy the Bacta small list, place a tank in each rotation with fluid at 25, 50 and 100%,
and capture each: the blue rises from the bottom of the glass and stays inside it.

## criteria
- The fluid level reads as a height in the glass on a north/south tank.
- On an east/west tank the column lies along the tank, inside its glass.

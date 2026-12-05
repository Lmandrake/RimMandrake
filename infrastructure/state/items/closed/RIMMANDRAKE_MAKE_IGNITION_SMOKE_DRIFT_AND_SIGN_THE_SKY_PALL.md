# RIMMANDRAKE_MAKE_IGNITION_SMOKE_DRIFT_AND_SIGN_THE_SKY_PALL

## spec
The owner's second look at Ignition's smoke, 2026-12-05 (his words are on the ledger event that filed this item).
1. The painted smoke does not change over time. Each cell's cloud is placed by a stable hash of the cell
   (`RM_SmokePaint.Hash01`, the quad's grow, offset and flips), so a dense plume reads as soot on the ground. The smoke
   must change slowly, as a smoke cloud does, and move with the wind.
2. The whole map changed hue after the large fires burned for a while, with the weather still reading Clear and no
   sign. A change of the whole sky by smoke must have a sign that the player can read.
3. At his walk he could not read the water reference of the Red sky station. Make it readable or remove it.

## verify
Offline: the paint's kernel gives a different cloud layout for the same cell at two times far apart, and the same
layout at two ticks close together (no flicker); the cost of a repaint stays within the mod's own budget test. The sky
sign has a kernel test: pall above its threshold gives the sign, below gives none. One live scene with a fresh judge
beside the game reads "the plume moves and changes" from two captures apart in time.

## criteria
The checks pass on main; the live scene's row is recorded or UNRUN with its command; a save is staged for his look.

## refs
file: src/RimMandrake/Ignition/Source/Kernel/RM_SmokePaint.cs
file: src/RimMandrake/Ignition/Source/Game/HeatAshSky.cs

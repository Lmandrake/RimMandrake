# For Miasma: surge and pool numbers checked against physics (science desk, 2026-12-22)

These are offline physics answers to "what drives the surge on a tidally locked world, how fast it walks, and how
fast the pools shrink". Nothing here is a ruling. The owner's line stands: the surge is core, and "the sea walks in
and goes home" (VISION.md).

Units and assumptions:
- 1 tick = 1.44 game-seconds [measured: GenDate.TicksPerDay 60000, TicksPerHour 2500].
- 1 cell = 1.5 m (ASSUMPTION).
- Every value below is in RM_DeltaTuningDef (Defs/MapGeneration/RM_Delta.xml) or DeltaParams (RM_DeltaKernel.cs).

## Numbers to change

| Number | Now | Suggest | Why |
|---|---|---|---|
| `poolDropMetresPerDay` | 0.045 | **0.012** (range 0.004 to 0.02) | Penman open-water evaporation over 729 cases (26 to 51 °C) came out at 1.0 to 30.5 mm/day, median 9.9; extended to the hottest tile (59.1 °C) the top is 31.9. None reached 45. Central case (arc 47, haze lets through 50 %, 80 % RH, 3.3 m/s, brine): 11.7 mm/day at 35 °C, 12.5 at the tile median 42.8 °C. Coastal case (arc 66, 30 °C): 6.0 mm/day [sourced: Penman, FAO-56]. Seepage into wet delta mud is small [guess ~60%]. Effect: pools last about 4 to 5 times longer. |
| `inlandDrop` (DeltaParams, RM_DeltaKernel.cs:34; set in code only, `new DeltaParams()` at RM_Delta.cs:187, so it needs a rebuild) | 0.40 m | **0.10 m** | Manning friction loss across a map of about 375 m during a 4 to 8 h rise is a few cm at n = 0.05. It reaches 0.3 m or more only on tree-choked ground (n = 0.15) with a fast rise [computed, rough: own model on Manning and the engineeringtoolbox n table]. Physical range: 0.05 to 0.15 m. |
| `peakMetres` | 0.34~0.68 | **0.27~0.51**, if the reach should stay the same | With drop 0.40, peaks 0.34/0.52/0.68 flood 0.25/0.42/0.58 of the land. With drop 0.10, peaks 0.27/0.39/0.51 flood the same fractions [computed: reach.py and match.py on the kernel's base profile]. Or keep the peaks, so surges reach further: 0.35/0.59/0.79 of the land at drop 0.10. That is a design choice. |
| `wrackLevel` (DeltaParams, RM_DeltaKernel.cs:39, compared with floodHeight at :398) | 0.46 | **0.35**, if inlandDrop goes to 0.10 | The old high-water line is computed from inlandDrop. At drop 0.10 and 0.46 it would sit at 0.52 of the land instead of 0.37, out of step with the surges a player sees [computed]. |
| `firstPeakMetres` | 0.52 | **0.39**, paired with the row above | Same reach match. |

## Numbers that hold

- `maxSquaresPerTick` 10: keep.
  - The front's real speed is limited by the level rise: dh/dt divided by the ground slope gives about 0.008 to
    0.14 cells/tick [guess ~60 %: not scripted].
  - Manning sheet flow gives 0.009 to 0.79 cells/tick [computed].
  - On a front 50 to 400 squares wide, 10 squares/tick is 0.025 to 0.2 cells/tick. That sits inside the Manning range.
  - A bore at sqrt(gh) (0.7 to 2.1 cells/tick) would need a large tide in a funnel. Ashkarr has none.
- `riseHours` 4 to 8: keep.
  - Wind setup builds over hours.
  - A 20 to 50 km lagoon or bay seiches in 3.5 to 9 h (Merian: 20 km at 1 m deep gives 3.5 h; 50 km at 3 m deep
    gives 5.1 h).
- `peakMetres` 0.34 to 0.68 can be reached:
  - By wind setup (Δh = sqrt(2κu²F cosφ/g + h²) − h, κ = 3.3e-6). At 8 m/s onshore, h 10 m, F 200 to 500 km:
    0.42 to 1.02 m. In a lagoon (h 1 m, F 20 km) the lake form Δh = 0.5κu²F/(gh) applies: 0.22 m at 8 m/s, 0.48 m at
    12 m/s [computed].
  - Plus low pressure, at 1 cm/hPa.
- `minGapDays` / `mtbDays`: no physics objection. A Grey Sea seiche (3 to 9 days, 100 to 10 m deep) can follow a
  storm with a smaller second surge.

## What drives the surge: wind spells, not a tide

- **No libration tide.** The world definition never mentions eccentricity, libration or a moon.
- **The everyday wind is too weak to give the peaks.**
  - The Miasma's tile-mean winds are 1.8 to 6.7 m/s (median 3.3); coastal tile means 1.8 to 2.4 m/s, strong share 0
    (some inland tiles reach 0.12) [planet wind model, `design/specs/2026-12-22-planet-wind-model/`].
  - These give a few cm to 0.3 m.
- **The Stormwall's strong winds are not on these coasts.** Its strong share of up to 0.29 is on Grey Sea tiles far
  from the Miasma; every sea tile within 800 km of the 12 coastal tiles has a strong share of 0.0005 or less. 8 m/s
  comes only in the "fresh" band (5.5 to 10.8 m/s): at most 10 % of the time on the coastal tiles, at most 29 % on
  the nearby sea [model].
- **Suggestion**: start a surge from a fresh-wind spell, an onshore wind of 8 m/s or more held for hours, rather than from
  the `mtbDays` clock alone. Scale the peak by u². This fits "no timer gives it away". It also gives the player a
  sign they can read: the wind turns onshore and rises before the warning.
- **Rain or meltwater: none at the coast.** Rain falls only high up on the dayside, and the median tile gets 0 mm.
  A river flood pulse is possible only on the 32 river tiles. It would come from the fresh edge.

## The premise, as evidence (question for the owner, not a change)

- Only 12 of the 93 Miasma tiles lie within one tile (about 200 km) of a sea:
  - Twilight Sea: 171, 1828, 8306, 8310, 18249 and 18267 (18267 is Dew Horn, the only river mouth);
  - Grey Sea: 6645, 11505, 14753, 14755, 16894 and 16895.
- The other 81 tiles have a median distance of 2,624 km to any sea (2,236 km over all 93) [measured: ASHKARR_WORLDMAP_tiles.csv]. No sea
  surge reaches them.
- A version that keeps "the sea walks in" everywhere: on inland tiles the "sea" is a brine lagoon or salt pan at the
  map's brine end, too small for the world map. The same wind setup works on it, at 0.22 to 0.48 m in a 20 km, 1 m
  lagoon at 8 to 12 m/s; the top peaks need a longer lagoon or a pressure low on top. Coastal tiles keep the true sea surge.
- Possible question card: "Inland Miasma maps: is the brine edge a lagoon that the wind pushes, or does the surge
  appear only on the 12 coastal tiles?"

## Sources (all fetched)

- https://en.wikipedia.org/wiki/Wind_setup
- https://en.wikipedia.org/wiki/Storm_surge
- https://en.wikipedia.org/wiki/Seiche
- https://en.wikipedia.org/wiki/Tidal_bore
- https://en.wikipedia.org/wiki/Manning_formula
- https://www.engineeringtoolbox.com/mannings-roughness-d_799.html
- https://en.wikipedia.org/wiki/Penman_equation
- https://www.fao.org/4/x0490e/x0490e07.htm
- https://en.wikipedia.org/wiki/Pan_evaporation

## Unchecked

- The cell size: 1.5 m is an ASSUMPTION.
- The depths of the Grey and Twilight Seas: not defined; I assumed 10 to 30 m.
- The haze transmittance and the humidity: not in the tile data; I swept 0.3 to 0.7 and 60 to 95 %.
- The pressure drop of a Stormwall low.
- In a live game: the width of the front, the real map slope, and "the time per tick read while the water moves"
  (VISION.md). Those are owed to a live run.

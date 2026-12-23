# For Windswept (run MovingDunes): the ordinary wind of each biome, where the Haboob may strike, and the severe storms

This file holds two tables. Table 1 is the wind and the Haboob (first pass). Table 2 is the severe-storm layer (second
pass, `planet_storms.py`).

## Table 1: the ordinary wind and the Haboob

From `design/specs/2026-12-22-planet-wind-model/` in the RimMandrake repo (item
`RIMMANDRAKE_BUILD_PLANET_WIND_MODEL_BY_HIS_OWN_HAND`, 2026-12-22). Speeds are on vanilla's scale, the one your
spec section 2 uses (0 to 2 ordinary). The ladder edges are matched to the Beaufort scale's m/s: breeze 0.1 = 0.3 m/s,
fresh 0.6 = 5.5, strong 1.2 = 10.8, gale 2 = 17.2, storm 3 = 24.5, hurricane 4.5 = 32.7. Bearings are toward, degrees
clockwise from north. Painted defs are named; your RM_ twin of each is in `design/RimMandrake/biome_mod_architecture.md`
(ExtremeDesert = Stillsand, Desert = Long Shade, AridShrubland = Leaning Scrub, ZBiome_Grasslands = Pyrelands).

How to read it for `WindsweptBiomeWind`:
- **base strength**: `ordinary` is the median wind of the biome's tiles. On the Pyrelands map today's game averages about 0.25 (1 on
  Ignition's unit), so the inner dayside should blow about three times harder than it does now.
- **gustiness** is on your contract's scale, 0 steady to 1 squally. **calm share** is the share of time under 0.1.
- **prevailing**: "toward the sun point" means use `lockToSubstellar` with the wind blowing TOWARD it (owner,
  2026-11-30, world definition 2c). That is the opposite of Stillsand's present lock, which blows along the shadows,
  away from the sun. A compass way is given where a small biome's tiles all agree.
- **gale or more** is the share of an ordinary year at rung 4 or above *from ordinary weather and gusts alone*. It is
  about 1 % or less in every biome; the worst regions are the Anvil (3 %) and the Stormwall (Nightspill, 2 %). Your DECIDE 3 (only
  events reach rung 6) fits this: no biome reaches rung 6 by chance.
- **Haboobs a year / peak / from**: where the Haboob event may strike, how often in a game year (mean over the biome,
  and its worst tile), its peak gust, and the way it comes from (blank when its storms come from all ways). The peak
  is rung 5 (storm), never 6. None strike on the night side or at sea.

| biome | ordinary | gustiness | calm share | over fire-driving (1.0) | gale or more | Haboobs/yr mean | worst tile | peak | from deg | prevailing |
|---|---|---|---|---|---|---|---|---|---|---|
| RUT_RustCathedral | 0.67 | 0.49 | 0.2 % | 15 % | 0.03 % | 0.12 | 1.53 | 3.26 | 234 | toward the sun point |
| RUT_Scarlands | 0.93 | 0.59 | 0.0 % | 44 % | 0.84 % | 0.25 | 5.02 | 2.15 | 255 | toward the sun point |
| RUT_TheForge | 0.78 | 0.67 | 0.1 % | 32 % | 1.27 % | 7.25 | 13.03 | 2.56 | 198 | toward the north-east |
| ZBiome_Grasslands | 0.78 | 0.52 | 0.1 % | 26 % | 0.51 % | 1.70 | 19.82 | 3.60 | 273 | toward the sun point |
| RUT_TheScald | 0.96 | 0.51 | 0.0 % | 44 % | 0.95 % | 0.00 | 0.00 | 0.00 | - | toward the east |
| RUT_Webwork | 0.54 | 0.47 | 0.2 % | 8 % | 0.04 % | 0.34 | 2.22 | 3.32 | 287 | toward the east |
| RUT_Greentide | 0.46 | 0.46 | 0.3 % | 6 % | 0.11 % | 0.25 | 1.82 | 3.27 | - | toward the east |
| RUT_ExtremeDesert | 0.67 | 0.51 | 0.1 % | 23 % | 0.58 % | 0.37 | 19.58 | 3.84 | - | toward the sun point |
| RUT_Miasma | 0.47 | 0.41 | 0.3 % | 8 % | 0.01 % | 0.02 | 0.37 | 2.13 | 301 | toward the sun point, turned 5 deg clockwise |
| RUT_FeverWood | 0.43 | 0.36 | 0.4 % | 1 % | 0.00 % | 0.01 | 0.10 | 1.47 | 183 | toward the south-east |
| RUT_Contagion | 0.50 | 0.58 | 0.3 % | 10 % | 0.69 % | 2.01 | 5.85 | 3.21 | 240 | toward the sun point |
| RUT_WeepingStones | 0.47 | 0.44 | 0.4 % | 10 % | 0.10 % | 1.00 | 9.65 | 3.47 | 274 | toward the east |
| RUT_CrackedLands | 0.41 | 0.41 | 0.4 % | 5 % | 0.19 % | 2.23 | 24.00 | 3.66 | - | toward the sun point |
| RUT_Desert | 0.40 | 0.36 | 0.5 % | 1 % | 0.02 % | 0.04 | 5.96 | 2.44 | - | toward the sun point |
| RUT_AridShrubland | 0.36 | 0.38 | 0.6 % | 3 % | 0.18 % | 0.56 | 9.06 | 3.52 | - | toward the sun point |
| RUT_GreySea | 0.39 | 0.29 | 0.3 % | 1 % | 0.03 % | 0.00 | 0.00 | 0.00 | - | toward the west |
| RUT_TwilightSea | 0.38 | 0.27 | 0.3 % | 1 % | 0.02 % | 0.00 | 0.00 | 0.00 | - | toward the east |
| RUT_Slime | 0.32 | 0.26 | 0.7 % | 0 % | 0.00 % | 0.00 | 0.00 | 0.00 | - | toward the sun point, turned 10 deg clockwise |
| RUT_PoisonForest | 0.28 | 0.29 | 1.1 % | 0 % | 0.00 % | 0.00 | 0.00 | 0.00 | - | toward the sun point |
| RUT_Wasteland | 0.37 | 0.33 | 0.5 % | 1 % | 0.01 % | 0.02 | 4.99 | 2.42 | 230 | toward the sun point |
| RUT_Sump | 0.33 | 0.29 | 0.5 % | 0 % | 0.00 % | 0.00 | 0.00 | 0.00 | - | toward the east |
| RUT_ForsakenCrags | 0.38 | 0.46 | 0.6 % | 7 % | 0.54 % | 0.00 | 0.23 | 1.20 | 102 | toward the sun point |
| RUT_TheRot | 0.33 | 0.38 | 1.0 % | 4 % | 0.64 % | 0.00 | 0.00 | 0.00 | - | toward the sun point |
| RUT_NightsideIce | 0.35 | 0.33 | 1.0 % | 2 % | 0.03 % | 0.00 | 0.00 | 0.00 | - | toward the sun point, turned 3 deg clockwise |
| RUT_BlueDesert | 0.36 | 0.34 | 1.1 % | 2 % | 0.02 % | 0.00 | 0.00 | 0.00 | - | toward the sun point |
| RUT_Umbra | 0.35 | 0.29 | 1.0 % | 1 % | 0.00 % | 0.00 | 0.00 | 0.00 | - | toward the sun point |
| RUT_PropaneLake | 0.13 | 0.09 | 14.5 % | 0 % | 0.00 % | 0.00 | 0.00 | 0.00 | - | toward the sun point |

Assumed, not measured: the peak mean wind (10 m/s), every biome's roughness and loose ground, the storm rate, and the
24-a-year top. Each is marked `ASSUMPTION` in `planet_wind.py`. The full table per tile is `planet_wind_tiles.csv`.


## Table 2: severe storms by biome (second pass, `planet_storms.py`)

How to read it:
- **storm days / severe days** are days of a 60-day game year with a thunderstorm, and with a severe one, at a tile of
  the biome (mean over the biome's tiles; and its worst tile). They are relative within this planet, not calibrated
  counts, and they rest most on one assumed choice (README second section, "How sure"): under the other two choices
  tried, the Anvil's 17 severe days a year become 31 or 9. All severe storms lie inside arc 42 of the sun point.
  Nothing convects on the outer day side, at the terminator or on the night side, because warm upper air puts a lid there.
- **organised days**: days a year on which the storms organise into squall lines or long-lived storm clusters (shear
  of 13 m/s or more between the ground and 6 km, more than 32 mm of water in the air). These need no Coriolis spin.
- **downburst peak**: the strongest storm outflow gust in the biome, on the game's scale and the Windswept rung. In
  the dry, high-based storms of the inner desert it reaches the "hurricane" rung (5.1 to 5.7 = 36 to 40 m/s). That is
  above the Haboob's peak in Table 1 (3.3 to 3.8), because a downburst is the gust right under the storm and a Haboob
  is its outflow front far from it. For DECIDE 3: the only path to rung 6 is a storm event, so rung 6 fits as an
  event, never as ordinary weather.
- **hail at the ground**: the largest stone that survives the fall through the warm lower air. Stones grow to 6 to
  15 cm aloft, and most melt on the way down.
- **lightning** is the CAPE × precipitation proxy, scaled 0 to 100 at the worst tile. **rain lost before ground**: the
  share of a storm's rain that evaporates on the way down. Where it is high the storms are dry thunderstorms, whose
  lightning lands on dry ground and starts fires (Ignition may care).
- **flash flood** is scaled 0 to 100 at the worst tile. It sits on lowland tiles whose painted rain is 0, so in the
  game today it cannot happen; README "Against the rulings".
- **cold-air front**: the night's cold pool running sunward as a standing density current (mean over the biome,
  zeros included). It reaches arc 65 at most. It brings a wind shift and gusts up to 16 m/s (1.85 game), not storms.
- On 19 terminator-sea tiles the front would make lake-effect snow squalls, coming ashore on 6 night-side shore tiles
  (Twilight Crags, Nightspill). This is a proxy, and 17 of those sea tiles are painted below −2 °C, so they may be ice.
  See `planet_storm_tiles.csv`, columns `lake_effect_*`.

| biome | storm days/yr (mean) | severe days/yr (mean / worst tile) | organised days/yr | downburst peak (game, rung) | hail at ground, max cm | lightning (0-100) | rain lost before ground | flash flood, worst (0-100) | cold-air front, mean m/s (game) |
|---|---|---|---|---|---|---|---|---|---|
| RUT_RustCathedral | 6.5 | 5.0 / 44 | 3.8 | 5.5 hurricane | 3.9 | 1.9 | 92 % | 14 | 0.0 (0.00) |
| RUT_Scarlands | 5.1 | 4.6 / 43 | 4.8 | 5.1 hurricane | 0.0 | 1.0 | 90 % | 13 | 0.0 (0.00) |
| RUT_TheForge | 42.3 | 25.9 / 49 | 0.6 | 3.0 gale | 5.1 | 16.6 | 76 % | 100 | 0.0 (0.00) |
| ZBiome_Grasslands | 8.3 | 7.8 / 50 | 1.4 | 4.8 hurricane | 4.5 | 6.7 | 81 % | 100 | 0.0 (0.00) |
| RUT_TheScald | 13.2 | 13.2 / 31 | 0.7 | 2.0 gale | 5.9 | 15.4 | 46 % | 0 | 0.0 (0.00) |
| RUT_Webwork | 9.7 | 8.4 / 49 | 2.8 | 4.7 hurricane | 4.3 | 4.8 | 79 % | 81 | 0.0 (0.00) |
| RUT_Greentide | 9.5 | 8.2 / 46 | 1.9 | 3.8 storm | 5.8 | 5.7 | 78 % | 64 | 0.0 (0.00) |
| RUT_ExtremeDesert | 1.0 | 0.9 / 48 | 0.4 | 5.7 hurricane | 4.8 | 0.3 | 90 % | 74 | 0.0 (0.00) |
| RUT_Miasma | 3.6 | 3.1 / 42 | 3.2 | 4.2 storm | 0.0 | 0.5 | 89 % | 15 | 0.0 (0.00) |
| RUT_FeverWood | 0.0 | 0.0 / 0 | 0.0 | 2.0 gale | 0.0 | 0.0 | 73 % | 0 | 0.0 (0.00) |
| RUT_Contagion | 5.8 | 4.4 / 50 | 0.1 | 3.1 storm | 4.4 | 2.8 | 78 % | 97 | 0.0 (0.00) |
| RUT_WeepingStones | 4.3 | 3.7 / 48 | 2.0 | 4.4 storm | 3.3 | 2.5 | 82 % | 81 | 0.0 (0.00) |
| RUT_CrackedLands | 2.2 | 2.1 / 50 | 0.1 | 4.3 storm | 5.6 | 2.3 | 69 % | 96 | 1.0 (0.17) |
| RUT_Desert | 0.0 | 0.0 / 0 | 0.0 | - | 0.0 | 0.0 | - | 0 | 1.4 (0.21) |
| RUT_AridShrubland | 0.5 | 0.4 / 43 | 0.2 | 3.8 storm | 2.6 | 0.2 | 82 % | 46 | 2.0 (0.26) |
| RUT_GreySea | 0.0 | 0.0 / 0 | 0.0 | - | 0.0 | 0.0 | - | 0 | 2.9 (0.35) |
| RUT_TwilightSea | 0.0 | 0.0 / 0 | 0.0 | - | 0.0 | 0.0 | - | 0 | 2.1 (0.27) |
| RUT_Slime | 0.0 | 0.0 / 0 | 0.0 | - | 0.0 | 0.0 | - | 0 | 4.6 (0.51) |
| RUT_PoisonForest | 0.0 | 0.0 / 0 | 0.0 | - | 0.0 | 0.0 | - | 0 | 4.4 (0.49) |
| RUT_Wasteland | 0.0 | 0.0 / 0 | 0.0 | 2.9 gale | 0.0 | 0.0 | 83 % | 0 | 5.1 (0.56) |
| RUT_Sump | 0.0 | 0.0 / 0 | 0.0 | - | 0.0 | 0.0 | - | 0 | 4.6 (0.51) |
| RUT_ForsakenCrags | 0.0 | 0.0 / 0 | 0.0 | - | 0.0 | 0.0 | - | 0 | 6.7 (0.74) |
| RUT_TheRot | 0.0 | 0.0 / 0 | 0.0 | - | 0.0 | 0.0 | - | 0 | 5.9 (0.65) |
| RUT_NightsideIce | 0.0 | 0.0 / 0 | 0.0 | - | 0.0 | 0.0 | - | 0 | 5.3 (0.58) |
| RUT_BlueDesert | 0.0 | 0.0 / 0 | 0.0 | - | 0.0 | 0.0 | - | 0 | 5.8 (0.63) |
| RUT_Umbra | 0.0 | 0.0 / 0 | 0.0 | - | 0.0 | 0.0 | - | 0 | 2.5 (0.31) |
| RUT_PropaneLake | 0.0 | 0.0 / 0 | 0.0 | - | 0.0 | 0.0 | - | 0 | 0.2 (0.07) |

Assumed, not measured: the Scald's altitude, the upper-air choice, the jet speed, the trigger chances, and every
efficiency in `planet_storms.py` (each marked `ASSUMPTION`). The full table per tile is `planet_storm_tiles.csv`.

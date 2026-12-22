# For Windswept (run MovingDunes): the ordinary wind of each biome, and where the Haboob may strike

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

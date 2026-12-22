# The wind of Ash'karr, and where Haboobs strike (2026-12-22)

Item `RIMMANDRAKE_BUILD_PLANET_WIND_MODEL_BY_HIS_OWN_HAND`. Program `planet_wind.py`; tests `selftest_planet_wind.py`
(seen red `red_run.txt`, then green 14/14 `green_run.txt`); outputs `planet_wind_tiles.csv` (one row per tile),
`planet_wind_biomes.csv`, `planet_wind_latitude.csv`. Speeds are on the game's scale (vanilla 0 to 2; Ignition's unit is
4 times this). "Ordinary" is the median wind.

![mean wind](map_mean_wind.png)
![Haboob risk](map_haboob_risk.png)

**What existed.** The owner's ruling of 2026-11-30 (`design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md` §2c)
fixes the direction: on both sides the ground wind blows toward the sun point, and the Stormwall stands at the terminator.
No field of speeds existed, so this work builds one. It is one overturning cell about the sun axis, with speeds from
continuity (air rises over the sun point and at the Stormwall and sinks everywhere else). Slope, cold-air drainage,
roughness and the slow spin then bend and slow the wind on each tile.

**By latitude.** Arc from the sun is the axis, not latitude. On the day side the ordinary wind is 0.52 to 0.58 at
latitudes below 40° and falls to about 0.33 at the poles. Haboobs strike only between 40° S and 40° N, most often at 20° S to
10° S (1.7 a year). On the night side it is 0.31 to 0.39 at every latitude. Coriolis comes only from the one turn a
year (60 days). At the poles it is 4.7 times weaker than Earth's at 4.5°, and real tropical cyclones rarely form that
close to the equator ([tropical cyclogenesis](https://en.wikipedia.org/wiki/Tropical_cyclogenesis)). It turns the
ground wind 0° at the equator to 14° at the poles, clockwise in the north. A 500 km storm in a 20 m/s wind has a
Rossby number of at least 16 anywhere on Ash'karr (Earth at 4.5°: 3.5). **So no storm here spins up into a hurricane.**
The papers agree: a slow rotator carries one cell from day to night ([Haqq-Misra et al. 2018](https://arxiv.org/abs/1710.00435)),
and its surface winds converge on the sun point ([Merlis & Schneider 2010](https://arxiv.org/abs/1001.5117)). Cyclones
need faster spin and open warm ocean ([Garcia et al. 2024](https://arxiv.org/abs/2402.16687)). The only spin here needs
no Coriolis: dust devils on the hot flats ([dust devil](https://en.wikipedia.org/wiki/Dust_devil); `dust_devil_index`).

**By biome** (ordinary / share of time over Ignition's fire-driving 4 / gale or worse):
- **Windiest: the inner day side, arc 10 to 40.** The Scald sea 0.96 / 44 % / 1 %, Warscar 0.93 / 44 %, Pyrelands
  0.78 / 26 %, the Forge 0.78 / 32 %, Stillsand 0.67 / 23 %. The Anvil region is the windiest place on the planet (0.99, gales 3 %).
- **Moderate: arc 40 to 70, on rough or wet ground.** Webwork 0.54, Greentide 0.46, Weeping Stones 0.47, Cracked Lands 0.41.
- **Still: the terminator and the night side.** Long Shade 0.40, Wasteland 0.37, Rot 0.33, Umbra 0.35, Poison Forest
  0.28. Fire-driving wind blows there 0.5 % to 4 % of the time. The Propane Lake is the stillest at 0.13 (calm 15 %).
  Steep cold slopes drain cold air downhill and gust (Forsaken Crags, the Rot's ranges).
- **The Stormwall's squalls** are strongest where the tile data's temperature cliff lies, just inside the night (arc
  100 to 125: Nightspill, Gray Crags, Twilight Crags). There they bring gales up to 2 % of the time.

**Haboobs.** Rain from a storm falls into dry hot air and evaporates, and the chilled air hits the ground and runs out
as a density current ([haboob](https://en.wikipedia.org/wiki/Haboob), [downburst](https://en.wikipedia.org/wiki/Downburst),
[Knippertz et al. 2007](https://doi.org/10.1029/2007JD008774)). The model uses the planet's 936 day-side rain tiles as
storms, takes the chill from the wet bulb, and gets the speed from Benjamin's front law
([gravity current](https://en.wikipedia.org/wiki/Gravity_current)). It lifts dust only on loose, dry ground.
- **They strike in a ring round the Scald**, out of the Cratercrown into the Dune Sea, the Anvil and the Pyrelands.
  They also come **off the Dew Horn and the Ashfall Range into the Cracked Lands and the Weeping Stones**, and off the
  Forge. The worst tile gets 24 a year (the scale is set there). Means: Forge 7, Cracked Lands 2.2, Pyrelands 1.7. Each
  comes *from* its mountain (`haboob_from_deg`), often against the ground wind.
- The peak front gust is 3.3 to 3.8 game units (26 to 29 m/s), the Windswept "storm" rung, at or just above the
  published 35 to 100 km/h. **None strike on the night side or at sea, and almost none in Fever Wood or Miasma.**

**Against today's game.** On the Pyrelands map today averages about 1 on Ignition's unit, where 3 was meant as ordinary,
and drives fire 4 % of the time. This model gives the Pyrelands biome 0.78 (3.1 on Ignition's unit) and fire-driving
wind 26 % of the time. **So today's game is about three times too still on the inner day side.** The night side
(ordinary 0.38) is closer to today's level, but nobody has measured today's game on a night map.

**Assumed** (each one is marked `ASSUMPTION` in `planet_wind.py`): an Earth-sized planet; a peak mean wind of 10 m/s;
25 % of the rising air in the Stormwall; the ground-drag rate, which sets the 14° turn; slope steering; every biome's
roughness and loose ground; the storm rate and the 24-a-year top; the outflow's depth and efficiency. **Sourced:** the
geometry, the tile data, the [Beaufort edges](https://en.wikipedia.org/wiki/Beaufort_scale), the
[log wind profile](https://en.wikipedia.org/wiki/Log_wind_profile), Magnus's vapour pressure, the
[Rice distribution](https://en.wikipedia.org/wiki/Rice_distribution) of gusts and the papers above. No real place's
haboob count per year could be fetched, so the counts here are relative.

# RESULT: planet wind model (RIMMANDRAKE_BUILD_PLANET_WIND_MODEL_BY_HIS_OWN_HAND), 2026-12-22

The order came from the user at about 11:55 AM PST on 2026-12-22, and it replaces the ticket's opening line: "explore where on this particular
tidally locked worldmap, by real physics, the wind would blow according to the current model and where variability and
cyclone-like forces might make fearsome windstorms as a function of latitude and biome."

## What was built (all in this folder)
- `planet_wind.py`: it reads `world/ASHKARR_WORLDMAP_tiles.csv`, takes about 8 s serially, and writes the outputs below.
- `selftest_planet_wind.py`: 14 tests. Eight are known-answer cases: bearing, the zero ends of the continuity profile, mass
  continuity against an independent integral, the Beaufort anchors, the Rice limits, Coriolis magnitude, the wet-bulb
  energy balance, and the gravity-current law. Six test properties of the whole map. All 13 first tests went red against a stub
  (`red_run.txt`). The 14th, cold-slope drainage, was added later and was seen red with the drainage switched off (in
  `red_run.txt`). All 14 are green (`green_run.txt`). The first real run caught one bug: the wet-bulb bisection was reversed.
- `planet_wind_tiles.csv`: one row per tile for all 21,872 tiles. Each row gives the bearing toward and from, the mean and its
  swing, the ordinary wind, gustiness, steadiness, the share of time in each rung of the Windswept ladder, the share over
  fire-driving strength, Haboobs a year with their peak and their direction, katabatic drainage, the Stormwall swing,
  and a dust-devil index.
- `planet_wind_biomes.csv` and `planet_wind_latitude.csv`: one table by biome, and one by latitude band and side.
- `map_mean_wind.png` and `map_haboob_risk.png`: the two planet maps, with labels.
- `README.md`: the plain-words page for the owner.
- `for_windswept_inbox.md`: the biome table, ready for the Conductor to copy into the MovingDunes run's inbox.
- A fresh Opus judge read the page, the inbox file, the maps and the code. The verdict was PASS WITH FIXES. The judge
  found the Scald hidden on the map, latitude numbers missing, the Stormwall placed wrongly, labels missing, and small
  overclaims. All of these were fixed.

## The three findings that matter most
1. **No hurricanes, by physics.** The planet turns once a year (60 days), so at its poles Coriolis is 4.7 times weaker
   than Earth's at 4.5°, where real tropical cyclones rarely form. A storm 500 km wide has a Rossby number of at least
   16 everywhere. Nothing spins up into a cyclone. The fearsome windstorms here are Haboobs (cold outflows) and the
   Stormwall's squalls, not spinning storms. The only spin is dust devils and the eddies along a gust front.
2. **Haboobs strike in a ring round the Scald and off the Dew Horn and the Ashfall Range.** These are the only places
   where the dayside rain falls next to dry, loose ground: the Dune Sea, the Anvil, Pyrelands, the Cracked Lands, the
   Weeping Stones and the Forge. None strike on the night side, at sea, or in the wet forests. A Haboob peaks at the
   Windswept "storm" rung (3.3 to 3.8). It never reaches "hurricane" (4.5 and above), which bears on the spec's DECIDE 3.
3. **Today's game is about three times too still on the inner dayside.** The model's ordinary wind on Pyrelands is 0.78
   (3.1 on Ignition's unit), and it drives fire 26 % of the time. Today the wind averages about 1 on Ignition's unit and
   drives fire 4 % of the time. The night side is truly still (ordinary about 0.38, fire-driving wind under 5 % of the time).
   The windiest place on the planet is the Anvil, under the sun.

## Assumed and measured
- **Measured or sourced:** the tile data, the geometry and bearings, Coriolis on a 60-day rotation, the Beaufort edges,
  the log wind profile, Magnus's formula, Benjamin's front law, the Rice distribution, and the published shape of
  slow-rotator circulation. The papers are Merlis & Schneider 2010, read in full from its PDF, Haqq-Misra et al. 2018,
  Garcia et al. 2024 and Yan & Yang 2020 (abstracts). The haboob physics comes from Knippertz et al. 2007 and Heinold et al. 2013
  (abstracts) and from Wikipedia's haboob, downburst and gravity-current pages. Each source is cited by URL on the page.
- **Assumed:** each choice below is marked `ASSUMPTION` in `planet_wind.py`.
  - The planet is Earth-sized.
  - The peak mean wind is 10 m/s.
  - 25 % of the rising air rises in the Stormwall.
  - The ground drag rate sets the 14° Coriolis turn.
  - Slope steering, the katabatic constants, and every biome's roughness and loose ground.
  - The storm rate, and the worst tile's 24 Haboobs a year, which sets the scale.
  - The outflow's depth and efficiency, and the gust factor.
  - Pairing the Windswept rung names with the Beaufort numbers of the same names.

## What I could not do
- **No real haboob count per year.** I could not fetch one for Khartoum, Phoenix or Arabia: the NWS pages returned
  404, Wiley returned 403, and the abstracts give no counts. The counts per year are therefore relative. Only the top
  is set, at 24.
- **The jets are not modelled.** The superrotating jet aloft and its Rossby gyres are left out, and so is the eastward
  offset of the hot spot. The owner's ruling (R4) puts the jet at altitude, out of the player's wind. For a 60-day
  rotator the gyres are weak: this is [guess ~70%], from the regime paper's slow-rotator class.
- **No fluid simulation.** The mean flow is an axisymmetric continuity model with corrections on each tile. It is not
  a GCM.
- **The Stormwall's position is the tile data's.** Its squalls are strongest where the painted temperature cliff lies,
  about 20° into the night side (arc 100 to 125), not at arc 90. Whether the painted cliff or the ruled terminator
  is right is the owner's call.
- **Today's game has not been measured on a night map.** The comparison with the game rests on the ticket's
  Pyrelands figures alone.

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

---

# RESULT, second pass: the severe-storm layer, 2026-12-22

His words (about 2:38 PM PST): "But there's GOT to be some vicious convection from all that intense heating and high
temperature and humidity around there, right? Severe storm activity and lots of ambient temperature gradients..." and
then "And make sure to consider the wildly different day and night temperatures".

## What was built (all in this folder; the first pass's outputs are kept)
- `planet_storms.py`: it runs `planet_wind.run_model`, then the storm layer, in about 10 s serially. The layer has six
  steps. (1) A steady humidity field per tile, carried by the wind model's own mean wind on the tile graph. Its sources
  are evaporation off the Scald, the terminator seas, rivers and swamps; its sinks are entrained dry air and dew or fog
  at saturation. Tagged runs say where each tile's vapour came from. (2) One upper-air column for the whole planet
  (the weak temperature gradient of a slow rotator), set by the mean of the convecting ground air, and CAPE and CIN
  of a lifted surface parcel against it, with a pseudo-adiabat in pressure. (3) The 0 to 6 km shear from the ground
  wind against the return flow and an assumed jet. (4) The day-night contrast: a standing cold-air front by Benjamin's law where the
  night's cold pool meets warmer air, the land-sea breeze front, and lake-effect squalls. (5) Storm days and severe
  days from the day-to-day swing of the ground air's moist static energy and the trigger chances. (6) Hazards:
  downburst gust, hail aloft and at the ground, lightning, dry lightning, flash floods and organised systems. It also
  flags tiles where physics and the rulings disagree.
- `selftest_planet_storms.py`: 14 tests. Eight are known-answer cases: moist static energy kept by a lifted parcel,
  Espy's cloud-base rule, zero CAPE for the reference parcel, CAPE against the published share of the energy surplus,
  the cold-ground lid, the hail and downburst anchors, and the surge law. Six test properties of the whole map. All 14
  went red against a stub (`red_run_storms.txt`), then green (`green_run_storms.txt`). The first pass's 14 tests are
  still green.
- `planet_storm_tiles.csv` (one row per tile), `planet_storm_biomes.csv`, `planet_storm_regions.csv`,
  `planet_storm_sensitivity.json` (three upper-air closures and three jet speeds), `map_severe_storms.png` (the whole
  planet, and a zoom on the storm core).
- `README.md`: a new section that answers his question first. `for_windswept_inbox.md`: rewritten to hold both tables.

## The three findings that matter most
1. **Yes, the convection is vicious, and it is in one place: the eastern Scald and the hot ground sunward of it (the
   Anvil, the inner Dune Sea, the Rust Cathedral), inside about 40° of the sun point.** The wind carries Scald air with
   dew points of 38 °C (47 °C at the edge) onto 64 °C ground. In the default run the severe-storm CAPE is 9,000 to
   14,000 J/kg at the median and 26,000 at the worst, several times Earth's strongest (5,000 to just over 8,000).
   Updrafts are 50 to 80 m/s. The worst tile, in the Anvil, has a severe storm on 50 of the 60 days of the year. These
   figures are an upper estimate. In the most self-consistent choice of upper air (the Scald run), the median CAPE is
   5,000 to 6,000 J/kg, Earth's extreme, and the worst tile is 12,800.
2. **Over the hot desert they are dry storms, and their downbursts reach the "hurricane" rung.** The cloud base is 3
   to 4 km up, so most of the rain evaporates before it lands. Downbursts reach 36 to 40 m/s (5.1 to 5.7 game). The
   hail grows to 15 cm aloft, and most of it melts before it lands. Where the jet's shear meets this air (the Anvil,
   the inner Dune Sea, the Rust Cathedral), the storms organise into long-lived squall lines and storm clusters
   without any spin: 339 tiles get one on at least one day a year. "No spin" is not "no severe storms".
3. **The day-night contrast puts a lid on the terminator; it does not make thunderstorms there.** The upper air is
   one warm column set by the substellar convection, so wherever the ground is cooler, warm air sits on cold. The lid
   is 8 K at arc 65, 29 K at the terminator and 73 K at arc 130. That is an upper estimate, because the model carries the
   column down to the ground. Nothing convects beyond arc 46, nor beyond arc 69 under any choice tried. What the
   contrast does make is a standing cold-air front: the night's cold pool runs sunward at about 8 m/s (up to 16 m/s),
   back to about arc 65. Where it crosses the terminator seas it may make lake-effect snow squalls (a proxy; most of
   those seas are painted below freezing).

## For the owner: where physics and the rulings disagree (nothing was changed)
- The Stormwall's "lightning" (§2c) cannot come from moist convection under this lid. It needs another cause.
- The lake-effect squalls would snow the terminator seas' vapour onto 6 night-side shore tiles, against R8 and §4
  (nothing falls on the night side). If the ruling holds, those seas are frozen (17 of 19 painted below −2 °C) or too cold.
- §4.1 puts rain only at altitude, mostly on the Cratercrown, and §6b paints 0 on the lowlands. Physics puts the
  storms over the Scald, the Anvil and the inner Dune Sea, and 401 land tiles there get rain at the ground at least
  once in 10 years where the painting has 0. Most of those storms are dry, and most of the rain evaporates. The
  painted rain sits mostly on the Dew Horn and the Ashfall Range, where physics gives almost no storms (forced
  orographic rain is not modelled). The first pass's Haboobs off the Dew Horn and the Ashfall Range rest on that
  painting, not on this physics.

## Assumed and measured
- **Measured or sourced:** the tile data; the thermodynamics (Magnus, the moist-adiabatic ascent, moist static energy,
  Espy's rule, all tested); the CAPE definition and w = sqrt(2 CAPE); the even upper-air temperature of slow rotators
  ([Mills & Abbot 2013](https://arxiv.org/abs/1308.1670), [Wang & Yang 2023](https://arxiv.org/abs/2304.11627),
  abstracts); deep convection under the sun ([Song et al. 2022](https://arxiv.org/abs/2108.04143),
  [Yang et al. 2013](https://arxiv.org/abs/1307.0515), [Sergeev et al. 2025](https://arxiv.org/abs/2504.19883),
  abstracts); the share of the energy surplus that becomes CAPE ([Wang & Moyer 2022](https://arxiv.org/abs/2212.05548),
  abstract: about 25 % on Earth's mid-latitudes; this model 34 %); the downburst and hail anchors, the thresholds for
  organised systems, the lake-effect and thundersnow thresholds, and the dry thunderstorm (Wikipedia pages, each cited
  by URL in the README); the lightning proxy ([Tippett et al. 2018](https://arxiv.org/abs/1810.00930), abstract).
- **Assumed** (each marked `ASSUMPTION` in `planet_storms.py`): the Scald's altitude (400 m), evaporation and
  entrainment rates, the upper-air choice, the jet (15 m/s) and the return flow, the day-to-day swing, the trigger
  chances, the updraft and downdraft efficiencies, hail melt and rain evaporation, runoff, the front's depth and
  threshold, and the sea tile's painted temperature as its water temperature. The upper-air choice matters most: the
  tiles with a severe storm every year are 1,578, 704 or 341 under the three choices. The centre (Scald and Anvil)
  and the dead terminator hold under all three.
- **A fresh Opus judge** read the README section, the map, the code and the tests (it ran them: green). Verdict: PASS
  WITH FIXES, 13 findings. All were fixed. The CAPE is now called an upper estimate, with the Scald run beside it. The
  rain conflict is recounted against §4.1 (401 tiles, not 14). The lake-effect is called a proxy, with the frozen-sea
  caveat. The "dry lightning" wording, the ground-hail figure and the citations are fixed. The lid caveat is stated.
  The surge is renamed a standing front. The arc-70 limit is now recorded in the sensitivity file and pinned by a
  test. The jet's non-monotonic effect is explained. Dead code is removed. The map labels the inner Dune Sea and has
  a full legend. The jargon is glossed.

## What I could not do
- **No storm count was calibrated.** I fetched no paper that gives severe-storm days a year for a hot desert or for a
  tidally locked planet, so storm days, the lightning index and the flood index are relative.
- **No published hot-climate CAPE scaling law was fetched.** The Science lightning paper (DOI 10.1126/science.1259100)
  returned 403, and the arXiv searches found no other scaling paper. The CAPE here comes from a parcel
  lifted against a column, not from a scaling law; Wang & Moyer 2022 is the only published scaling checked.
- **Orographic rain is not modelled.** Forced lifting over the Cratercrown, the Dew Horn and the Ashfall Range would
  make rain without CAPE. This is probably why the painting puts rain there.
- **No cloud-resolving or GCM run, no diurnal cycle** (there is none on a locked world), **and no jet from first
  principles.** The jet speed is assumed (Hammond et al. 2020 give the mechanism, not a number).
- **The Stormwall's own dynamics** (the two cells meeting) are not modelled beyond the standing cold-air front, and
  the front is a steady field with no event frequency.
- **No water temperature.** The terminator seas' lake-effect uses the painted tile temperature as the water's.

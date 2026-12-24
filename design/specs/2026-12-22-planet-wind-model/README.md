# The wind of Ash'karr, and where Haboobs strike (2026-12-22)

Item `RIMMANDRAKE_BUILD_PLANET_WIND_MODEL_BY_HIS_OWN_HAND`. Program `planet_wind.py`; tests `selftest_planet_wind.py`
(seen red `red_run.txt`, then green 14/14 `green_run.txt`); outputs `planet_wind_tiles.csv` (one row per tile),
`planet_wind_biomes.csv`, `planet_wind_latitude.csv`. Speeds are on the game's scale (vanilla 0 to 2; Ignition's unit is
4 times this). "Ordinary" is the median wind.

![mean wind](map_mean_wind.png)
![Haboob risk](map_haboob_risk.png)

**What existed.** The owner's ruling of 2026-11-30 (`design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md` §2c)
fixes the direction: on both sides the ground wind blows toward the sun point, and the Stormwall stands at the terminator.
On 2026-12-24 the owner ruled that this is the average, and
that "there are gusty variations and storms that change it temporarily" (same section). The plan that puts it into the game
is `concepts/MovingDunes/SUNWARD_WIND_PLAN.md` in the hansolo repository.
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

---

# The storms of Ash'karr: where the vicious convection is (2026-12-22, second pass)

Program `planet_storms.py` (on top of `planet_wind.py`); tests `selftest_planet_storms.py` (seen red 0/14 against a
stub, `red_run_storms.txt`, then green 14/14, `green_run_storms.txt`); outputs `planet_storm_tiles.csv` (one row per
tile), `planet_storm_biomes.csv`, `planet_storm_regions.csv`, `planet_storm_sensitivity.json`, and the map below.

![severe storms](map_severe_storms.png)

**His question: "there's GOT to be some vicious convection from all that intense heating and high temperature and
humidity around there, right?"** Yes. By Earth's measure it is at least as violent as Earth's worst, and in the default
run several times worse. But it is packed into one place: **the eastern half of the Scald and the hot ground just
sunward of it, the Anvil and the inner Dune Sea, inside about 40° of the sun point.** All 704 tiles that get a severe
storm at least once a year lie inside arc 42, and 680 of them lie west of the sun point, downwind of the Scald.
- **The Scald itself:** a severe storm on 13 days of the 60-day year (31 at the worst tile). The storm energy (CAPE,
  the energy a rising bubble of air gains from its own buoyancy) on those days is 14,000 J/kg at the median and 26,000
  at the worst. On Earth 2,500 J/kg counts as "large", and the strongest examples on the
  [CAPE page](https://en.wikipedia.org/wiki/Convective_available_potential_energy) run from 5,000 to just over 8,000.
  Updrafts run at about 60 m/s and up to 80. Hail grows to 10 cm aloft, but it falls through almost 10 km of air above
  freezing, so most stones that reach the water are near 1 cm, and the biggest are 6 cm. Cloud bases sit at about 950 m, so
  half the rain reaches the sea, and the lightning is densest here.
- **The Anvil (the sun point):** a severe storm on 17 days a year across the region, and on **50 of the 60 days** at
  its worst tile, the most storm-struck place on the planet. The CAPE is 9,000 J/kg at the median. The cloud base is
  3.2 km up in 64 °C air, so only about an eighth of the rain reaches the ground. **These are dry thunderstorms**
  ([dry thunderstorm](https://en.wikipedia.org/wiki/Dry_thunderstorm)): about 88 % of their rain evaporates on the
  way down. The evaporation chills the air, and it falls as downbursts of 29 m/s at the median and **40 m/s at the
  worst** (5.7 on the game's scale, the Windswept "hurricane" rung). Their outflows are the Haboobs.
- **The inner Dune Sea, the Rust Cathedral and the Scorch:** 5 severe days a year, 44 to 50 at the worst tiles. These
  are the same dry, high-based storms, with downbursts of up to 33 to 38 m/s. The inner Dune Sea has the worst flash
  floods on the planet: the little rain that lands falls on bare ground in short, hard bursts.

**Why there.** The ground wind blows sunward across the Scald, from the Cratercrown toward the Anvil (first pass, R4).
The Scald is a 46 °C sea, 52 °C at its sunward edge. The air crossing it takes up vapour until its dew point is 38 °C at
the median and 47 °C at the edge. (The [wet-bulb page](https://en.wikipedia.org/wiki/Wet-bulb_temperature) gives a
35 °C dew point at Dhahran on the day of Earth's highest heat index. That is far above ordinary, though the page does
not call it the record.) The wind then carries this air onto 64 °C ground at the sun point. On a planet that turns once a
year, the air above the ground layer cannot hold temperature differences: one temperature column stands over the
whole planet ([Mills & Abbot 2013](https://arxiv.org/abs/1308.1670), [Wang & Yang 2023](https://arxiv.org/abs/2304.11627)).
The air that convects sets that column, and the deep convection sits over the area under the sun
([Song et al. 2022](https://arxiv.org/abs/2108.04143)). Air richer in heat and vapour than the column's source is
buoyant against it. The Scald-fed air is the richest on the planet. CAPE then grows with that surplus. This model
turns 34 % of the surplus into CAPE. [Wang & Moyer 2022](https://arxiv.org/abs/2212.05548) find about 25 %, but on
Earth's mid-latitudes, not in 55 °C air.

**How sure: the CAPE is an upper estimate.** The biggest choice is what sets that one column, the *closure*. Three
were run (`planet_storm_sensitivity.json`). In the *edge* run, the coolest of the convecting air sets the column. In
the *mean* run (the default, all figures above), the mean of the convecting air sets it. In the *Scald* run, the
Scald's air alone sets it. The Scald run is the most self-consistent: the main convecting source should not keep a
steady surplus over the column it sets itself. Under the three closures:

| closure | tiles with a severe storm every year | furthest arc of any storm | Anvil severe days | Scald severe days | median severe-storm CAPE, Scald / Anvil (J/kg) | worst CAPE |
|---|---|---|---|---|---|---|
| edge | 1,578 | 69 | 31 | 15 | 33,500 / 12,400 | 51,000 |
| mean (default) | 704 | 46 | 17 | 13 | 14,200 / 9,200 | 26,000 |
| Scald | 341 | 39 | 9 | 11 | 6,100 / 5,400 | 12,800 |

Three things hold under all three. The Scald and the Anvil are the centre. The storm energy is at or above Earth's
strongest (the Scald run's median of 5,000 to 6,000 J/kg matches Earth's extremes, and its worst tile of 12,800 is
1.6 times them). And nothing convects beyond arc 69. The jet speed (assumed 15 m/s; 0 and 30 m/s tried) changes where storms organise
(731, 339 or 631 tiles), not where they strike. The jet's effect is not monotonic because almost all storms lie west
of the sun point. There the return flow aloft blows west, and an eastward jet first cancels it and then overshoots it.

**"No spin" is not "no severe storms".** The first finding stands: Coriolis is too weak for a hurricane (Rossby number
at least 16). But squall lines, bow echoes and long-lived storm clusters (mesoscale convective systems) need wind shear
and a pool of rain-cooled air, not spin ([squall line](https://en.wikipedia.org/wiki/Squall_line); on the
[bow echo](https://en.wikipedia.org/wiki/Bow_echo) page, Coriolis acts only late in a bow's life). Wind shear is the
change of wind between the ground and 6 km up. Where it is 13 m/s or more and the air holds more than 32 mm of water
([mesoscale convective system](https://en.wikipedia.org/wiki/Mesoscale_convective_system)), the storms organise. That
happens in the Anvil, the inner Dune Sea, the Rust Cathedral and the Scorch: 339 tiles get an organised system on at
least one day a year (white hatching on the map). There the shear comes from the jet aloft over the sunward ground
wind. Over the Scald the shear is weak (4 m/s), so its storms are huge but unorganised: towering single cells that
rain out where they stand.

**The day-night contrast ("make sure to consider the wildly different day and night temperatures").** On a locked
world the contrast is not a daily swing (the game's own day-night swing is a separate matter, not modelled here). It
is two permanent sides: 64 °C near the sun point, −68 °C deep in the night. It does four things, and the first is the
opposite of what one might expect.
- **It puts a lid on the outer day side and the terminator.** The one column is warm (13.7 °C at 500 hPa, about 5.5 km
  up; freezing at 9.8 km), because the substellar convection sets it. Wherever the ground is cooler, this warm air sits
  on cold air, a temperature inversion. One km up, the lid is 8 K at arc 65, 29 K at the terminator and 73 K at arc
  130. Under it air cannot rise far on its own, and the outer day side's air holds only 4 g/kg of water. **So beyond
  arc 46 nothing convects, and beyond arc 69 nothing convects under any closure tried** (`planet_storm_sensitivity.json`,
  `max_arc_storm_any`; the tests pin arc 70). The heat contrast drives the planet's wind, but it does not make
  thunderstorms at the terminator. One caveat: the papers apply the one column only *above* the ground layer. This
  model carries the column down to the ground and reads the lid 1 km up, so the K figures are an upper estimate. A real
  hot desert mixes a layer several km deep. The sign and the place of the lid are robust; its size is not.
- **A standing cold-air front off the night side.** The night's cold pool spills sunward under the lid as a density
  current, by Benjamin's law: a cold layer runs at about sqrt(g h ΔT / T), the same law as for the Haboobs. This
  model computes it as a steady front, not as separate events with a frequency. Wherever a tile is 3 K or more warmer
  than the cold pool 300 km nightward, the front runs at 8.4 m/s at the median (0.93 on the game's scale), up to 16 m/s
  at Nightspill. That happens on two thirds of the tiles from arc 85 to 145, and the front reaches back to about arc 65
  (violet on the map). It brings sudden cold, a wind shift and gusts, but no thunderstorms, because the air it lifts is
  dry. (It may overlap the night's mean drainage wind of the first pass; the two are not added.)
- **Lake-effect squalls over the terminator seas, a proxy.** The tile data has no water temperature, so the sea
  tile's painted temperature stands in for the water. Where the front brings night air that is 13 to 26 K colder than
  that, the sea heats it from below, as in [lake-effect snow](https://en.wikipedia.org/wiki/Lake-effect_snow) (threshold
  13 K). This happens on 19 sea tiles of the Twilight and Grey Seas, and shallow snow-squall bands come ashore on 6
  sunward-shore tiles (Twilight Crags, Nightspill). Only one tile reaches the 25 K at which lake-effect storms make
  [thundersnow](https://en.wikipedia.org/wiki/Thundersnow). **But 17 of the 19 sea tiles are painted below −2 °C**,
  where seawater freezes. Unless those seas are brine, they are ice and make no squalls. Light blue on the map.
- **A sea-breeze front round the Scald.** The Scald (46 °C) is cooler than the ground round it (55 °C to 64 °C). Its
  shore air pushes inland as a breeze front on 15 tiles, mostly on the Dune Sea shore, and lifts the wettest air on the
  planet into the storms ([sea breeze](https://en.wikipedia.org/wiki/Sea_breeze)). Further sunward, the jet's shear
  meets this moist rising air in the Anvil and the inner Dune Sea, and that is where the long-lived lines form.

**By biome** (storm days a year / severe days, mean and worst tile / downburst peak in game units and rung). The
full table is in `for_windswept_inbox.md`.
- **Worst:** the Forge 42 / 26 and 49 / 3.0, gale (its tiles lie in the Dune Sea, downwind of the Scald). The Scald
  13 / 13 and 31 / 2.0, gale (wet storms, so the downbursts are weaker). The Pyrelands-painted grassland
  (`ZBiome_Grasslands`) on the inner ground 8 / 8 and 50 / 4.8, hurricane. Webwork and Greentide 10 / 8 and 46 to 49.
- **Dry-storm biomes:** the Rust Cathedral and the Scarlands 5 to 7 / 5 and 43 to 44 / 5.1 to 5.5, hurricane. About 90 % of
  their storms' rain evaporates before it lands.
- **Almost none:** Fever Wood (0.01), the outer deserts (Glare, Kiln), the Pyrelands *region* at arc 52, the Dew Horn and
  the Ashfall Range. **Nothing at all** beyond arc 46: the terminator biomes, the seas and the whole night side.

**Against the rulings (for the owner; nothing was changed).**
- **The Stormwall's lightning.** The ruling (world definition §2c) gives the terminator "the volatile precipitates,
  the lightning". Physics with water gives the terminator a strong lid, dry air, a cold front and, at most, shallow
  snow squalls, but **no deep convection, so no thunderstorm lightning.** If the Stormwall is to flash, the cause must
  be something other than moist convection, for example the volatile precipitates or the shear between the two cells.
  This model includes neither.
- **R8 and the night side.** The lake-effect bands would snow the terminator seas' vapour onto 6 night-side shore tiles.
  R8 says that vapour never rains, and §4 says nothing falls on the night side. Either those 6 shores get snow
  squalls, or the ruling holds, and then the seas there are frozen (17 of the 19 are painted below −2 °C) or too cold.
- **The painted rain, against §4.1 and §6b.** §4.1 rules that rain condenses only at altitude, mostly on the
  Cratercrown. §6b sets `rain_mm` to 0 on the lowlands, so the game can never rain there. Physics puts the storms over
  the Scald, the Anvil and the inner Dune Sea instead. Most of their rain evaporates or falls on the sea, but some
  lands: **401 land tiles** get rain at the ground at least once in 10 years where the painting has 0 (Dune Sea 189, Anvil 133,
  Rust Cathedral 49, Scorch 16, Cratercrown 12, Fever Wood 2; column `physics_rain_but_painted_dry`). The flash-flood
  risk above sits on those tiles. Physics also gives almost no storms to the **Dew Horn and the Ashfall Range**, where
  most of the painted rain is, because their ground air is too cool and too dry under the lid. Rain forced out of air
  lifted over the ranges (orographic rain) is real, needs no CAPE, and is not modelled here; it may be what the
  painting stands for. The first pass took its Haboob sources from the painted rain, so its Haboobs off the Dew Horn
  and the Ashfall Range rest on the painting, not on this storm physics.

**Assumed** (each is marked `ASSUMPTION` in `planet_storms.py`): the Scald's altitude (400 m; no height is ruled);
evaporation and entrainment rates; the closure; the jet speed and the return flow; the day-to-day swing of the ground
air; the trigger chances; the updraft and downdraft efficiencies; hail melt and rain evaporation; the runoff shares;
the front's depth and its 3 K threshold; the sea tile's painted temperature as the water temperature, and the ground
air as the lake-effect's 850 hPa air. **Sourced:** the moist-adiabatic ascent
([moist lapse rate](https://en.wikipedia.org/wiki/Moist_adiabatic_lapse_rate)), moist static energy (heat + height +
latent heat of the vapour, [moist static energy](https://en.wikipedia.org/wiki/Moist_static_energy)), the cloud-base
rule ([Espy](https://en.wikipedia.org/wiki/Lifted_condensation_level), tested to 0.2 %), the CAPE definition and the
updraft limit w = sqrt(2 CAPE), the downburst anchor (a negative buoyancy energy of 312.5 J/kg gives 25 m/s,
[downburst](https://en.wikipedia.org/wiki/Downburst)), hail fall speeds (1 cm at 9 m/s, 8 cm at 48 m/s,
[hail](https://en.wikipedia.org/wiki/Hail)), the shear, water and 800 J/kg thresholds for organised systems, the
lake-effect 13 K and thundersnow 25 K, the entraining-updraft idea ([Peters et al. 2023](https://arxiv.org/abs/2301.04712)),
and the CAPE × precipitation lightning proxy ([Tippett et al. 2018](https://arxiv.org/abs/1810.00930)). Storm days, the
lightning index and the flood index are relative within this planet, not calibrated counts.

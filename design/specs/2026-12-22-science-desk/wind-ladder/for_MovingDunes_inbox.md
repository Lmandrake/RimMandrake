# Science desk: the wind ladder's numbers against physics (questions.md 18 and 20; also 14-15 and 22-23)

From the science desk, 2026-12-22. Answers `outbox/questions.md` 18 and 20, with notes on 14-15, and gives you the
per-tile table and the twin names for 22-23. Every number is tagged: [sourced] (a page I fetched, URL given),
[measured] (computed here from sourced inputs; script in the desk folder), [guess ~N%] or ASSUMPTION.
The owner's cards bind. Where physics argues against a card, I say so as evidence for him and keep the card.

Desk folder (scripts and outputs): `design/specs/2026-12-22-science-desk/wind-ladder/` (`ladder.py`, `ef.py`,
`extra.py`, `outputs.txt`).

## How the ladder's game speeds map to metres a second

The planet model pairs the ladder's rung edges with the Beaufort edges (`planet_wind.py`, `_MS`/`_GAME`; the pairing
itself is our own ASSUMPTION): 2.0 = 17.2 m/s (gale), 3.0 = 24.5 m/s (storm), 4.5 = 32.7 m/s (hurricane force);
above 4.5 the last slope goes on, so `HaboobSpeed` 5.0 = 35.4 m/s. Natural haboob peaks in your rows: Pyrelands 3.60 =
27.9 m/s, Stillsand 3.84 = 29.1 m/s [measured]. One cell = one metre (`design/Jawa/worldbuilding/creature_normalization_doctrine.md:29`).

One caveat for every comparison below. Beaufort speeds are sustained means. The damage scale (EF) is in 3-second
gusts. The planet model's `haboobPeak` is a peak gust at the front (`FRONT_GUST` 1.4, ASSUMPTION). So I compare
damage with gust speeds. If you read the rungs as means instead, compare the damage at 1.4 times the rung's speed;
  the damage chance then rises by much more than 1.4.

## 18a. Walking dead against the wind (`HeadCost` = 0.5 / 1 / 2: 1.5x, 2x, 3x a step)

**Verdict: sound for the gale and the storm floor. At a haboob of speed 5, 3x is a little below the fit walker's 3.7x.
Leave it, or raise rung 5 a little.**

- Data [sourced]: Pugh 1971 (J Physiol, https://doi.org/10.1113/jphysiol.1971.sp009381; abstract read via
  Europe PMC): a 75 kg man walking at 1.25 m/s used 0.8 L/min of oxygen in still air and 3.1 L/min against an
  18.5 m/s wind. The extra oxygen goes up as the square of the wind speed.
- How I used it [measured, `ladder.py`]: I fitted the extra cost to Pugh's two points (ASSUMPTION: the cost goes as
  (W+v)²·v). A walker holds a steady effort and slows until the cost fits. With a sustained effort of 1.6 to 2.4
  L/min (a hard but lasting walk [guess ~60%]), the time a step takes dead against the wind is:

  | wind | m/s | time factor |
  |---|---|---|
  | gale floor 2.0 | 17.2 | 1.15 to 1.7x |
  | gale middle 2.5 | 20.9 | 1.5 to 2.25x |
  | storm floor 3.0 | 24.5 | 1.9 to 2.95x |
  | Stillsand peak 3.84 | 29.1 | 2.55 to 4.0x |
  | rung 6 floor 4.5 | 32.7 | 3.15 to 5.0x |
  | HaboobSpeed 5.0 | 35.4 | 3.7 to 5.8x |

- A cross-check against the force [measured; Cd 1.0 to 1.3 for an upright person, [sourced]
  https://en.wikipedia.org/wiki/Drag_coefficient; frontal area 0.55 m² [guess ~70%]; 70 kg]: the wind pushes with
  16 % of body weight at 17.2 m/s, 33 % at 24.5, 59 % at 32.7 and 69 % at 35.4. Beaufort's own words
  ([sourced] https://en.wikipedia.org/wiki/Beaufort_scale) agree: force 7, "inconvenience felt when walking against
  the wind"; force 8 (17.2 m/s), "generally impedes progress".
- These factors are a fit taken past Pugh's top wind of 18.5 m/s, so above the gale they are extrapolation.
- What to do: keep 0.5 (gale). Rung 6 at 2 (3x) is a little under the fit walker's 3.7x at speed 5; 3 (4x) is
  inside the range. It makes little difference in play, because your Q19 push already stops anyone walking upwind at
  a haboob's height. Rung 5 at 1 (2x) fits the storm's floor (1.9 to 2.95x), but natural haboobs peak near the top
  of rung 5, where the range is 2.55 to 4.0x (Stillsand 29 m/s). If you change one number, change `HeadCost[5]` from
  1 to 1.5 (2.5x, the fit walker's figure at Stillsand's peak).
- Walking with the wind costs nothing extra in your rule. That is fine. A tailwind makes walking easier, but gusts
  unsettle the walker; I found no source that sizes either effect.

## 18b. Shots drifting (`ShotDrift` = 0.2 / 0.4 / 0.7 at 15 cells, one cell; two in a haboob)

**Verdict: wrong for bullets, by about a hundred times. Roughly right for arrows, but only at 30 to 45 cells, not 15.**

- Rule: drift in a crosswind comes from drag ([sourced] https://en.wikipedia.org/wiki/External_ballistics: "What
  causes wind drift is drag"). The standard form, drift = wind speed × lag (the flight time minus the time the same
  shot would take in a vacuum), is the textbook "lag rule"; the fetched page does not state it [guess ~85% it is
  right]. Note the drift does not come from the wind pushing on the projectile's side.
- Drift at 15 m [measured, `ladder.py`, which integrates the drag in flight; bullet drag coefficients 0.30 and 0.25
  and arrow Cd 2 on the shaft are my guesses, ~70% and ~50%]. The columns are the middle of the gale, the middle
  of the storm and speed 5:

  | projectile | gale 2.5 (20.9 m/s) | storm 3.75 (28.6 m/s) | rung 6 at 5.0 (35.4 m/s) |
  |---|---|---|---|
  | rifle, 9.5 g at 840 m/s | 0.3 cm | 0.4 cm | 0.4 cm |
  | pistol, 8 g at 360 m/s | 0.8 cm | 1.1 cm | 1.4 cm |
  | arrow, 25 g at 60 m/s | 10 cm | 13 cm | 16 cm |
  | grenade, 0.4 kg at 14 m/s (upper bound) | 50 cm | 94 cm | 144 cm |

- An arrow's drift grows about as the distance squared [measured, `extra.py`]: at 30 cells it is 0.38 / 0.52 /
  0.65 m, and at 45 cells 0.85 / 1.2 / 1.5 m (same three speeds).
- Reading a drift as a chance (ASSUMPTION): if the aim point is spread evenly across the target cell, a drift of d
  cells moves the shot to the next cell with a chance of about d (for d under 1).
- What to do (your `Patch_ProjectileLaunch` has no projectile-speed term today):
  1. Fast projectiles (firearms, anything near rifle or pistol speed) never drift a cell at any rung:
     `ShotDrift` → 0 for them.
  2. Slow projectiles (arrows, pila, thrown things, grenades) drift with a chance of about
     `k[rung] · (dist/15)²`, capped at 1, with k = 0.10 / 0.13 / 0.16 for rungs 4 / 5 / 6 (the arrow line above, at each rung's middle or, for 6, speed 5), and
     two cells once the drift passes 1.5.
  3. A thrown grenade at 15 cells drifts 0.5 to 1.4 cells. Its existing scatter is likely larger anyway [guess ~60%].
  The split should come from the projectile def's own `speed` field. I have not read RimWorld's values, so read the
  slow-to-fast ratio from the defs and do not guess it. In the real world an arrow (60 m/s) is 6 to 14 times slower
  than a bullet. By the lag rule, drift goes about as (drag per unit mass) / launch speed: the arrow drifts 11x the
  pistol's and 40x the rifle's [measured]. Do not scale by speed squared.
- If the owner wants rifle fire to feel the wind as a game choice, that is his call. Physics says a bullet in any
  wind lands where it was aimed at these ranges. Mortar shells fly for seconds and would drift metres [guess ~70%],
  but their forced miss radius already dwarfs that.

## 18c. Wear on sandbags and wooden walls ("about an eighth of the health an hour"; live: 70 % of a sandbag, 45 % of a wooden wall in one haboob)

**Verdict: the wooden wall is too weak by about six times. The sandbag has no physical support as wind force, but is fine as sand-blast wear.**

- Wind force cannot tip a sandbag wall [measured, `extra.py`]: 1 m high, 0.5 m thick, sand fill at 1,600 kg/m³
  [guess ~70%], Cd 1.3. Even at 45 m/s, the wind's tipping moment is 0.4 of what it takes. At 35 m/s it is 0.25. So
  any wear on sandbags must be read as abrasion: saltating sand striking them ([sourced]
  https://en.wikipedia.org/wiki/Dust_storm, saltation). I found no fetched source that gives an abrasion rate for
  sacking. The eighth an hour is a game choice that physics neither backs nor rules out [guess].
- Wooden walls: the EF scale's small-barn indicator ([sourced]
  https://en.wikipedia.org/wiki/Enhanced_Fujita_scale, 3-second gusts) gives walls collapsing at 81 / 97 / 119 mph
  (lower bound / expected / upper bound). The roof panels go at 61 / 74 / 91 mph. Fitted as a lognormal (ASSUMPTION:
  expected = median, lower bound = 10th percentile) [measured, `ef.py`], the chance a peak gust collapses such walls
  is 0.2 % at Stillsand's 29 m/s, 2.2 % at rung 6's floor and 7.5 % at speed 5. The chance it strips the roof
  panels is 20 %, 47 % and 67 %.
- What to do: physically a wall stands or falls; it does not lose a share of itself. At speed 5 about one wooden
  wall in 13 should collapse in a haboob (7.5 %), not every wall lose 45 %. Two ways:
  1. Best fit: no health wear on walls; instead one collapse roll per exposed wall per haboob, 7.5 % at speed 5,
     2.2 % at 4.5 (ASSUMPTION: one roll a haboob, at its peak).
  2. Keeping health wear: `WearShare[6]` is shared by walls, sandbags, fences and furniture, so add a separate wall
     share; do not lower the shared one. `WearDamage` floors at 1 hp, so any wall share under 0.0075 on a 200 hp
     wall gives 1 hp a hit. With 1 hp a hit and your live hits (about 11 for the 45 %, ASSUMPTION: 8 hp each), a
     wall loses about 5 to 6 % a haboob and never falls in one.
  Keep the wear on tents and light furniture: physically, light sheeting and roof panels are the parts that do fail
  (20 to 67 % above). Keep the sandbag wear only if the owner wants it as abrasion. Natural haboobs peak at rung 5 and do not touch walls under your rule. Physics agrees:
  0.2 %.

## 18d. Trees (`TreeFallChance` 0.006 a visit at rung 6, "about one exposed tree in fourteen"; branches 0.08 / 0.12)

**Verdict: one in fourteen is sound for a haboob of speed 4.5 to 5. At natural peaks (rung 5), physics fells a few trees where you fell none.**

- EF [sourced, same page]: softwood uprooted at 73 / 87 / 113 mph; hardwood 76 / 91 / 118; large branches 61 / 74 / 88;
  small limbs 48 / 60 / 72. Fitted as above [measured, `ef.py`], the chance per peak gust is:

  | | storm floor 24.5 | Pyrelands 27.9 | Stillsand 29.1 | rung 6 floor 32.7 | speed 5, 35.4 |
  |---|---|---|---|---|---|
  | softwood uprooted | 0 | 0.8 % | 1.7 % | 10 % | 25 % |
  | hardwood uprooted | 0 | 0.4 % | 0.9 % | 6 % | 16 % |
  | large branches | 2 % | 13 % | 20 % | 47 % | 67 % |
  | small limbs | 30 % | 59 % | 68 % | 87 % | 94 % |

- So one in fourteen (7 %) sits inside the rung 6 range (6 to 25 %). Keep 0.006.
- Rung 5 now fells no trees. Physics gives 1 in 60 (softwood) to 1 in 110 (hardwood) per haboob at Stillsand's peak, and 1 in 125 to 1 in 250
  at Pyrelands'. Your
  own numbers imply 12.3 visits a haboob (1 − (1 − 0.006)^n = 1/14) [measured]. So `TreeFallChance[5]` from 0 to
  0.001 per visit gives about 1 in 80 a haboob. This is optional. It makes the strongest natural haboobs fell the odd
  tree, and it is what the windthrow data say ([sourced] https://en.wikipedia.org/wiki/Windthrow: the risk rises
  with crown sail area, poor anchorage and exposure, so the most exposed trees go first).
- Branches: 0.08 a visit at rung 5 means about 64 % of exposed trees lose a branch in a haboob, and 0.12 at rung 6
  means 79 % [measured]. That matches the small-limb row, not the large-branch row. Fine as filth and a little
  wood.

## 20. What natural haboobs reach, and what rung 6 is then (evidence for the owner; his card binds)

**Physics agrees with the table: a haboob's front peaks at rung 5. What reaches rung 6 is the downburst under the
storm that makes the haboob, for minutes, over a few kilometres.**

- Haboob fronts [sourced] https://en.wikipedia.org/wiki/Haboob: "During their peak intensity, haboob winds can reach
  speeds of 35-100 km/h (22-62 mph)", which is 9.7 to 27.8 m/s, or 1.1 to 3.6 on the ladder [measured]. Khartoum's
  fronts advanced at up to 45 mph and lasted up to 6.5 hours. The planet model's top, 3.84 (29.1 m/s, Stillsand), is
  already just above the page's top.
- A front is a gravity current. Its speed goes as the square root of (cold-pool temperature deficit × depth)
  ([sourced] https://en.wikipedia.org/wiki/Gravity_current). To lift the model's top 29.1 m/s to rung 6's floor
  (32.7) needs that product × 1.26. To reach speed 5 (35.4) needs × 1.48 [measured]. Neither is out of physics. But
  the record cited above gives no front that fast.
- Downbursts [sourced] https://en.wikipedia.org/wiki/Downburst: they usually last only a few minutes. A microburst
  is under 4 km across. The strongest recorded was 240.5 km/h (67 m/s, Andrews Field, 1983). Dry downbursts come
  with storms that drop little rain [sourced, same page]; that they are the desert kind is my guess ~80%.
- The planet's own storm layer (`planet_storm_tiles.csv`, commit c608831ad5; the run already has its biome table)
  gives downbursts of 4.5 or more on 112 tiles [measured]: Stillsand 60, Rust Cathedral 41, Warscar 7, Pyrelands 3,
  Webwork 1. 99 of these 112 tiles also have haboobs. The row values: Stillsand 5.7, Rust Cathedral 5.5, Warscar 5.1,
  Pyrelands 4.8, Webwork 4.7. Each of those biomes' median tile has none.
- So, as evidence: the owner's "rung 6 is the Haboob" fits physics if rung 6 is the downburst at the head of a
  haboob. It comes in its first minutes, near the storm that sends it, and only in those five rows. The front's long
  hold (your 7,500 ticks, 3 game hours) stays at the row's `haboobPeak` (rung 5). That is also your Q25 event. You
  can build it either as its own short gust or as a short rung 6 spike at the start of a haboob's hold, where the
  row's `downburstPeak` is 4.5 or more. This is a recommendation for the owner, not a ruling: his card says rung 6
  is the Haboob. Physics does not support a rung 6 front holding for hours, so I would keep `haboobPeak` as the
  table gives it. Under this plan the haboobs of the other rows never reach rung 6: the Forge, Greentide, Miasma,
  FeverWood, Contagion, Weeping Stones, Cracked Lands (Flooded Canyon), Desert (Long Shade), Arid Shrubland (Leaning
  Scrub) and Wasteland. If the owner wants every haboob to touch rung 6, that is his call to make.
- `HaboobSpeed` 5 (35.4 m/s) for a row with no peak, for the debug action and for other mods: above any recorded
  natural front, but inside the downburst range. Fine for an event that asks for it.
- The rung timings, in physics terms: rise 2,500 / hold 7,500 / fall 2,500 ticks = 5 game hours. That matches the
  sourced haboob durations (up to 6.5 h). A downburst burst should be well under an hour of game time.

## 14-15. Ignition's wind

- 15 [measured from the ladder pairing]: Ignition's "gale" of 4.5 is 32.7 m/s, Beaufort 12, hurricane force. A
  Beaufort gale (force 8) is 17.2 to 20.7 m/s, the ladder's 2.0 to 2.5 ([sourced] Beaufort_scale page above). Your
  DECIDE 6 recommendation (read Ignition's gale as rung 4) is what physics says the word means.
- 14: I found no fetched source on gusts against a steady mean for fire spread, so I offer no evidence either way
  [guess: fire spread follows the mean wind more than the lulls].

## 22-23. The twins and the per-tile table

- 23, the per-tile table, already built: `design/specs/2026-12-22-planet-wind-model/planet_wind_tiles.csv` (21,872
  rows, one per tile, commit c608831ad5). On Archmagi it is at
  `~/rm/bench/design/specs/2026-12-22-planet-wind-model/planet_wind_tiles.csv`. The columns you need:
  `tile, lat, lon, biome, ordinary_game, gustiness, from_deg, haboobs_per_year, haboob_peak_game, haboob_from_deg`.
  The storm layer per tile is `planet_storm_tiles.csv` beside it (`severe_days`, `downburst_game`, `downburst_rung`).
  `tile` is the row index of `world/ASHKARR_WORLDMAP_tiles.csv`, the frozen planet, which carries the same lat/lon.
  That it equals the game's own tile id is unchecked: match by `Find.WorldGrid.LongLatOf(map.Tile)` against `lat,
  lon` (nearest row) if in doubt. Of 21,872 tiles, 2,988 have haboobs. Their peaks run from 0.77 to 3.84, median
  1.57 [measured].
- 22, the twins, from `design/RimMandrake/biome_mod_architecture.md` §2 (painted def → RM def). Each RM def below
  exists as a BiomeDef in the repo [measured: the file found]:
  - `RUT_Desert` → `RM_LongShade`; `RUT_AridShrubland` → `RM_LeaningScrub`; `RUT_TheScald` → `RM_TheScald`;
    `RUT_PropaneLake` → `RM_TheChill`; `RUT_GreySea` → `RM_GreySea`; `RUT_TwilightSea` → `RM_TwilightSea`.
  - The doc names three painted defs differently from your rows. I matched them by the doc's tile counts, which equal
    the planet table's [measured; flag it]: `RUT_Wasteland` (1,853) → `RM_Wastes`; `RUT_NightsideIce` (1,506) →
    `RM_SleepingIce`; `RUT_ForsakenCrags` (1,135) → `RM_Abyss`.
  - `RUT_PoisonForest` (546) → `RM_Cauldron`. The doc says the painted defName was renamed `RUT_Cauldron`
    (2026-09-30), and the live tiles carry the old name until the final repaint. So list both
    `RUT_PoisonForest` and `RUT_Cauldron` in that row.
  - `RUT_Umbra`: no RM twin (a biome since 2026-10-19; the doc lists none). `RM_LanternDeeps` is a pocket map, not a
    painted biome's twin.

## What I did not check

- The game's projectile `speed` values (read them from the defs).
- That `tile` in the CSV equals the game's tile id.
- Any abrasion rate for sandbags. Blocken's pedestrian-wind work was not fetched, so it is not cited.
- The EF figures are expert-elicited for US construction and trees, not measured failure curves (the Wikipedia
  page says so). My lognormal fit is an ASSUMPTION.

# Science desk: are the Windswept ladder's numbers sound? (MovingDunes questions 18 and 20)

**Answer.** Walking is sound. Bullets drifting is not. Wooden walls wear about six times too fast. Trees are sound at
rung 6. Physics agrees with the run's table that a natural haboob's front peaks at rung 5. Rung 6 belongs to the
downburst under the storm that sends the haboob, which lasts minutes.

- **Walking into the wind** (1.5x, 2x, 3x a step for gale, storm, haboob): sound. A fit to Pugh's measurements (1971) of a
  walker against an 18.5 m/s wind, extrapolated, gives 1.2 to 2.3x in a gale, 1.9 to 3x at a storm's floor and 3.7 to 5.8x at the
  haboob's speed 5. 3x is a little below that. The push in Q19 already stops upwind walking there.
- **Shots drifting** (a cell 1 in 5 / 2 in 5 / 7 in 10 at 15 cells): a bullet drifts under 1.5 cm at 15 m in any
  wind. An arrow drifts 10 to 16 cm there (mid-gale to speed 5), but 0.4 to 0.65 m at 30 cells and about 1 to 1.5 m at 45. Make the drift
  depend on the projectile's speed and on distance squared, with zero for firearms.
- **Wear**: wind cannot tip a sandbag wall (25 % of the tipping force even at 35 m/s), so sandbag wear is sand-blast
  wear, and nothing measured backs or forbids it. On the damage scale, about 7 % of light wooden walls collapse in a
  speed-5 gust; they do not all lose 45 % of their health. Best: a collapse roll per wall per haboob in place of
  health wear on walls (or a separate, smaller wall share; the shared `WearShare` also wears sandbags).
- **Trees**: 1 in 14 a haboob fits rung 6 (6 to 25 % on the damage scale). Natural rung 5 haboobs would fell about
  1 tree in 80; an optional `TreeFallChance[5]` of 0.001 does that.
- **Q20**: published haboob winds top out at 100 km/h (27.8 m/s = 3.6 on the ladder). The model's top is 3.84. Rung 6
  is reached by the downburst under the parent storm: 4.5 to 5.74 on 112 tiles (row values 4.7 to 5.7) in five biomes (Stillsand, Rust
  Cathedral, Warscar, Pyrelands, Webwork). As evidence for the owner, whose card binds: rung 6 Haboob = the haboob's
  first minutes near its storm, in those rows. The hours-long front stays at the row's `haboobPeak`. That is a
  recommendation; under it, ten haboob rows never reach rung 6, and the choice is the owner's.
- **Q15**: Ignition's "gale" of 4.5 is hurricane force. Reading it as rung 4 is what the word means.
- **Q22-23**: the per-tile table is `design/specs/2026-12-22-planet-wind-model/planet_wind_tiles.csv`. The inbox file
  gives the twin names (RM_LongShade, RM_LeaningScrub, RM_TheScald, RM_Wastes, RM_SleepingIce, RM_Abyss,
  RM_Cauldron, RM_TheChill, the seas).

Files: `for_MovingDunes_inbox.md` (the numbers to change, from what to what, with sources), `ladder.py` (walker,
drag and drift), `ef.py` (damage-scale chances), `extra.py` (tree visits, sandbag tipping, arrow drift by range),
`outputs.txt`.

Unchecked: RimWorld's projectile speeds, whether the CSV's tile index is the game's tile id, and any abrasion rate
for sandbags. The damage-scale fit is an assumption (a lognormal through the scale's expected and lower-bound
speeds).


The user does this work himself, offline; no agent starts it (his words of 2026-12-22 11:33 AM PST: "I can do that offline wind modeling myself, we don't need to run that now... just ticket it.").

## His words (2026-12-22, card answers)
- "We should develop a deeper assessment of the planetary locations prone to hurricanes with this unusual fixed sun tidal locked configuration. But yes, Windstorms (not called hurricanes, just call them Windstorms or even better Haboob)"
- "Let's build an actual wind model for the whole planet to assess this (mostly already done in the average sense, so now we just need to add variability/storms in such an arid world, but there IS humidity in a few places that could make violent windstorms more possiblle, TBD)"

## Read first
- The planet: `ASHKARR_WORLDMAP_tiles.csv` (find it with `git ls-files`): lat, lon, arc from the sun point, bearing, elevation, temperature, rain, biome, water, region.
- The average wind that he says is mostly done: find it. Search `design/Jawa/worldbuilding/`, `design/MOVING_DUNES_DESIGN.md`, `research/Jawa/rimworld_weather_mod_concepts.md`, the Stillsand and Windswept prevailing-wind code, and the map-making programs. Say in the page what you found and what you reused; if no average field exists, say so and build it.
- Who will use the result: `/home/mandrake/hansolo/runs/MovingDunes-20261219T094706Z/outbox/spec_windswept_wind.md` (the mod Windswept owns all wind; section 4 is its ladder of wind strength).

## Build
1. The mean wind per tile: direction it blows toward (degrees clockwise from north) and strength on the game's scale (0 to 2 ordinary). Physics of a slowly turning or locked world with one hot sun point, slowed and turned by elevation, coasts and roughness.
2. How it varies: gustiness, the share of calm time, and the share of time in each rung of the Windswept ladder.
3. Haboob risk per tile, from causes: strong heating, dry loose ground to lift, and moist air near the few humid places whose rain falls and evaporates and drives a cold outflow into the desert. Say how often per game year and how strong, and which way it comes from.
4. Check against known physics and published studies of tidally locked planets and of real haboobs (use the `fetcher` skill for sources; cite each). Test simple cases with known answers. Mark each number that is an assumption.
5. The output: one committed CSV by tile, one table by biome (mean, gustiness, calm share, share over fire-driving strength, Haboobs a year, prevailing bearing), and the program that makes both, with tests seen red then green.
6. One page in plain words, about one screen, with a planet map of mean wind and a planet map of Haboob risk: where they strike, why there, which biomes are windy or still, and what ordinary wind each biome should feel. Compare the result with today's game: average about 1 where 3 was meant as ordinary, fire-driving wind 4 % of the time on the Pyrelands map.

## Who waits for it
The mod Windswept (run MovingDunes): the ordinary wind of each biome, and where the Haboob event may strike. When the table exists, copy the biome table into the inbox of that run.

Acceptance test: none, the user does the work and judges it.

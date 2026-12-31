# Which biome each dark Wastes tile becomes: the night repaint plan

For the terminal world paint (`infrastructure/state/items/BIOME_PAINT_ONCE_AT_THE_END_1.md`) and for the Map Table sitting (`RIMMANDRAKE_FINALIZE_THE_ASH_KARR_WORLDMAP_WITH_HIM_MAP_TABLE`). This plan paints nothing. The user has not yet seen it.

**The list to paint: `wastes_night_repaint_2026-12-28/tiles.csv`.** Its first two columns are `tile,biome`: 1,265 tiles, each with the def name of the biome that it becomes. The other columns say what stands there now.

![before](wastes_night_repaint_2026-12-28/before.png)
![after](wastes_night_repaint_2026-12-28/after.png)

## Why

The user, Dec 28 2026, 1:45 PM PST: "The Wastes are created by a Drying Process. That's the whole story. [...] On the night side, it would only be the wastes if there were a similar drying process. [...] We should probably replace the night side ones with cooler icier climes. The planetary weather story by the way is that the water is slowly migrating back to the nightside where it gets locked in ice forever, ever-thickening, while the dayside grows ever more arid..." (whole: `design/RimMandrake/biome_rulings.md`, last section).

Measured in the save `world/ASHKARR_DEV_START_2026-10-21_REPAINT.rws` on Dec 28 2026: 1,853 Wastes tiles, and 1,265 of them lie more than 90 degrees from the point under the sun. 739 of those came from commit d601c0a1311 of Sept 9 2026, which turned 745 cold desert tiles into Wastes with no word of the user (the other 6 are sea today). This plan undoes that commit and goes further: the older night tiles go too.

## What they become

| new biome | tiles | heat of the ground, middle | where |
|---|---|---|---|
| Abyss (`RM_Abyss`), cold crags | 931 | 0 °C | most of it: the Scour, Sinkground, Darkreach, Nightspill, Gray Crags, and the hills everywhere |
| the Rot (`RM_TheRot`), fungus land | 160 | +5 °C | low, warmer ground that touches today's Rot: the Knuckles, the north end of the Gray Crags, a strip in Sinkground |
| Sleeping Ice (`RM_SleepingIce`) | 159 | -13 °C | low, frozen ground: half of the Ashen Wastes, a third of Darkreach |
| the land round it | 15 | +10 °C | specks of 1 to 4 tiles inside Cracked Lands (7), Leaning Scrub (3), the Long Shade (3) and the Cauldron (2) |

588 Wastes tiles stay, all by day.

## How each tile was chosen

`make_plan.py` in the same folder weighs three things for each tile and lets neighbours agree, so that patches and natural borders come out and no line follows a degree:

1. **Heat of the ground.** The order from warm to cold is the one of `ASHKARR_WORLD_DEFINITION.md` §6c: the Rot, then the Abyss, then the ice. Ice needs frost: no ice above -2 °C.
2. **Shape of the land.** Crags stand on hills; ice and fungus lie in the low places.
3. **What stands beside it.** New ground grows out of the colder ground that touches it today: a patch lies at most 3 steps from old ground of its kind. Three patches have no colder ground so near (55 tiles beside the Twilight Sea, 28 in the Pan, 6 in the Grey Sea); they take the nearest one, the Abyss, 4 to 8 steps away.

Slow waves push each border to and fro, so that it does not follow a line of equal heat. The Blue Desert touches these tiles only in the far south, where the ice fits too, so it was left out.

Half of this ground lies above freezing, so only a part of it can be icy. The ice of the user's words stands where there is frost and low ground to hold it; the crags of the Abyss take the rest.

`python3 design/RimMandrake/wastes_night_repaint_2026-12-28/make_plan.py check` reads the save and the list and goes red when a night Wastes tile is missing, ice lies without frost, a patch is smaller than 5 tiles or stands far from its kind, or the Gaping Doom is touched. Run it again if the save changes before the painting.

## Kept

- **The Gaping Doom** (tile 2403, 32.12N 94.76E) stays in Junker ground: it stands in Cracked Lands with Leaning Scrub round it, and neither it nor a neighbour is in the list.
- Every settlement and landmark keeps its place. The `place` column names the ones whose ground changes.

## To decide at the Map Table

These are not in `tiles.csv`. Each has my pick.

- **The straight edge.** Where day-side Wastes touch the new ground (35 tiles: Pan, Scour, Salt, Pale Flats), the border follows the edge of night like a ruler. `extras.csv` holds 16 day-side tiles that would break the line if they are painted too. They lie by day, so his word does not cover them. My pick: paint them.
- **Nine lone Long Shade tiles** (510, 1417, 1752, 2126, 5538, 5763, 8972, 12241, 15464) become islands of desert in the cold. `extras.csv` gives each a biome. My pick: paint them, except where he wants an oasis of sand.
- **Two places whose names or lives need the old ground.**
  - Brinefield (tile 815, a settlement, region Pan) needs a brine pan by its name, and becomes the Abyss. My pick: it lies at 91.9 degrees, so keep that one tile and move the edge round it, or give the settlement a new name.
  - Longfurrow (tile 19212, a settlement of vapor farmers at the edge of night) becomes the Abyss. Its story holds: moist air passes it.
- **The region name Ashen Wastes** will hold no Wastes tile. A new name is his to give. "The Scour", "Sinkground" and "The Verge" still fit cold ground.
- **Marks that promise a dry or sunny place** stand on 95 of the tiles: 71 salt plains, 10 dust bowls with dust storms, quicksand, dry rivers, a dry lake, "more sun". `marks.csv` lists them. My pick: take off the ones that promise sun, dust and salt; keep a dry lake or a dry river in the Abyss as an old wound.
- **Landmarks with a dry name on cold ground**, for example Guagalgalcroi Salt Flat (1415), Falconleg Dust Bowl (8973), Penguin Fang Dust Bowl (10468), Icyechidna Scorched Dustplain (12936), Roxigotolgo Toxic Lake (20018).

## Found on the way

- **The world's radiation mark stands on the wrong biome.** The mark `RM_AmbientRadiation` lies on 104 tiles, all of them Rust Cathedral, and on no Wastes tile. Since his words of Dec 28 the radiation belongs to the Wastes, and the Rust Cathedral is "much less toxic". My pick: move the mark to the lowest day-side Wastes tiles (the pans at the river ends).
- **An old seam.** Near the south pole of the map the Cauldron ends in a dead straight line along the 180 degree meridian, about nine tiles long, at 100 to 110 degrees from the sun. It was there before; this repaint does not mend it, and it will show between the Cauldron and the new ground.
- `world/ASHKARR_DESERT_WASTELAND_ENRICHMENT_plan.json` gives marks to bare Wastes tiles at the last paint. Build it again after this repaint, because most of its night tiles are no Wastes any more.

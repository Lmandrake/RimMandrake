# Settlements on the painted world map: six ways, and what each one needs

Made on Dec 30 2026 for the user's words: "Please think through some ways to depict settlements that is less cartoonish but doesn't disappear into the detailed planetary surface."

The page is `D:\ClaudeWork\art\world-map-settlements-2026-12-30\look.html` on Archmagi. The page is a mockup. The user chose way 6, the blend; `boundary.md` beside this page describes the one that is built, `src/RimMandrake/BiomesShell/Source/RM_WorldSettlements.cs`.

The ground of every picture is a live picture of the game (look `Orbit`, save `ASHKARR_RULES_1_2026-12-29`) with all world objects removed from the loaded planet. Nothing was saved. The settlements are painted in at their true tiles.

The nightly job deletes the picture folder after 30 days without use. The pictures that the build needs are therefore in this folder, in `assets/`. The live ground pictures are not: `method/live.py` takes them again.

## The six ways

| Way | What it is | Where it fails |
|---|---|---|
| 1 | The real town of each people, seen from straight above, with a shadow | In forest it sits on treetops and across a river; from the whole globe nobody can read whose it is; on the dark side it almost goes out |
| 2 | The town on ground that its people changed | The yard needs room, so the town is smaller; from the whole globe it is a stain with no name |
| 3 | Lit windows in the dark; sparks of sun and thin smoke by day | It adds little by day, and most settlements stand in the sun |
| 4 | A seal of worn metal with the faction's sign | It is still an icon; close by it shows no town |
| 5 | A hologram: ring, thin beam, the sign in light | Light is weak on bright sand; thirty at once look like a control panel |
| 6 | The blend: town, ground, light and smoke when close; seal from the whole globe; hologram with the name under the mouse | The middle height shows town and seal together and is the busiest; it is the most work to build |

Way 6 is the recommendation of the Conductor. The picture judge also named way 6 in each pass that showed all six ways.

## Sizes that worked

The picture was 2914 x 1980 points. The camera has a field of view of 20 degrees; the planet has a radius of 100.

| Height | Camera distance | Town | Ground patch | Seal | Hologram sign |
|---|---|---|---|---|---|
| Close | 128 | 0.8 of a tile width | 1.3 of a tile width | none | 7.5 % of the picture height |
| Middle | 215 to 235 | 0.95 of a tile width, at least 5.5 % of the picture height | 1.5 times the town | 4 % of the picture height, under the town | 6 % |
| Whole globe | 620 | none | none | 3.7 % of the picture height (the game shrinks it with the planet from the height 380 on) | 5 % |

## What the build must do to keep the look

- Draw the ground patch under the town, take 22 % of its colour from the land round it (72 % for the Tusken on sand, 34 % for the Empire), and leave rivers uncovered.
- Shade the town with the slopes under it, and cool and darken it where the sun is low. The sun stands over latitude 0, longitude 0.
- On the dark side, light the windows. From the whole globe, lay a glow in the colour of the town's windows behind its seal, or the seal is lost.
- From the whole globe, let one seal stand for its neighbours of the same people, and keep each seal on its true place and wholly on the planet. (The mockup pushed the seals apart. In the game they crowded round the planet, and the user found it strange.)
- The living effects of the world map already lay lights round each settlement (`src/RimMandrake/BiomesShell/Source/RM_WorldEffects.cs`, shape `Towns`). The lights of a new town must replace that ring or join it, or the town is lit twice.
- The Junkers' hologram uses the present faction icon, and its small skull is hard to read. The sign on the Junkers' seal is bigger. Use the sign of the seal. (Built so. Since 2026-12-31 the signs of the Deepwater and the Helix are new, and their faction icons come from the seals: `method/seals_again.py`.)

## The pictures

`assets/towns`, `assets/ground` and `assets/seals` hold one WebP picture with a clear background for each of 12 peoples: Hutts, Junkers, Tusken, Moot (the Jawa trade moot), Empire, Hive (Geonosian), Homestead, Blackstar, Wildsteam, Deepwater, Helix, FreeDroids. RimWorld loads PNG or DDS, so the build converts them. The PNG originals are in the picture folder.

## How to make them again

1. `method/prompts.py` holds the words for the picture model. `method/draw.sh town Hutts` draws one picture through Codex.
2. `method/cut.py` cuts the drawings and writes the assets.
3. `method/live.py ArchSmall` takes the ground pictures. First claim the game with `python3 src/RimMandrake/rimflow/game_lock.py claim ArchSmall --seat BENCH`, start the game with the mod list `ModsConfig.world33.xml`, and load the save.
4. `method/pics.py` paints the six ways with `method/ways.py`; `method/page.py` writes the page.

The scripts run in `D:\ClaudeWork\art\world-map-settlements-2026-12-30\work` with `~/.cache/wlook-venv/bin/python` (it has cv2 and scipy). The scripts are the record of a mockup, not a part of the game.

## What the judge found

A judge that did not make the pictures (`src/RimMandrake/Utils/picture_judge.py`) read them six times. The first pass was on test pictures.

- Mended: towns that floated (yards, softer rims, shade from the land), square yards of the Empire and the Geonosians (drawn again), rivers cut by a yard, daylight sparks that were too bright, seals half in space at the rim, seals that touched, four peoples with the same grey seal, dark seals that were lost.
- The last pass still said FAIL for the way 2 close picture, the way 6 close picture and the way 6 whole globe. After that pass the droid and Helix seals became duller and the Geonosian yard took more of the colour of its land. No judge has read the pictures since.
- The middle height and the dark side of way 6 passed in each pass that showed them (passes 2, 3 and 4). Both were painted again after pass 4 with small changes.
- What the last pass still disliked: the straight walls of the Empire on a mountain, the dark Junkers town in dark forest, the Jawa face as a cute sign, and seals that lie flat like coins at the rim of the globe.
- The passes disagreed about the dark side: one called the seals too dim to find, the next called the seals too bright for the night. The page keeps them findable.

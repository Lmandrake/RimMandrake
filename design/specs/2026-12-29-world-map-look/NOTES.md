# Four directions for the look of the world map: what each one needs

**State on Dec 30 2026:** all four looks are drawn whole and are on main; `TEXTURES.md` says what each file is, `boundary.md` how the game draws them. The text below is the study from before that work, and its counts of what is made are history.

Made on Dec 29 2026 for the user's words: "I think we can do MUCH better for graphics for these worldmap biomes btw... they look a bit cartoonish right now". There are two views, both screenshots of the user's screen: the Fever Wood view (`feverwood_clean2.png`) and the coast view with New Horn, Cratercrown and the Scald (`red_river_1.png`). The pictures are on `look.html` in the picture folder. No mod file was changed. No game was claimed. Nothing here was seen in the running game.

The page with the pictures, the new textures and the scripts are in `D:\ClaudeWork\art\world-map-look-2026-12-29` on Archmagi. The nightly job deletes that folder after 30 days without use, unless a `KEEP` file stands in it. When the user picks a direction, commit its textures and its scripts first.

## What makes the map cartoonish today

The Conductor's reading was tested against the texture files and the code. All four points hold, and three causes were added.

| What the eye sees | The texture or the code that draws it |
|---|---|
| Mountains like folded paper: flat polygons, black shade | `TerminalBiomes/Textures/World/RM_Peaks/*.png`, made by `src/RimMandrake/Utils/art/world_peak_decals.py` |
| Two mountain shapes, one stamp for each tile, never a range | `RM_WorldPeaks.cs`: one quad for each tile from a sheet of 2 x 2 cells, so 2 shapes for each sun height |
| Thick black road edges, straight strokes with corners | `RM_WorldPaths.cs`: the road "Outline" layer (0.05, 0.04, 0.035) is wider than the road; the strips run straight from the tile centre to the middle of each tile edge |
| Rivers in one flat blue with a hard pale rim and colour steps | `RM_WorldPathsDrawn.cs`: pale bank strip, straight pieces, colour set for each tile |
| Ground without any land in it | `<mod>/Textures/World/Biomes/RM_*.png`: 512 px, program-made cloud noise in two tones |
| Small clip-art trees, arches and blobs | `World/Decals/RM_*`, 2 or 3 on each flat tile, placed by `RM_WorldDecals.cs` |
| The same outlined place pictures everywhere (55 waterholes in the coast view) | vanilla and Vanilla Expanded landmark icons; `RM_WorldLandmarks.cs` changes them only when the camera is far away |
| Soft hexagons in the borders | `RM_WorldLook.cs` blends a border over the 6 corners of a tile only |

The settlement marks have thick black outlines too. The settlement marks are the game's faction icons, so all directions keep the marks.

The mountains in the west of the coast view are in the tile data (hilliness 2 to 4). Today `RM_WorldPeaks.cs` draws no peak on a tile that has a landmark, so the waterhole icons hide them.

## Counts that all directions share

- 27 biomes stand on the planet. 4 are seas (`RM_TheScald`, `RM_TwilightSea`, `RM_GreySea`, `RM_TheChill`), so 23 land biomes need a ground texture.
- 65 kinds of landmark stand on the planet. The 9 most frequent are Cavern, Valley, Cenotes, Oasis, Cliffs, Ruins, Dry Lake, Dry River, Jagged Rocks.

## The code changes that directions 1 and 2 need

All changes are in `src/RimMandrake/BiomesShell/Source/`. No new shader is needed: each layer is a mesh with a texture and a transparency at each corner, as the mod draws now.

1. **Large ground textures.** One 2048 px texture for each biome, laid over about 10 tiles, on one flat frame for each connected patch. The swirl layer of `RM_WorldLook.cs` (`swirlBiomes`) does this today for two biomes with one frame for the whole biome; a large biome needs a frame for each patch.
2. **Finer borders.** More mesh points on border tiles and coast tiles, moved by noise that depends on the place, so a border becomes ragged and no hexagon shows.
3. **Ranges in the place of peak stamps.** All hilly tiles share one continuous texture for hills and one for mountains. The hilliness of the tile sets the transparency. The rock takes the colour of its biome. On wooded slopes only light and shade are drawn. The texture is turned once, so that its bright side looks to the fixed spot where the sun always stands overhead (latitude 0, longitude 0). This replaces the stamps of `RM_WorldPeaks.cs`.
4. **Our own landform pictures.** One quad for each landmark tile, from sheets of 3 x 3 pictures, in the place of the outlined icons.
5. **Curved roads and rivers.** The same links between the same tiles, drawn as smooth strips with soft edges. The black outline goes. The river colour slides from tile to tile.
6. The small clip-art glyphs of `RM_WorldDecals.cs` are switched off.

What stays: tile data, borders, the river colours of each biome, the rule that slopes are lit from the sun point, settlement marks, names, the sea layers, and the on/off switches in Mod Settings.

## Direction 1, From orbit (the pick)

- **Textures:** 23 ground textures, 2 range textures, 3 landform sheets for the kinds in these two views, about 4 more sheets for the other landmark kinds `[guess ~70%]`.
- **Made already:** Fever Wood, Greentide, Contagion, Stillsand, bare rock, hills, mountains, 3 landform sheets (`textures/sat/`).
- **Code:** changes 1 to 6.
- **Why this one:** soft daylight fits every place on the globe, and the regions keep their own colours.

## Direction 2, Low sun

- **Textures:** the same count as direction 1. Every ground texture carries light from one side.
- **Made already:** the same set (`textures/lowsun/`). The waterhole sheet is the one of direction 1.
- **Code:** changes 1 to 6, plus a thin dust layer (one more transparent layer over a biome) and a wider shade at the foot of ranges.
- **Risk:** the light is part of the texture. The low light is false where the sun stands high over the planet, and the warm tint brings the colours of neighbouring regions closer together.

## Direction 3, Painted relief

- **Textures:** 23 calm washes, 2 range textures, the same landform sheets in paint.
- **Code:** changes 1 to 6.
- **Tried and dropped:** a picture from real textures was made. The judge called it no less cartoonish than today (blurred lowlands, pastel mountains), so it is not on the page. The painting passed.
- **Risk:** cool white mountains read as snow on a hot world.

## Direction 4, Explorer's chart

- **Textures:** 23 inked washes, 2 range textures in pen strokes, landform sheets in pen, 1 paper grain.
- **Code:** changes 1 to 6, plus one paper layer over the whole globe.
- **Not tried with real textures.** Fine pen strokes shimmer when the camera moves away, so each texture needs a calm far version `[guess ~70%]`.
- The burnt paper edge is only in the painting. A globe has no edge.

## What is a painting and what is composed

- **Paintings** (all four directions, both views): repaints by the picture model. The settlement marks and the information panel were laid back on top from the screenshot. The paintings change small things: some small ponds and ruins became rocks, and the muddy river in the painting of direction 1 reads greener than it is.
- **Composed from real textures** (directions 1 and 2, both views): drawn offline from the tile data of the user's save, with the camera of the screenshots (the mean error of the camera fit is 1.6 px). Fever Wood, Greentide, Contagion, Stillsand, hills and mountains use their own new textures. The other 8 land biomes in these views use recoloured copies of the bare-rock, forest and sand textures. The sea, the marks and the panel are pixels of the screenshot.
- **Not drawn yet in the composed pictures:** the two coastal islands at the top left of the Fever Wood view, bays, harbours and gravel beaches.

## What the judge said

A judge that did not make the pictures compared each one with today (`method/judge1.md`, `method/judge5.md`).

| Picture | Less cartoonish than today | Verdict |
|---|---|---|
| From orbit, painting | yes, least cartoonish of all | pass |
| Low sun, painting | yes | pass |
| Explorer's chart, painting | yes | pass |
| Painted relief, painting | yes, but the most toy-like painting | pass |
| From orbit, real textures | yes | failed once, redrawn, then passed 4 times |
| Low sun, real textures | yes | failed 3 times, redrawn, then passed |
| Painted relief, real textures | no | dropped |

Points of the judge that stay open for the build: ruins are hard to see in the forest, cave mouths are too black, the ochre strip beside the forest (Pyrelands) needs its own texture, and thin dirt roads are faint on rock.

## How to make the composed pictures again

`method/both.sh <sat|lowsun>` runs `compose.py` with the values in `looks.py`. `gtex3.sh` draws a texture, and `mktex.py` makes the texture seamless. `keysheet.py` and `water3.py` prepare the landform sheets. `finish.py` lays marks and panel on the paintings, and `page.py` writes the page.

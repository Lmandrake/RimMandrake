# Boundary for the looks of the world map: today's look and four painted ones, one choice in Mod Settings

Code: `src/RimMandrake/BiomesShell/Source/RM_WorldLooks.cs`, `RM_WorldLookTable.cs`, `RM_WorldLookPaths.cs`, `RM_WorldLookNames.cs`,
`RM_WorldLookRuins.cs` and `RM_CityRuins.cs` beside it,
`src/RimMandrake/BiomesShell/WorldLooks/looks.xml`, `src/RimMandrake/TerminalBiomes/1.7/Shaders/RM_WorldLook*.glsl`,
`src/RimMandrake/TerminalBiomes/1.7/Defs/ShaderDefs/RM_WorldLooks.xml`, `ship_world_looks` in `src/RimMandrake/Utils/biomes_compose.py`,
`src/RimMandrake/BiomesShell/prove_world_map_looks_live.py`, `src/RimMandrake/BiomesShell/world_look_colours.py`.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_world_map_looks.py`.
Live proof and pictures: `python3 src/RimMandrake/BiomesShell/prove_world_map_looks_live.py` (it needs a game with pictures, held by the caller).
The pictures and how they are made: `TEXTURES.md` in this folder. The first study: `NOTES.md`.

The user, 2026-12-29: "For the World Map textures, how difficult would it be to make these settings in the game rather than having to
decide now? They're absolutely breathtaking and I would love to see you try."

## How it works

- RimWorld 1.7 compiles the GLSL files of a mod, so the looks need no asset bundle. RimWorld 1.6 cannot, and keeps today's look.
- A look is a `<look>` block of `looks.xml` and a folder of pictures. The C# and the shaders are one for all looks.
- The ground is one mesh of triangles between the centres of three tiles that touch. Each vertex carries the shares of the biomes, of
  the sea and of the high ground. The shaders decide the border from these shares, a noise and the pictures, so no border follows a hex.
- The planet is covered by 72 flat charts that melt into each other (`RM_NorthUp`). North is up and west is left on each of them, as on
  the screen, whose camera keeps north up. So a forest or a range stands upright and is lit from the left of the screen everywhere, also
  where the sun of the planet stands on the other side. Near the poles north turns quickly: from about latitude 65 a picture may lean by up to 20 degrees at
  the middle of the view, and more at its edge. A landform leans by 6 degrees at most; a form of the coast turns its foot to the sea.
- Thin snow lies on the cold land of the night side, in the white of each look (`<snow>`): `design/specs/2026-12-30-world-map-thin-snow/boundary.md`.
- The layers of the game for hills, roads, rivers and mapped landmarks still build. Their meshes are not drawn while a look is chosen.
- The rock of hills and mountains is one picture for all biomes, so there only its colour says which biome it is. Each biome has its own `rock` in
  each look: the colour of its land, as stone. The user, 2026-12-30, on the border of the Blue Desert and the Auroral Umbra: "I wouldn't be able to
  tell a difference. [...] Probably don't want to surprise the player with the biome they're landing in."
- `touching_biomes.json` in this folder lists the 98 pairs of land biomes that touch on the painted planet, with the borders of each on flat land, small
  hills, large hills and mountains. After a repaint of the planet, write it again: `world_look_colours.py --touch <dump of the planet>`.
- The tallest mountain (`BuildSummits`, `<summit>`) is found by its height and not by a landmark: a landform is 0.78 tiles wide and fades out from orbit,
  and this mountain must be a visible point on the whole globe. It lies over the rivers and the roads, so both go behind it. `atX`, `atY`
  say where its tile stands on the picture. A look with no `<summit>` draws none.
- The land of the Rust Cathedral (`RM_RustCathedral`) is rusty land with about 700 small structures, whole and in ruins (`<ruins>` of `looks.xml`, `BuildRuins` in
  `RM_WorldLookRuins.cs`, the layout in `RM_CityRuins.cs`). It looks looted, poor and dull, and it must stay so. The user, 2026-12-31: "there needs to be a reason the empire
  hasn't messed with it. The place must look like it is thoroughly looted already with pointless sentries defending nothing at all. That's why. It's expensive and
  fruitless. And it must remain looking like that." So nothing on that land shines: no glint, no gold, and the one great mount at the hub is dull old bronze.
- What a tile shows is what the map builder deals to that tile. `RM_CityDeal` asks the map builder by name (`RimMandrake.RustCathedral.City.RM_CityWorld.Dealt`) and, when the mod of
  the Rust Cathedral is not on the list, deals with the same rules from the world seed and the number of the tile. `Info()` says which of the two spoke.
- The hub is the tile that lies deepest in the largest patch of the biome (`RM_WheelHub`), the rule by which the mod of the Rust Cathedral finds the tile of its great
  mount (`RM_CityWorld.FindHub`). On the planet of 2026-12-31 it is tile 1216. Paint the biome again and the structures are dealt again round the new hub.
- Order of drawing there: rust ground (3509), broken avenues (3510), structures (3511), the great mount (3512), then rivers, roads, seals and names. Of two structures the
  more southern one lies in front. No crater and no dune is drawn on that land; a marked place keeps its sign. A look with no `<ruins>` draws none of it.
- The numbers of the accepted pictures stand in `accepted_layout.json` (236 tiles, 713 pictures), and the selftest holds the C# to them.
- Roads and rivers have a least width in pixels, so they stay readable, and thin, when the whole globe is seen.
- From orbit (from about 290 of camera distance on a screen 1840 pixels high, whole at 480) a picture of the ground is so small that a hundred repeats
  of it are in view. There each stretch of land takes another part of its picture, the drawing of flat ground fades by `orbitCalm`, its light and dark
  patches grow by `orbitPatches`, a biome whose picture is a grid (the streets of the Rust Cathedral) fades by its own `orbitCalm`, and the landforms
  fade out, because one on every tile makes rows of dots. Nearer than that nothing changes, and the change runs with the height, with no step.
- The sea floor is a second layer of the planet on the sphere of the surface. `Patch_SeabedLayerCoplanarHide` (`src/RimMandrake/DivingInteraction`)
  draws one of the two. Until 2026-12-30 it drew both while the ORBIT layer was viewed (the game changes to it at about 425): the floor printed one
  dark dot for each tile over the whole planet, in all looks, like woven cloth. The pictures of the looks were not the cause.
- The boiling Scald (`design/specs/2026-12-29-world-sea-looks/boundary.md`) lies over the sea of a look in the look's own colours (`<boil>`).
- The names of lands and seas take the ink of the look (`<names>`): dark on the paper and on the pale Scald. Elsewhere they keep the ink of
  whoever draws them: the mod's own lettering (`../2026-12-31-world-region-names/boundary.md`), or the game's white when that is switched off.
- Where the sea boils, the surf at its coast moves with it (the clock of `RM_WorldSeaLooks`). In Explorer's chart the sea has ink lines that follow the
  coast, and far away the ranges are drawn larger, so that the strokes of the pen stay strokes.
- `Textures/World/Looks` of the repo ships as `WorldLooks/<Look>/` of the mod, outside `Textures/`: the game takes in each file of a
  `Textures/` folder at start. `landform_sheets.json` ships as `WorldLooks/landforms.xml`.

## What it costs (measured 2026-12-30, ArchBig, RTX 5080, the save of our planet, all pictures, the Scald boiling)

| look | pictures in video memory | video memory of the game | one redraw of the planet | GPU time of one frame: Fever Wood, Scald coast, whole globe |
|---|---|---|---|---|
| Today | 0 | 1303 MB | not taken | 1.18, 1.81, 1.21 ms |
| From orbit | 31 pictures, 101.3 MB | 1303 MB | 119 to 270 ms | 1.88, 2.48, 1.58 ms |
| Low sun | 31 pictures, 101.3 MB | 1367 MB | 161 ms | 2.10, 2.54, 1.86 ms |
| Painted relief | 31 pictures, 101.3 MB | 1367 MB | 164 ms | 1.96, 2.58, 1.71 ms |
| Explorer's chart | 32 pictures, 104.0 MB | 1367 MB | 193 ms | 2.02, 2.60, 1.86 ms |

- A frame at 60 pictures a second has 16.7 ms. A look adds 0.4 to 0.9 ms to Today. The card ran at 1.1 to 2.7 GHz while these were taken
  (it saves power when it has little to do), so the times are high; compare them with each other and not with another day.
- What the far view of 2026-12-30 costs (From orbit, no effects, share of the card at 60 pictures a second; distances 1000, 700, 500):
  before 4.7, 5.7, 7.2 % at about 1.0 GHz, after 4.6 to 5.2, 5.6, 7.4 % at about 0.6 GHz. It is no dearer: the sea floor is no longer drawn there.
- With the card at full speed on ArchSmall, the day before: Today 0.54 to 0.63 ms, From orbit 1.07, 1.04, 0.92 ms.
- The game takes video memory in blocks of 64 MB and more, so the pictures of From orbit fitted in room that it had.
- On 2026-12-31 (Guardian, game Steve3, 3032x1581, the same planet) From orbit held 32 pictures, 98.7 MB; three of them, 12.1 MB, are the structures, the mount and the avenue of
  the Rust Cathedral. A redraw took 298 ms with the pictures loaded. GPU time with the structures was not taken. Live proof of that day:
  `prove_world_map_looks_live.py --looks Orbit --views fever,scald,globe,cathedral_far,cathedral_near`, 15 readings, all PASS.
- Only the chosen look has its pictures in memory; the choice Today keeps none.

## ACCEPTS

- Mod Settings of Baroque Biomes, "World map look": `worldMapLook` = `Today` or the key of a look. It ships as `Orbit`: a judge that did not
  make its live pictures called them close to the painting.
- `RM_WorldLooks.Choose(key)`, `Reload("true|false")`, `Info()` and `IconsLeft()` by the bridge (`jawa/static_call`). `IconsLeft` counts the flat icons that
  the game still draws, those of them that lie under a painted form, and the loaded kinds of landmark that have no form.
- A biome of another mod: it takes the ground of `RM_Rockland` in the mean colour of its own world picture.
- A landmark of another mod: it keeps its own icon.

## DOES NOT SURVIVE

- RimWorld 1.6: the four looks are grey in Mod Settings.
- A look with no `Hills`, `Mountains` or `Ground/RM_Rockland` picture cannot be drawn: today's look stays, with one error that names the file.

## PROMISES

- **one-choice-of-five.** The page offers today's look and each look of the table; the choice is saved, reset, part of the redraw key, and
  applied when it is clicked. A look that this game or this build cannot draw is grey and cannot be chosen.
- **a-look-is-data.** No key of a look stands in the C# except the shipped default.
- **every-number-is-there.** Each number that the C# needs of a look stands in each look.
- **every-shader-gets-its-numbers.** Each ShaderDef names files that exist, and the C# sets each field and picture that a shader of the looks declares.
- **every-ground-has-a-colour.** Each biome of ours has a row in each look, with a colour, so a biome without a picture is drawn in its own colour.
- **two-biomes-that-touch-are-told-apart.** In each look, on each kind of ground on which two land biomes meet, the colours that they show lie at least
  8.5 apart (CIEDE2000) where both wear the shared rock, and 5.5 on flat land and in woods, where each also has a drawing of its own.
  `world_look_colours.py` computes the colour as the game does. The floors come from pictures of borders: the Blue Desert and the Umbra, which the
  user could not tell apart, stood at 0.4 on mountains and 3.5 on hills; pairs at 7.9 and 8.1 on rock still ran together, and pairs from 8.6 up did not. Two dark
  grounds (both under lightness 45, not woods) need 11, for the haze and the night take most of what is left: the Abyss and the Sump ran together in
  the game at 7.5 and 9.2. The model leaves out coloured shadows, haze banks and the night, so look at a changed border in the game as well.
- **the-colours-follow-the-game.** The lines of the C# and of the shaders that `world_look_colours.py` repeats stand there unchanged.
- **only-the-chosen-look-is-loaded.** No picture of a look ships under `Textures/`. Leaving a look destroys its pictures and materials.
- **landforms-are-the-sheets.** `landforms.xml` holds each cell of `landform_sheets.json`, and no cell outside a sheet.
- **one-mountain-stands-over-all.** The shipped look draws one great mountain (`Orbit/Summit.dds`) on each tile at least `<summit from>` metres high. The
  numbers part the 5000 m mountain over Warthorn from every range. It is more than 4 times as wide as a landform and does not fade out from orbit.
  No road and no river lies over it.
- **the-mountain-keeps-its-size.** The great mountain has one place and one size on the planet at every height of the camera, so from afar it is as small as
  the land round it. The user, 2026-12-31: "At maximum zoomout, the huge mountain you created Cloudthief becomes a significant fraction of the planet. That's
  not a good look. It should remain at regular scale with the planet and shrink like the settlements do."
- **no-wheel-lies-on-the-planet.** No plan of one huge structure lies on the Rust Cathedral, in no look: no picture, shader, code or number of it is left.
- **the-cathedral-is-looted-land.** The shipped look lays rust ground, broken avenues, small structures and one great mount on the land of the Rust Cathedral and nowhere else, at
  every height of the camera. No crater, dune or other form of the land lies there.
- **the-ruins-are-the-accepted-ones.** On the planet that the user saw, each of the 713 small pictures has the place, the size, the turn, the drawing and the tone of the
  picture that the user accepted.
- **the-map-builder-says-what-a-tile-holds.** With the map builder on the list its deal is drawn; without it the same rules deal from the world seed and the tile number, and
  the two agree. A map builder that throws costs one warning and no picture.
- **the-mount-stands-on-the-hub.** The hub is the deepest tile of the largest patch, the lowest number of equals; a planet without the biome has no city.
- **nothing-on-the-cathedral-shines.** No picture of that land holds shining gold or a light spot, and no world effect lies on that biome.
- **no-flat-icon-on-a-look.** Each kind of landmark that one of our mods or the game can put on the planet has a painted form in every look, so the flat icons of
  the game show in Today only. Peninsula, CoastalAtoll and Iceberg have none: they shape the coast and the game draws no icon for them.
- **no-icon-under-a-form.** A landmark that has a form does not also show its icon, whatever other landmark shares that icon. The icon is left out by landmark
  (`DrawStandardPrefix` on `WorldDrawLayer_Landmarks.DrawStandard`). Until 2026-12-31 it was left out by picture: Lightfall and Shadowed Overhang had no form
  and share `World/Landmarks/Ashkarr/Chasm` with the chasm, so the black icon of each chasm stayed under its painted form. The user, 2026-12-31: "the chasms (or
  whatever they're called) have cartoonish black/white blocks that look like oil or something as part of their icon." Live, on the save of our planet
  (Steve4, 2026-12-31): `IconsLeft` read 161 icons under a form with the code before, and 0 icons of any kind with this code.
- **a-form-takes-the-colour-of-its-land.** A form that is made of the land (`made_of_land` of `landform_sheets.json`) takes 85% of its colour from its own tile:
  the ground of the biome, the rock on hills and mountains, and the thin snow of the cold side (`LandAt`, `Step`). Water, lava, ice, salt and growth keep more
  of their own.
- **pictures-can-be-read.** Each picture that ships is DXT1 or DXT5 with its small copies, and the mean colour that the C# reads is the
  mean colour that another reader finds.
- **pictures-stand-upright.** Up to latitude 53 the up of each picture runs north on every chart, its left lies west, and its size stays
  between 0.6 and 1.7 of the size at the middle of the chart.
- **no-look-no-hole.** A look that fails gives today's look back, and says which.
- **dll-built-from-source.** The committed DLL is built from these sources.
- Live: **no-weave-from-orbit.** From orbit no ground repeats tile by tile like cloth. `weave()` of the live proof reads the median repeat of the
  picture at 0.6 to 1.9 tile widths, 0 to 1: with the old fault 0.39, 0.30, 0.42, 0.35 (From orbit, Low sun, Painted relief, chart: FAIL), after the
  repair 0.00, 0.08, 0.11, 0.16 (PASS at 0.22 and less). Offline, `selftest_divinginteraction_fuzz.py --fuzz-only sphere` holds the rule of the two layers.
- Live: **the-list-of-pairs-is-this-planet.** Each two land biomes that touch on the loaded planet stand in `touching_biomes.json`, on each kind of
  ground on which they meet. `--borders` of the live proof takes pictures of named borders; the eye decides, a distance is no proof.
- Live: **the-world-is-only-read.** Tiles, links and landmarks are the same after each look as before.
- Live: **at-once-and-back.** Each look draws on the open globe without a restart, and the choice Today brings the old picture back with no
  picture of a look left in memory (the middle
  pixel is as before: the Scald boils in Today too, so its water does not count).

# Boundary for the sea looks of the globe: the Scald boils, the Grey Sea is milk over a bed of salt, stained glass floats under the water of the Twilight Sea, each sea shows its own face

Code: `src/RimMandrake/BiomesShell/Source/RM_WorldSeaLooks.cs`, `src/RimMandrake/BiomesShell/Source/RM_WorldTerrainShader.cs`,
`src/RimMandrake/TerminalBiomes/1.7/Shaders/`, `src/RimMandrake/TerminalBiomes/1.7/Defs/ShaderDefs/RM_WorldSeas.xml`.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_world_sea_looks.py`.
Live proof: `python3 src/RimMandrake/BiomesShell/prove_world_sea_looks_live.py` (it needs a game with pictures, held by the caller).

The user, 2026-12-29: "Research if there's a way to make the Scald look boiling on the worldmap. Research if there's a way to make
the Grey Sea look more milky pale and even have crystalization showing through the waters."
The user, 2026-12-30: "The milky swirls are fantastic. The crystals look like crystal icons just stuck in the water. I was hoping for
something more like salt crystals forming a crust under there". And the Twilight Sea "was supposed to have a surface a bit like huge
floating panes of stained glass that partially overlap."
The user, 2026-12-30, after a look at the first panes: "The Twilight Sea needs some tuning. The material should be dulled by floating just
under the water, not quite so cartoon-crisp, and there are huge stretches of ocean not filled. Each panel was intended to be differently
colored."

## How it works

- RimWorld 1.7 compiles the GLSL files of a mod (`Shaders/` folder, named by a `ShaderDef`). No asset bundle and no Unity is needed.
- `RM_WorldLook` appends the meshes to the surface terrain layer when that layer is built, beside its films and swirls. One vertex
  carries its place on the sea in tile widths, its distance to the coast and the share of this sea.
- The game's own clocks (`_GameSeconds`, `_GameTime`) stand still while the game is paused. These looks take the real clock, set
  once in each drawn frame before `WorldRenderer.DrawWorldLayers`.
- The bed of the Grey Sea is two seamless pictures (`TerminalBiomes/Textures/World/RM_SeaBeds/`: rgb = salt, alpha = its height), made by
  `design/specs/2026-12-29-world-sea-looks/method/mksalt.py`. The shader lays each at chance offsets on a grid of triangles, where the
  highest salt wins, so no repeat shows. Water over the bed deepens away from the coast.
- The panes of the Twilight Sea are reckoned in the shader, with no picture. The sea is shared out among the middles of the panes, each pane
  ends half way to its neighbours, and each has a number of its own for how far it reaches over that line: three of five stop short of it and
  leave a narrow channel, two of five slide over their neighbours. So the panes fill the sea and still overlap. A few places hold no pane:
  a light well, seen from above as a small dark opening. The middles drift.
- Each pane is cut into leaded pieces. A piece takes one of seven colours from its column and row in the pane, `(x + 3y) mod 7`, so the eight
  pieces round it always have another colour.
- Each pane has a depth. The light goes through each pane from the deepest to the highest and then through the water over it, which takes the
  red out first; the deeper a pane, the dimmer, bluer and softer. A pane shades what lies under it. Over all lie slow waves that bend the
  picture, a net of light, short crests and a pale sheen, and the sea of the chosen look shows through by a quarter. Where the water throws
  the sun to the eye, a broad soft sheen lies over the glass, broken up by the waves; from high up the water dulls the glass more. From the
  closest height the lead is thinner and uneven, and the glass shows its grain.
- `RM_WorldSeaLooks.panes` holds the size of the panes, the lead, the share of wells and the size of a piece; `paneLight` holds the depth of
  the water, how much of the sea the glass hides, and the strength of the colours. `Lay` in the shader says where the panes lie.
- A pane reaches at most 0.98 of a place from its middle, because the shader looks for panes one place round. Farther, and a rim would be cut
  in a straight line. `method/glass.py` draws the glass offline, compares it with a search two places round (no
  pixel differs) and measures how much of the sea it covers.
- On the dark side of the globe the panes keep their light and shine a little more, as if lit from below; the sea between them goes
  black (the user, 2026-12-30, on the list of living effects for the world map: "Try them all please.").
- Until 2026-12-30 the glass was one texture (mean alpha 0.07) laid over today's look only: over dark water it changed a pixel by 6 of
  255 on average, and in the painted looks (From orbit is the one that ships) nothing was drawn.
- Of the shaders for the world, only `Clouds` moves, and it is transparent on the selected planet layer.

- The colours of the boiling water and its steam are fields of the shaders. Today's look uses their defaults; a painted look brings its own in
  `<boil>` of `looks.xml`, with how much of the sea under it the water covers in the middle and at the coast, where the shoreline of the look
  shows through.

## What it costs (measured 2026-12-29, ArchSmall, RTX 5080, window 2494x1658, both looks on against today's look)

- Building the meshes, once at each redraw of the planet: boil 7 ms (312 tiles and 79 shore tiles), milk 8 ms (472 tiles). The swirls
  that ship take 1 to 28 ms and the decals 3 to 8 ms in the same line of `RM_WorldLook.Info`.
- Each frame, GPU time of the whole game: whole globe 0.48 to 0.51 ms, the Scald at middle height 0.64 to 1.15 ms, the Scald at the closest
  0.53 to 1.38 ms, the Grey Sea at middle height 0.64 to 0.89 ms, at the closest 0.54 to 1.15 ms. A frame at 60 pictures a second has 16.7 ms.
- The frame time stayed 16.7 ms (the 60 Hz limit of the screen) in every state.
- The glass of the Twilight Sea, 2026-12-30, offline (`method/glass.py`, the same card at rest, 2494x1658): 2.0 to 2.4 ms a frame at middle
  height, 3.4 to 3.6 ms near, 3.7 to 4.7 ms at the closest. Its cost in the game is not measured.

## ACCEPTS

- Mod Settings of Baroque Biomes: `worldScaldBoils` (on), `worldScaldSteam` (0 to 1), `worldGreyMilk` (on),
  `worldGreyMilkStrength` (0.2 to 1), `worldSeaFaces` (on).
- `RM_WorldSeaLooks.Switch(look, value)` by the bridge (`jawa/static_call`): `boil`, `milk`, `glass` or `faces` with `true` or `false`, and
  `clock` with a second to hold for a picture, or `-1`. The four switches are saved in Mod Settings, the clock is not.
- `RM_WorldLook.Set("panes|7.2,0.05,0.12,1.8")` and `paneLight|1.4,0.75,1.22` by the bridge, for tuning; not saved.
- `boilBiomes`, `milkBiomes` and `paneBiomes`: lists of BiomeDef names, comma separated, also through `RM_WorldLook.Set`.

## DOES NOT SURVIVE

- RimWorld 1.6: it has no ShaderDef. The boil, the milk and the panes draw nothing there (the Twilight Sea keeps its old texture), and the seas keep the 1.6 ocean shader, which shows the faces.
- The frame of a sea is one flat plane at the middle of its tiles. A sea wider than about 60 degrees from its middle would be drawn
  out at its rim. The Scald reaches 19 degrees and the Grey Sea 34.

## PROMISES

- **shipped-switches.** By default and after a reset the Scald boils (the user, 2026-12-30: "I love the New look with roiling bubbles."), the
  Grey Sea is milk over its bed of salt (on since 2026-12-30, when the bed passed its judge), and the glass and the sea faces are on.
- **every-shader-is-there.** Each `ShaderDef` names files that exist, each file it includes exists, and each shader that the C# asks
  for by name has its `ShaderDef`.
- **the-clock-reaches-the-shader.** The uniform that the C# sets is declared by each of the moving shaders.
- **real-clock.** The clock is `Time.realtimeSinceStartup`, so the looks move while the game is paused.
- **switches-redraw.** Each switch is saved, reset, drawn on the settings page and part of the redraw key. The glass is drawn in every look of the world map.
- **the-bed-of-salt-has-its-pictures.** Both pictures of the bed exist, repeat, and are given to the shader by the names that it reads.
- **each-piece-has-its-own-colour.** The glass has seven colours at least 10 degrees of hue apart, and no piece has the colour of one of the
  eight pieces round it (the user, 2026-12-30: "Each panel was intended to be differently colored.").
- **the-panes-fill-the-sea.** At most one place in five holds a light well, and a channel is at most a tenth of a pane wide (the user, 2026-12-30:
  "there are huge stretches of ocean not filled"). Measured on the offline picture of our planet: glass covers 93 to 94 % of the sea, before 59 to 67 %.
- **panes-end-where-they-began.** Every motion of the panes makes whole turns in 7200 s, the length of the clock, so no pane jumps.
- **sea-face-has-no-depth.** `RM_WorldSeaFace` reads no elevation, and keeps the stencil of `WorldOcean`, so no river is drawn over a sea.
- **noise-has-no-cuts.** The random numbers of the shaders are reckoned in whole numbers, so one place has one value wherever the
  compiler puts the call, and no straight cut stands in a sea.
- **old-game-loads-nothing-of-this.** `TerminalBiomes/LoadFolders.xml` gives the `1.7` folder to 1.7 only.
- **dll-built-from-source.** The committed DLL is built from these sources.
- **the-water-runs-under-a-ragged-coast.** In a painted look the ground draws its coast inside the corners of a land tile. The milk and the boil run on under
  the land tiles beside the sea, and the ground lies over them, so no flat wedge of bare sea stands at a corner of the coast. Today's look has no such coast and gets no such water.
- Live: **follows-the-biome.** A tile that becomes the Scald boils after the redraw, and one that stops being the Scald does not.
- Live: **moves-while-paused.** Two pictures a second apart of a paused game differ over the Scald, and do not when the look is off.

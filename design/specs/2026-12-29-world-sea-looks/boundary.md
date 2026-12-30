# Boundary for the sea looks of the globe: the Scald boils, the Grey Sea is milk over a bed of salt, stained glass floats on the Twilight Sea, each sea shows its own face

Code: `src/RimMandrake/BiomesShell/Source/RM_WorldSeaLooks.cs`, `src/RimMandrake/BiomesShell/Source/RM_WorldTerrainShader.cs`,
`src/RimMandrake/TerminalBiomes/1.7/Shaders/`, `src/RimMandrake/TerminalBiomes/1.7/Defs/ShaderDefs/RM_WorldSeas.xml`.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_world_sea_looks.py`.
Live proof: `python3 src/RimMandrake/BiomesShell/prove_world_sea_looks_live.py` (it needs a game with pictures, held by the caller).

The user, 2026-12-29: "Research if there's a way to make the Scald look boiling on the worldmap. Research if there's a way to make
the Grey Sea look more milky pale and even have crystalization showing through the waters."
The user, 2026-12-30: "The milky swirls are fantastic. The crystals look like crystal icons just stuck in the water. I was hoping for
something more like salt crystals forming a crust under there". And the Twilight Sea "was supposed to have a surface a bit like huge
floating panes of stained glass that partially overlap."

## How it works

- RimWorld 1.7 compiles the GLSL files of a mod (`Shaders/` folder, named by a `ShaderDef`). No asset bundle and no Unity is needed.
- `RM_WorldLook` appends the meshes to the surface terrain layer when that layer is built, beside its films and swirls. One vertex
  carries its place on the sea in tile widths, its distance to the coast and the share of this sea.
- The game's own clocks (`_GameSeconds`, `_GameTime`) stand still while the game is paused. These looks take the real clock, set
  once in each drawn frame before `WorldRenderer.DrawWorldLayers`.
- The bed of the Grey Sea is two seamless pictures (`TerminalBiomes/Textures/World/RM_SeaBeds/`: rgb = salt, alpha = its height), made by
  `design/specs/2026-12-29-world-sea-looks/method/mksalt.py`. The shader lays each at chance offsets on a grid of triangles, where the
  highest salt wins, so no repeat shows. Water over the bed deepens away from the coast.
- The panes of the Twilight Sea are reckoned in the shader, with no picture: sheets of panes that drift and turn over each other, each
  pane cut into leaded pieces. The light of a place goes through each pane over it, from the lowest to the highest. `RM_WorldSeaLooks.panes`
  and `paneLight` hold their size, lead, number, pieces, share that is lit and strength.
- On the dark side of the globe the lit panes keep their light and shine a little more, as if lit from below; the sea between them goes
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

## ACCEPTS

- Mod Settings of Baroque Biomes: `worldScaldBoils` (on), `worldScaldSteam` (0 to 1), `worldGreyMilk` (on),
  `worldGreyMilkStrength` (0.2 to 1), `worldSeaFaces` (on).
- `RM_WorldSeaLooks.Switch(look, value)` by the bridge (`jawa/static_call`): `boil`, `milk`, `glass` or `faces` with `true` or `false`, and
  `clock` with a second to hold for a picture, or `-1`. The four switches are saved in Mod Settings, the clock is not.
- `RM_WorldLook.Set("panes|7.5,0.042,0.62,1.8")` and `paneLight|3,0.55,0.95` by the bridge, for tuning; not saved.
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
- **panes-end-where-they-began.** Every motion of the panes makes whole turns in 7200 s, the length of the clock, so no pane jumps.
- **sea-face-has-no-depth.** `RM_WorldSeaFace` reads no elevation, and keeps the stencil of `WorldOcean`, so no river is drawn over a sea.
- **noise-has-no-cuts.** The random numbers of the shaders are reckoned in whole numbers, so one place has one value wherever the
  compiler puts the call, and no straight cut stands in a sea.
- **old-game-loads-nothing-of-this.** `TerminalBiomes/LoadFolders.xml` gives the `1.7` folder to 1.7 only.
- **dll-built-from-source.** The committed DLL is built from these sources.
- Live: **follows-the-biome.** A tile that becomes the Scald boils after the redraw, and one that stops being the Scald does not.
- Live: **moves-while-paused.** Two pictures a second apart of a paused game differ over the Scald, and do not when the look is off.

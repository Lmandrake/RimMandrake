# Boundary for the sea looks of the globe: the Scald boils, the Grey Sea is milk, each sea shows its own face

Code: `src/RimMandrake/BiomesShell/Source/RM_WorldSeaLooks.cs`, `src/RimMandrake/BiomesShell/Source/RM_WorldTerrainShader.cs`,
`src/RimMandrake/TerminalBiomes/1.7/Shaders/`, `src/RimMandrake/TerminalBiomes/1.7/Defs/ShaderDefs/RM_WorldSeas.xml`.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_world_sea_looks.py`.
Live proof: `python3 src/RimMandrake/BiomesShell/prove_world_sea_looks_live.py` (it needs a game with pictures, held by the caller).

The user, 2026-12-29: "Research if there's a way to make the Scald look boiling on the worldmap. Research if there's a way to make
the Grey Sea look more milky pale and even have crystalization showing through the waters."

## How it works

- RimWorld 1.7 compiles the GLSL files of a mod (`Shaders/` folder, named by a `ShaderDef`). No asset bundle and no Unity is needed.
- `RM_WorldLook` appends the meshes to the surface terrain layer when that layer is built, beside its films and swirls. One vertex
  carries its place on the sea in tile widths, its distance to the coast and the share of this sea.
- The game's own clocks (`_GameSeconds`, `_GameTime`) stand still while the game is paused. These looks take the real clock, set
  once in each drawn frame before `WorldRenderer.DrawWorldLayers`.
- Of the shaders that ship for the world, only `Clouds` moves, and it is transparent on the selected planet layer.

## What it costs (measured 2026-12-29, ArchSmall, RTX 5080, window 2494x1658, both looks on against today's look)

- Building the meshes, once at each redraw of the planet: boil 7 ms (312 tiles and 79 shore tiles), milk 8 ms (472 tiles). The swirls
  that ship take 1 to 28 ms and the decals 3 to 8 ms in the same line of `RM_WorldLook.Info`.
- Each frame, GPU time of the whole game: whole globe 0.48 to 0.51 ms, the Scald at middle height 0.64 to 1.15 ms, the Scald at the closest
  0.53 to 1.38 ms, the Grey Sea at middle height 0.64 to 0.89 ms, at the closest 0.54 to 1.15 ms. A frame at 60 pictures a second has 16.7 ms.
- The frame time stayed 16.7 ms (the 60 Hz limit of the screen) in every state.

## ACCEPTS

- Mod Settings of Baroque Biomes: `worldScaldBoils` (off), `worldScaldSteam` (0 to 1), `worldGreyMilk` (off),
  `worldGreyMilkStrength` (0.2 to 1), `worldSeaFaces` (on).
- `RM_WorldSeaLooks.Switch(look, value)` by the bridge (`jawa/static_call`): `boil`, `milk` or `faces` with `true` or `false`, and
  `clock` with a second to hold for a picture, or `-1`. The three switches are saved in Mod Settings, the clock is not.
- `boilBiomes` and `milkBiomes`: lists of BiomeDef names, comma separated, also through `RM_WorldLook.Set`.

## DOES NOT SURVIVE

- RimWorld 1.6: it has no ShaderDef. The two looks draw nothing there, and the seas keep the 1.6 ocean shader, which shows the faces.
- The frame of a sea is one flat plane at the middle of its tiles. A sea wider than about 60 degrees from its middle would be drawn
  out at its rim. The Scald reaches 19 degrees and the Grey Sea 34.

## PROMISES

- **looks-ship-off.** Both looks are off by default and after a reset; the sea faces are on.
- **every-shader-is-there.** Each `ShaderDef` names files that exist, each file it includes exists, and each shader that the C# asks
  for by name has its `ShaderDef`.
- **the-clock-reaches-the-shader.** The uniform that the C# sets is declared by each of the three moving shaders.
- **real-clock.** The clock is `Time.realtimeSinceStartup`, so the looks move while the game is paused.
- **switches-redraw.** Each switch is saved, reset, drawn on the settings page and part of the redraw key.
- **sea-face-has-no-depth.** `RM_WorldSeaFace` reads no elevation, and keeps the stencil of `WorldOcean`, so no river is drawn over a sea.
- **noise-has-no-cuts.** The random numbers of the shaders are reckoned in whole numbers, so one place has one value wherever the
  compiler puts the call, and no straight cut stands in a sea.
- **old-game-loads-nothing-of-this.** `TerminalBiomes/LoadFolders.xml` gives the `1.7` folder to 1.7 only.
- **dll-built-from-source.** The committed DLL is built from these sources.
- Live: **follows-the-biome.** A tile that becomes the Scald boils after the redraw, and one that stops being the Scald does not.
- Live: **moves-while-paused.** Two pictures a second apart of a paused game differ over the Scald, and do not when the look is off.

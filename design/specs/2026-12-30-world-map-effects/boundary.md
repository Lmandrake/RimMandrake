# Boundary for the living effects of the world map: lava, aurora, lights, fire, steam, clouds, rings and more

Code: `src/RimMandrake/BiomesShell/Source/RM_WorldEffects.cs`, `src/RimMandrake/TerminalBiomes/1.7/Defs/WorldEffects/RM_WorldEffects.xml`,
`src/RimMandrake/TerminalBiomes/1.7/Defs/ShaderDefs/RM_WorldFx.xml`, `src/RimMandrake/TerminalBiomes/1.7/Shaders/RM_WorldFx*`.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_world_effects.py`.
Live proof: `python3 src/RimMandrake/BiomesShell/prove_world_effects_live.py` (it needs a game with pictures, held by the caller).

Picture: `src/RimMandrake/TerminalBiomes/Textures/World/RM_Clouds/Clouds.jpg`, made by `src/RimMandrake/TerminalBiomes/Tools/bake_world_clouds.py`.

The user, 2026-12-30: "What other animated or illuminated effects can we create?" and "Try them all please." On the clouds and the rings: "Yes. And
bring back the rings. We had a mod that added beautiful rings."

## How it works

- An effect is one row of data (`RM_WorldEffectDef`: tiles, shader, strength, queue, switch, one line of plain words) and one fragment
  shader. The C# holds no code for a single effect.
- Five shapes of row. `Ground` lies on the tiles of its biomes. `Stream` lies on each tile that the wind reaches from its source biome and
  carries on to its goal biome. `Towns` lays light on the three rings of tiles round each settlement;
  each corner says land or water. `Sky` is a ball over the whole planet. `Rings` is one flat disc with a hole. `Sky` and `Rings` need one
  tile of their biomes, so another planet has neither.
- The clouds (`RM_FxClouds`) stand for the clouds of the game: a prefix of `WorldDrawLayer_Clouds.Render` draws those only when ours are not
  drawn, and ours fade as they do. So they show from orbit and leave when the camera comes down. Their shapes come from one picture, laid by
  the turn about the sun line and the arc from the sun; the streams flow outward on it, the Stormwall turns, and the lightning is that of the
  storm over the Abyss (`RM_WorldFxLightning.glsl`).
- The rings (`RM_FxRings`) are computed, with no picture: bands, gaps, clumps and hulls that tumble. Their shadow on the ground is a second row
  (`RM_FxRingShadow`) with no switch of its own (`with`). They fade between 860 and 460 units from the middle of the planet.
- `RM_WorldLook.Wrap` calls `RM_WorldEffects.Build` whenever the surface is drawn again, so the effects follow the biome of each tile, in
  every look of the world map. The settlements are compared once a second, and their mesh is built again only when one came, went or
  changed hands.
- The meshes are not part of the terrain layer. A postfix of `WorldRenderer.DrawWorldLayers` draws them, so a switch and the strength
  act at once and the planet does not redraw.
- A vertex is a tile centre. Its four channels (place, share, tiles inward, wind, way along a stream, mirror, colour) stand in
  `RM_WorldFx.vert.glsl`. A place is told in tile widths on a flat frame round the middle of its patch.
- The clock is `RM_WorldSeaLooks.Now`: the real clock, so the effects move while the game is paused.
- Order of drawing: lava, fire, glow and glints lie on the ground under landforms (3512), rivers and roads (3540); ash, sand, storm and
  steam lie under roads; the lights of towns (3541), the aurora, the clouds, the shadow of the rings and the rings (3545) lie over roads. Settlement marks (3550) and names (3610) lie over all.

## ACCEPTS

- Mod Settings of Baroque Biomes: one switch for each row (`worldEffects`, by defName; absent = the default of the row) and one strength
  for all (`worldEffectStrength`, 0 to 1.5).
- `RM_WorldEffects.Switch(what, value)` by the bridge (`jawa/static_call`): a defName with `true` or `false`; `strength` with a number;
  `only` with a defName, `none`, or an empty value for the switches again; `look` with `longitude,latitude,distance` puts the camera there, from
  425 units on in orbit. `RM_WorldSeaLooks.Switch("clock", second)` holds the clock.

## DOES NOT SURVIVE

- RimWorld 1.6: it has no ShaderDef and loads no row. Nothing is drawn, and the settings page says so.
- A patch wider than about 120 degrees: its flat frame stretches things sideways near the rim. The Umbra reaches 48 degrees from its middle.
- A rim of a world with less than full coverage: the effects stop half a tile before it.

## PROMISES

- **every-row-is-whole.** Each row names a `ShaderDef` that exists, its files and their includes exist, and it has a label and one line of
  plain words. No two rows share a place in the order.
- **ships-on-and-switches.** Each row ships on, but for the ash of the aurora (the user: "The black streaks don't seem very intuitive."). Each
  row has its own switch, drawn on the settings page from the rows; the switches and the strength are saved,
  and a reset puts them back.
- **the-clock-and-strength-reach-each-shader.** Each shader reads the clock (but for the shadow of the rings, which stands still), and its output goes through `fxOut`, which holds the strength.
- **marks-and-names-stay-on-top.** No row is drawn at 3546 or later, and no shader writes depth.
- **no-undefined-ramps.** No `smoothstep` of an effect runs downward: OpenGL and Vulkan leave that undefined.
- **night-only.** The aurora, the glowing life and the lights of towns multiply by `fxNight`.
- **no-window-over-water.** The lights of a town go out where the tile is water.
- **one-sky.** Our clouds and the clouds of the game are never drawn together, ours thin away when the camera comes down, and their picture is in
  the repository.
- **the-rings-are-one-thing.** The disc of the C# has the size that the shader draws, and the shadow has the switch of the rings.
- **dll-built-from-source.** The committed DLL is built from these sources.
- Live: **moves-while-paused.** Two clock times give two pictures; one held clock time gives one picture.
- Live: **switch-acts-at-once.** With the switch off the picture is the picture without effects.
- Live: **far-away-only.** The clouds and the rings are drawn and move far away, and leave no trace when the camera stands over the ground.
- Live: **follows-the-tile.** A tile that becomes the Forge carries lava after the redraw; the tile is put back.

## COST

GPU time, 2026-12-30, the real shaders and meshes in a bench outside the game (OpenGL, RTX 5080, 2494 x 1658, median of 40); not yet measured
inside the game. The meshes are built in about 70 ms, once for each drawing of the planet, in the game.

| view | all ten | dearest alone |
|---|---|---|
| whole globe, night side | 0.21 ms | aurora 0.13, ash 0.11, glow 0.10 |
| whole globe, day side | 0.15 ms | sand 0.10 |
| middle: Umbra | 0.34 ms | aurora 0.34 |
| middle: Abyss | 0.30 ms | lightning 0.34, glow 0.29 |
| middle: Scald, Stillsand | 0.22, 0.27 ms | steam 0.24, sand 0.21, glints 0.17 |
| closest: Umbra, Forge | 0.48, 0.45 ms | aurora 0.48; lava 0.45, steam 0.39 |

The card draws them side by side, so all together cost less than their sum. The largest sum at one view is 0.86 ms, so the limit of 1 ms holds
even without that. Fires and lights of towns stay under 0.04 ms.

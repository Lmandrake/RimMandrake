# Boundary for the look of the asteroids of the world map: solid rocks with a day side and a night side

Code: `src/RimMandrake/BiomesShell/Source/RM_WorldAsteroids.cs`, `src/RimMandrake/TerminalBiomes/1.7/Shaders/RM_WorldAsteroid.frag.glsl` and
`RM_WorldAsteroid.vert.glsl` beside it, `src/RimMandrake/TerminalBiomes/1.7/Defs/ShaderDefs/RM_WorldAsteroid.xml`.
The rocks: `src/RimMandrake/TerminalBiomes/Tools/bake_asteroids.py` makes the two sheets of `src/RimMandrake/TerminalBiomes/1.7/WorldAsteroids`.
The kinds: `src/RimMandrake/TerminalBiomes/1.7/Defs/WorldAsteroids/RM_AsteroidLooks.xml`.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_world_asteroids.py`.
Bench, no game: `src/RimMandrake/BiomesShell/bench_world_asteroids.py` draws the real shader over a plain ball for the planet.
Live proof: `python3 src/RimMandrake/BiomesShell/prove_world_asteroids_live.py` (a game with pictures, held by the caller).
The way in to an asteroid: selftest `python3 src/RimMandrake/BiomesShell/selftest_asteroid_zoom.py`, live proof `src/RimMandrake/BiomesShell/prove_asteroid_zoom_live.py`.
Where the asteroids stand, and why: `design.md` and `boundary.md` beside this page.

The user, 2026-12-30: "Yes the asteroids should be made to look gorgeous and realistic, and they should have a day and night side for sure."

## What a person sees

- Each asteroid is a solid rock with craters, ridges, broken faces, loose stones and dust. No outline.
- The sun lights one side. Ridges and crater rims throw real shadows. The other side is nearly black, with a faint light from the planet. The lit side stays
  toward the sun from wherever the camera looks.
- From the night side of the planet each rock is a solid dark stone. A cold glow from the edge of the planet lights the side that is turned to the planet, and that side alone. While a part of the side in the sun can be seen, there is no such glow.
- One that stands behind the planet lies in its shadow: dark, with a thin cold rim by which it is found. The edge of that shadow is soft.
- The stone and what is in it tell what is mined there: rusted red stone with bare iron, pale cold stone with silver, tawny stone with gold, charcoal with yellow-green
  uranium, grey-green stone with jade, blue metal for plasteel, brown stone with the plates and pipes of a ship for the machines. Another ore: plain grey-brown stone.
- Before the globe a large rock throws a soft shadow on the land, away from the sun, and its dark side shows a little of its stone. Without them a judge took black
  rocks for holes and red rocks over the sea for islands (2026-12-31).
- The asteroids of the line do not turn, because the fiction says that one side of each always has the sun. One that has left the line turns once in 7 minutes.
- An asteroid of a quest carries a small lamp that blinks.
- While the belt of rubble is drawn (`belt.md`), the light of the night on its stone is stronger and has the colour of its ore, so that it is found among
  dark rubble (`markDay`, `markNight`). There is no light round it: drawn there it looked like a thin empty ring from the globe.
- The chosen one has the brackets of the game and a pale light round it, the one under the mouse a strong white light. Yellow light: a search found it. Green light: its map is open.

- Scrolling in, an asteroid grows with each step until it is a large rock with craters that one can count. All the way there it can be clicked, whichever layer is
  chosen. Only then, in the last two steps of the wheel before the camera would go through it, it fades and the ground behind it is there. Scrolling out brings it back at
  the same place. One under the mouse keeps its place on the screen, so it grows there and does not slide away.

The user, 2026-12-31: "When he tried to zoom in on the asteroids, they vanished before he could really see them clearly. He should be able to zoom in enough to see
them well and select them, THEN they should vanish if he scrolls further in still."

## The method, and the one that lost

Two ways were drawn on 2026-12-30 with the same sun from five directions.

- **Drawn pictures with a normal map** (four rocks by Codex): the finest stone, seen from the front. But a picture is flat: when the sun goes to the side, the
  whole face goes grey at once, with no dark side and no edge between day and night, and no crater throws a shadow. From each side of the planet it is the same picture.
- **A solid rock in the shader** (this page): a true day side and night side at every angle, true shadows, another face from each side. It won.
- The stone of the drawn rocks was the better stone, so the solid rocks wear it: `Tools/asteroid_stone/stone.png`, laid on from three sides by the bake.

## How it works

- A rock is a height over each direction from its middle. The bake writes ten of them on one sheet (`Shape.png`: which way the ground faces, and the height;
  `Ground.png`: open sky, dust, ore, grain). It is not a mesh: each asteroid is one square that faces the camera, and the shader follows the ray of each pixel to
  the ground of the rock, and from there the way to the sun over the same ground.
- The rock, its size (4.2 to 6.4 units; the planet has 100) and the way it lies come from the ID of the world object, so they are the same after each load.
- All asteroids are one mesh and one draw, the far ones first. The shader works out the planet, its shadow and the rings for itself and tests no depth.
- The game still owns each asteroid. Only its icon is left out while ours is drawn. The game is told how large the rock is on the screen, and so a click finds it.
- The cause of what the user saw: the wheel chooses the ground at the height 1100, where a rock is 20 pixels, and the game hides whatever stands in the orbit as soon as the
  ground is chosen. Ours were then faint marks of at most 20 pixels that no click found. The fade by the distance, which began at 40 units, was never reached.
- Now `RM_WorldZoomKernel.Space(depth)` alone says how much of a thing in orbit shows: whole from 52 units off and farther, gone at 30. Over an asteroid that is the camera
  heights 182 and 160: the game opens the planet at 160, and nothing hides the ground there. The picture, the click, the brackets and the light under the mouse all hang on that number and never on the chosen layer. The same holds
  for a wreck, a platform or another place in orbit that keeps the icon of the game: its icon grows to three times its size.
- `RM_WorldZoom` turns the planet a little at each step, so that the thing under the mouse keeps its place on the screen and stays whole on it. A move of the mouse, a drag
  or a key lets it go.
- What is chosen in orbit stays chosen where the wheel changes the layer. A click finds an asteroid before the settlement behind it; the next click finds the settlement.
- While a target or a way is picked with the ground chosen, everything in orbit is faint and lets the mouse through to the ground.
  A faint rock over a sea looks like a stain or an island, so an asteroid is then seen beside the globe only. A whole one over the globe is a rock.
- The sheets are not under `Textures/`: the game would press them there, and a pressed height throws steps into the shadows.

## ACCEPTS

- Mod Settings of Baroque Biomes: `worldAsteroids`, on by default. Off gives the icons of the game, at once.
- `RM_AsteroidLookDef` rows from any mod: ores, stone, ore, much, shine, shapes. An ore with no row takes the row with no ores.
- `RM_WorldAsteroids.Switch(what, value)` by the bridge: `on` with `true` or `false`; `where`, `find` and `select` with a tile. `Info()` says what is drawn.

## DOES NOT SURVIVE

- RimWorld 1.6: no shader of a mod. The icons of the game stay.
- A sheet or a shader that is missing: one error in the log, and the icons of the game come back until the next start.

## PROMISES

- **the-game-keeps-its-own.** Only asteroids are drawn by us. Wrecks, platforms and satellites keep their icons, and after a fault each asteroid has its icon again.
- **lit-side-to-the-sun.** The light lies on the side of the sun, from each camera place, down to a rock of 20 pixels.
- **dark-side-is-dark.** The dark side is nearly black and not a hole. Ground that a ridge hides from the sun is dark.
- **shadow-of-the-planet.** A rock deep behind the planet has less than half the light of one in the sun, the edge is soft, and the rock can still be found.
- **behind-the-planet-is-hidden.** A rock behind the planet is not seen.
- **no-outline.** The shader draws nothing past the edge of a rock that has no light of its own, but the shadow on the land. A chosen one has light there.
- **solid-at-night.** From the night side a rock is lit on the side of the planet and dark on the other. One that can be flown to is lighter than the rubble and has no ring of light round it.
- **stands-over-the-land.** A large rock before the globe throws a soft shadow away from the sun, and its dark side shows stone. Beside the globe there is no shadow.
- **no-two-alike.** No two of the ten shapes look alike.
- **the-line-stands-still.** Only an asteroid that has left the line turns.
- **the-same-rock-after-a-load.** Shape, size and lie come from the ID, and the dice of the game are not moved.
- **one-set-of-numbers.** The bake, the shader and the C# read the sheet with the same numbers.
- **a-row-is-whole.** Each row has shapes that are on the sheet, no ore stands in two rows, and one row is for every other ore.
- **drawn-in-its-place.** Over the rings and over the clouds of the game, which lie far under an asteroid.
- **comes-with-the-height.** Strength and size of a rock are the same just below and just above the height where the wheel changes to the orbit.
- **none-over-the-ground.** A faint asteroid never lies over the globe: while a target is picked on the ground it is seen beside the globe only, unless it is chosen, searched for or has an open map.
- **grows-to-a-rock.** On the way in every asteroid grows to a fifth of the height of the screen or more while it is still whole.
- **clicked-on-its-stone.** The click and the brackets take the width of the rock as it is turned, not the square that it is drawn on.
- **no-hole-in-the-stone.** No light from behind comes through the rock where a ridge stands before farther ground.
- **goes-only-after.** It fades only after that, in one to three steps of the wheel, and is gone 30 units before the camera reaches it.
- **found-while-seen.** Wherever it is seen the game finds it under the mouse, and where it is not seen it does not.
- **one-strength.** The picture, the click, the brackets and the light under the mouse hang on one number, whichever layer is chosen.
- **stays-under-the-mouse.** One under the mouse keeps its place on the screen while the wheel turns, in and out again.
- **stays-chosen.** A chosen one stays chosen where the wheel changes the layer.
- **the-ground-keeps-its-picks.** While a target or a way is picked on the ground nothing in orbit takes the mouse, and the orbit of another planet is left alone.
- **ships-on-and-switches.** On by default, saved, reset, applied at once.
- **dll-built-from-source.** The committed DLL is built from these sources.
- Live, the way in: **grows-to-a-rock**, **goes-only-after**, **found-while-seen**, **stays-under-the-mouse**, **stays-chosen**, **comes-back** (the same size, strength and place
  at the same height on the way out), **clicked-on-its-stone** (measured on pictures), **click** and **double-click**: for an asteroid of the line, one over the day side, one over the night side, and a platform.
- Live: **every-asteroid-is-a-rock**, **lit-side-to-the-sun** (measured on pictures of the game, on rocks with no neighbour in the measured square; at most one rock
  in ten may lean the other way, and ten rocks are the least that decide), **the-game-finds-the-rock**, **click-selects**,
  **switch-gives-the-icons-back**, and the cost below.

## COST

Measured on 2026-12-30 on the game Steve3 (window 1028x749, frame limit off, 44 asteroids; five turns of six seconds off and on, the middle one):

- the whole line in view: 2.07 ms for a frame without, 2.03 ms with. Close: 2.49 ms without, 2.48 ms with. The cost is below what this reading can show:
  single turns differ by up to 0.8 ms. Two earlier rounds the same day gave differences from -0.57 to +0.08 ms.
- our drawing on the processor: 0.07 to 0.13 ms for a frame. The two sheets are read once, in 0.3 to 0.4 s.
- The landed build in a window of 1900x1000: UNMEASURED. The machine carried other games and one same frame took from 3 to 27 ms.
- Not measured: a 4K window, a weak graphics card, and the time of the graphics card alone.

## NOT SEEN IN THE GAME

- A rock deep in the shadow of the planet: no asteroid of the save of 2026-12-29 stands there. The nearest one is at the edge of the shadow and is still lit.
  The bench draws that shadow, and the selftest reads it.
- The machines kind: no asteroid of that save has old machines. The bench draws it.
- The last bake of the sheets (whole ship plates, loose stones that go on over the seam of the sheet): it landed after the live visit. The bench draws it.

## To draw them again

`<venv>/bin/python src/RimMandrake/TerminalBiomes/Tools/bake_asteroids.py` (numpy, scipy, Pillow; four minutes), then the bench with `--lineup` and
look, then the selftest. `CELL`, `GUTTER` and `LOW` stand in the bake and in the shader; `Rocks` also in the C#.

# Boundary for the belt of rubble round the terminator

Code: `src/RimMandrake/BiomesShell/Source/RM_WorldBelt.cs` (the game side), `src/RimMandrake/BiomesShell/Source/RM_AsteroidBeltKernel.cs` (where each piece lies, with
no game type), `src/RimMandrake/TerminalBiomes/1.7/Shaders/RM_WorldAsteroidBelt.vert.glsl` and `RM_WorldAsteroidDust.frag.glsl` beside it,
`src/RimMandrake/TerminalBiomes/1.7/Defs/ShaderDefs/RM_WorldAsteroidBelt.xml`. The numbers: `<belt>` of
`src/RimMandrake/TerminalBiomes/Defs/AsteroidLine/RM_AsteroidLine.xml`.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_asteroid_belt.py`.
Bench, no game: `src/RimMandrake/BiomesShell/bench_world_asteroids.py --belt 1`.
Live proof: `python3 src/RimMandrake/BiomesShell/prove_asteroid_belt_live.py` (a game with pictures, held by the caller).

The user, 2026-12-31: "There need to be WAY more asteroids as well in their own rough ring orbiting the terminator"

## What a person sees

- A rough ring of thousands of broken rocks, gravel and dust stands over the line between day and night, all the way round the planet. It is thick in some places and thin
  in others, rises and falls, and has knots and gaps. Small rocks fly beside the large one that they broke from.
- Each rock is lit by the sun as an asteroid is: one side bright, one side dark. From the day side the ring is bright, from the night side it is dark stone in shining dust,
  and from the edge of day each rock is half and half.
- The 40 asteroids of the line stand among the rubble. They are larger than every piece of it, they have the colours of their ores, they stand still while the rubble
  drifts by, and the light of the night on the stone of each has the colour of its ore: hardly seen from the day side, plain from the night side, where every rock is dark. Under
  the mouse the light is white and strong. The rubble gets none, and no click finds it.
- The broken rings of the war are another thing: they are wide, flat and tilted, and begin farther out. The belt is narrow and stands upright over the terminator.
- While the ground is viewed the belt is faint beside the globe and is not drawn before it until the last stretch before the view from orbit (faint rocks over a sea looked like stains), and it is gone when the camera is near the ground, so that it does not hide the towns at the edge of day.

## More asteroids that one can fly to: no

The line keeps its 40 places. `design.md` gives the reason: they stand about two tiles apart, so that each can be clicked alone and the whole line can be flown with full
transport pods. On the whole globe two neighbours are 36 pixels apart and each is 23 wide (window of 749 lines), so a second one between them could not be clicked. The eye
wanted a belt, and a belt is scenery.

## How it works

- `RM_AsteroidBeltKernel` throws the pieces with dice of its own, always the same ones. It first makes the ring uneven: how much lies at each quarter degree, how wide it is
  there, how far it rises and sways. The first pieces of a thick belt are the pieces of a thin one, so the slider adds rocks and moves none.
- Each piece is one square in a mesh that is built once. The vertex shader turns the square to the camera. The rocks and the gravel are drawn by the shader of the
  asteroids itself (`RM_WorldAsteroid.frag.glsl`, on the same two sheets), so there is one light and one set of shapes. The dust has a shader of its own.
- The rocks hide each other without a depth test: their order, the far ones first, is made once for each of 26 ways to look at the belt. The mesh gets another order when
  the camera has gone round that far. Do not give the orders as 26 submeshes of one mesh: RimWorld 1.7 drew none of them, with no error (Steve4, 2026-12-31: the rocks
  alone changed the picture by 0.00, the gravel by 0.20).
- The matrix of the draw turns the belt about the line to the sun: once in two hours of the real clock. The rocks do not tumble, so each keeps its lit side.
- A piece that would be thinner than about half a pixel is drawn that wide and as much fainter.

## ACCEPTS

- Mod Settings of Baroque Biomes: `asteroidBelt` (on), `asteroidBeltDensity` (20% to 200%, 100%). Both act at once.
- `RM_WorldBelt.Switch("on"|"density", value)` and `Info()` by the bridge. `Switch("only", "dust"|"gravel"|"rocks"|"")` draws one kind alone, for a proof.

## DOES NOT SURVIVE

- RimWorld 1.6: no shader of a mod, no belt. A planet whose sun moves, or with no orbit layer: no belt.
- A shader that is missing: one error in the log, and no belt until the next start. The asteroids stay.

## PROMISES

- **thousands-of-all-sizes.** Thousands of rocks, more gravel than rocks, few large ones and many small ones, of every shape.
- **smaller-than-an-asteroid.** The largest piece is at most three quarters of the smallest asteroid that one can fly to.
- **round-the-terminator.** The ring is closed, half of it lies within 3 degrees of the terminator, all of it within 14.
- **clear-of-rings-and-planet.** No piece touches the broken rings or comes near the ground.
- **rough-with-knots-and-gaps.** At least three gaps and three knots; it is more than twice as thick in some places as in others, and it rises and falls.
- **the-slider-only-adds.** A thinner belt is a part of the thicker one.
- **far-ones-first.** No far rock is drawn over a near one.
- **ships-on-and-switches.** Both settings are shipped, saved, reset and drawn, and act at once.
- **scenery-only.** No thing of the game, no save, no dice of the game. A fault switches off the belt alone.
- **in-its-place.** Over the clouds of the game and the broken rings, under the asteroids.
- **faint-over-the-ground.** At most half as strong from the ground, nothing of it before the globe, nothing close by. Between the camera heights 1000 and 1100
  it grows to whole (`RM_WorldZoom.Orbit`), so it does not jump when the wheel changes to the orbit at 1100.
- **drift-without-a-jump.** It turns about the line to the sun by whole turns of the clock.
- **the-same-light-as-an-asteroid.** One rock drawn as a piece and as an asteroid gives the same picture.
- **far-gravel-thins-out.** From afar gravel does not shine as large as a rock.
- **hidden-and-veiled.** Nothing of it is seen through the planet, and what stands before the globe can be made faint alone.
- **each-kind-is-drawn.** Dust, gravel and rocks each stand in the one submesh that the game draws.
- **a-flyable-one-stands-out.** While there is a belt, each asteroid that one can fly to takes more of the light of the night on its stone than the rubble does, in the colour of its ore.
- **dll-built-from-source.** The committed DLL is built from these sources.
- Live: **the-belt-is-there**, **each-kind-is-drawn**, **it-drifts**, **the-slider-acts**, **the-asteroids-stay-found**, **faint-over-the-ground** (close by) and the cost below.

## READ IN THE GAME

Steve4, window 1920x1080, 2026-12-31, the save of our planet (`ASHKARR_RULES_3_MARKS_2026-12-30`): every live row passes, once with the five asteroids of that save and
once after `RM_AsteroidLine.Arrange` had filled the line to 43. With 43, the search of the game finds each of the 40 that stand alone on the whole globe, and a click
between the rubble selects the asteroid under the mouse.

**That save has five asteroids that one can fly to, not 40.** The line fills when somebody runs `Arrange` on the save (`boundary.md`), or one by one in play.

## COST

The graphics card alone, in the bench outside the game (the real shaders and meshes, RTX 5080, 1920x1080), the 43 asteroids included:

| view | no belt | belt | belt at 200% |
|---|---|---|---|
| whole globe, sun side | 0.02 ms | 0.18 ms | 0.33 ms |
| whole globe, edge of day | 0.02 ms | 0.19 ms | 0.35 ms |
| whole globe, night side | 0.02 ms | 0.16 ms | 0.30 ms |
| close, and right under the belt | 0.02 to 0.03 ms | 0.09 to 0.13 ms | 0.13 to 0.20 ms |

With every other effect of the planet (`design/specs/2026-12-30-world-map-effects/boundary.md`: 0.19 to 0.48 ms) that stays under the limit of 1 ms, also at 200%.
On the processor: 0.02 ms for a frame in the game. The meshes are built in 41 to 150 ms, once, and again when the slider moves.
The time of a whole frame in the game, Steve3, window 3032x1840, build 8109ef57c6ed, 2026-12-31: the whole globe from the sun side 4.21 ms without the belt, 5.41 ms
with it (+1.20 ms, and single turns differ by 0.09 ms), so **over the limit of 1 ms** at that size; from the edge 3.91 ms and 4.68 ms (+0.77 ms). Close by: UNMEASURED, one same
frame took up to 10 ms more. The window has 2.7 times the pixels of the bench above. The map still draws about 185 frames in a second there. The slider of the belt
lowers the cost. Not measured: a 4K window, a weak graphics card, and the new order of the rocks when the camera goes round.

## NOT SEEN IN THE GAME

- The two rows on the page of Mod Settings. The switch and the slider themselves were read by the bridge.

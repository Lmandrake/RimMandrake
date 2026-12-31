# Boundary for the settlements of the world map: a town close by, a worn metal seal from afar, a hologram under the mouse

Code: `src/RimMandrake/BiomesShell/Source/RM_WorldSettlements.cs`, `src/RimMandrake/TerminalBiomes/1.7/Defs/ShaderDefs/RM_WorldSettle.xml`,
`src/RimMandrake/TerminalBiomes/1.7/Shaders/RM_WorldSettle*`.
The peoples and their pictures: `src/RimUtinni/UtinniPatches/Defs/WorldMap/RUT_SettlementLooks.xml`,
`src/RimUtinni/UtinniPatches/Textures/World/RUT_Settlements`, made by `src/RimUtinni/UtinniPatches/bake_settlement_art.py` from `assets/` beside this page.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_world_settlements.py`.
Bench, no game: `src/RimMandrake/BiomesShell/bench_world_settlements.py` draws the real shaders over a real picture of the map.
Live proof: `python3 src/RimMandrake/BiomesShell/prove_world_settlements_live.py` (it needs a game with pictures, held by the caller).
The six ways, and why this one: `NOTES.md`.

The user, 2026-12-30: "I completely accept your proposal for the "blended solution" of how to show settlements on the worldmap, breathtaking. Make
sure the hologram text and symbol have some darkness behind them for contrast to help them be perceived."

## What a person sees

- Close: the town of that people from straight above, on ground that its people changed. By day sparks of sun and thin smoke, in the dark lit windows.
- Farther out the town shrinks and fades while a worn metal seal with the sign of the faction grows in its place. One passes into the other.
- The whole globe: the seals, each wholly on the planet, none on another. In the dark a glow in the colour of the windows stands behind the seal.
- Under the mouse, at every height: a hologram with the sign and the name, on a soft dark backing; each letter and each line of the sign has a dark edge of its own. It stands on the town, or on the seal while the seal is seen; a seal behind the sign, the name or the beam leaves while it is there.
- The player's own settlement, and one whose map is open, has a ring of green light.

## How it works

- A people is one row of data (`RM_SettlementLookDef`: factions, pictures, colours, chimneys). Baroque Biomes owns the row and the drawing; the mod
  that owns the faction writes the row and ships the pictures. The C# names no faction.
- A faction with no row gets a seal: the blank seal of `World/RM_Settlements/Blank`, in the colour of the faction, with the faction's own icon as
  its sign. It has no town, so its seal stays at every height.
- Three passes: the changed ground (queue 3530, under rivers and roads), the town with its shadow, light and smoke (3541), and the marks
  (seals 3611, the player's own 3612, hologram 3613: over the names of the map at 3610, so no name runs across a seal).
- The ground and the town lie on the tiles, on the triangles between tile centres, so the coast of a painted look cuts the yard where it cuts the land.
- The marks face the camera, keep their size on the screen and stand at the depth of their settlement; they test no depth. Their places are
  worked out again only when the camera, the mouse or a settlement changed.
- The game still owns each settlement. Only its two icons are left out: the flat one of the ground (`WorldDrawLayer_WorldObjects_Expandable`) and the
  one that keeps its size (`ExpandableWorldObjectsUtility`). The place where a click finds it, and the brackets of a chosen one, move to the picture that is seen.
- The lights of towns (`RM_FxTowns`) light only settlements without a town of ours. The windows of our towns obey the switch and the strength of that row.

## ACCEPTS

- Mod Settings of Baroque Biomes: `worldSettlements`, on by default. Off gives the icons of the game, at once.
- The game's own button that hides the icons of settlements: the seals go, the towns stay.
- `RM_WorldSettlements.Switch(what, value)` by the bridge: `on` with `true` or `false`; `hover` with a tile, or an empty value for the mouse again;
  `where` with a tile: where its picture is; `find` with a tile: what the game finds under a mouse on that picture. `Info()` says what is drawn, `Crowd()` counts seals that touch.

## DOES NOT SURVIVE

- RimWorld 1.6: no shader of a mod. The icons of the game stay, and the settings page says so.
- The view from orbit (another layer is chosen): the game shows no settlement of the ground there, and neither do we.

## PROMISES

- **every-settlement-is-seen.** A settlement of the ground is drawn by us or by the game, never by neither and never by both. One that has no
  row has a seal. A shader or picture that is missing gives the game's icons back.
- **lit-once.** No settlement that has a town of ours stands in the mesh of `RM_FxTowns` while ours is drawn.
- **the-click-finds-the-picture.** The rectangle in which the game looks for a settlement under the mouse lies on the seal, or on the town while the town is seen.
- **town-or-seal.** The sum of the two shares stays between 0.85 and 1.45 at every height, and the band in which both are seen is a tenth of the height: there is no height with both in full, and none with neither.
- **dark-behind-the-hologram.** Soft dark lies under all of the sign (a cover of at least 0.30) and under all of the name (at least 0.20), and a darker edge lies close round the lines of the sign and round the letters. The wide dark stays under 0.55: a fresh judge called 0.60 and more soot on bright sand.
- **own-is-marked.** The player's settlement carries the ring at every height, lies over the others and is never pushed aside.
- **seals-apart-and-inside.** From the whole globe no two seals touch, and none hangs over the rim; the glow of a seal ends with the planet.
- **signs-beside-the-seals.** A sign of a marked place (`../2026-12-30-marked-places/boundary.md`) goes to the edge of the seal or town that it would
  cover, and from afar it leaves (promise few-from-afar of that page). It is not drawn where a hologram stands, or where the seals leave no room: closer, it is there.
  The interface draws it, so it would lie over all of ours.
- **others-stay.** Sites, caravans and settlements of other layers are not touched.
- **a-row-is-whole.** Each row names a faction, a town, a ground, a seal, a lamp picture and a sign that exist.
- **ships-on-and-switches.** On by default, saved, reset, applied at once.
- **dll-built-from-source.** The committed DLL is built from these sources.
- Live: **switch-gives-the-icons-back**, **click-selects**, **hover-names**, and the cost below.

## COST

Measured on 2026-12-30 on Guardian (game Steve3, RimWorld 1.7, a window of 1028x749, frame limit off) by `prove_world_settlements_live.py --only cost`:
the whole planet in view with 96 settlements, five pairs of 6 seconds, off and on in turn. Last build, beside the
signs of marked places, on game Steve1 in a window of 1024x728: 3.76 ms for a frame without, 3.77 ms with. Over ten visits the difference lay between -0.63 and
+0.24 ms, on both sides of zero: no cost can be seen. Our own drawing takes 0.02 to 0.04 ms of the processor. What StepAside adds to the interface is not measured alone.
Not measured: a window of 4K, and the graphics card alone.

## LIVE PROOF: WHAT A LATER RUN MUST KNOW

- The mouse of the game is set by `UnityEngine.InputSystem.InputSystem.QueueMouseMove` through `jawa/static_call`. A window message does not hold it: the
  game parks its mouse at -1,-1 while the real pointer is elsewhere. A click is four window messages with the middle button held.
- A save whose interface throws in the colonist bar hears no click on the globe: the bar is drawn before the globe listens. That is a fault of the save.

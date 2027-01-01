# Boundary for the settlements of the world map and its zoom: a town close by, a worn metal seal farther out, small marks on the whole globe

Code: `src/RimMandrake/BiomesShell/Source/RM_WorldSettlements.cs`, `src/RimMandrake/BiomesShell/Source/RM_WorldZoom.cs` (the wheel and the two layers),
`src/RimMandrake/BiomesShell/Source/RM_WorldZoomKernel.cs` (the numbers of the zoom), `src/RimMandrake/TerminalBiomes/1.7/Defs/ShaderDefs/RM_WorldSettle.xml`,
`src/RimMandrake/TerminalBiomes/1.7/Shaders/RM_WorldSettle*`.
The peoples and their pictures: `src/RimUtinni/UtinniPatches/Defs/WorldMap/RUT_SettlementLooks.xml`,
`src/RimUtinni/UtinniPatches/Textures/World/RUT_Settlements`, made by `src/RimUtinni/UtinniPatches/bake_settlement_art.py` from `assets/` beside this page.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_world_settlements.py`.
Bench, no game: `src/RimMandrake/BiomesShell/bench_world_settlements.py` draws the real shaders over a real picture of the map.
Live proof: `python3 src/RimMandrake/BiomesShell/prove_world_settlements_live.py`, and for the zoom `python3 src/RimMandrake/BiomesShell/prove_world_zoom_live.py`
(each needs a game with pictures, held by the caller).
The six ways, and why this one: `NOTES.md`.

The user, 2026-12-30: "I completely accept your proposal for the "blended solution" of how to show settlements on the worldmap, breathtaking. Make
sure the hologram text and symbol have some darkness behind them for contrast to help them be perceived."

The user, 2026-12-31: "There's histerisys in the zoom on the planet. Zooming out, the settlement icons try to survive, crowing around the planet like
this. Then they all vanish at once. Zooming in, you have to zoom in quite far before they re-appear. Strange."

## What a person sees

- Close: the town of that people from straight above, on ground that its people changed. By day sparks of sun and thin smoke, in the dark lit windows.
- Farther out the town shrinks and fades while a worn metal seal with the sign of the faction grows in its place. One passes into the other.
- Farther still the seals shrink with the planet, and one seal stands for its neighbours of the same people. On the whole globe a few small seals
  are left, each on its true place. In the dark a glow in the colour of the windows stands behind the seal.
- Farther than the whole globe they go one after another, and all are gone before the view changes to the orbit. The clouds gather after that, so nothing jumps.
- The way in shows the same things as the way out, at the same heights.
- Under the mouse, at every height where settlements show: a hologram with the sign and the name, on a soft dark backing; each letter and each line of the sign has a dark edge of its own. It stands on the town, or on the seal while the seal is seen, or on the bare place of a settlement whose seal is left out; a seal behind the sign, the name or the beam leaves while it is there.
- The player's own settlement, and one whose map is open, has a ring of green light. The player's own seal never fades, also in the view from orbit.
- **The coins are kept art.** The user, 2026-12-31, of the town seals: "I like your new ascendant helix and deepwater compact. the others should be restored to the older coins."
  The sign of each of the five peoples: the Hive a honeycomb of seven cells, the Wildsteam three leaves, the Junkers a skull with crossed wrenches, all three older coins;
  the Deepwater webbed hands that hold a ball of water, the Helix three bands round a pearl, both new (`method/seals_again.py`). The settlement of the player's own clan
  carries the icon that the game gives a player's faction, on the blank seal; no sign of ours.
  The rule "Nothing on a sign comes from Earth" is about the signs of marked places (`../2026-12-30-marked-places/boundary.md`). It does not reach the town seals: no judge
  refuses a coin for a leaf, a honeycomb, a skull or the house of the clan, and no run paints one again without a new word of the user.
  Enforced by: `t_kept_coins` and `t_the_clan_keeps_the_icon_of_the_game` of the selftest, and the user's keep of each picture in the art ledger.

## How it works

- A people is one row of data (`RM_SettlementLookDef`: factions, pictures, colours, chimneys). Baroque Biomes owns the row and the drawing; the mod
  that owns the faction writes the row and ships the pictures. The C# names no faction.
- A faction with no row gets a seal: the blank seal of `World/RM_Settlements/Blank`, in the colour of the faction, with the faction's own icon as
  its sign. It has no town, so its seal stays at every height.
- Three passes: the changed ground (queue 3530, under rivers and roads), the town with its shadow, light and smoke (3541), and the marks
  (seals 3611, the player's own 3612, hologram 3613: over the names of the map at 3610, so no name runs across a seal).
- The ground and the town lie on the tiles, on the triangles between tile centres, so the coast of a painted look cuts the yard where it cuts the land.
- The marks face the camera and stand at the depth of their settlement; they test no depth. Their places are
  worked out again only when the camera, the mouse or a settlement changed.
- The game still owns each settlement. Only its two icons are left out: the flat one of the ground (`WorldDrawLayer_WorldObjects_Expandable`) and the
  one that keeps its size (`ExpandableWorldObjectsUtility`). The place where a click finds it, and the brackets of a chosen one, move to the picture that is seen.
- The lights of towns (`RM_FxTowns`) light only settlements without a town of ours. The windows of our towns obey the switch and the strength of that row.

## The zoom

A height is the distance of the camera from the middle of the planet, whose radius is 100. The view is 20 degrees high, so the whole globe fits the screen from 576 on.

| Height | What the zoom does |
|---|---|
| 125 to 180 | every settlement has its own town or seal |
| 176 to 200 | the town passes into the seal |
| 180 to 800 | one seal stands for more and more neighbours of its people: `RM_WorldZoomKernel.Reach`, thinned by `RM_KnownPlacesKernel` as the signs of marked places are |
| 380 and farther | a seal keeps its size on the planet; closer, its size on the screen |
| 760 to 985 | the seals go one after another, each at the height of its own turn: `RM_WorldZoomKernel.Stays` |
| 820 to 1000 | the other marks of the ground fade to nothing: `RM_WorldZoom.Ground(height)`, for the names, the signs of marked places and all else that is drawn over the ground |
| 1000 to 1100 | the clouds of the orbit gather: `RM_WorldZoom.Orbit(height)` |
| 182 to 160 | an asteroid under the camera, whole until here, fades: `RM_WorldZoomKernel.Space` (`../2026-12-30-asteroid-line/zoom.md`) |
| 1100 | the wheel changes from the ground to the orbit on the way out, and from the orbit to the ground on the way in |
| 1400 | the farthest |

The cause of the fault that the user saw: the game has two layers, and its wheel changes them at two heights. On the way out it leaves the ground at
1100. In orbit the camera stands 300 higher than its own number says and that number ends at 125, so on the way in the ground comes back only at 425.
Between 425 and 1100 the same height showed the ground with all its marks on the way out and the bare orbit on the way in. Our seals
kept their size on the screen while the planet shrank, and were pushed off each other, so they crowded round it until the layer changed.

What we change: `WorldCameraDriver.WorldCameraDriverOnGUI` keeps its own reading of the wheel. After it, a turn of the wheel in orbit that goes
below 1100 chooses the ground, and the camera glides on from where it was (the game alone drops the glide at a change of layer). It does nothing while
an object in orbit is chosen or a target is being picked, or when the player has switched the game's own option off that lets the wheel change the layer.

## ACCEPTS

- Mod Settings of Baroque Biomes: `worldSettlements`, on by default. Off gives the icons of the game, at once.
- Mod Settings of Baroque Biomes: `worldZoomJoined`, on by default. Off gives the two heights of the game, at once.
- The buttons of the game that choose a layer. The orbit chosen by its button from below 1100 stays until the wheel reaches the game's own end of it, 425.
- The game's own button that hides the icons of settlements: the seals go, the towns stay.
- `RM_WorldSettlements.Switch(what, value)` by the bridge: `on` with `true` or `false`; `hover` with a tile, or an empty value for the mouse again;
  `where` with a tile: where its picture is; `find` with a tile: what the game finds under a mouse on that picture. `Info()` says what is drawn, `Crowd()` counts seals that touch, `Standing()` names the seals that stand.
- `RM_WorldZoom.Switch(what, value)` by the bridge: `on` with `true` or `false`; `wheel` with a number of steps, below 0 for in; `layer` with `Surface` or `Orbit`. `Info()` gives the layer and the height.

## DOES NOT SURVIVE

- RimWorld 1.6: no shader of a mod. The icons of the game stay, and the settings page says so.
- The view from orbit (another layer is chosen): the game shows no settlement of the ground there, and we show only the player's own.
- A step out and a step in are not the same length: the game takes a part of the height that the camera has at that moment. The heights where things change are the same; the number of steps may differ by one.

## PROMISES

- **every-settlement-is-seen.** A settlement of the ground is drawn by us or by the game, never by both. Up to the height 180 each has its own town
  or seal. Farther out one that has none has a neighbour near by whose seal stands for it. One that has no row has a seal. A shader or picture that is missing gives the game's icons back.
- **lit-once.** No settlement that has a town of ours stands in the mesh of `RM_FxTowns` while ours is drawn.
- **the-click-finds-the-picture.** The rectangle in which the game looks for a settlement under the mouse lies on the seal, or on the town while the town
  is seen. One whose seal is left out is found on its own tile, unless another seal covers it.
- **town-or-seal.** The sum of the two shares stays between 0.85 and 1.45 at every height, and the band in which both are seen is a tenth of the height: there is no height with both in full, and none with neither.
- **dark-behind-the-hologram.** Soft dark lies under all of the sign (a cover of at least 0.30) and under all of the name (at least 0.20), and a darker edge lies close round the lines of the sign and round the letters. The wide dark stays under 0.55: a fresh judge called 0.60 and more soot on bright sand.
- **own-is-marked.** The player's settlement carries the ring at every height and in both layers, lies over the others, is never left out and never gets too small to find.
- **seals-apart-and-inside.** Each seal stands on its true place and is never pushed. No two seals touch from the height 186 on, because those that would touch
  are left out. A seal goes before it hangs over the rim; the glow of a seal ends with the planet.
- **seals-shrink-and-thin.** From the height 380 on a seal keeps its size on the planet. On the way out seals only go, none comes. At most 18 stand on
  the whole globe. Between 760 and 985 they go one after another, never all at once, and none but the player's is left from there on.
  A seal is whole or gone, and takes a fifth of a second to come or go: one that rests half faded looks like a smudge on the land or a ghost on the rim.
- **one-height-one-view.** What is drawn hangs on the height, the way that the camera looks and the chosen layer, never on the way there. Only a fade of a fifth of a second remembers.
- **one-join.** The wheel changes the layer at one height, 1100, out and in. The camera does not jump there, and the picture does not change. What a button chose stays.
- **signs-beside-the-seals.** A sign of a marked place (`../2026-12-30-marked-places/boundary.md`) goes to the edge of the seal or town that it would
  cover, and from afar it leaves (promise few-from-afar of that page). It is not drawn where the seals leave no room: closer, it is there.
  It lies on the ground under all of ours. A hologram stands over it close by; from afar the sign leaves it free.
- **others-stay.** Sites, caravans and settlements of other layers are not touched.
- **one-people-one-sign.** The hologram and the icon of the faction in the lists of the game show the sign of the seal. For the Deepwater and the Helix
  `bake_settlement_art.py` makes both from the seal (`FROM_SEAL`). The icon of each other people is a drawing that the bake reads and never writes; the hologram
  comes from it, and that of the Junkers from the seal, for the skull of the icon is too small. Test, for the two: `t_one_people_one_sign`.
- **kept-coins.** The drawing, the seal, the hologram sign and the icon of the Hive, the Wildsteam, the Junkers, the Deepwater and the Helix are the pictures that the user
  kept. Test: `t_kept_coins`.
- **the-clan-keeps-the-icon-of-the-game.** No patch of UtinniPatches gives a player's faction an icon. Test: `t_the_clan_keeps_the_icon_of_the_game`.
- **a-row-is-whole.** Each row names a faction, a town, a ground, a seal, a lamp picture and a sign that exist.
- **ships-on-and-switches.** On by default, saved, reset, applied at once.
- **dll-built-from-source.** The committed DLL is built from these sources.
- Live: **switch-gives-the-icons-back**, **click-selects**, **hover-names**, and the cost below. The live proof of the zoom reads **one-height-one-view**, **one-join**,
  **own-is-marked** and **seals-shrink-and-thin** in the game, his own steps (**the-seals-come-back**: out as far as the game goes, then in one step at a time), and **the-camera-glides**, **the-join-shows-nothing** and **the-button-chooses**, which no offline test can read.

## COST

Measured on 2026-12-30 on Guardian (game Steve3, RimWorld 1.7, a window of 1028x749, frame limit off) by `prove_world_settlements_live.py --only cost`:
the whole planet in view with 96 settlements, five pairs of 6 seconds, off and on in turn. Last build, beside the
signs of marked places, on game Steve1 in a window of 1024x728: 3.76 ms for a frame without, 3.77 ms with. Over ten visits the difference lay between -0.63 and
+0.24 ms, on both sides of zero: no cost can be seen. Our own drawing takes 0.02 to 0.04 ms of the processor. What StepAside adds to the interface is not measured alone.
With five seals painted again on 2026-12-31, two of which stayed (Steve3, 3032x1581, 13 seals in view): 17.61 ms for a frame without, 18.09 ms with, 0.025 ms of our own drawing; 19 readings, all PASS.
Not measured: a window of 4K, and the graphics card alone.

## MEASURED: THE ZOOM

On 2026-12-31 on Guardian (game Steve1, RimWorld 1.7, 1920x1080, save `ASHKARR_RULES_3_MARKS_2026-12-30`) by `prove_world_zoom_live.py`, over tile 20791, one wheel step at a time.
A pair is the height before and after the step.

| | our join off (the game alone) | our join on |
|---|---|---|
| the wheel leaves the ground | 1058 to 1127 | 1055 to 1129 |
| the wheel comes back to the ground | 447 to 418 | 1122 to 1049 |
| the last seal of another people goes | 933 to 994 | 916 to 990 |
| the first one is back | 447 to 418 | 991 to 927 |

With the join on, the pictures of the way out and of the way in at 160, 420, 600, 794, 860, 930, 1060 and 1200 differ by 0.00 of 255. At 1100 the ground and the orbit give the same picture (0.00):
the clouds, the belt of asteroids and the asteroids have grown to whole by then (`../2026-12-30-asteroid-line/belt.md`, `look.md`).

## LIVE PROOF: WHAT A LATER RUN MUST KNOW

- The mouse of the game is set by `UnityEngine.InputSystem.InputSystem.QueueMouseMove` through `jawa/static_call`. A window message does not hold it: the
  game parks its mouse at -1,-1 while the real pointer is elsewhere. A click is four window messages with the middle button held.
- A save whose interface throws in the colonist bar hears no click on the globe: the bar is drawn before the globe listens. That is a fault of the save.

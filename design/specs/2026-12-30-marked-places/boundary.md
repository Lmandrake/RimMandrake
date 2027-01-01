# Boundary for the marked places of the world map: known, found and spent

Code: `src/RimMandrake/BiomesShell/Source/RM_KnownPlacesKernel.cs` (the rules, with no game type), `RM_KnownPlaces.cs` (the one reader, the save, the
finding, the letter), `RM_PlaceStock.cs` (what a place gives and what is left of it), `RM_PlaceSigns.cs` (the signs and the text of the tile), all in that folder;
`src/RimMandrake/BiomesShell/prove_marked_places_live.py` (the live proof of the rules);
`src/RimMandrake/BiomesShell/prove_place_signs_live.py` (the live proof of the signs from afar); `src/RimMandrake/Utils/maptable/stamp.py` (the plan's marks as a list of edits).
Data: `src/RimMandrake/TerminalBiomes/Defs/MarkedPlaces/` (15 of the 17 kinds, five landmark defs and one letter). The two sarlacc kinds stand with the beast, in
`src/RimStarWars/SWBestiary/Defs/DonorPackPort/RSW_SarlaccMarks.xml`.
Signs: 29 pictures, `World/RM_Marks/*.png` of Terminal Biomes and `World/RSW_Marks/*.png` of the Star Wars Bestiary. `method/bake.py` beside this page cuts them
from four painted sheets (`assets/sheet.webp`, `assets/spent.webp`, `assets/sarlacc.webp`, `assets/kiln.webp`) and makes the landmark icons `RSW_Sarlacc`, `RSW_DeadSarlacc` and `RUT_Kiln` too; `method/prompts.py` holds the words that the sheets were painted from, `method/draw.sh` asks for them, and `method/mend.py` lays a kind that was painted again into the two sheets.
The light on them: `src/RimMandrake/TerminalBiomes/1.7/Shaders/RM_WorldPlaceSign.frag.glsl` with its def beside it.
Without a game: `src/RimMandrake/BiomesShell/bench_place_signs.py` lays them with the real shader over a picture of the map.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_marked_places.py`.
Live proofs (the caller holds a game with a picture): `python3 src/RimMandrake/BiomesShell/prove_marked_places_live.py` for the rules, the finds and the
strip; `python3 src/RimMandrake/BiomesShell/prove_place_signs_live.py` for the signs from afar and close by.
The marks on the planet: `src/RimMandrake/Utils/maptable/stamp.py` writes the plan's marks as a list of edits; `selftest_stamp.py` beside it holds the list.
The plan of the kinds and of the 275 marks: `design/specs/2026-12-30-marks-and-landforms/PLAN.md`.

The user by card, 2026-12-30: "Famous ones shown, the rest found by flying over them or landing near them both. You should be able to look out the
windows. Ones along roads should also be "known" as that is where the Jawa often wander (on the dayside of course)." And for a place stripped bare: "Its
sign stays, marked as spent".

## How it works

- **A marked place** is a tile of the surface that carries a landmark or a tile mutator of one of the 17 kinds (`RM_MarkKindDef`).
  A def joins a kind by the extension `RM_MarkedAs`, which its own mod declares. No tile number stands
  anywhere, so a planet that is painted again has its own places. A landmark outranks a mutator, then `order` of the def decides which kind the sign shows.
- **The state** of a place is unknown, known or spent, and `RM_KnownPlaces.StateOf` is the one place that says which. Three things make it known: a rule
  (famous, or a road on the day side), a find, or the switch in Mod Settings. The rules are asked each time and never saved. Only finds and spent places are
  saved, each with its kind: a find on a tile that now holds another kind counts for nothing. A spent place holds only while the tile holds what a strip
  leaves: a landmark of that kind or of none, and no other kind that can be spent.
- **Unknown** means that the game's own map tells nothing: the methods that draw or write a landmark or a mutator for the player read a version without
  the hidden ones (`RM_KnownPlaces.Swap`). The tile keeps them, so the map that is made there is the same.
- **The find in flight.** Each 15 ticks a flying ship finds each place within the flight distance of the arc from its start to where it is now. The sign
  shows at once; the painted piece and one letter come when the ship has landed. A flight to or from orbit finds nothing on its way.
- **The find on the ground.** Each 250 ticks each map of the clan and each caravan of the clan finds the places within the standing distance of its tile.
- **Spent.** When a map is made at a marked place, the game counts what the place gives. When the map goes, it counts again. A place is spent when each of
  its kinds that can be spent is stripped. Then its giving mutators leave the tile, so that a second landing is not a full store again, and the
  sign, the name and the landmark stay.

**The glassed crater** is the 17th kind and came after the plan: the Kiln, the great Hutt town that a detonator in its cargo burned to glass. It stands once on the planet,
as the landmark `RUT_Landmark_Kiln` of Utinni Patches on tile 11183, among five tiles with the mutator `RUT_Kiln`. The mutator alone is no marked place, so the crater
has one sign and not five. `world/map_table/kiln.jsonl` puts it on the planet with the dead end of the old river and the broken road.

## The signs from afar

**A sign is a small painted thing that lies in the land.** Each of the 17 kinds has its own picture: a leaning launch tower with split tanks and halo rings, a sealed vault, a
pool in a ring of strange growth, a vent that smokes. It lies flat on the ground north up, under the marks of settlements, the marks of the game and the names. Its foot thins out into the land (an oasis runs out into damp ground and grass), the
dust on it has the colour of its biome, and its shadow falls to the right like that of the mountains. On the night side it is as dark as the land there, with a faint
glow round it. What makes it easy to find is its shadow and, from afar, a little soft dark round it: no rim and no flat colour. The spent form is the same
thing dead: grey, broken, filled with the dust of its land, with no light and no steam.

The user, 2026-12-31, of the flat icons that stood here before: "They now seem quite discordant with the painterly beauty of everything else."

**Nothing on a sign comes from Earth.** No plant, animal, vessel, building or machine that a person knows from Earth, and each made thing carries a part that is plainly not of
our world. A large broken shape is good; a crane, a mast or a hull that a person can name is not. `method/prompts.py` puts these words (`STRANGE`) into each order for a
sheet. Enforcement: none, a program cannot see what a picture shows; a judge is asked of each new sign "does anything here come from Earth?".
The rule is about the signs of marked places. It does not reach the town seals, which are kept art (`../2026-12-30-world-map-settlements/boundary.md`, "The coins are kept art").

The user, 2026-12-31: "Worldmap: Oh no, you made images of terrestrial boats in 'where the water was,' please don't use terrestrial plants, animals, or vessels in these images.
Some kind of large wrecked shape is ok, but remove the recognizable crane and masts and add something sci-fi to all such shapes, not just this one."

The five families (old works, water, land, maw, vent) still say which signs stand for each other from afar; they are not pictures.

The whole globe is a picture first. So the higher the camera, the farther apart the signs stand:

- **One sign for its neighbours.** Signs of one family (and of one state, known or spent) that would stand nearer than the gap become one: one of them
  stays, on its own tile, and the others wait. The gap is 0.088 of the height of the window on the whole globe, falls as the camera comes down, and is 0
  from the height 170 down. There each known place has its own sign.
- **Each sign has one height.** `RM_KnownPlacesKernel.Part` works out once, from the places alone, the gap at which each sign parts from the others: the sign
  farthest from all that stand already comes next. So a lower camera only adds signs, and nothing jumps while the globe turns.
- **Small signs give way.** A sign of another family stands at least 0.027 of the window away, and a settlement counts as a sign that is there already, so
  a family shows from afar beside a town and not under its seal. A seal that is pushed over a sign from afar takes its place; close by the sign steps aside.
- **The rim.** Ground that is seen from the side has room for fewer signs, so they thin out toward the rim of the planet.
  A sign that would hang over the edge of the planet is not drawn.
- **Farther out** a sign shrinks with the planet from the height 380 up, and fades from 820 to 1000, by the same rule as the seals (`RM_WorldZoomKernel.cs`).
- **Under the mouse** a sign that stands for others says how many more lie near. A click selects the tile of the sign.
- **Size.** From afar a sign keeps its size on the screen up to the height 380: 0.038 of the height of the window, and at least 27 points. Close by it is as large as its land, 0.62 of the width
  of a tile, and it stands in the place of the landform that the look, or the game itself, had there. So a place is never on the globe twice.
- RimWorld 1.6 has no shader of a mod: there the interface draws the same pictures over the globe, with no light of the land on them.
- The slider "Fewer signs from afar" (`placesThin`, 1) multiplies the gap; at 0 each sign stands at every height.

**What crowded the globe on 2026-12-30.** Two causes, measured on the planet of that day (`ASHKARR_RULES_2_2026-12-30`):

| | tiles with a mark of the 16 kinds | known on day one |
|---|---|---|
| the planet as it was | 2,175 | 520, of them 242 famous (213 oases) and 278 by a road of the day side; 52 stand where the plan has a mark |
| the plan on that planet | 272 | 86 |

The mod shows what the planet carries, and no stamp had put the plan on the planet: the old marks of the world stood there. `stamp.py` takes them off and puts
the plan's own. The second cause was the drawing: each known place had its sign at every height.

Signs in one view, read by `prove_place_signs_live.py` on ArchBig (window 3032x1840, 2026-12-30), on the save as it was and on the copy that `marks_on_rules_2.jsonl` stamped
(the thinned save was read before whole-or-gone, the plan after it):

| camera | the save, every sign | the save, thinned | the plan, every sign | the plan, thinned |
|---|---|---|---|---|
| whole globe, day (620) | 404 | 29 | 59 | 17 |
| whole globe, dark (620) | 136 | 12 | 33 | 8 |
| middle, day (260) | 80 | 44 | 10 | 10 |
| close, day (128) | 6 | 6 | 1 | 1 |

## The two distances

Measured on the 272 marks of the plan (2026-12-30, 2,000 random hops for each row): 86 places are known on day one, 52 by fame and 34 more by a road on the day side.

| hop | finds within 4 tiles | hops that find nothing | finds within 5 tiles | hops that find nothing |
|---|---|---|---|---|
| 8 tiles | | | 1.5 | 19% |
| 12 tiles | 1.4 | 20% | 2.0 | 11% |
| 20 tiles | 2.0 | 10% | 2.7 | 4% |
| 40 tiles | | | 4.8 | 0% |

So the flight distance is 5 tiles: a normal hop finds two or three places. The standing distance is 3 tiles: 27% of the landings find something new by
themselves. Both are sliders.

## When a place is spent

| kind | what it gives | it is stripped when |
|---|---|---|
| Old vault | goods in the store, on the ground and in crates; the stockpile under a hatch | at most 20% of the value is left, and each hatch has been entered |
| Old garrison | goods, arms and armour | at most 20% of the value is left |
| Fuel works | goods, most of it fuel in canisters | at most 20% of the value is left |
| Ruins | goods | at most 20% of the value is left |
| Old harbor | old wrecks and boxes that can be taken apart | at most 25% of them are left |
| Launch site | the working pods | at most 20% of them are left |
| Junk field | old wrecks and boxes that can be taken apart | at most 25% of them are left |
| Rich lode, old quarry | ore in rock | at most half of the ore rock is left. The old machines of a quarry cannot be taken apart, so they do not count. Ore that a deep scanner finds does not count either: the game makes it when the scanner finds it, so it has no first count |
| Uplink | one secret | it is hacked, or gone |
| Sarlacc | the beast | no pit is left |
| Giant bones | the skeletons | at most 20% of them are left |
| Oasis, great cavern, dead sarlacc, old vent, glassed crater | water, shelter, a cave of bone, an old machine that breathes, ground of glass | never |

- The numbers stand in the defs. Value is the game's market value. Goods that the clan brought do not count: of each thing at most as many count as were there at the start.
- A place with two kinds needs both stripped. A place whose own kind is never spent is never spent.
- A gift that the map never had says nothing. So a place that gave nothing that the game can count is never stripped, and stays known. A map that was
  made before this feature is not counted and stays known.
- Wrecks and boxes: no door, and nothing that links to its neighbour (wall, fence, razor wire).
- What maps of 250 by 250 cells gave on 2026-12-30, one map for each row: vault goods worth 1,100 to 8,100; garrison 900 to 1,400; fuel works 2,400 to
  2,900; ruins 300 to 3,750; harbor 11 to 29 wrecks; junk field 418 to 488; quarry 717 to 891 ore rocks; lode 575 to 1,025; launch site 7 pods;
  uplink 1; sarlacc 1 pit; giant bones 8 or 9 skeletons.

## ACCEPTS

- Mod Settings of Baroque Biomes, section "Marked places": `placesShowAll` (off), `placesFlightReach` (5 tiles), `placesStandReach` (3 tiles), `placesSigns` (on),
  `placesThin` (1).
- `jawa/static_call` on `RimMandrake.Biomes.RM_KnownPlaces`: `Info`, `List` (each place: tile, state, reason, kind, name), `Shows`
  (what one tile tells the player), `Refresh` (after a direct write to the planet). On `RM_PlaceStock`: `Stock` (the count of the current map).
  On `RM_PlaceSigns`: `View` (the signs of the last frame: tile, place on the screen, how many each stands for, family, title), `Thin` (the slider for this session).
- A name: `Landmark.name` of the tile. Kinds that had no landmark have one now: `RM_Landmark_Uplink`, `RM_Landmark_JunkField`, `RM_Landmark_RichLode`,
  `RM_Landmark_GiantBones`, and `RM_Landmark_IslandHarbor` for a harbor with no bay. No world generation places them. A place with no landmark shows the name of its kind.

## DOES NOT SURVIVE

- The filter for landmarks on the page that chooses the first landing tile: it can still jump to a hidden place.
- A quest text of the game that names the landmark of its own site.
- Another mod that draws landmarks or mutators of the planet by itself.
- A planet painted again under an old save: a tile that now holds no marked thing still shows the spent sign that it had.

## PROMISES

- **one-reader.** Only `RM_KnownPlaces` decides the state; drawing, text and search ask it.
- **known-by-rule** (also live, against the plan). Famous kinds are known, and so is each place on or beside a road on the day side; on the night side a road tells nothing. When the sun moves, each road counts.
- **near-the-path.** A place within the distance of the arc is found, and one behind the start, past the ship or farther to the side is not.
- **spent-by-its-gift.** The table above, and its three rules.
- **counts-what-it-gives.** What counts as wreck, goods and ore is what the rules under the table say.
- **each-kind-has-a-rule.** Each of the 16 kinds has a family, a text, and either a count or the word never; each called-out tile of the plan has a kind.
- **hidden-from-every-text.** Each method in the list of the swap really reads a hidden thing, or the log says so at start.
- **all-shown.** The switch makes each place known and writes nothing to the save.
- **signs-ship.** Each of the 17 kinds has its own picture, and a spent form if it can be spent; no picture is left that no kind asks for. A sign steps aside for the seal, town or hologram of a settlement
  (`../2026-12-30-world-map-settlements/boundary.md`, promise signs-beside-the-seals).
- **painted-and-not-flat.** Each picture has many colours and a soft shadow to the right; no two are alike; the spent form has lost its colour.
- **a-living-sarlacc-is-not-a-dead-one.** On the sign and on the landmark icon the living one has red tongues that reach past its rim, so its outline is a star; the dead one,
  and a living one that the clan has killed, is a hollow with a pale broken rim, a dark throat and no tongue; the dead one has most of its colour from its land (`ofItsLand`), as the rock of a great cavern has. Sand has run over the rim of the living mouth between its tongues. The user, 2026-12-31: "Dead sarlaac's and live ones look the same on the map. That shouldn't be."
- **lies-in-the-land.** The sign is drawn on the ground, under the marks and the names; close by it is as large as its land and the landform of the look is gone from under
  it. No sign hangs over the edge of the planet; farther out they shrink and fade with it. Signs off: the landform is back at once.
- **few-from-afar.** At each gap no two signs of one family stand nearer than the gap, each sign that waits has one that stands for it within the gap (or a
  settlement or a sign of another family in its place), and no sign that stands goes on the way down.
- **each-has-its-own-close-by.** From the height 170 down each known place has its sign, its name and its click.
- **whole-or-gone** (also live, in few-from-afar). While the camera rests a sign is whole or it is not there; it fades in or out in a fifth of a second.
- **signs-ask-the-rules.** The drawing asks the kernel; the slider multiplies the gap; a sign that cannot be seen takes no click.
- **only-the-plan-stands** (`selftest_stamp.py`). After the stamp each mark of the 16 kinds is one that `build.py` placed on that planet, with its name, and no
  other landmark stands. Each other mutator is true of its tile (`mark_needs.csv`, page `design/specs/2026-12-28-map-table/boundary.md`), and a mark of the plan that is not true stops the
  stamp. No other field of a tile changes.
- **dll-built-from-source.**
- Live: **unknown-tells-nothing**, **flight-finds**, **caravan-finds**, **stripped-is-spent**, **left-full-stays-known**, **survives-a-save**, **show-all**; **parts-on-the-way**, **click-finds-it**.

## COST

The list of places is made once for each world and again when a landmark or a mutator changes: one pass over the tiles. A find costs one redraw of the
planet at the end of the flight. The signs cost one draw for each different picture that stands, at most 28. Which
signs part at which gap is worked out again only when a place is found, stripped or painted, or a settlement comes or goes.

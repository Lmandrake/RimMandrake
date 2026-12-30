# Boundary for the marked places of the world map: known, found and spent

Code: `src/RimMandrake/BiomesShell/Source/RM_KnownPlacesKernel.cs` (the rules, with no game type), `RM_KnownPlaces.cs` (the one reader, the save, the
finding, the letter), `RM_PlaceStock.cs` (what a place gives and what is left of it), `RM_PlaceSigns.cs` (the signs and the text of the tile), all in that folder;
`src/RimMandrake/BiomesShell/prove_marked_places_live.py` (the live proof).
Data: `src/RimMandrake/TerminalBiomes/Defs/MarkedPlaces/` (14 of the 16 kinds, five landmark defs and one letter). The two sarlacc kinds stand with the beast, in
`src/RimStarWars/SWBestiary/Defs/DonorPackPort/RSW_SarlaccMarks.xml`.
Signs: `design/specs/2026-12-30-marked-places/signs.py` draws the ten pictures `World/RM_Marks/*.png` of Terminal Biomes.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_marked_places.py`.
Live proof: `python3 src/RimMandrake/BiomesShell/prove_marked_places_live.py` (the caller holds a game with a picture).
The plan of the kinds and of the 275 marks: `design/specs/2026-12-30-marks-and-landforms/PLAN.md`.

The user by card, 2026-12-30: "Famous ones shown, the rest found by flying over them or landing near them both. You should be able to look out the
windows. Ones along roads should also be "known" as that is where the Jawa often wander (on the dayside of course)." And for a place stripped bare: "Its
sign stays, marked as spent".

## How it works

- **A marked place** is a tile of the surface that carries a landmark or a tile mutator of one of the 16 kinds (`RM_MarkKindDef`).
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
| Oasis, great cavern, dead sarlacc, old vent | water, shelter, a cave of bone, an old machine that breathes | never |

- The numbers stand in the defs. Value is the game's market value. Goods that the clan brought do not count: of each thing at most as many count as were there at the start.
- A place with two kinds needs both stripped. A place whose own kind is never spent is never spent.
- A gift that the map never had says nothing. So a place that gave nothing that the game can count is never stripped, and stays known. A map that was
  made before this feature is not counted and stays known.
- Wrecks and boxes: no door, and nothing that links to its neighbour (wall, fence, razor wire).
- What maps of 250 by 250 cells gave on 2026-12-30, one map for each row: vault goods worth 1,100 to 8,100; garrison 900 to 1,400; fuel works 2,400 to
  2,900; ruins 300 to 3,750; harbor 11 to 29 wrecks; junk field 418 to 488; quarry 717 to 891 ore rocks; lode 575 to 1,025; launch site 7 pods;
  uplink 1; sarlacc 1 pit; giant bones 8 or 9 skeletons.

## ACCEPTS

- Mod Settings of Baroque Biomes, section "Marked places": `placesShowAll` (off), `placesFlightReach` (5 tiles), `placesStandReach` (3 tiles), `placesSigns` (on).
- `jawa/static_call` on `RimMandrake.Biomes.RM_KnownPlaces`: `Info`, `List` (each place: tile, state, reason, kind, name), `Shows`
  (what one tile tells the player), `Refresh` (after a direct write to the planet). On `RM_PlaceStock`: `Stock` (the count of the current map).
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
- **signs-ship.** Ten pictures, five families, known and spent. A sign steps aside for the seal, town or hologram of a settlement
  (`../2026-12-30-world-map-settlements/boundary.md`, promise signs-beside-the-seals).
- **dll-built-from-source.**
- Live: **unknown-tells-nothing**, **flight-finds**, **caravan-finds**, **stripped-is-spent**, **left-full-stays-known**, **survives-a-save**, **show-all**.

## COST

The list of places is made once for each world and again when a landmark or a mutator changes: one pass over the tiles. A find costs one redraw of the
planet at the end of the flight. The signs cost one picture for each known place on the near side of the globe.

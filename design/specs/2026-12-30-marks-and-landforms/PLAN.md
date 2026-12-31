# One plan for every mark on the planet Ash'karr

Design Version: this plan is a Convergent change of the world map of the version in build (it sorts and places what the
planet already carries; it adds no kind of mark). Written 2026-12-30 on the direct line
`RIMMANDRAKE_MARKS_AND_LANDFORMS_OF_THE_PLANET_WHICH_FOLD_INTO`. No planet and no save was changed.

**The user accepted the plan as written** (2026-12-30, 11:40 AM PST: "I accept your marks and landforms plan."): 16
called-out kinds, 275 marks, all six kinds of old vent on the world map, five family signs, and no sign for a coast or
mountain shape. The same day at 11:45 AM PST he answered four more questions by card: when a mark shows, what is left of a
stripped place, lone islands in two seas, and a name for every place. The three sections after "CALLED OUT" hold the answers.

The user gave the task at the world map walk of 2026-12-30 (his words: said.py event `S20261230T181006Z-7427`; the commit
message of this plan carries them whole). He asked which marks are baked into the biome map generators, which stay as
called-out chances for a ship that moves often, where exactly those stand, a rationalization of the landforms, and a look at
their art against the new painted globe.

## The files

| file | what it is |
|---|---|
| `table.csv` | every kind: kind, type, class, idea, rule, biomes, count now, how many of today's fit the plan, count after, why |
| `called_out_tiles.csv` | the 275 marks that the placement rules pick on this planet (272 tiles: three tiles hold a sarlacc and giant bones), with the name, where the name came from, and how the mark comes to show (`famous`, `road`, `found`) |
| `names.csv` | the name of each of the 275, with one line of why; `biome` is the land that the name was written for |
| `names_spare.csv` | 68 names in reserve, by kind and biome, for a mark that a later planet adds |
| `islands.csv` | the 8 lone islands that the repaint adds to the Twilight Sea and the Grey Sea |
| `landform_tiles.csv` | every coast, mountain and river tile with the shape that the rule reads from its neighbours |
| `biomes/` | one hand-over page for each of the 27 biomes (`biomes/README.md` is the list) |
| `ideas.py` | the class of every kind, written by hand: the one place to change a class |
| `build.py`, `maps.py`, `pages.py` | the programs that apply the rules, draw the maps and write the pages |
| `selftest_marks.py` | tests of `build.py`, `ideas.py` and `pages.py` on small planted planets |
| `planet_walk_2026-12-30/` | the dump of the loaded planet from the walk, the input of every count here |
| `counts.json` | the counts that this page quotes |

To make everything again: `python3 design/specs/2026-12-30-marks-and-landforms/build.py --maps <folder>`, then `pages.py`.
`--planet <dump folder>` reads another planet, `--out <folder>` writes the lists elsewhere, and `--island-maps <folder>` draws
the two seas before and after the islands.
The planet is painted once more at the end (the rules of 2026-12-29 change 2,013 tiles and add mountains round the Scald).
The rules are the plan; the tile lists are their result on the planet of today. Run `build.py` on the dump of the painted
planet and the lists follow.

## What the planet carries today [measured, the dump of the walk]

- 21,872 tiles; 20,424 land, 1,448 sea.
- 14,430 tiles carry a tile mutator: 27,601 marks of 155 kinds.
- 2,925 tiles carry a landmark, of 65 kinds.
- A player who lands anywhere has a median of 56 landmarks within 12 tiles. Nothing stands out, because everything is marked.

## Three facts from the game's own code [read in the decompiled 1.7 source and in our source; not run in a game]

1. **A landmark makes no map.** The map generator reads the tile's mutators only. A landmark is a name and a picture on the
   world map; the game gives it its mutators once, when a world is generated. On this planet the landmarks were stamped by
   program, and many came without the mutator. Such a mark promises a place that its map does not hold:

   | landmark | marks | tiles that hold its mutator |
   |---|---|---|
   | Cavern | 582 | 117 |
   | Valley | 351 | 65 |
   | Cliffs | 159 | 70 |
   | Dry river | 120 | 28 |
   | Jagged rocks | 111 | 34 |
   | Chasm | 107 | 36 |
   | Complex structures (ours) | 75 | 0: the def is a picture only |
   | Gravel beach | 30 | 10 |
   | Stagnant rivulet | 18 | 5 |
   | Crevasse | 16 | 0 |
   | Harbor | 11 | 0 |
   | Ice dunes | 10 | 0 |

2. **The game's coast shapes look for a biome that this planet does not have. Mended in Sea Shores on 2026-12-30** (see "Work that follows",
   item 1); this is what a game showed without the mend. Bay, Peninsula, Coastal island, Archipelago,
   Atoll, Gravel beach and Rising waters all ask `World.CoastAngleAt(tile, Ocean)`. Ash'karr has no tile of the biome Ocean:
   its seas are our four sea biomes. The answer is empty, the worker takes the angle 0, and the water lies on one fixed side
   of the map whatever the real coast is, as the game's ocean water and not as the sea's own. Our own `RM_SeaCoast` asks for
   the right sea and lays its water; the vanilla shapes did not. The user's doubt was right: a bay beside any of the
   four seas had its water at the same heading, 261 degrees, with the sea painted at 17, 197 or 108 degrees. The same question steers Valley, Cliffs, Hollow, Chasm and Cavern toward the coast; with no answer they turn at
   random, which harms nothing.
3. **A river delta beside our seas fails.** `TileMutatorWorker_RiverDelta` takes the coast angle of Ocean, then of Lake, and
   reads `.Value` with no test. With neither neighbour the river graph threw, and the map got no river and no shore at all.
   6 tiles carry `RiverDelta`. The same mend cures it.

So the coast angle had to answer for our seas before any coast shape is used. It does now (see "Work that follows").

## The four classes

| class | what the player gets | mutator kinds | their marks today | landmark kinds | their marks today | marks after |
|---|---|---|---|---|---|---|
| FOLD | the biome's own generator makes it on some maps; the world map says nothing before | 86 | 12,528 | 36 | 1,174 | none on the world map |
| CALLED OUT | it stays on the world map, because a player would move the ship for it | 26 | 2,401 | 21 | 1,141 | 275 marks on 272 tiles |
| PHYSICS | a rule sets it from sun, height, water or a river; nobody places it | 27, of which the river confluence is on no tile today | 11,532 | 9 | 579 | by rule, no icon |
| DROP | it leaves the planet | 17 | 1,140 | 3 | 31 | none |

155 mutator kinds and 65 landmark kinds are on the planet; `table.csv` has one row for each, and six more rows for
kinds that are not placed yet: four landmarks of ours, the river confluence and `RM_LoneIsland`.

The first two classes are a ruling that already stands (Truestore, the world; his answer of 2026-08-31): the places that
the world adds to a tile are of two kinds. A marker on the planet map shows the first kind, and the tile keeps what the
marker promises. The second kind is a surprise by biome and region, and the text of the landing tells of it.

## CALLED OUT: sixteen things worth a flight

The test: would a Jawa clan move the ship for it? The clan lives on salvage, water, fuel and cover.

| mark | what the player gains or risks | today (mutator marks) | after |
|---|---|---|---|
| Old vault | a sealed store of old goods; its guns may still work | 61 warehouses, 198 stockpiles | 24 |
| Old garrison | weapons and armour; working turrets | 42 | 16 |
| Fuel works | fuel in bulk, which is flights; guards; fire | 18 | 12 |
| Launch site | working pods; one lies in the Warscar and one in the Rust Cathedral | 2 | 2 |
| Old quarry | ore, old mining machines, a cave; old charges | 26, of which 4 on a mountain | 8 |
| Uplink | it shows a hidden place in orbit | 81, with no mark of its own | 12 |
| Ruins | walls, small finds; whatever moved in | 274, and 75 pictures with nothing behind them | 40 |
| Junk field | much junk to strip, four or more tiles from any town | 186, of which 77 on the Rust Cathedral | 24 |
| Old harbor | a dead port on a true bay; a sheltered beach | 11 marks, all on sea-floor tiles | 6 |
| Oasis | water, food, shade in dry land, far from any river | 212, of which 105 on the Weeping Stones | 30 |
| Great cavern | shade from the fixed sun, cover from the search in orbit | 141, of which 56 on a mountain | 30 |
| Rich lode | far more ore than usual | 614 and 163 | 24 |
| Sarlacc | a living sarlacc | 8 | 8 |
| Dead sarlacc | a cave of bone; the Gaping Doom is one | 8 | 8 |
| Giant bones | bone; a mark to steer by | 7 | 7 |
| Old vent | a ruin whose old machine still breathes, in six ways: cold, heat, smoke that hides the ship; poison, red rain, a grey pall | 360 | 24 |

**The placement rule, for a program** (`build.py`, `place_called`):

1. The hand-placed kinds keep their tiles: launch site, sarlacc, dead sarlacc, giant bones.
2. The other kinds are placed in this order: old quarry, great cavern, oasis, old harbor, rich lode, fuel works, old garrison,
   uplink, old vault, junk field, old vent, ruins. The most demanding ground goes first.
3. A kind may stand only on a tile that passes its gate. `table.csv` gives each gate in words (biome, hills, temperature,
   distance to water, coast shape). No mark stands on a sea tile or on a town.
4. A mark that the program places stands at least 3 tiles from every other called-out mark. The hand-placed marks keep their
   tiles, close together as they are: the dead sarlaccs and the giant bones stand 1 to 2 tiles apart, and three tiles hold a
   sarlacc and giant bones.
5. Within a kind, each next mark takes the candidate tile that is farthest from the marks of that kind already placed. This
   spreads a kind over all the ground that it may stand on.
6. A tile that holds the thing today wins when it is at least 0.7 times as far as the farthest candidate. So 110 of the 275
   marks stay on a tile that already holds the thing. The section on names says when such a tile keeps its name.
7. Ties and the first tile go by a fixed scramble of the tile number. The same planet gives the same list.

**Is a choice near on every leg?** [measured] After the plan, a land tile has a median of 6 called-out marks within 12
tiles, and 99.7% of the land tiles have marks of two or more kinds within 12 tiles. No land tile of the 20,424 has none
within 12 tiles. The first flight reaches 40 tiles (Truestore, the game), so every leg has several choices and none is crowded.

**An old vent stands at a ruin.** The Truestore (geysers and vents) rules that an ancient vent is a machine of a ruin and
stands only where an ancient ruin stands. So each of the 24 vent tiles gets the ruin too, and the heat vents stand in the
cold country where that page allows a ruin's vent (the Rot, the Abyss, the Sump), not on the Sleeping Ice, the Blue Desert
or the Umbra. With the 40 ruins, 64 tiles of the plan hold a ruin.

**How many is a choice of taste.** The user accepted the counts per kind and the total of 275 with the plan.

## When a mark shows on the world map

His answer by card (2026-12-30, 11:45 AM PST): "Famous ones shown, the rest found by flying over them or landing near them
both. You should be able to look out the windows. Ones along roads should also be "known" as that is where the Jawa often
wander (on the dayside of course)." The option that he picked says: sarlaccs, giant bones, oases and launch sites show on day
one; vaults, garrisons and vents appear as you fly near.

1. **Famous: shown from the start.** Launch site, sarlacc, dead sarlacc, giant bones and oasis: 55 marks.
2. **On a road of the day side: shown from the start.** 34 marks more. Delegated reading of "along roads": a road crosses the
   tile of the mark or a tile that touches it. Delegated reading of "dayside": the sun stands above the horizon there.
3. **All others are found: 186 marks.** The crew finds a mark when the ship flies over it, and when the ship lands near it.
   Both ways count, because the crew looks out of the windows. Near is 5 tiles from the way of the ship and 3 tiles from where
   the ship or a caravan stands; both are sliders (the measured choice: `design/specs/2026-12-30-marked-places/boundary.md`).
4. **A stripped place keeps its sign, marked as spent.** The option that he picked says: "Its sign stays, marked as spent":
   the globe becomes the clan's own history, and never sends you back by mistake. The name stays too.

Enforced by: `build.py` (`shown`) writes the word for each mark in `called_out_tiles.csv`, and `selftest_marks.py` holds the
rule and the file. In the game the mod decides from the planet itself and reads no column: `RM_KnownPlaces.StateOf`, held by
`src/RimMandrake/BiomesShell/selftest_marked_places.py`; `prove_marked_places_live.py` compares the two on the planet.

## Every place has a name, from the start

His answer by card (2026-12-30, 11:45 AM PST): "All of them, from the start". Each of the 275 marks has its own name before
the first landing.

- A place keeps its name of today only when a person wrote it for that place: 7 names, all of dead sarlaccs, the Gaping Doom among
  them. The other 268 are written by hand for the plan, as the people who lived, worked or were afraid there would say it.
- No mark holds a name of the game's random name maker, which often names another thing: the giant bones on tile 25 were "Delistia
  Oasis". The record of names that a person wrote is `world/ASHKARR_R3_landmark_renames_2026-11-03.json`.
- No name repeats: not in the 275, the spares and the islands, and not a town or a region. No name holds a Star Wars word,
  because these files ship in the RimMandrake tier.
- **A name goes with its place.** On a new planet `build.py` gives each mark the first of these: the name written for its tile,
  kind and biome; the name of today, if a person wrote it; the nearest unused name of the same kind and biome; a spare for that
  biome; a spare for any biome. When all are used up the build stops, and says which kinds and biomes need a new name.

Enforced by: `build.py` (`name_marks`, `check_names`) and `selftest_marks.py`.

## Eight lone islands

His answer by card (2026-12-30, 11:45 AM PST): "A few, each with a reason to go": about 6 to 10, each holding one marked place.

| tile | sea | land | mark | name | why a crew goes there |
|---|---|---|---|---|---|
| 18547 | Twilight | Leaning Scrub | Oasis | Sweet in the Middle | Sweet water in the middle of a salt sea: the ship fills its tanks and never goes near a shore where others wait. |
| 18539 | Twilight | Long Shade | Old harbor | Midcrossing | A dead port where boats of both shores once stopped: docks and stores to strip, with no road that ever led scavengers to it. |
| 10166 | Twilight | Weeping Stones | Old vault | The Dripping Strongroom | A buried store under stone that weeps: goods for the hold and pools to drink from at one stop. |
| 9440 | Twilight | Abyss | Old garrison | Lamps Out | A fort inside the Dark: the crew hides from the search in orbit while it takes the weapons off the walls. |
| 2868 | Grey | Wastes | Fuel works | White Tanks | An old refinery on a salt flat that the sinking sea has bared: fuel in bulk, far from every road. |
| 11530 | Grey | Leaning Scrub | Uplink | Wind in the Mast | An old mast that no road and no caravan reaches: it shows the crew a hidden place in orbit. |
| 8890 | Grey | Cauldron | Rich lode | Sour Silver | Far more ore than usual on a rock that nobody has dug, for a crew that can stand the acid air. |
| 21870 | Grey | Sleeping Ice | Old vault | Nobody Rowed Back | A buried store at the frozen end of the sea, where nothing rusts: goods as good as the day they were put down. |

The picks are delegated. Each tile is sea today with sea on every side, and at least four steps from every coast. The maps
are in `D:\ClaudeWork\art\marks-and-landforms-2026-12-30\islands\`. The two "after" pictures show the same sea with the islands.

- The islands come on top of the 275: after the repaint `build.py` places 283 marks, and no mark on the mainland moves
  [measured on the repainted planet with the islands applied].
- The repaint applies `islands.csv` **after** its stage "lone tiles". That stage takes out patches of one tile, so it would take the islands
  out again.
- They break no rule of `world/map_table/rules_2026-12-29.json` [measured].
- The mutator of an island is our `RM_LoneIsland`, not the game's `CoastalIsland`: the game's worker also lays mainland along one side
  of the map, and its island held no ship on any of ten test maps [measured].
- **The map of an island** [measured on maps of 250 and 325, each of the eight rows, by `src/RimMandrake/SeaShores/prove_islands_and_harbors_live.py`]:
  the sea's own water lies along all four edges. Ground of 98 by 98 cells is dry, firm and free of rock, wrecks, vents and
  great trees; the ship is 92 by 86. The marked place stands beside that ground, on the side that the number of the tile picks:
  the garrison and the fuel works on cleared ground, the harbor at the shore with its docks out to sea, the pool of the oasis on its own
  ground. The vault hatch, the uplink and the ore lie anywhere on the island outside the ship's ground.
- No land of an island touches the edge of the map, and the game seeks its start and its animals on such land only: 23 of 57 animals
  stood in the deep sea [measured]. Now people who come without the ship start on the ship's ground, and animals stand on the land.
  No new animal walks
  in from the edge later, because no land joins it [read in the code].
- An old harbor finds the brine of the Grey Sea: Sea Shores lends the sea's water the tag `Ocean` while the harbor is laid, and lets the
  game look for the house on dry ground alone, because on 1 of 24 test maps, one with a wide bay, it found no place and built no harbor. The
  harbors of tiles 6634, 9959 and 21824 were read with their biome, their hills and the side of their sea.
- The game's Harbor landmark asks for a bay, so Midcrossing takes `RM_Landmark_IslandHarbor`. The uplink and the rich lode of an
  island take `RM_Landmark_Uplink` and `RM_Landmark_RichLode`.

Enforced by: `selftest_marks.py` (sea today, sea on every side, four steps from a coast, one marked place, one name, one reason).

## PHYSICS: what a rule sets

### The landforms: what each does to the map, the shape it needs, and how many of today's are right

A land tile has five or six neighbours. "Sea" is a tile of one of the four sea biomes. A "mountain" is a tile with hills =
mountains. A run is an unbroken row of neighbours going round the tile.

| landform | what it does to the map (the game's worker) | the shape of the planet that it needs | today | of these, on ground of that shape | after |
|---|---|---|---|---|---|
| Sea coast (`RM_SeaCoast`) | water of the real sea along the side where the sea lies; a beach | the tile touches a sea tile | 374 | 374 | 577: every land tile that touches a sea |
| Bay | the coast, and a round bite of water 0.6 of the map wide cut into the land from the coast side | the head of an inlet: sea on one or two sides, and one of those sea tiles has only one or two sea neighbours | 16 | 0 | 57 |
| Peninsula | a round body of land in water, joined to the land by a neck on one side | sea on four or five sides in one run | 7 | 1 | 54 |
| Lone island (ours; the game's Coastal island also lays mainland on one side) | an island in the middle, water all round | sea on every side | 128 | 0 | 1 |
| Archipelago | several small islands along a coast | sea on two separate sides: a neck of land between two waters | 35 | 2 | 15 |
| Pool shore | (the sea coast, beside a small pool) | the water is a body of fewer than 10 tiles: the brine pools round the Grey Sea | none | none | 48 |
| Atoll | a ring of land round a lagoon | DROP: the ship has no room to land | 5 | none | 0 |
| Mountain | a mountain fills one side of the map | hills = mountains or more | 1,038 | 418 | 1,530 |
| Cliffs | rock on three sides, open on one | the edge of a range: ground that is no mountain on one side only, one or two tiles wide, and 200 m or more below | 263 | 22 | 222 |
| Valley | a steep cut through the mountain from edge to edge | a way through a range: ground that is no mountain on two separate sides, or a river on the tile | 69 | 2 | 149 |
| Hollow | an open place closed in by cliffs | inside a range: every neighbour a mountain, and four or more of them higher | 29 | 1 | 25 |
| Basin | a hollow with a small lake fed from the ground | inside a range and lower than every neighbour | 1 | 0 | 3 |
| Plateau | a low rise with sharp cliffs and a flat top | flat ground 150 m over every neighbour, all of them flat or low hills | 6 | 0 | 1 |
| River | the river that the globe shows | a river link that shows | 184 | 180 | 210 |
| Headwater | a river's spring | one link and nothing above it | 14 | 14 | 15 |
| River confluence | two rivers join | three links or more | 0 | none | 9 |
| River delta | the river splits into branches at the sea | the tile touches a sea and the water goes on to no land tile | 6 | 1 | 4 |

Today's coast and mountain forms are nearly all on ground that does not have their shape: 3 of 186 coast shapes fit, and 25
of 368 mountain shapes. 48 coastal islands, 20 icebergs and 21 gravel beaches lie on sea-floor tiles, where a crew stands
under the sea and no coast exists. Of the 69 valleys, 27 lie on a mountain at all; the def needs one.

Does the player need to see a landform? No icon. The painted globe already shows the coast and the relief, and the tile's
own text names the shape.

Chasm, serpentine canyons, jagged rocks, rock ridge, stone forest, crater and the terraforming scar follow from no
neighbour: they are FOLD (broken rock).

### The other rules

| what | the rule | today | does the player need to see it |
|---|---|---|---|
| Solar power | the sun's height over the tile; nothing else (ruling: one Direct Sun) | 4,362 "more" all under a high sun, but 1,116 of the 5,478 tiles under a high sun lack it; 3,900 "less" on a dark side of 10,828 tiles | no mark; the lit and the dark half of the globe say it |
| Fish | a sea tile one or two tiles from land has more, five or more tiles from land fewer; a river tile of the four green biomes has more | 605 and 93 | the tile's text |
| Pollution | his ruling of 2026-12-29; the Map Table holds that rule | 43 marks | the game's own tint |
| Wind, fog, rain, storms | the biome's weather and the planet's wind and rain rules | 352 marks | the globe's moving weather |
| Fouled river | a river tile in or below the Rust Cathedral or the Warscar, to the river's end | 7 | later, the river's colour |

## FOLD: what goes into the biome generators

Seventeen ideas fold. Each biome page says which of them, how often, and what it looks like there.

| idea | homes | kinds | marks today |
|---|---|---|---|
| Sand country (dunes, pebble dunes, quicksand, red sand) | Stillsand, Long Shade, Wastes | 7 | 1,567 |
| Where water was (dry lake, dry river, salt plain, dust bowl) | Wastes, Long Shade, Stillsand, Leaning Scrub, Cracked Lands | 9 | 819 |
| Ground with no ore | Stillsand, Long Shade, Wastes, Leaning Scrub | 2 | 3,067 |
| Plants of ours that a mark adds | Stillsand, Leaning Scrub, Wastes | 2 | 1,379 |
| Richer and poorer maps | every biome | 9 | 1,188 |
| The Rot's ground (mould, spores, mycelium, sinkhole pools) | the Rot | 5 | 629 |
| Wet ground (marsh, mud, pools, lakes, flood plain, slow river) | Greentide, Webwork, Fever Wood, Miasma, Rot, Contagion | 10 | 591 |
| Swarm country (locusts, nests, the great hive, sickness, stench) | Fever Wood, Miasma, Greentide | 7 | 191 |
| Caves and cave pools | every land biome | 3 | 1,768 |
| Broken rock (chasm, canyons, ridges, scar, crater) | every land biome | 8 | 527 |
| Fire ground (lava, magma vents, hot springs, steam) | Forge, Scald, Weeping Stones, Greentide, Webwork | 12 | 120 |
| The machine city's own (derelict clusters, ship chunks, sour lakes) | Rust Cathedral, Warscar, Scald | 7 | 437 |
| Toxic gas geysers | Rust Cathedral, Warscar, Cauldron | 1 | 91 |
| Tar lakes | the Sump | 1 | 10 |
| Radiation | Wastes, Umbra | 1 | 104 |
| Gravel beach | the shores of the Leaning Scrub, the Rot, the Wastes | 1 | 31 |
| Flesh pits | the dark biomes, in the mod of old dangers | 1 | 9 |

**How often** is today's share of the biome's tiles, so that the planet keeps the variety it has and loses only the
foreknowledge. Where the thing is the place itself the page says "every map" (dunes on the Stillsand, tar on the Sump, the
Rot's ground, canyons on the Cracked Lands, wreckage on the Rust Cathedral).

**Fire and gas follow the rule that stands.** The Truestore page `design/truestore/geysers_and_vents.md` has one row for
each biome. Steam and hot springs fold only where heat below meets water; magma and open lava only on the Forge; toxic gas at
dead machines and in the Cauldron. The Contagion (7 hot springs today) and the Pyrelands get none.

**The landing text tells of it.** By the ruling of 2026-08-31 the surprise is told when the ship lands. The hidden roll
therefore gives the generator's result to the landing text.

**The dunes lose their ban.** The game's `Dunes` also strips junk, ruins, shrines and old structures from a tile (world
definition 13.1), on 1,393 tiles of the Stillsand: a third of a scavenger's largest biome. Folded, the Stillsand's generator
makes dune ground and keeps its salvage.

**Nature pass and ecosystem reports found**, by path: the Cauldron (`~/hansolo/concepts/Cauldron/NATURE_PASS_RESULT.md`),
the Greentide, the Rot and the Contagion (`~/hansolo/concepts/<Greentide|TheRot|Contagion>/ECOSYSTEM_PASS.md`, of
2026-12-25), and the four sea floors (`~/hansolo/concepts/NaturePass/SEAS_2026-12-29.md`, a repair, no pass). The other 19
biomes have none yet; `~/hansolo/concepts/NaturePass/BIOMES.md` gives each its class and its place in the order.

The pages went into the builders' inboxes on 2026-12-30, each with the biome's report where one exists. The Auroral Umbra
has no builder run and no concept folder, so its page went to the inbox of the WholeGame run.

## DROP

| what | marks | why |
|---|---|---|
| Plants of another world (wild cotton and cocoa, oak groves, archean trees, four Earth cacti, red desert cacti) | 516 | each biome's plants are its own roster, made by the nature pass |
| Mixed biome | 326 | it mixes the next biome's life into the map; each biome's life is ordered by its own pass |
| Sunny | 145 | the sun stands still; clear weather is the biome's |
| Rising waters | 90 | a flood by the clock; this world has no moon and no clock, and the Miasma's surge is that biome's own (Truestore) |
| Ice and snow on a sea (iceberg, ice dunes, deep snow; the Crevasse landmark) | 48 and 26 landmarks | a sea is its floor; nobody stands on its surface |
| Deadlife geysers | 10 | his card of 2026-10-22: "Drop them"; no vent raises the dead (Truestore) |
| Atoll | 5 | no room for the ship |

## What the world map must show

**Today** [seen on the stills of 2026-12-29 and 2026-12-30: `D:\ClaudeWork\art\world-map-look-2026-12-29\live\Orbit_fever.png`,
`D:\ClaudeWork\rimmandrake\scratch\morning\now.jpg`; not walked in a game by this run]. The Orbit look draws a landmark as a
painted piece of ground one tile wide, tinted to the ground under it. `WorldLooks/landforms.xml` of the Biomes mod has a piece
for each of the 65 landmark kinds on the planet [measured, the deployed file]. A kind with no piece would keep the game's own
icon at 60% size and 55% opacity; no kind on the planet is in that case today. Close up, the pieces read as faint grey rings, dots and squiggles that cannot be told apart. From orbit none is seen at all.

**Verdict.** The marks do not fight the painted globe. They are lost in it. That was right for 2,925 marks, which were
texture: his card of 2026-10-20 reads "Landmark icons cause the world-map speckle → Fade and shrink icons". It is wrong for
275 marks that a player must find. A clear sign goes against that card; the user accepted the signs below with the plan, so
each called-out mark gets one.

**What is needed** (no art was made in this run):

- The painted piece stays, as the ground of the place.
- Each called-out mark gets a small clear sign over it, of one of five families: old works to strip, oasis, land (cavern,
  ore, bones), sarlacc, old vent. The sign is smaller and quieter than a town's badge and has one flat colour for each
  family, so that 275 of them read as a second, thin layer and never as confetti.
- Uplink, junk field, rich lode and giant bones had no landmark. Each has one now (`RM_Landmark_*` in
  `src/RimMandrake/TerminalBiomes/Defs/MarkedPlaces/`), with a painted piece borrowed from a kind like it.
- The vents share one sign; the tile's text says what the vent breathes.
- The landforms and the physics get no sign.

## Work that follows

1. **The coast angle answers for our seas: DONE.** `RM_Patch_CoastAngleAt` and the three water patches beside it
   (`src/RimMandrake/SeaShores/Source/RM_SeaShoresHarmony.cs`): when a tile has no Ocean neighbour and touches a sea of ours,
   `World.CoastAngleAt` answers the side of that sea, and the water laid is that sea's own. It mends bay, peninsula, island
   and delta at once. Read in a game by `src/RimMandrake/SeaShores/prove_coast_shapes_live.py` (`--off` shows the game without the patch).
2. **The hidden roll: DONE.** `src/RimMandrake/EnvironmentalHazards/Source/RM_FoldedFinds.cs` rolls the finds that a biome's def states
   when a map is made, from the world seed, the tile number and the find's name; the world map shows nothing before the landing and
   the landing's letter tells of them. `HOW_TO_FOLD.md` in this folder tells a builder how to state them. The first biome is the
   Stillsand (old water; more or less life). Its broken rock and caves cannot fold: its own generator clears every rock but the one
   island. Read in a game by `src/RimMandrake/EnvironmentalHazards/prove_folded_finds_live.py`.
3. **The stamp.** DONE for the called-out marks: `src/RimMandrake/Utils/maptable/stamp.py` runs `build.py` on the painted planet and writes the marks as a list
   for `maptable replay`. It takes off every landmark that the plan does not place and every mutator that is not true of its tile, and lays the radiation on
   the Wastes. The list for the planet of the campaign is `world/map_table/marks_on_real_planet.jsonl`. With `--islands` it puts the lone islands of `islands.csv` on
   the planet first (`marks_with_islands.jsonl`); they wait for the user's look. The landforms of `landform_tiles.csv` wait for the last paint: 749 of the 1,470 mountain
   tiles carry no mark of a mountain shape [measured 2026-12-31], so their maps have the plain mountain of the game.
4. **A check that stays: DONE.** `every-mark-is-true-of-its-tile` in `src/RimMandrake/Utils/maptable/promises.py`: a landmark stands only with its own mutator, and each
   mark only on ground that has the biome, the heat, the hills and the water that it needs. The table of needs is `mark_needs.csv` beside it.
5. **The signs, the finding and the spent form: DONE.** What the mod does, and when each kind is spent:
   `design/specs/2026-12-30-marked-places/boundary.md`. The stamp (item 3) puts a landmark on each mark that has a def for it, because the
   name stands on the landmark; a mark with no landmark shows the name of its kind.
6. **The lone island's map: DONE.** Water on every side, room for the ship beside the marked place, and a harbor that finds the brine of
   the Grey Sea: `src/RimMandrake/TileFeatures/Source/RM_LoneIsland.cs` and `RM_Patch_HarborFindsTheSea` in Sea Shores.
7. **Two rich lodes on Stillsand: DONE.** Stillsand's generator clears every rock but its one island, and the ore went with it. Now that island carries the ore
   (`RM_RockIsland.LayLode`): 723 ore rocks on tile 11556 and 767 on tile 12870 [one map each, 2026-12-31].

## What this plan does not cover

His words of the same message name two more things, and the brief of this run did not hold them:

- "zooming ALL the way in drops you into the Sea Floor layer where there's absolutely nothing to see, sadly. Needs attention."
- The asteroids "should orbit around the terminator so that each of them has a day and night side that's fixed". The dump
  has five asteroids on the orbit layer (tiles 110, 716, 971, 1429 and 1997 of that layer). The uplink is their door: the
  12 uplinks of the plan should each point at one known place in orbit.

## What is not measured

- No map was made in a game for the plan itself. Code facts 2 and 3 were read in a game on 2026-12-30; code fact 1 is read, not run.
- The stills of the world map are of the days before; the judgment of the signs is from two stills.
- `UndergroundCave` (40 tiles) is a Core def with no text; what it does on a surface tile is not known.
- `AnimalHabitat` lies on 172 of the 472 tiles of the Grey Sea. Whether the Brine Elders (one on each Grey Sea tile, Truestore)
  need that mark is not checked; the plan folds the mark and the sea's generator keeps the Elder.
- `VEE_FloodPlains` lies on 87 tiles with no river, and `VEE_StagnantRivulet` on 53: what their workers do there is not
  known. The fold puts them only on river maps.

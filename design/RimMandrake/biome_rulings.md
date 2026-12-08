# Biome, roster and naming-tier rulings
- Every line in this file states a present fact or a present act.
- When a line turns false, delete the line at once. Never annotate a false line.

## A biome's mechanics work by their conditions

- Before you design, build or audit a biome's mechanic, read `GUIDING_PRINCIPLES.md` entry 1.
- By default, make a mechanic work by the physical conditions where it acts (sun angle, heat, water, fire, ground, roof, food), not by the biome it is in. This rule is a default, not a prohibition. Apply this default on vanilla and third-party biomes too.
- A mechanic can be a heavy load even where it is not active. A mechanic whose code costs performance on a map where the mechanic is inactive may stay unloaded outside the biome whose design it serves. Write each such exception in the mod's design, with its reason.
- A biome holds its data: plants, animals, terrain, weather odds and map generation.
- A biome relates to a mechanic in three ways: it depends on the mechanic, it showcases the mechanic, or it holds the mechanic's materials or sources.
- Test a mechanic in game, on the biome whose design it serves.
- When an existing mod reaches its next version, convert what `design/specs/2026-11-21-guiding-principles/conversion_list.md` lists for that mod.

## A BIOME WITH ZERO TILES IS NOT A DEFECT

- **The planet is painted once, at the end, after the content of every biome is in its mod.** That paint pass redoes the whole biome-to-tile assignment. Do not work on worldmap painting before then.
- The biome mods ship as one player-facing `RimMandrake.Biomes` mod, with a toggle for each biome.
- **A BiomeDef of ours on 0 tiles is the expected state.** That state is not a finding. It is not a reason to do, defer or escalate anything.
- **If you are about to report that one of our biomes is on zero tiles, stop.** You do not need to keep rediscovering this.
- **Never point our own content at a donor def to make the content appear on today's map.** Keep our content on our own BiomeDef.
- **Do not cite a tile count as evidence that something is or is not built.** A tile count of our BiomeDefs means nothing until the paint pass.
- When the content of a biome is in its mod, add the BiomeDefs of that biome to the paint list. The paint list is `infrastructure/state/items/BIOME_PAINT_ONCE_AT_THE_END_1.md`. The repaint then has a source of truth.

## And the instrument that keeps producing it: the tiles CSV is a RECORD, not the planet

- `world/ASHKARR_WORLDMAP_tiles.csv` is **exported from the savegame**. It is a **RECORD** of the planet on its export date. The CSV never shows what the planet is now. Its freeze stamp is `ASHKARR_WORLDMAP_tiles.csv.frozen.json`. Its export date is the date `git log -1 -- world/ASHKARR_WORLDMAP_tiles.csv` prints.
- To change the world, change the world and re-export `world/ASHKARR_WORLDMAP_tiles.csv`. Never edit the CSV and import it back.
- When you run a live-vs-CSV validate, state which direction it is evidence for.
- The CSV does not show a liveᴸ edit to the world made after its export date. When the CSV and a live read disagree, the live read decides.
- Never call a tile count from the CSV MEASURED about the live world. Only the live system can measure "right now" (`~/.claude/skills/measuring-large-artifacts`).

## The painted worldmap answers "which biomes exist"

- **The painted worldmap is the 2026-10-20 dev world.** Answer "which biomes exist" from it.
- The painted worldmap's tiles file is `world/paint_inputs_2026-10-20/ASHKARR_WORLDMAP_tiles.csv`. Its render report is `D:\ClaudeWork\remake\2026-10-20\view\biome\ASHKARR_DEV_LANDED_2026-10-20.report.json`.
- The painted worldmap holds **27 biomes**: 26 `RM_` defs and `RUT_Umbra`.
- `RUT_Umbra` is the **Auroral Umbra**, the biome with perpetual aurora. Count it as a biome. Its sheet is `the_propane_lakes.md` §0.
- Every other `RUT_` def is a frozen twin. Its `RM_` successor is the biome. The twin is not counted.
- **A sea IS its floor:** in a table of biomes, give each sea one row. Put the sea floor's minerals in that row. The `RM_SeabedFloor_*` defs are internal plumbing, not biomes.
- **RM_Cauldron's design is `design/concepts/Cauldron/design.md`.** The Cauldron is the toxic pools in the terminator band. Its key in `_freeze_matrix.csv` is `poison_forest`.
- Never ask the user about a biome's existence, home or sheet before you read the painted tiles file, its render report, `the_propane_lakes.md` and `design/concepts/Cauldron/design.md`.

## Design process and biome/roster rulings

- **Ask GPT for five different ideas when you design or enhance a biome.** The Designerᴸ asks for ideas for skillful enhancement through `src/RimMandrake/Utils/gpt_consult.py`. Give GPT the mechanics of the other biomes. Insist that the five ideas differ from each other and from the content of every other biome. Have GPT do deep research on other games like RimWorld and on the content of other mods. Cite the consult output in the biome's design in `design/concepts/<Mod>/`.
- **Before you design, file or build a mechanism or content, search `src/` and every biome's flora and fauna rosters for it.** This project often has the thing built already.
- **Name the exact greatbole defName every time: the species is three defs.** `RM_Greatbole` is the mature fellable giant. `RM_GreatboleHeartwood` is the mineable `RockBase` blob that a player sees and digs. `RM_GreatboleCore` is a 1×1 bookkeeping marker that draws nothing (`drawerType` None). `RUT_GreatboleHeartwood` and `RUT_GreatboleCore` are aliases of the `RM_` defs, in `src/RimMandrake/Greentide/Defs/Misc/RM_GreentideTierMove_Aliases.xml`.
- **An animal belongs to ONE biome unless there is an IN-GAME reason.** When the user names several biomes for a creature, treat them as the candidate set and pick one home from it. Only two in-game reasons let a creature live in more than one biome. The first is a flier that migrates, including from a wetter region into a hot one to lay eggs. The second is a life stage that moves. A shared habitat is not an in-game reason: "they're both arid / both nightside / both sea" does not count.
- **Fill a hole in a roster with a NEW creature. Never re-use a neighbour's creature.** There is surplus cast.
- Before you state how many species are in the rosters of more than one biome, read the twin trap in `infrastructure/state/facts/instrument_traps.md`. One instrument cannot read a patched-in roster.
- **No pass edits a roster to enforce the one-biome rule for animals.** Evictions are stopped, and this is not a rule system. Handle the biomes one by one, not by sweeping change.
- When a biome comes up for its sitting, put its multi-homed species as rows on that biome's own review sheet. That review judges those rows at that biome's stage of completion.
- In each roster that holds a deliberately multi-homed species, say why the species is there. Say not to "fix" it. Never cut that multi-homing.
- When consecutive questions to the user each add a clause to a procedure and do not resolve a concrete case, stop. Put the case on the review sheet of the biome it concerns.
- **Do not re-derive the tie-break algorithm for which biome a creature lives in from the rulings recorded in `infrastructure/state/items/closed/BIOME_SPECIFIC_FAUNA_LAW_1.md`.** Treat those rulings as input to per-biome sittings, not as a work queue.
- A rule derived in-session never overturns a placement that a human already approved.
- **In every sea, each sea species owes a living floor resident in `<wildAnimals>`.** A catch item with no living counterpart that swims the floor map is incomplete work, not a finished species. **Only fish-sized creatures owe a catch**: each one also owes a catchable entry in `<fishTypes>`. Giants and predators (`RM_GrippingTerror`, `RSW_SandoAquaMonster`) stay floor-only.
- **Only the gravship carries the player onto the sea floor and off it.** The ship is the only way down and the only way back. No single pawn dives to the sea floor or returns from it. The ship FLIES there: the sea floor is its own planet layer, `RM_SeabedLayer`. `RM_SeaDiveHatch` is not the mechanism, so do not build on it. The def still exists and is due for removal.
- All four seas carry `fishTypes` and a real floor roster. Count sea rosters on the `RM_` defs, which ship. Do not count them on the `RUT_` twins.
- **Parse `<wildAnimals>` as an XML ELEMENT. Never count `<li>`.** The custom loader of `BiomeAnimalRecord` reads the node name as the animal and the node text as the commonality, as in `<RSW_Faa>0.5</RSW_Faa>`, with no `<li>`. A `<li>` count returns 0 for a populated roster.
- When you ask whether wildAnimals spawn on a biome, know that the engine does not read `impassable` for animal spawns: `impassable` is a red herring. The first gate is `animalDensity > 0`. `DesiredAnimalDensity` multiplies `map.TileInfo.AnimalDensity`, so at 0, the animal ecosystem counts as full at once. The second gate applies only to spawns during play: a walkable cell that `CanReachMapEdge`.
- **Every BiomeDef with a roster must set `animalDensity`.** An unset value defaults to `0f`. The `RM_SeabedFloor_*` biomes are the one exception, and their 0 is by design. `RM_SeabedFloorLife` copies each sea's cast onto its floor at startup.
- **A review sheet's `cut` applies to THAT SHEET'S BIOME only, never to the planet, even when its note is empty.** A species that one sheet cut and that lives in another biome is correct, not a leak. Do not "fix" it. Do not read one sheet's verdict as a planet-wide sweep.

## "Star Wars style" naming is NOT Star Wars IP

- The tier line is IP, not flavour. Place a name in a naming tier by its IP, not by how it sounds. An invented exotic name lives in the franchise-free `RM_` tier and is cast inline.
- Treat only a genuine canon name as IP. Route a canon name through the Utinni layerᴸ. For how canon routes, read §7 Q11 of `design/RimMandrake/biome_mod_architecture.md`.
The rules that follow:
- **Make every `RM_` roster rich enough to stand alone.** A `RM_` biome does NOT get a thin dependency-free "fallback" roster. The free mod looks *the same* as the campaign one, with canon content added on top. Canon content never substitutes for an impoverished base.
- **When a tier or provenance question starts to make sub-questions, first ask whether we need the CATEGORY at all.** Only then adjudicate inside the category.
- **A donor mod's defName never counts as canon evidence, even when it is the only evidence.**
- Absence from `canon_references/` proves nothing, because that set is curated by design.
- Verify a canon name on Wookieepedia with the search API (`action=query&list=search&srsearch=`). Never verify with a guessed exact title: a title miss returns `MISSING` and proves nothing.
- **`<wildPlants>` uses the shorthand `<DefName>commonality</DefName>` form**, not `<li><plant>` children. Parse and measure it in that form. A parser written for the `<li>` form reads every row as empty and reports a roster of `None`.

## No random anima trees, on any biome

- Block Royalty's random anima-tree generation on every biome.
- In Utinni, the anima tree is a rare, unique entity. Place it only intentionally. That placement has no design yet.

## No biome-specific sun or heat

- A biome sheet or BiomeDef never declares a heat kind, a sun-heat number or a shade rule.
- A tile's position sets the sun at that tile. A biome's temperature sets its hot air.
- **Hot water is physics, not a Scald exception**. Apply its harm on any map where such water is.
- Steam from hot water keeps its exposure clock. Contact with the hot water harms faster than that clock.
- At the Scald's next version, rewrite the Scald's clock to read the water's heat and the steam on the tile.
- For the full text of these rules, read `standing_rulings.md` §Direct Sun.

## Natives drink their own environmental water

- In every biome of Baroque Biomesᴸ, a native creature in or beside its own biome's water accrues no thirst or dehydration from that water. This includes the Scald's boil.
- For the player, the Scald's water is never potable. Row 1 of `design/Jawa/worldbuilding/biomes/kits/scald_kit_spec.md` states this ban.
- `src/RimMandrake/FlowWorks/selftest_natives_drink_own_water.py` checks every biome for the rule that natives drink their own water. Do not start a second audit.

## Hydrocarbon life is inedible to us

- The life of the Chill, and of any other hydrocarbon biome, is not food for colonists or for day-side animals, because its biochemistry is different. No catch, flesh, jelly, bead or corpse of that life is eaten, cooked or digested.
- Hydrocarbon life eats only hydrocarbon life.
- Every race of that life must carry the `RM_HydrocarbonLife` extension. It must butcher to an inedible product.
- Items of that life carry no `<ingestible>`, no food parent and no food category.
- A corpse of that life must fail the `CanEverEat` gate.
- The use of that life to the player is fuel, materials and trade goods, never a meal.
- Water ice and melt water are water, not hydrocarbon life.
- To check that hydrocarbon life stays inedible, run the chain `chill_hydrocarbon_inedible` in `src/RimMandrake/TerminalBiomes/validation.py`.
- Design: `design/concepts/TerminalBiomes/TheChill_design.md` §What forces the crew out.

## Each biome makes its own map

- Give each biome its own map-maker, with fully hand-built map logic. Do not use a shared landform kit with per-biome weights.
- The design of a biome's map shape is part of that biome's own design, in `design/concepts/<Mod>/`. The Designer writes it at the biome mod's next Design Versionᴸ.
- Ship the map-maker in that biome mod, behind its own Mod Settings.
- Use the BiomeDef's `extraGenSteps` and `preventGenSteps` as the engine hook. For engine facts, the existing per-biome GenSteps and the shape intent of each biome, read `design/RimMandrake/biome_map_makers_design_2026-10-10.md`.
- When a biome's design asks for a landform (a canyon, a crater, a plateau), build it as our own `TileMutatorDef` with our own worker. Paint it on a tile by hand in the one final paint of the planet (`infrastructure/state/items/BIOME_PAINT_ONCE_AT_THE_END_1.md`). Use the sea-shore mutator (`src/RimMandrake/SeaShores/`) as the model.
- Keep Geological Landforms out of the shipped list.

## Each biome names its stones

- Each biome's design names the natural stones of its maps. The BiomeDef lists them in `forceRockTypes`, or in `extraRockTypes` for a rock that sets `building.biomeSpecific`. The mechanism is in `design/RimMandrake/world_remake_2026-10-19/12_rocks_design.md` §0.
- Every new rock def of ours sets `building.biomeSpecific`, or a biome lists it in `forceRockTypes`. Otherwise the rock goes into the random draw of every tile on the planet.
- The stone list is computed when a map is made. The stone list is mod content, not world paint.
- New stones come for the volcanic biomes, basalt first, when a volcanic biome takes its stones at its next Design Version. The Forge has a basalt terrain, `RM_BasaltShingle`, which is not a rock. The first volcanic biome that takes its stones builds the basalt rock, its chunk and its blocks. Install their art through `art install` (CLAUDE.md §Art).
- Take the stuffProps numbers of a new stone's blocks from `design/RimMandrake/world_remake_2026-10-19/stone_buildstats_table.json`. When you build the block, set the stone's `defName` in that table. Then run `python3 src/RimMandrake/Utils/stone_buildstats.py check`.
- A biome takes its stones at its next Design Version. The bars of its current version do not move.

## Five biome answers by card

- Each biome design records these answers in its `Answered on 2026-11-19` section.

### 1. Cover from orbit: one step each, and steps add up
- After each landing, the Empire searches for the ship from orbit, up a ladder: probe droid, scouts, strike team.
- The game has five levels of how hidden a crew is.

- One step of cover is one level of the crew's visibility. One step more makes each wait of the Empire's search from orbit about 1.4 times longer.
- Ordinary full dark is one step. Measure how dark a tile is from the sun's angle at that tile.
- Canopy, steam, fog and rock walls are one step each. Steps on the same tile add up.
- The Abyss's Dark and the sea floor are the top level. No sum of ordinary steps goes past the top level.
- Nothing pauses the search for good. No biome is a free hideout.
- Cover is what is on the tile at that moment.
- A blast, a Burn, an Unveiling or a lit ship takes away the dark or the cover while it lasts.

### 2. A biome's first version: one signature that a stop is sure to see
- Each biome mod has a first version (0.1.0) and a next one (0.2.0).
- Land and life are terrain, plants, animals and weather. The signature is exactly one mechanic.
- See every design through the Jawa ship on the run. This is the overriding priority.

- A biome's 0.1.0 holds land, life, the ship's three shared systems (cover, hull wear, fuel) and one signature.
- A normal stop must see the signature. Each design names its signature and says why a stop is sure to see it.
- Everything else goes to 0.2.0, with its text kept. This includes the user's own picks.

### 3. Rich fuel: three of the strongest, and the Chill stays replete

- The richer fuel sources are the Abyss (tholin), the Fever Wood (seep-oil) and the Sump (tar at the found refinery). Each one is its biome's fuel in 0.1.0.
- The Chill's frozen beach is replete.
- Every other biome has the slow route (biomass rendered to chemfuel) and buying.
- The slow route (plants and carcasses) is very slow and is for emergencies.
- Buying fuel is the intended motivation to trade constantly. Trade stays the main fuel route.
- The Blue Desert, the Cauldron, the Greentide, the Lantern Deeps, the Wastes and the Webwork each need a reason to visit. The table is `design/RimMandrake/biome_reason_to_visit_2026-11-19.md`.

### 4. Ship ideas turned down before the ship lens stay turned down
- A ship idea is an idea where a biome acts on the landed ship.

- Every ship idea that the user refused or passed over before 2026-11-18 stays out of every version. There is no review sheet and no second look.
- Only the user brings one back, by its name.
- The list of the ideas that stay down is `design/RimMandrake/biome_declined_ship_ideas_recount_2026-11-19.md`.

### 5. Overheating: a crew member walks to shade alone
- The sun heats people by its angle. Shade comes from roofs, parasols and trees.

- Before heatstroke turns serious, a crew member walks to the nearest reachable shade where they can recover. The crew member recovers there and goes back to work.
- A person under the player's direct control (drafted) is left alone.
- Build the rule once for every day-side biome, with the one sun (`standing_rulings.md` §Direct Sun).
- The rule is not built. Test it in game in our own day-side biomes only (no foreign-map check, `GUIDING_PRINCIPLES.md` entry 1).
- The rule stands until the user opens the fuller overheating discussion.

## Seven signature picks by card

- Each design carries its answer in its answered section. The answer quotes the option's description word for word.
- The design folder of each biome, `design/concepts/<Biome>/`, defines each design name below.
The user's picks:
- **Gelatinous Slime: the contact film.** The gene journey and resistance by gene are in 0.2.0.
- §Six biome answers gives the Slime two draws.
- **The Sump: the tar's burden.** The dig is in 0.2.0.
- **The Warscar: the mark.** The Settling and the shells that its film finds are in 0.2.0.
- **The Weeping Stones: the truce at the water.** These are in 0.2.0: the pen, the netting of live stock, the ones that are not fish, and the vhorrin.
- **The four seas: each its own signature.** Every sea gets an underocean river.
- The river in the other three seas is in 0.2.0. §Six biome answers gives the river's timing and the Twilight's signature.
- The falling shards of the ocean's colorful cover are a suggestion for the Twilight, not a ruling.
- The Grey Sea's signature is *the sea keeps what it is given*. The Chill's is *the garden answers warmth*.
- The Scald's signature is **the herd**. The vent cycle stays as plain land behaviour.
- **The Contagion: a raised particulate screen keeps the Bloom off crew inside its bubble.**
- The built dose reads only what is overhead. The dose must also check whether the pawn is inside a raised screen's bubble (`design/concepts/Contagion/design.md`).
- While the Contagion mod is on Holdᴸ, file no build ticketᴸ.

## Six biome answers by card

- Each design carries its answer in its `Answered on 2026-11-22` section.
- **The Twilight Sea's signature: the light-wells, with glowing colourful shafts of light under the panes.**
- In the Twilight Sea, the bare spots (the wells) are bright. The floor between the wells can be pitch dark. The shafts hang under the panes and do not quite reach the floor.
- The shafts are an artistic portrayal. The shafts light nothing on the floor and change no darkness.
- The shafts need art. How to draw the shafts is undecided.
- The falling panes are the Twilight's hull wear, not its signature.
- The Twilight's wells move in 0.1.0. A well closes and another opens elsewhere.
- **Rivers:** the Twilight keeps its built river in 0.1.0. The Grey Sea, the Chill and the Scald get the river at 0.2.0.
- **The Long Shade's 0.1.0 draw** is black chitin and the long-shade mast.
- **The Rot's 0.1.0 draw** is native food that warms its own store. That draw is also the Rot's signature.
- **The Rot's cover from orbit** counts three steps: canopy, fog and dark. The glow of the forest floor does not cancel the dark.
- **The Gelatinous Slime's 0.1.0 draw is both** raw slime as the antitoxin and the slime pit.

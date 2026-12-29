# Biome, roster and naming-tier rulings
- Delete any line that turns false (`infrastructure/agents/CHARTER.md` §Correctness outranks seat ownership).

## A biome's mechanics work by their conditions

- Before you design, build or audit a biome's mechanic, read `GUIDING_PRINCIPLES.md` entry 1 (`design/specs/2026-11-21-guiding-principles/conversion_list.md` for next-version conversions).

## A BIOME WITH ZERO TILES IS NOT A DEFECT

- **The planet is painted once, at the end, after the content of every biome is in its mod.** That paint pass redoes the whole biome-to-tile assignment. Do not work on worldmap painting before then.
- The biome mods ship as one player-facing `RimMandrake.Biomes` mod, with a toggle for each biome.
- **A BiomeDef of ours on 0 tiles is the expected state.** That state is not a finding and is not a reason to do, defer or escalate anything. Stop if you are about to report it.
- **Never point our own content at a donor def to make the content appear on today's map.** Keep our content on our own BiomeDef.
- **Do not cite a tile count as evidence that something is or is not built.** A tile count of our BiomeDefs means nothing until the paint pass.
- When a biome's content is in its mod, add its BiomeDefs to the paint list (`infrastructure/state/items/BIOME_PAINT_ONCE_AT_THE_END_1.md`).
- **Root line:** `CLAUDE.md` §A biome with zero tiles is not a defect.

## And the instrument that keeps producing it: the tiles CSV is a RECORD, not the planet

- `world/ASHKARR_WORLDMAP_tiles.csv` is **exported from the savegame** and records the planet on its export date (`git log -1 -- world/ASHKARR_WORLDMAP_tiles.csv`), never what the planet is now. Its freeze stamp is `ASHKARR_WORLDMAP_tiles.csv.frozen.json`.
- To change the world, change the world and re-export `world/ASHKARR_WORLDMAP_tiles.csv`. Never edit the CSV and import it back.
- When running a live-vs-CSV validate, state which direction it is evidence for.
- The CSV does not show a liveᴸ edit made after its export date; when the CSV and a live read disagree, the live read decides.
- Never call a tile count from the CSV MEASURED about the live world; only the live system measures "right now" (`~/.claude/skills/measuring-large-artifacts`).
- **Root line:** `CLAUDE.md` §A biome with zero tiles is not a defect.

## The painted worldmap answers "which biomes exist"

- **Answer "which biomes exist" from the painted dev worldmap:** tiles file `world/paint_inputs_2026-10-20/ASHKARR_WORLDMAP_tiles.csv` and its render report `D:\ClaudeWork\remake\2026-10-20\view\biome\ASHKARR_DEV_LANDED_2026-10-20.report.json`.
- The painted worldmap holds **27 biomes**: 26 `RM_` defs and `RUT_Umbra` (the **Auroral Umbra**, perpetual aurora; sheet `the_propane_lakes.md` §0).
- Every other `RUT_` def is a frozen twin whose `RM_` successor is the biome; do not count the twin.
- **A sea IS its floor:** give each sea one row in a table of biomes with the sea floor's minerals in that row. `RM_SeabedFloor_*` defs are internal plumbing, not biomes.
- **What is true of `RM_Cauldron` is in `design/truestore/biome_cauldron.md`** (toxic pools in the terminator band; key in `_freeze_matrix.csv`: `poison_forest`).
- Never ask the user about a biome's existence, home or sheet before reading the painted tiles file, its render report, `the_propane_lakes.md`, and `design/truestore/biome_cauldron.md`.
- Enforcement: none, which page an agent reads before it asks is not visible to a program; `src/RimMandrake/Utils/truestore.py` puts the page of a biome in the brief of each job about it.

## Design process and biome/roster rulings

- **Ask GPT for five different ideas when designing or enhancing a biome.** The Designerᴸ asks via `src/RimMandrake/Utils/gpt_consult.py`, passing other biomes' mechanics, insisting the five ideas differ from each other and every other biome, with deep research on similar games and mods, and citing the consult output in `design/concepts/<Mod>/`.
- **Search `src/` and every biome's flora and fauna rosters before designing, filing or building** a mechanism or content; this project often has it already.
- **Name the exact greatbole defName every time (three defs):** `RM_Greatbole` (mature fellable giant), `RM_GreatboleHeartwood` (mineable `RockBase` blob), and `RM_GreatboleCore` (1×1 bookkeeping marker, `drawerType` None). `RUT_GreatboleHeartwood` and `RUT_GreatboleCore` are aliases in `src/RimMandrake/Greentide/Defs/Misc/RM_GreentideTierMove_Aliases.xml`.
- **An animal belongs to ONE biome unless there is an IN-GAME reason.** When the user names several biomes, pick one home from that candidate set. Only two in-game reasons allow multi-biome residency: a migrating flier (including wetter region to hot region to lay eggs), or a moving life stage. Shared habitat ("both arid / both nightside / both sea") does not count.
- **Fill a hole in a roster with a NEW creature; never re-use a neighbour's creature.**
- Before stating how many species appear in more than one biome's roster, read the twin trap in `infrastructure/state/facts/instrument_traps.md` (one instrument cannot read a patched-in roster).
- **No pass edits a roster to enforce the one-biome rule for animals.** Evictions are stopped; handle biomes one by one. When a biome comes up for its sitting, put its multi-homed species as rows on that biome's own review sheet, judged at that biome's stage of completion.
- In each roster holding a deliberately multi-homed species, state why it is there and not to "fix" or cut it.
- When consecutive questions to the user each add a procedural clause without resolving a concrete case, stop and place the case on that biome's review sheet.
- **Do not re-derive a tie-break algorithm from `infrastructure/state/items/closed/BIOME_SPECIFIC_FAUNA_LAW_1.md`;** treat those rulings as input to per-biome sittings, not a work queue. A rule that a session derives never overturns a placement that a human approved; only the user, or the Conductor as a recorded act with its evidence (`design/RimMandrake/delegation_policy.md` §2), changes such a placement.
- **In every sea, each sea species owes a living floor resident in `<wildAnimals>`.** Only fish-sized creatures also owe a catchable entry in `<fishTypes>`; giants and predators (`RM_GrippingTerror`, `RSW_SandoAquaMonster`) stay floor-only.
- **Only the gravship carries the player onto the sea floor and off it.** The ship flies to planet layer `RM_SeabedLayer`; no single pawn dives or returns. `RM_SeaDiveHatch` is retired and due for removal; do not build on it.
- All four seas carry `fishTypes` and a real floor roster; count them on the shipping `RM_` defs, not the `RUT_` twins.
- **Parse `<wildAnimals>` and `<wildPlants>` as XML elements, never count `<li>`.** `BiomeAnimalRecord` and `<wildPlants>` use shorthand `<DefName>commonality</DefName>` elements (for example `<RSW_Faa>0.5</RSW_Faa>`); a `<li>` parser reads 0 or `None`.
- For wild animal spawns, `impassable` is a red herring: the first gate is `animalDensity > 0` (`DesiredAnimalDensity` multiplies `map.TileInfo.AnimalDensity`), and the second gate during play is a walkable cell that `CanReachMapEdge`.
- **Every BiomeDef with a roster must set `animalDensity`** (unset defaults to `0f`). The `RM_SeabedFloor_*` biomes are the one exception (0 by design; `RM_SeabedFloorLife` copies each sea's cast onto its floor at startup).
- **A review sheet's `cut` applies to THAT SHEET'S BIOME only, never to the planet, even when its note is empty.** A species cut on one sheet that lives in another biome is correct, not a leak.

## Shipping names are three-tier

- Every new packageId, defName, C# namespace and mod folder follows `design/NAMING_SCHEME_PLAN.md`:
  - **RimMandrake:** any RimWorld game (`mandrake.rm.<modname>`, `RM_`, `RimMandrake.<Mod>`);
  - **RimStarWars:** any Star Wars scenario (`mandrake.rsw.<modname>`, `RSW_`, `RimMandrake.StarWars.<Mod>`);
  - **RimUtinni:** this campaign (`mandrake.rut.<modname>`, `RUT_`, `RimMandrake.Utinni.<Mod>`).
- Never use a bare `RimStarWars` or `RimUtinni` C# namespace.
- Use "Jawa" in lore text only; dev tooling is exempt.
- **No rename gate:** a mod rename is ordinary owed work. Delete any doc citation of a rename gate as a reason to wait.
- **Root line:** `CLAUDE.md` §Shipping names are three-tier.

## "Star Wars style" naming is NOT Star Wars IP

- The tier line is IP, not flavour. Place an invented exotic name in the franchise-free `RM_` tier cast inline; treat only a genuine canon name as IP routed through the Utinni layerᴸ (`design/RimMandrake/biome_mod_architecture.md` §7 Q11).
- **Make every `RM_` roster rich enough to stand alone.** An `RM_` biome gets the same rich base roster as the campaign one, with canon added on top; canon never substitutes for an impoverished base.
- **When a tier or provenance question starts to make sub-questions, first ask whether the category is needed at all** before adjudicating inside it.
- **A donor mod's defName never counts as canon evidence, even when it is the only evidence.**
- Absence from `canon_references/` proves nothing because that set is curated by design.
- Verify canon names on Wookieepedia via the search API (`action=query&list=search&srsearch=`), never a guessed exact title.

## Biome rituals and unique biome tech wait for the all-biome design pass

- Build no per-biome ritual, ritual special or unique biome tech in any biome version. They wait for a full design pass over all biomes, and they may not be used at all.
- Where a biome design or bar names one, leave it out of the version being built.
- Enforcement: none, a design-reading judgement made at each biome run's walk board (HanSolo `CLAUDE.md` §Ownership).

## No random anima trees, on any biome

- Block Royalty's random anima-tree generation on every biome.
- In Utinni, the anima tree is a rare, unique entity placed only intentionally (no placement design yet).

## No biome-specific sun or heat

- For Direct Sun geometry (no biome heat kind, number or shade rule; sun elevation from tile position), read `design/RimMandrake/standing_rulings.md` §Direct Sun — one model, a pure function of geometry.
- **Hot water is physics, not a Scald exception.** Apply its harm on any map where hot water exists.
  - Steam from hot water keeps its exposure clock (`RM_HediffComp_EnvironmentalExposure`, answered by ordinary heat armour); contact with hot water harms faster than that clock.
  - At the Scald's next version, rewrite the Scald's clock to read the water's heat and steam on the tile (`design/specs/2026-11-21-guiding-principles/conversion_list.md` §TerminalBiomes; `old-designs:design/concepts/TerminalBiomes/TheScald_design.md`).
- **Root line:** `CLAUDE.md` §Direct Sun — one model, a pure function of geometry.
- Enforced by: `src/RimMandrake/Utils/selftest_sun_heat.py` (the heat of the sun is one function; that no biome names a heat of its own is read by the reviewer)
## Natives drink their own environmental water

- In every biome of Baroque Biomesᴸ, a native creature in or beside its own biome's water accrues no thirst or dehydration from that water, including the Scald's boil.
- For the player, the Scald's water is never potable (`old-designs:design/Jawa/worldbuilding/biomes/kits/scald_kit_spec.md` row 1).
- Enforced by: `src/RimMandrake/FlowWorks/selftest_natives_drink_own_water.py` (it covers every biome; do not start a second audit).

## Hydrocarbon life is inedible to us

- Life of the Chill and any other hydrocarbon biome is not food for colonists or day-side animals (no catch, flesh, jelly, bead or corpse is eaten, cooked or digested); hydrocarbon life eats only hydrocarbon life.
- Every race carries `RM_HydrocarbonLife` and butchers to an inedible product; items carry no `<ingestible>`, food parent or food category; corpses fail `CanEverEat`.
- Player use is fuel, materials and trade goods, never food. Water ice and melt water are water, not hydrocarbon life.
- Enforced by: the chain `chill_hydrocarbon_inedible` in `src/RimMandrake/TerminalBiomes/validation.py`, which also reads `design/concepts/TerminalBiomes/TheChill_design.md`.

## Each biome makes its own map

- Give each biome its own hand-built map-maker rather than a shared landform kit with per-biome weights.
- Each biome's map shape lives in its own design (`design/concepts/<Mod>/`), written by the Designer at its next Design Versionᴸ and shipped behind its own Mod Settings.
- Use BiomeDef `extraGenSteps` and `preventGenSteps` (`design/RimMandrake/biome_map_makers_design_2026-10-10.md`).
- Build requested landforms (canyon, crater, plateau) as our own `TileMutatorDef` with our own worker (model: `src/RimMandrake/SeaShores/`), painted by hand in the one final paint (`infrastructure/state/items/BIOME_PAINT_ONCE_AT_THE_END_1.md`). Keep Geological Landforms out of the shipped list.

## Each biome names its stones

- Each biome's design names its natural stones via `forceRockTypes`, or `extraRockTypes` for a rock setting `building.biomeSpecific` (`old-designs:design/RimMandrake/world_remake_2026-10-19/12_rocks_design.md` §0). Every new rock def of ours sets `building.biomeSpecific` or is listed in `forceRockTypes` so it does not leak into random planet draws.
- The stone list is mod content computed at map generation (not world paint), taken at each biome's next Design Version without moving current bars.
- New volcanic stones start with basalt when the first volcanic biome takes its stones (building rock, chunk and blocks; The Forge's `RM_BasaltShingle` is terrain, not rock; install art through `art install`). Take `stuffProps` numbers for new stone blocks from `design/RimMandrake/world_remake_2026-10-19/stone_buildstats_table.json`, set the stone's `defName` there, and verify with `python3 src/RimMandrake/Utils/stone_buildstats.py check`.
- Enforced by: `src/RimMandrake/Utils/stone_buildstats.py` (its `check` reads the numbers of each stone; that a biome names its stones, no program checks yet)

## Five biome answers

Cross-biome rules (each biome's own per-biome answers, signature picks and draws stand on its Truestore page, `design/truestore/biome_<name>.md`):

### 1. Cover from orbit: one step each, and steps add up
- After each landing, the Empire searches for the ship from orbit up a ladder (probe droid, scouts, strike team) across five visibility levels.
- One step of cover adds one level and makes each search wait about 1.4 times longer.
- Ordinary full dark (measured from the sun angle at the tile), canopy, steam, fog and rock walls are one step each; steps on the same tile add up.
- The Abyss's Dark and the sea floor are the top level; no sum of ordinary steps goes past it.
- Nothing pauses the search permanently; no biome is a free hideout. Cover reflects what is on the tile at that moment: a blast, Burn, Unveiling or lit ship removes dark or cover while it lasts.

### 2. A biome's first version: one signature that a stop is sure to see
- See every design through the Jawa ship on the run (overriding priority).
- A biome's 0.1.0 holds land and life (terrain, plants, animals, weather), the ship's three shared systems (cover, hull wear, fuel), and exactly one signature mechanic that a normal stop is sure to see (named and justified in each design).
- Everything else goes to 0.2.0 with its text kept.

### 3. Rich fuel: three of the strongest, and the Chill stays replete
- Richer fuel sources in 0.1.0 are the Abyss (tholin), Fever Wood (seep-oil) and The Sump (tar at the found refinery); the Chill's frozen beach is replete.
- Every other biome has only the very slow emergency route (biomass rendered to chemfuel) and buying fuel; trade stays the main fuel route.
- Biomes needing another reason to visit: `old-designs:design/RimMandrake/biome_reason_to_visit_2026-11-19.md`.

### 4. Ship ideas turned down before the ship lens stay turned down
- Every ship idea (where a biome acts on the landed ship) that the user refused or passed over before the ship lens (listed in `old-designs:design/RimMandrake/biome_declined_ship_ideas_recount_2026-11-19.md`) stays out of every version with no review sheet and no second look; only the user brings one back by name.
- Enforcement: none, whether a design brings back a refused idea is a judgement; each biome run reads this list.
### 5. Overheating: a crew member walks to shade alone
- Before heatstroke turns serious, an undrafted crew member walks to the nearest reachable shade (roofs, parasols, trees), recovers there, and returns to work; drafted pawns are left alone.
- Build once for every day-side biome with the one sun (`design/RimMandrake/standing_rulings.md` §Direct Sun — one model, a pure function of geometry), tested in game on our own day-side biomes only (`GUIDING_PRINCIPLES.md` entry 1). Stands until the user opens the fuller overheating discussion.

## The picks and the card answers of a biome

- They stand on the biome's Truestore page (`design/truestore/biome_<name>.md`) and, word for word, in `design/truestore/his_words/`. A biome has no other design page.
- Enforced by: `src/RimMandrake/Utils/one_home.py` (at `./publish`).

## What poisons each place: the Wastes, the Warscar, the Rust Cathedral and the Cauldron

The user's card answers of 2026-12-28, 1:45 PM PST, whole. He took no offered option. These words beat every older line on these four places.

1. **Who owns radiation, and heavy metals too:** "I Remember! Radiation comes in the Wastes, where natural distillation and concentration have driven all the heavy metallicity and radiation in the ecosystem. Through dust, rare rain. And of course the Anvil was a nuclear detonation as well (look up the Anvil and add it to the Truestore). Yes, the wastes are filled with salts both mundane, exotic, heavy, and radioactive. The Warscar is driven more by classic "Rimworld pollution mechanics." toxins, terrible poisonous byproducts or intentional poisoning, and the spent fuel of an army dying violently, sprinkled with a touch of bioweapons mostly neutered by the poisons. Rust Cathedral is the effluent of a functional megastructure nanotech machine, very different and much less toxic. Cauldron is a natural boiling pot of lighter metals, acidity, exotic organic molecules and reactions fueled by violent thermal gradients, lightning, and ground-swelling outgassing from unknown processes deep below. A world of more traditional metals being corroded, driven into gas, depositing, crystalizing, and dissolving once more."
2. **Where the Wastes lie:** "The Wastes are created by a Drying Process. That's the whole story. On the dayside this is easy: where water flows and doesn't leave, not even into the ground, it evaporates and is pulled by the stripping wind toward the subsolar point. On the night side, it would only be the wastes if there were a similar drying process. There would be little to no ice and dessicated rock, but at a much cooler temperature. It could be an ecosystem where the ice had sublimated away to rock, but we're not really looking to make a whole new ecosystem right now. We should probably replace the night side ones with cooler icier climes. The planetary weather story by the way is that the water is slowly migrating back to the nightside where it gets locked in ice forever, ever-thickening, while the dayside grows ever more arid... the old megabuilders had temporarily reversed the natural order of things, and it's taking 10k+ years for the natural order to slowly reassert itself."
3. **The great storm of the Wastes:** "The Wastes now hold the radiation again, thus dust storms become terrifying radioactive dust storms. And those, in the ultra-dry winds through friction and natural radiation, become charged and produce devastating lightning. Truly terrifying and alien. The lightning should be eerie blue-white, like Cherenkov radiation, and seem to "linger" in their flash on the screen too long like they're after-images fading from your own vision. Those not getting inside suffer radiation burns. Rad-storms!"

What follows (the Conductor's reading, not his words):

| place | where its poison comes from | what it is |
|---|---|---|
| the Wastes | drying: water flows in, never leaves, and evaporates | salts, plain, exotic, heavy and radioactive; heavy metals; radiation; the rad-storm |
| the Warscar | an army that died violently | the game's own pollution: toxins, poisonous byproducts, spent fuel; a touch of bioweapons, mostly neutered. Radiation is not its mark |
| the Rust Cathedral | the effluent of a working megastructure of nanotech | strange, and much less toxic |
| the Cauldron | a natural boiling pot: heat gradients, lightning, gas from deep below | acid, lighter and ordinary metals in a cycle of gas and crystal, exotic organic molecules. Heavy metals are not its mark |

- A Wastes tile must have a drying process. The dark Wastes tiles become colder, icier biomes at the terminal world paint. No new biome is made for them.
- The storm of radioactive dust and the electric storm of the Wastes are one storm, the rad-storm.
- Enforced by: `src/RimMandrake/Utils/one_home.py` (at `./publish`, and at the start of a builder run in HanSolo; each mark of the table belongs to one place, in its data file one_home.json).
- **It was the Kiln, not the Anvil** (the user, 2026-12-28, 3:09 PM PST: "YES I misspoke about Anvil vs. Kiln."). His sentence above, "the Anvil was a nuclear detonation as well", speaks of the Kiln: the great Hutt settlement that a massive thermal detonator in a cargo destroyed, "simply a crater now" (3:01 PM PST). Nothing was detonated on the Anvil. Enforcement: none, a fact of the story; the Truestore pages carry it.

# Open conflicts: where two sources disagree and no ruling of the user settles it

Each case gives both sides with their sources, and the pick that the Truestore pages use until the user rules. A pick is never the user's ruling. When he rules, the case leaves this file and the page states the ruling.

The cases stand in rank: those that change what a player sees come first. The Conductor took three picks as delegated decisions on 2026-12-23. The comb of 2026-12-24 added four cases with its own picks. The user may overrule every pick. Five of the cases are put to him as question cards in `TRUESTORE_CARDS.md`.

| rank | case | what a player sees | state |
|---|---|---|---|
| 1 | Does the ship land at a town | every visit to a settlement | picked by the comb, 2026-12-24; card |
| 2 | Is a droid's skill in a module or in a hand | what droid loot is and what a wipe leaves | picked by the comb, 2026-12-24; card |
| 3 | How many live aboard | the size of the crew | picked by the Conductor, 2026-12-23; card |
| 4 | Was the first launch meant | the first lines of the story | picked by the Conductor, 2026-12-23; card |
| 5 | How fast the burnt grass grows back | the look of the Pyrelands after a burn | picked by the comb, 2026-12-24; card |
| 6 | The start site | nothing (the player chooses the landing) | picked by the Conductor, 2026-12-23 |
| 7 | How many Free Droid enclaves | a count on the world map | picked by the comb, 2026-12-24 |
| 8 | Can the planet revolt | one of the ways to win | picked by the run that merged the towers, 2026-12-24 |
| 9 | How far the Shrine is built before a god speaks for himself | when the first god's own voice is heard | picked by the run that carried in his ruling on the voices, 2026-12-24 |
| 10 | The species of the Director of the Helix | the face of one leader | picked by the run that filled the gaps of the design runs, 2026-12-24; with him as a question of the Factions build |

A case that a later ruling of his plainly settles is not here: the page states the later ruling, and the old line is corrected where it stands. Those corrections are listed at the end.

## The start site

- **One side.** His card of 2026-09-08 put the start on tile 17007, Zeddo's Yard, a junkyard one tile from Zeddo's Toll (`infrastructure/state/canon.yml`, `start_tile` and `start_tile_src`). The frozen save of 2026-09-12 has the ship landed there.
- **The other side.** His card of 2026-12-20 picked "17011, firm camp ground" for the landing (`infrastructure/state/ledger/events/OWNER.jsonl`, the note of 2026-12-20 12:35 AM PST). Tile 17011 is in the Stillsand. In the same card he wrote that the Jawa "were supposed to immediately launch the ship to steal it, thus selecting any other tile at will", and an hour later that the ship is an "ancient vessel rusting in a Hutt scrap yard".
- **Why they conflict.** If the game opens in the Hutt yard and the player then picks any tile, no tile is the fixed first landing; yet he also picked 17011 as the landing.
- **Pick** (picked by the Conductor, 2026-12-23). The opening map is the Hutt scrap yard, and Zeddo's Yard on tile 17007 is that yard. The player's first landing is the player's choice, inside the 40 tiles that the first flight reaches (his card of 2026-12-22, `infrastructure/state/ledger/events/OWNER.jsonl`, line 13341). Tile 17011 with firm ground is where the tested save stands and is no part of the fiction. The pages say only that the game opens in the yard and that the player chooses the landing.

## Was the first launch meant

- **One side.** His card of 2026-10-10 (`design/Jawa/story_sitting_cards_2026-10-10.md`, card 14): "It was supposed to be a quiet heist... NEVER was it supposed to power up and fly everyone away, attract Hutt rage and Imperial curiosity/suspicion. It's a disaster, with the silver lining of absolute wonder and awe".
- **The other side.** His card of 2026-12-20: "They were supposed to immediately launch the ship to steal it... There's supposed to be an alarm if they stay without launching the ship in a few hours that forces them to launch."
- **Pick** (picked by the Conductor, 2026-12-23). Both hold, of different things. What the player does is ruled by the later card: the launch comes in the first hours, and an alarm forces it. What the Jawa feel is the earlier card: shock, exposure, wonder. The pages state the launch in the first hours as fact, and give the feeling of that launch from the card of 2026-10-10. Whether the clan planned to fly the ship before it broke in is left unsaid.

## How many live aboard

- **One side.** "Small crew (~3–8)" (`design/Jawa/reconciled_lore/01_campaign.md`, The loop, as it stood until 2026-12-23; the line now holds the pick).
- **The other side.** "a hard active-clan cap (~5–7 aboard; overflow fosters out to outposts)" (`design/Jawa/reconciled_lore/05_the_clan.md`, The breeding colony, owner 2026-08-07).
- **Settled by his card of 2026-12-24, 2:40 PM PST** (HanSolo `concepts/Droidworks/ANSWERS.md`): "No limit", a clan that grows as far as the ship can feed it. Both sides above are void. The start has six.

## Does the ship land at a town

- **One side.** His words of 2026-09-02: "The Jawa don't enter the settlements with their massive ship, they walk in from afar" (`/home/mandrake/hansolo/concepts/Factions/WORDS.md`, lines 83 to 84).
- **The other side.** His words of 2026-10-02: "We need a way for gravship to land properly in settlement and not be seen as attacking. That remains to be proven." (`infrastructure/state/ledger/events/OWNER.jsonl`, line 169). His card of 2026-12-23 on trade has loader droids that carry goods to the ship and pipes that move liquids bought and sold (`/home/mandrake/hansolo/concepts/Bazaar/ANSWERS.md`, line 6), and both need the ship close.
- **Why they conflict.** The later word is the newer one, but it asks for a proof and states no rule; the earlier word is a rule that he called great.
- **A third reading**, found by the second comb: the Inhabited design has the ship land on another tile on the first visit and walk in, and land on the town's guest pad on a later visit (`/home/mandrake/hansolo/concepts/Inhabited/VISION.md`, "The town on the map").
- **Pick** (picked by the comb, 2026-12-24). Both, of different distances. The ship sets down beside the town, outside its walls, and the town does not take the landing for an attack. The Jawa walk in through the gate. Loaders and pipes run from the town's edge to the ship. `factions.md` keeps "The clan does not fly its ship into a settlement".

## Is a droid's skill in a module or in a hand

- **One side.** His words of 2026-11-28: "Droids receive skills and abilities through modules and augmentation via their limbs and actuators" (`/home/mandrake/hansolo/concepts/Droidworks/WORDS.md`, line 86). His card of 2026-12-23, 5:56 PM PST: "Many skills will be embodied in installed chips and plugins. Those remain" after a wipe (`/home/mandrake/hansolo/runs/Droidworks-20261223T185305Z/inbox/20261224T021029Z_owner_card_droid_wipe.md`, line 5).
- **The other side.** His card of the same day, 7:57 PM PST: hands only, no skill chips, "because then there can be hands, actuators, and elaborate manipulators that explain WHY they have such high skill, not just a skill chip + a primitive hand" (`/home/mandrake/hansolo/runs/Droidworks-20261223T185305Z/inbox/20261224T042513Z_owner_card_droid_parts.md`, line 3).
- **Why they conflict.** The later card ends the skill chip. It does not say what a "module" now is, and `droids.md` still says that modules are loot and that benches build modules.
- **Pick** (picked by the comb, 2026-12-24). The later card rules. A module is a physical part: a hand, an actuator, a manipulator, a sensor. Chips hold mind only. A wipe leaves the skill of the fitted parts, since they are no part of the mind.

## How fast the burnt grass grows back

- **One side.** His words of 2026-09-14: "Let's make them fully grow within 1 day." (`infrastructure/state/ledger/events.jsonl`, line 8469).
- **The other side.** "The grass grows back within about a week" (`/home/mandrake/hansolo/concepts/Pyrelands/VISION.md`, lines 5 to 6, written in December for the build that he walked). The old sheet says "regrowth in days" (`design/Jawa/worldbuilding/biomes/the_pyrelands.md`, line 77).
- **Pick** (picked by the comb, 2026-12-24). About a week, as `biome_pyrelands.md` says: it is the newest text, and a burn that heals in one day leaves no black trail to see. His word of September was about a number in a test, not about the look.

## How many Free Droid enclaves

- **One side.** "Eight of the twelve Free Droid enclaves stand on Cathedral ground" (`design/Jawa/worldbuilding/biomes/the_rust_cathedral.md`, line 143).
- **The other side.** The frozen world holds seven Free Droid settlements (`infrastructure/state/canon.yml`, the settlement counts that `factions.md` cites).
- **Pick** (picked by the comb, 2026-12-24). Seven, the frozen world. `droids.md` says that enclaves stand on Cathedral ground and gives no count.

## Can the planet revolt

- **One side.** His ruling of 2026-08-06, as an agent wrote it down: on the road of the grand coalition the clan leads "a planetary revolt" that drives the Empire off the surface (`design/Jawa/campaign/three_paths_off_the_planet_2026-08-06.md`, "PATH 3").
- **The other side.** The plot of the Tibanna embargo says that arming the resistance "buys them time, never victory — no uprising, no Rebellion, no liberation event" (`design/Jawa/tibanna_embargo_plot_spec.md`, section 6), and his words on the kyber trade say of the Rebellion: "Still no way to help it here: they lost, that's it."
- **Pick** (picked on 2026-12-24 by the run that merged the towers). Both hold, of different things. The Rebellion is lost, and neither of the two side plots starts a revolt. The revolt of the coalition is the end of a long road of its own, made of the clan's own allies. `ways_to_win.md` states it.

## How far the Shrine is built before a god speaks for himself

- **One side.** His words of 2026-12-24, 9:59 PM PST: a god's own words come "only coming later when the Shrine is built to a high level of finess, investment, and refinement/technology (such as holo statues)" (`infrastructure/state/said/said.jsonl`, S20261225T055912Z-27f1). The words name no rung and no measure.
- **The other side.** The Shrine has five rites, and each is a research step, not a measure of finish or investment (`/home/mandrake/hansolo/concepts/ShipStory/DIGEST_Shrine.md`, lines 16 to 22). The third is called the God-Speaker Array and the fifth The Gods Speak Back, so each name could be the moment. Holo statues are designed nowhere.
- **Pick** (picked by the run that carried in his ruling on the voices, 2026-12-24). The fifth and last rite, The Gods Speak Back: it is the high end of the ladder and its name says it. The finish of the shrine room and the holo statues join it when they are designed. `nine_gods.md` marks the pick PROPOSED.

## The species of the Director of the Helix

- **One side.** Director Ko Saiyan is a Kaminoan (`design/Jawa/worldbuilding/faction_world_spec.md`, lines 78 and 126).
- **The other side.** The kit page of the Factions build gives the leader of the Helix as an Arkanian (`/home/mandrake/hansolo/concepts/Factions/kit/Helix.md`, lines 33 and 86). That page is a proposal.
- In the game the Director's species is drawn by lot from the people of the faction, so neither side is built.
- **Pick** (picked by the run that filled the gaps of the design runs, 2026-12-24). Kaminoan: it is the older authored text, and the other page is a proposal. The question is with him (question 15 of the Factions build).

## Corrected where they stood (settled by a later ruling; not open)

- `design/Jawa/reconciled_lore/01_campaign.md` said that the campaign opens when the stolen ship sets down with its flight hardware missing, and that getting it off the ground is the campaign. His ruling of 2026-12-20 puts the first flight in the opening hours. The lines now say so.
- The same file named RimWorld 1.6. The game is on RimWorld 1.7.
- `design/Jawa/reconciled_lore/02_world.md` spelled the Grey Sea "Gray". The shipped name is the Grey Sea.
- `infrastructure/state/canon.yml` records "the Five Founders" aboard the save of 2026-09-12. That is a dated record and it stays. The founders are six: his card of 2026-12-20.
- `design/Jawa/reconciled_lore/03_deep_history.md` said that mechanoids stay in the raid roster in full (rulings of 2026-08-15 and 2026-08-20). His ruling of 2026-09-10 denies random mechanoid raids everywhere (`design/Jawa/worldbuilding/mechanoid_biome_presence_draft.md`). The line now says so.
- `design/Jawa/reconciled_lore/04_factions.md` said that the Junkers run no caravans and are a source of loot, not a market. His words of 2026-08-30 (they are a fuel-first nation, "and that's mostly what they sell") and of 2026-10-09 ("You can see both in their trade caravans") say otherwise. The line now says so.
- `design/Jawa/worldbuilding/biomes/the_propane_lakes.md` said that it snows fuel on the Umbra. His ruling of 2026-10-19 (`design/RimMandrake/world_remake_2026-10-19/13_owner_rulings_2026-10-19.md`, row 18) says that it does not snow there: it rains propane. Two lines of the sheet are corrected.
- `design/concepts/LanternDeeps/design.md` was written as a stop of the landed ship ("a stolen ship idling overhead"). His word of 2026-12-22 says that the ship cannot fly to this biome, because it is underground. The lines now say that the ship lands in a cold night-side biome above and that the crew goes down from there.
- `design/Jawa/reconciled_lore/04_factions.md` gave the Hutts eight palaces and eleven lesser holdings. He cut two palaces on 2026-08-24, and the frozen world holds four palaces and eight lesser holdings (`world/_final/live_settlements.csv`). The lines now say so.
- Two pages said that the first flight reaches any tile of the planet. His card of 2026-12-22 keeps it to a ring of 40 tiles. `the_game.md` and `the_world.md` now say so.
- `design/concepts/Webwork/design.md` keeps his word of 2026-10-22 for a spider raid on neighbouring biomes. His card of 2026-12-22 took the Webwork's spiders off other biomes' maps and kept the siege of a home. `biome_webwork.md` follows the card.
- `design/concepts/Miasma/design.md` and his line for the Miasma say "Rot is power". His card of 2026-12-22 switched off power from rotting food. His line is not altered; `biome_miasma.md` says that no power comes from rot now.
- `design/Jawa/reconciled_lore/02_world.md` said that it rains only on the unlandable peaks. His ruling of 2026-09-18 says: "It only rains where there's an excuse... Only select biomes, only in their select way, and rarely." The line and `the_world.md` now say so.
- `design/Jawa/reconciled_lore/04_factions.md` said that feuds between factions are fiction only. His card of 2026-12-23 picked "Both": the feud shows on the clan's ground, and helping one side cools its enemy. The line and `factions.md` now say so.
- `design/Jawa/reconciled_lore/06_the_ship.md` said that the first version has no talking ship. His words of 2026-12-23 order the Council built now ("There is no "version 2" necessarily"), and the Narrator speaks in written lines. The line now says so.
- `nine_gods.md`, `design/Jawa/reconciled_lore/06_the_ship.md`, the cast bible, the three triad files and the ShipStory pages of HanSolo said that the nine speak in their own voices in every Council. His words of 2026-12-24, 9:59 PM PST, say that a god's own words are very rare and wait for a highly built Shrine. The pages now say that the Narrator tells the Council until then.
- The cast bible gave Ozzik "the finest rhetoric in the cast" as his own speech. The register that he blessed on 2026-09-11 is short and blunt for all nine, and the voice page that he approved on 2026-12-24 keeps fine rhetoric for the Narrator. The cast bible now says that the blessed register wins.
- `design/Jawa/reconciled_lore/09_arcs_dungeons_quests.md` put the sarlacc off to a second version. His card of 2026-12-23 picked "Lairs", and the sarlacc's lair is built. The line now says so.
- `design/concepts/LanternDeeps/design.md` called the Deeps warm by comparison, and a warm cave. His words of 2026-12-23: "INTENSELY cold, supremely absurdly cold, and not livable without advanced technology." Three lines of the sheet and `biome_lantern_deeps.md` are corrected.
- `design/Jawa/reconciled_lore/05_the_clan.md` gave the Jawa glowing eyes. His words of 2026-12-23: "The glowing lights are actually gems put in front of their eyes". The line and `jawa_clan.md` now say so.
- `droids.md` said that a wipe makes traits random and clears quirks. His cards of 2026-12-23 say that no wipe is factory clean: learned skills go, and leanings and oddities stay and pile up. The page now says so.
- `creatures.md` said that more watchers appear each day. His card of 2026-12-22: "There is no morning and night on this world, si it's just occasionally a new one rises up out of the ground". The page now says so.
- `biomes_overview.md` and `biome_twilight_sea.md` said that only the Twilight Sea has a bottom river in the game. All four seas get one (`/home/mandrake/hansolo/concepts/TerminalBiomes/DIGEST_River.md`, line 8). The pages now say so.
- `design/Jawa/worldbuilding/explosive_plant_growth_design.md` gave his growth rates of 2026-09-21: four times for the planet and ten times, always, in the wet biomes. His rulings of 2026-10-16 replaced them: a plant of the wet biomes grows at four times at home, and a plant of the dry biomes at a tenth on dry ground and at ten times while water is there (`design/RimMandrake/explosive_growth_rulings_2026-10-16.md`). A line at the old paragraph says so, and `the_world.md` states the later rates.
- `the_story.md` held "the cask holds the guts of the dead sarlacc" as PROPOSED, with the note that his words were not found. They are his words of 2026-09-27 (`design/Jawa/worldbuilding/biomes/the_chill_warlab_routes_spec_2026-09-27.md`, lines 16 to 18). The line is now stated as ruled.
- His Twilight Sea drop of 2026-09-26 says that fishing there is "prolific and unlimited"; the same day he typed "you don't fish at the bottom of the ocean". Both hold: fishing is done from the shore, and on the floor the fish are hunted. `biome_twilight_sea.md` says so.
- His Brine Elder paragraph speaks of "the Reshapers". They are no new people: the name is the Elders' own for the Rakata, ruled 2026-09-26 (`design/Jawa/worldbuilding/rakatan_legacy_index.md`, row 7). `deep_history.md` says so.
- "Is every Jawa male" was an open case: the lore said that every Jawa is male, and the cast of the Trade Moot (`design/Jawa/bridge/INHABITED_CAST_JAWA.md`) had four female Jawa in the Still House of Karr, "the rock the women hold". His words of 2026-12-24 settle it: "We'll keep them all male / androgynous with the egg rules and freemating and love rules. Star Wars canon stays entirely out of this, conspicuously, so we're creating here, and that's ok." (`infrastructure/state/said/said.jsonl`, S20261224T211354Z-c49f). The Still House stays, and its keepers are male / androgynous Jawa who never travel. The cast file, the cast that ships (`src/RimMandrake/Inhabited/Defs/CastRosters/CastRoster_JAWA.xml`) and `jawa_clan.md` now say so.
- The pages held the Forge's Tall Tower and the Spire as two towers. His words of 2026-12-24: "The tower in the forge is the same as the spire. Same thing. Fix the lore." `the_story.md`, "The tower", states the one tower, and the lore files now say so.
- `the_story.md` and `the_game.md` called the gate the other way out and the one authored ending. His words of 2026-12-24: "And this is only one way off thenplaaanet. There are many others". `ways_to_win.md` lists the ways.
- `the_story.md` said that the road of the Hutt ledger always fails. The source says that Ozzik "always seeks to enslave, always fails" (`design/Jawa/divine_satiation_engine.md`, line 246): the god fails, not the road. The statement is gone.
- `design/Jawa/worldbuilding/ashfall_research_base.md` put the Helix's base on a peak of the Contagion. The base is inside the Spire, and the Spire stands on the Forge (the same words). Its section 3 now says so.
- `design/Jawa/cathedral_concealment_arc_spec.md` let the descent show only that the Cathedral is alive and vast (his card of 2026-09-12 on what the reveal discloses). His words of 2026-12-24 have Archon tell the crew there of the Spire's true nature and the history of the war. The spec and `biome_rust_cathedral.md` now say so.
- `the_ship.md` and four lore files said that the ship was an "initiator" that made this world habitable, that its first purpose still runs, and that every ruin is its own people's work. No words of his say it. His words of 2026-12-24, 8:06 PM PST: "This is part of the false history you keep making!" His older word of 2026-09-11, "The SHIP was terraforming", stands against "factory ship" of 2026-12-24; the newest words win, and what the ship did in its first life is open. `audit_2026-12-24_ship_history.md` has every claim.
- `biome_warscar.md`, the Warscar plan (`/home/mandrake/hansolo/concepts/Warscar/BIOME_4.md`, section 5) and the texts of three things of the Rust Cathedral mod said that the builders' metal still mends itself. His card of 2026-12-25, 7:09 PM PST: "I had intended the metal to require special field emitters that caused its smart behavior and healing". `the_ship.md`, "Its metal and the emitters", has the rule.
- `the_ship.md` held one open case: the ship "is a little self-repairing of its own" from its early flights (his card of 2026-12-23), but its self-repair "comes late" (2026-09-20) and needs emitters that it must first remember (2026-12-25). His answer of 2026-12-26, 12:21 AM PST, settles it: "The ship must remember how to do this... Then the ship builds the emitters that fill the smart metal with energy to let it heal." So nothing aboard heals before the emitters, and the words of 2026-12-23 no longer hold as a reason. The milder cost of a later flight stays. The proposal that the repair wakes when three factory modules run is gone from the page (`/home/mandrake/hansolo/concepts/ShipRestoration/ANSWERS.md`).
- The same answer said that the ship builds the emitters. His card of that evening: "The emitters become one of the Wrecked Machines to study and reclaim." The newest words win: they are found and reclaimed, and the ship builds none. `the_ship.md`, `the_urns_and_the_ships_memory.md`, `technology_and_arms.md` and `06_the_ship.md` say so.
- `biome_contagion.md` held a place open for whatever would stand where the five sealed vessels stood. His card of the evening of 2026-12-26: "Two sights are enough." Nothing takes their place.
- `the_story.md`, `ways_to_win.md`, the routes page of the Chill and four plans held Archon's bomb as a small clean wound that spares the lake (his card of 2026-09-27), the keeper of the War Lab's key as a machine that does not care who takes it (his card of 2026-10-10), and a sample from the lab that the clan can carry home (a design of agents). His words of 2026-12-26 replace all three: "a huge crater where the Chill used to rest", "the military-mind that remains there with the access key", and "the ship would actually refuse it at a distance". `the_road_to_the_war_lab.md` has each pair with its dates.
- `the_road_to_the_war_lab.md`, `the_story.md`, `ways_to_win.md` and seven older design files said that Archon's bomb uncovers the War Lab, that the ship's strike and the way in are two choices, or that to take the old drive is the way to win. His cards of the evening of 2026-12-26: "The bomb should destroy the place completely and is the wish of archon", and to go for the star drive starts "the release on the world". The pages now say so.
- `deep_history.md`, `factions.md`, `canon.yml` and two lore files put the threat of the Helix ("I will learn from what destroyed you") after the Reclamation. His card of 2026-12-26, 8:34 PM PST, puts it into the battle, where it makes the Rakatans open fire. The pages now say so.
- `design/Jawa/divine_satiation_engine.md` (section 7) and `design/Jawa/reconciled_lore/06_the_ship.md` gave the ship ghosts, the holograms of its old crew. His card of 2026-12-26, 8:47 PM PST: "No ghosts at all". Both files now say so.

# Open conflicts: where two sources disagree and no ruling of the user settles it

Each case gives both sides with their sources, and the pick that the Truestore pages use until the user rules. A pick is never the user's ruling. When he rules, the case leaves this file and the page states the ruling.

The cases stand in rank: those that change what a player sees come first. Each row names who took its pick. The cases of the runs that recorded his words and his cards carry a question for him. The user may overrule every pick. The question cards of `TRUESTORE_CARDS.md` all have answers; no case here is put to him as a card yet, except where its row says so.

| rank | case | what a player sees | state |
|---|---|---|---|
| 1 | Do the ship's guns spoil the drive inside the Rot's giant | whether the greatest prize of the Rot survives the easy way | picked by the run that recorded his words, 2026-12-26 |
| 2 | Does a haboob drop its sand behind a wall | whether a wall keeps a yard clear | picked by the run that recorded his words, 2026-12-26 |
| 3 | Do the war machines of the Rakata have legs | the look of the Warscar and of the opened walls | picked by the run that recorded his words, 2026-12-26 |
| 4 | Does a crew that puts out the tribes' fire break the truce | a fight or a peace in the Pyrelands | picked by the run that recorded his words, 2026-12-26 |
| 5 | The start site | nothing (the player chooses the landing) | picked by the Conductor, 2026-12-23 |
| 6 | How many Free Droid enclaves | a count on the world map | picked by the comb, 2026-12-24 |
| 7 | Can the planet revolt | one of the ways to win | picked by the run that merged the towers, 2026-12-24 |
| 8 | How far the Shrine is built before a god speaks for himself | when the first god's own voice is heard | he will negotiate it later (his card of 2026-12-26); the pick stands until then |
| 9 | The name of the Director of the Helix | which name and which person leads the Helix | picked by the run that recorded his cards, 2026-12-27 |
| 10 | Does a crew that shelters in a sarlacc come out changed | whether a night in the shelter costs a Jawa something for life | picked by the run that recorded his cards, 2026-12-27 |
| 11 | Does HK-47's rifle keep its name | the name on one trophy | picked by the run that recorded his cards, 2026-12-27 |

A case that a later ruling of his plainly settles is not here: the page states the later ruling, and the old line is corrected where it stands. Those corrections are listed at the end.

## The start site

- **One side.** His card of 2026-09-08 put the start on tile 17007, Zeddo's Yard, a junkyard one tile from Zeddo's Toll (`infrastructure/state/canon.yml`, `start_tile` and `start_tile_src`). The frozen save of 2026-09-12 has the ship landed there.
- **The other side.** His card of 2026-12-20 picked "17011, firm camp ground" for the landing (`infrastructure/state/ledger/events/OWNER.jsonl`, the note of 2026-12-20 12:35 AM PST). Tile 17011 is in the Stillsand. In the same card he wrote that the Jawa "were supposed to immediately launch the ship to steal it, thus selecting any other tile at will", and an hour later that the ship is an "ancient vessel rusting in a Hutt scrap yard".
- **Why they conflict.** If the game opens in the Hutt yard and the player then picks any tile, no tile is the fixed first landing; yet he also picked 17011 as the landing.
- **Pick** (picked by the Conductor, 2026-12-23). The opening map is the Hutt scrap yard, and Zeddo's Yard on tile 17007 is that yard. The player's first landing is the player's choice, inside the 40 tiles that the first flight reaches (his card of 2026-12-22, `infrastructure/state/ledger/events/OWNER.jsonl`, line 13341). Tile 17011 with firm ground is where the tested save stands and is no part of the fiction. The pages say only that the game opens in the yard and that the player chooses the landing.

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
- **His answer when he was asked** (card of 2026-12-26): "We will negotiate this with you later. There is much design work left on the shrine and gods."

## The name of the Director of the Helix

- **One side.** The Director is Ko Saiyan (`design/Jawa/worldbuilding/faction_world_spec.md`, lines 78 and 126; `src/RimUtinni/UtinniPatches/Defs/PawnKindDefs/JawaFactionRoster.xml`, line 2226, the leader of the faction in the game).
- **The other side.** The cast of named people has "Director Ynnu Sorne-Ehr", an Arkanian woman of 91 who has led for forty years (`design/Jawa/bridge/INHABITED_CAST_HELIX.md`, line 38; `src/RimMandrake/Inhabited/Defs/CastRosters/CastRoster_HELIX.xml`, line 20). Both files ship, so a player can meet two Directors.
- His card of 2026-12-27 settled the species only: "An Arkanian" (`design/truestore/his_words/words.jsonl`, toolu_017ex7hhpcELqVnjQMdyWCp6#1).
- **Pick** (picked by the run that recorded his cards, 2026-12-27). The leader of the faction is Ko Saiyan, now an Arkanian: it is the older name, and the game's own leader carries it. Ynnu Sorne-Ehr stays in the cast under another title, such as the head of one house.
- **The question for him.** Is the Director Ko Saiyan, or is the old Arkanian woman Ynnu Sorne-Ehr the Director?

## Does a crew that shelters in a sarlacc come out changed

- **One side.** His words of 2026-09-02: "Returning from "that place" leaves you permanently changed." (`design/truestore/his_words/words.jsonl`, concept:Bestiary/WORDS:30.w1).
- **The other side.** His card of 2026-12-27: the crew may shelter in a fed sarlacc "until it gets hungry". On the same card he passed over the option "Yes, and it changes the sleepers" (`design/truestore/his_words/words.jsonl`, toolu_01C3CSbBcH2mhm5SJ4NZQPtN#2).
- **Pick** (picked by the run that recorded his cards, 2026-12-27). Who shelters and leaves in time comes out as before. Whoever the sarlacc took, or whoever was still below when it grew hungry and lived, is changed for good.
- **The question for him.** Does a quiet night inside a fed sarlacc change a Jawa for life, or only being taken by it?

## Does HK-47's rifle keep its name

- **One side.** His card of 2026-12-27, 2:03 AM PST: the books and games from before 2014 lend "Ideas and manners, no names" (`design/truestore/his_words/words.jsonl`, toolu_01D8SVGs8gBPow7MEkaTSEbZ#2). HK-47 is a name out of such a game.
- **The other side.** His card of 12:32 AM PST the same night made the named guns trophies, and the card of 2:03 AM named "HK-47's rifle, which you just made a trophy" in an option that he passed over.
- **Pick** (picked by the run that recorded his cards, 2026-12-27). The card of 2:03 AM speaks of droids. The rifle keeps its name as a trophy, and no droid is called HK-47.
- **The question for him.** May a trophy on the wall carry a famous old name, or do the names from the old games go from things too?

## Do the ship's guns spoil the drive inside the Rot's giant

- **One side.** His words of 2026-10-02 on the drive of an older ship that lies inside the giant: "you can't use ship weapons on the giant without harming it, making the fight much harder." (`design/truestore/his_words/words.jsonl`, ledger:OWNER:1790963785567080878:ownerSaid).
- **The other side.** His words of 2026-12-23, when he was told that two people with rifles kill the giant: "a mega giant should take ship level guns to kill." (`design/truestore/his_words/words.jsonl`, toolu_01KZVTvcfA4HA7sTnNiBJEMb#1).
- **Pick** (picked by the run that recorded his words, 2026-12-26). Both hold. The ship's guns kill the giant and spoil the drive. A crew that wants the drive whole needs weapons of that strength that it carries by hand or sets on the ground, and that is the harder fight.
- **The question for him.** Do the ship's guns kill the giant and spoil the drive, or is there no way to kill it that spoils the drive?

## Does a haboob drop its sand behind a wall

- **One side.** His card of 2026-12-21: ash leaves the sheltered side of a wall clear, "like sand", so that a wall keeps a yard clear (`design/truestore/his_words/words.jsonl`, toolu_01VDoTWQiYeYuVCQLYoQZfJr#3).
- **The other side.** His words of 2026-12-26 on the haboob: things "get stuck in the vortices and lees, gathering in piles that way. The same way the sand should get "dropped" in the vortices and anywhere the wind is forced to bend." (`design/truestore/his_words/words.jsonl`, S20261226T182237Z-9fd7).
- **Pick** (picked by the run that recorded his words, 2026-12-26). The later words rule for a haboob: it drops sand and loose things in the lee and at every bend of the wind. In ordinary wind the sheltered side stays clear, for sand and for ash.
- **The question for him.** Does a wall stop protecting the yard behind it only in a haboob, or in every storm?

## Do the war machines of the Rakata have legs

- **One side.** His words of 2026-12-23: the machines that the Cathedral's mind made for the war "are both the old line items AND old mechanoids, warspiders, warwalkers, etc." (`design/truestore/his_words/words.jsonl`, concept:Warscar/WORDS:76.0).
- **The other side.** His card of 2026-12-25 for the war machines that stand opened behind the walls: "Hovering slab and sphere", a body with no legs and no face (`design/truestore/his_words/words.jsonl`, toolu_013DN6hBZpncbNRbNXux4sBd#1).
- **Pick** (picked by the run that recorded his words, 2026-12-26). Both kinds exist. The machines behind the walls are the hovering slabs; the dead mechanoids that lie in the Warscar are the walkers and spiders of the mechanoid kind.
- **The question for him.** Do walkers and spiders still lie in the Warscar, or is every war machine there a hovering slab?

## Does a crew that puts out the tribes' fire break the truce

- **One side.** His words of 2026-09-02 on the desert tribes and their wall of fire: "If the players try to put out the fire they become hostile." (`design/truestore/his_words/words.jsonl`, concept:Factions/WORDS:139.w1).
- **The other side.** His card of 2026-12-18: "Hostile, sacred truce", where a rite party in the Pyrelands fights only to defend its fruit (`design/truestore/his_words/words.jsonl`, concept:Pyrelands/WORDS:15.0).
- **Pick** (picked by the run that recorded his words, 2026-12-26). Both hold. The truce covers a crew that leaves the fruit and the fire alone; a crew that puts out the tribes' own fire breaks it.
- **The question for him.** Does a crew that puts out a fire that threatens its own home break the truce too?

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
- `design/Jawa/worldbuilding/ashfall_research_base.md` put the Helix's base on a peak of the Contagion. The base went to the Spire on the Forge (the same words). His words of 2026-12-26 then took it out of the tower: the Helix are "already on the Forge studying the machines and  trying to enter the Spire". Its section 3 now says so.
- `design/Jawa/cathedral_concealment_arc_spec.md` let the descent show only that the Cathedral is alive and vast (his card of 2026-09-12 on what the reveal discloses). His words of 2026-12-24 have Archon tell the crew there of the Spire's true nature and the history of the war. The spec and `biome_rust_cathedral.md` now say so.
- `the_ship.md` and four lore files said that the ship was an "initiator" that made this world habitable, that its first purpose still runs, and that every ruin is its own people's work. No words of his say it. His words of 2026-12-24, 8:06 PM PST: "This is part of the false history you keep making!" His older word of 2026-09-11, "The SHIP was terraforming", stands against "factory ship" of 2026-12-24; his words of 2026-12-28 settle it: the ship is of an early fleet of terraforming projects, sent to seed the worlds (`the_ship.md`). `audit_2026-12-24_ship_history.md` has every claim.
- `biome_warscar.md`, the Warscar plan (`/home/mandrake/hansolo/concepts/Warscar/BIOME_4.md`, section 5) and the texts of three things of the Rust Cathedral mod said that the builders' metal still mends itself. His card of 2026-12-25, 7:09 PM PST: "I had intended the metal to require special field emitters that caused its smart behavior and healing". `the_ship.md`, "Its metal and the emitters", has the rule.
- `the_ship.md` held one open case: the ship "is a little self-repairing of its own" from its early flights (his card of 2026-12-23), but its self-repair "comes late" (2026-09-20) and needs emitters that it must first remember (2026-12-25). His answer of 2026-12-26, 12:21 AM PST, settles it: "The ship must remember how to do this... Then the ship builds the emitters that fill the smart metal with energy to let it heal." So nothing aboard heals before the emitters, and the words of 2026-12-23 no longer hold as a reason. The milder cost of a later flight stays. The proposal that the repair wakes when three factory modules run is gone from the page (`/home/mandrake/hansolo/concepts/ShipRestoration/ANSWERS.md`).
- The same answer said that the ship builds the emitters. His card of that evening: "The emitters become one of the Wrecked Machines to study and reclaim." The newest words win: they are found and reclaimed, and the ship builds none. `the_ship.md`, `the_urns_and_the_ships_memory.md`, `technology_and_arms.md` and `06_the_ship.md` say so.
- `biome_contagion.md` held a place open for whatever would stand where the five sealed vessels stood. His card of the evening of 2026-12-26: "Two sights are enough." Nothing takes their place.
- `the_story.md`, `ways_to_win.md`, the routes page of the Chill and four plans held Archon's bomb as a small clean wound that spares the lake (his card of 2026-09-27), the keeper of the War Lab's key as a machine that does not care who takes it (his card of 2026-10-10), and a sample from the lab that the clan can carry home (a design of agents). His words of 2026-12-26 replace all three: "a huge crater where the Chill used to rest", "the military-mind that remains there with the access key", and "the ship would actually refuse it at a distance". `the_road_to_the_war_lab.md` has each pair with its dates.
- `the_road_to_the_war_lab.md`, `the_story.md`, `ways_to_win.md` and seven older design files said that Archon's bomb uncovers the War Lab, that the ship's strike and the way in are two choices, or that to take the old drive is the way to win. His cards of the evening of 2026-12-26: "The bomb should destroy the place completely and is the wish of archon", and to go for the star drive starts "the release on the world". The pages now say so.
- `deep_history.md`, `factions.md`, `canon.yml` and two lore files put the threat of the Helix ("I will learn from what destroyed you") after the Reclamation. His card of 2026-12-26, 8:34 PM PST, puts it into the battle, where it makes the Rakatans open fire. The pages now say so.
- `design/Jawa/divine_satiation_engine.md` (section 7) and `design/Jawa/reconciled_lore/06_the_ship.md` gave the ship ghosts, the holograms of its old crew. His card of 2026-12-26, 8:47 PM PST: "No ghosts at all". Both files now say so.
- "Does the ship land at a town" was an open case: his words of 2026-09-02 ("they walk in from afar") stood against his words of 2026-10-02 (the ship should land properly in a settlement and not be seen as attacking). His card of 2026-12-24, 2:39 PM PST, settles it: "It has to be that the place supports all options depending on how they think of you and the plans of the Jawa." `factions.md` states it.
- "How fast the burnt grass grows back" was an open case: "fully grow within 1 day" (2026-09-14) stood against "within about a week". His cards settle it: "Yes, wet means fast" (2026-11-08: two to three days after a black rain, slow on dry ash) and "Reword both" (2026-11-17: burnt ground is green again within about a week). `biome_pyrelands.md` states both.
- "How many live aboard" was an open case (3 to 8, or a cap of 5 to 7). His card of 2026-12-24, 2:40 PM PST, settles it: "No limit", a clan that grows as far as the ship can feed it (HanSolo `concepts/Droidworks/ANSWERS.md`). The start has six.
- `biome_rust_cathedral.md` and `design/Jawa/reconciled_lore/03_deep_history.md` said that the Cathedral's mind grieves for the war that was lost (his card of 2026-12-23). His words of 2026-12-26: "All it feels now is utter hatred of the ancient enemy". Both now say so.
- "Was the first launch meant" was an open case: a quiet heist (his card of 2026-10-10) stood against "supposed to immediately launch the ship to steal it" (his card of 2026-12-20). His card of 2026-12-26, 10:40 PM PST, settles it: "No, the ship woke by itself". The clan came to strip it. `the_story.md` and `the_game.md` state it. The alarm, the few hours and the launch by the player stay.
- "Do old guard machines stand in the tower of the Forge" was an open case. His answer of 2026-12-26, 11:56 PM PST, was put against that very option, and he did not take it, so "No guards" (his card of 2026-12-24) stands for machines too. `the_story.md`, "The tower", states it.
- `the_story.md`, `factions.md`, `biome_contagion.md`, `ways_to_win.md` of HanSolo and five lore files had the Helix live and study inside the Spire. His words of 2026-12-26: "I was in error. The Helix is not already in the Spire." They are on the Forge and come in after the players. The pages now say so. Who the first Helix is that a crew can bring out of the tower (his cards of 2026-12-24) is open since then.
- `deep_history.md` held three points of the Reclamation as open. His cards of 2026-12-26, 10:40 PM PST, settle them: living captives only if the clan protected the Helix; the wave strikes everybody once; a Jawa that surrenders to a maker is gone for ever. A design page of HanSolo had such a Jawa escape; it now says for ever.
- `the_road_to_the_war_lab.md` held as PROPOSED that a bomb after the star drive comes too late and that the crew sees it at once. His words of 2026-12-26, 10:35 PM PST: "it will seem like it ends the enemy and all is well... but it will slowly be revealed that something has survived and escaped". The page now says so.
- "Is a droid's skill in a module or in a hand" was an open case: "modules and augmentation" (2026-11-28) and skills in "installed chips and plugins" (2026-12-23, 5:56 PM PST) stood against hands only (the same evening, 7:57 PM PST). His card of 2026-12-27, 12:08 AM PST, settles it: "A physical part". Hands, arms, tools and sensors carry all skill, and chips hold only the mind. `droids.md` states it.
- "The species of the Director of the Helix" was an open case: a Kaminoan (`faction_world_spec.md`) stood against an Arkanian (the kit page of the Factions build), and the game drew lots. His card of 2026-12-27, 12:32 AM PST, settles it: "An Arkanian". `factions.md` states it. The name of the Director is a new case above.
- `technology_and_arms.md`, `creature_normalization_doctrine.md` and the plan of the arms had health follow mass (his ruling of 2026-09-05). His card of 2026-12-27, 1:12 AM PST ("1+3"), sets it aside for how tough a beast is: "Twice the size is about three times the fight". The hide decides beside it. The pages now say so.
- `technology_and_arms.md` held Yayo's Combat as his open card C14. His card of 2026-12-27, 1:12 AM PST: "It goes, we rebuild its animations". It also said that no words of his were found for the five shots against advanced armour. They are his words of 2026-08-11, and the page now quotes them.
- `factions.md` had the clan see feuds at its door and did not say whether every meeting is a fight; it had paid raiders leave and did not say whether the clan may shoot at them. His cards of 2026-12-27, 12:32 AM PST: "Yes, always", and "A truce you can break by order".
- "Does a pulse of the magnetic spire also strike the clan's own ship" was an open case: "yours too unless shielded" (his card of 2026-12-24) stood against an option that he passed over on 2026-12-26. His card of 2026-12-27, 1:21 AM PST, settles it: "Ship safe, droids and camp not". `the_ship.md` and `biome_the_forge.md` state it.
- Three points were open on their pages since the night of 2026-12-26: when Archon warns the planet, what happens when the Helix win the key, and why the founders brought a mind core. His cards of 2026-12-27, 1:21 AM PST, settle them. `the_road_to_the_war_lab.md`, `biome_rust_cathedral.md`, `the_story.md` and `the_ship.md` state them.
- `design/Jawa/reconciled_lore/05_the_clan.md` said that a slave earns membership through love, with no word on the slave's people, and `04_factions.md` said that the Tribes are won by adoption. His card of 2026-12-28 says "We don't take non Jawa as crew." and "A Jawa would never survive the tusken ordeals". The lines, `jawa_clan.md` and `factions.md` now say so.

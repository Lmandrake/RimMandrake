# The Truestore: what is true in the game now, one page for each subject

The Truestore is the kept, correct reference pages of this game: when the truth changes, its page is rewritten. To send a fact here, say: "this needs to be represented in the Truestore".

Start here. Each page is short, says only what is true in the game, and cites the line it rests on. Read the page for your subject before you search the old design files; open an old file only when the page does not answer.

To find a fact, ask `./lore <question or name>` at the root of the repository. It searches these pages, his own words and the design pages at once, finds a thing by its other names and by meaning, and prints what is true now first, each line with its source. The names and links of the things stand in `names/names.jsonl`.

**To write a fact, never edit a page.** Each fact is one record in `facts/<page>.jsonl`, and a page is printed from its records: `./lore fact add <page.md> --under "<heading>" "<statement>" --his <id>`, `./lore fact replace <page.md>:<line> "<new statement>" --his <id>`, `./lore fact drop <page.md>:<line> --why "<why>"`. The command shows the facts that stand near the new one on every page before it writes, so that a new word replaces the old one. For a larger rewrite, edit the page and run `./lore fact adopt <page.md>`, which asks the same.

How to read a page:

- A statement marked **RULED** rests on the user's own words or on a shipped fact. A statement marked **PROPOSED** is a design that he has not approved: build nothing on it as if it were settled.
- A statement marked **DELEGATED** is a pick that the Conductor took for the user, with its date. Build on it. It is not the user's ruling, and the user may change it.
- A section with no mark at its head is RULED; a PROPOSED or DELEGATED statement always carries its mark.
- Each fact has one home. A page points to another page instead of repeating it.
- `python3 src/RimMandrake/Utils/truestore_page.py check` goes red when a cited line has changed. Read a red page beside its source and correct the fact with `./lore fact`, which pins the page; when the statement is still right, `truestore_page.py pin <page>` records what each cited line says now.
- A design page that no longer says what is true has left the live files. A key `old-designs:<path>` names it at the git tag `old-designs`; `./old-designs show <path>` prints it, and `./old-designs find WORD` searches there. Take no fact from it that a page here contradicts.
- `OPEN_BUT_ANSWERED.md` lists what each OPEN line asks, and which of them his words had answered in part (2026-12-28).
- Where two sources disagree and no ruling settles it, the case is in `OPEN_CONFLICTS.md` with both sides and a pick. A page never chooses silently.
- No page tells how the game is built, which mod holds what, or what state a build is in.

**His own words** stand beside the pages, whole and dated, the newest first: `his_words/<page>.md` for each page, and one file for each subject that has words of his and no page yet (the table "His words with no page of facts" below). Read them with the page. When a page or a plan says otherwise than his newest words, his words hold: correct the page. A new message or card answer of his gets its place there with `python3 src/RimMandrake/Utils/truestore_words.py owed` and `place`; never edit a file of `his_words/` by hand.

State of a page: **written** (the file exists and its check is green) or **owed** (not written yet).

## The spine

| page | subject | state |
|---|---|---|
| `the_game.md` | What the player plays: the premise, the loop, the pillars, the three pressures, how the game ships, how it ends | written |
| `the_world.md` | Ash'karr and its one sun: the lock, heat and cold, water, fire, the day side, the terminator, the night side, the start site | written |
| `the_story.md` | The story from the first launch on: the opening, the arcs, the dungeons, the one tower (the Spire, which is the Forge's Tall Tower), the gate, the quests | written |
| `the_road_to_the_war_lab.md` | The road to the War Lab in order: Archon's offer, the codes, the war mind of the Spire and its key, the scouting, the bomb, the scan, the three ends, the door; every way to open the Chill; the bomb on a settlement; his words, what is open and what agents made up, kept apart | written |
| `ways_to_win.md` | Every way to win the game and every way off the planet: what the clan does, what it costs, how it ends, and how far his word stands behind it | written |
| `deep_history.md` | The Rakata, the Assailant, the war, the sleepers, the vaults, the Forgotten Arsenal, the urns | written |
| `jawa_clan.md` | The Jawa clan: its people, its society and its faith | written |
| `nine_gods.md` | The nine gods and the Narrator: who they are, what they want, how their favour shows | written |
| `the_ship.md` | The Utinni: what it is (a factory ship and a wreck), its mind, whose will it is, its factory pieces, what it remembers, its flight; each RULED line cites his own words | written |
| `the_urns_and_the_ships_memory.md` | The tale of the urns, told as one road: the burned libraries, the art on ten thousand urns and its second reading, the urn reader and its five stages, what the ship forgot and how it comes back, and what comes with it: the works, the great parts, the emitters | written |
| `factions.md` | The thirteen factions and the peoples in them: who they are, what they hold, how they treat the clan and each other | written |
| `droids.md` | Droids: the five states, the shop, the brain, capture, the restraining bolt | written |
| `technology_and_arms.md` | The laws of harm, ion, weapons, turrets, explosions, the Force, research, wrecked machines | written |
| `trade_fuel_and_water.md` | What the clan lives on: trade, slaves as goods, fuel and its paths, water, food | written |
| `geysers_and_vents.md` | Where steam geysers, sulfur spouts, hot springs, green gas and ancient vents stand, and why: the rule, and one row for each biome | written |
| `creatures.md` | What is true of every creature: one home, true size, flight, what can be eaten, names, watchers | written |
| `biomes_overview.md` | What is true of every biome: how many, what each owes, what he switched off (where a biome sits is on its own page) | written |

## The biomes

One page for each of the 27 biomes of the painted world, and one for the Lantern Deeps, which lie underground and are not on the painted world. Each gives the user's line for the experience, where the biome sits, what a crew meets there, why the ship comes, what he switched off, and what is only proposed.

| page | biome | state |
|---|---|---|
| `biome_stillsand.md` | The Stillsand, the deep desert and the start of the game | written |
| `biome_long_shade.md` | The Long Shade | written |
| `biome_leaning_scrub.md` | The Leaning Scrub | written |
| `biome_wastes.md` | The Wastes | written |
| `biome_blue_desert.md` | The Blue Desert | written |
| `biome_cracked_lands.md` | The Cracked Lands | written |
| `biome_weeping_stones.md` | The Weeping Stones | written |
| `biome_pyrelands.md` | The Pyrelands | written |
| `biome_the_forge.md` | The Forge | written |
| `biome_rust_cathedral.md` | The Rust Cathedral, the place and the mind in it | written |
| `biome_warscar.md` | Warscar | written |
| `biome_the_scald.md` | The Scald, the boiling sea | written |
| `biome_greentide.md` | The Greentide | written |
| `biome_fever_wood.md` | The Fever Wood | written |
| `biome_miasma.md` | The Miasma | written |
| `biome_the_sump.md` | The Sump | written |
| `biome_webwork.md` | The Webwork | written |
| `biome_cauldron.md` | The Cauldron | written |
| `biome_contagion.md` | The Contagion | written |
| `biome_twilight_sea.md` | The Twilight Sea | written |
| `biome_grey_sea.md` | The Grey Sea | written |
| `biome_the_rot.md` | The Rot | written |
| `biome_gelatinous_slime.md` | The Slime | written |
| `biome_lantern_deeps.md` | The Lantern Deeps | written |
| `biome_the_chill.md` | The Chill, the hydrocarbon sea, and its crater | written |
| `biome_sleeping_ice.md` | The Sleeping Ice | written |
| `biome_abyss.md` | The Abyss | written |
| `biome_auroral_umbra.md` | The Auroral Umbra | written |

## His words with no page of facts

| file | subject |
|---|---|
| `his_words/digging_water_and_pits.md` | Canals, trenches, pits, bridges, moats, pumps, mud (FlowWorks) |
| `his_words/cords_pipes_and_hoses.md` | Power cords, pipes and hoses (Gimme Some Slack) |
| `his_words/fire_smoke_and_ash.md` | Fire, embers, smoke and ash (Ignition) |
| `his_words/art_and_look.md` | The style of the art, size, draw order, shading, outlines, the look of machines and plants |
| `his_words/faces_hair_and_clothes.md` | Heads, faces, bodies, hair, garments on people |
| `his_words/sound.md` | Sound and music |
| `his_words/weather_and_moving_sand.md` | Weather, wind, storms, Moving Dunes |
| `his_words/homes_and_furniture.md` | Small Things, rooms, storage, workbenches, work animations |
| `his_words/graffiti.md` | Graffiti |
| `his_words/voice_of_the_texts.md` | How the texts of the game are written |

## Beside the pages

| file | what it is |
|---|---|
| `OPEN_CONFLICTS.md` | Each case where two sources disagree and no ruling settles it: both sides, and the pick the pages use until he rules |
| `TRIAL_2026-12-23.md` | The trial of the first page against search over the files |
| `COMBED.md` | What the comb of 2026-12-24 read: one line for each lore document, with its verdict and how it was read |
| `one_home.json` | Which place owns which mark (radiation, heavy metals, war pollution, nanotech, the boiling pot, steam), and each design file of a biome that stays outside the Truestore, with the reason. `src/RimMandrake/Utils/one_home.py check` reads it at every landing |
| `TRUESTORE_CARDS.md` | The questions that the comb put to the user, each with its options and a pick |

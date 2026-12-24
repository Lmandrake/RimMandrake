# The canon pages: what is true in the game now, one page for each subject

Start here. Each page is short, says only what is true in the game, and cites the line it rests on. Read the page for your subject before you search the old design files; open an old file only when the page does not answer.

How to read a page:

- A statement marked **RULED** rests on the user's own words or on a shipped fact. A statement marked **PROPOSED** is a design that he has not approved: build nothing on it as if it were settled.
- A section with no mark at its head is RULED; a PROPOSED statement always carries its mark.
- Each fact has one home. A page points to another page instead of repeating it.
- `python3 src/RimMandrake/Utils/canon_page.py check` goes red when a cited line has changed. A red page is read again beside its source, corrected, and pinned again.
- Where two sources disagree and no ruling settles it, the case is in `OPEN_CONFLICTS.md` with both sides and a pick. A page never chooses silently.
- No page tells how the game is built, which mod holds what, or what state a build is in.

State of a page: **written** (the file exists and its check is green) or **owed** (not written yet).

## The spine

| page | subject | state |
|---|---|---|
| `the_game.md` | What the player plays: the premise, the loop, the pillars, the three pressures, how the game ships, how it ends | written |
| `the_world.md` | Ash'karr and its one sun: the lock, heat and cold, water, fire, the day side, the terminator, the night side, the start site | written |
| `the_story.md` | The story from the theft on: the opening, the arcs, the dungeons, the quests | written |
| `deep_history.md` | The Rakata, the Assailant, the war, the sleepers, the vaults, the Forgotten Arsenal, the urns | written |
| `jawa_clan.md` | The Jawa clan: its people, its society and its faith | written; its history and gods sections move to `the_story.md`, `the_ship.md` and `nine_gods.md` when those are written |
| `nine_gods.md` | The nine gods and the Narrator: who they are, what they want, how their favour shows | owed |
| `the_ship.md` | The Utinni: its two names, its mind and memory, its features, its factory, its flight, what a landing costs | owed |
| `factions.md` | The thirteen factions and the peoples in them: who they are, what they hold, how they treat the clan and each other | owed |
| `droids.md` | Droids: the five states, the shop, the brain, capture, the restraining bolt | owed |
| `technology_and_arms.md` | The laws of harm, ion, weapons, turrets, explosions, the Force, research, wrecked machines | owed |
| `trade_fuel_and_water.md` | What the clan lives on: trade, slaves as goods, fuel and its paths, water, food | owed |
| `creatures.md` | What is true of every creature: one home, true size, flight, what can be eaten, names, watchers | owed |
| `biomes_overview.md` | What is true of every biome, and where each of the 27 sits on the planet | owed |

## The biomes

One page for each of the 27 biomes of the painted world, and one for Warscar. Each gives the user's line for the experience, where the biome sits, what a crew meets there, why the ship comes, what he switched off, and what is only proposed.

| page | biome | state |
|---|---|---|
| `biome_stillsand.md` | The Stillsand, the deep desert and the start of the game | owed |
| `biome_long_shade.md` | The Long Shade | owed |
| `biome_leaning_scrub.md` | The Leaning Scrub | owed |
| `biome_wastes.md` | The Wastes | owed |
| `biome_blue_desert.md` | The Blue Desert | owed |
| `biome_cracked_lands.md` | The Cracked Lands | owed |
| `biome_weeping_stones.md` | The Weeping Stones | owed |
| `biome_pyrelands.md` | The Pyrelands | owed |
| `biome_the_forge.md` | The Forge | owed |
| `biome_rust_cathedral.md` | The Rust Cathedral, the place and the mind in it | owed |
| `biome_warscar.md` | Warscar | owed |
| `biome_the_scald.md` | The Scald, the boiling sea | owed |
| `biome_greentide.md` | The Greentide | owed |
| `biome_fever_wood.md` | The Fever Wood | owed |
| `biome_miasma.md` | The Miasma | owed |
| `biome_the_sump.md` | The Sump | owed |
| `biome_webwork.md` | The Webwork | owed |
| `biome_cauldron.md` | The Cauldron | owed |
| `biome_contagion.md` | The Contagion | owed |
| `biome_twilight_sea.md` | The Twilight Sea | owed |
| `biome_grey_sea.md` | The Grey Sea | owed |
| `biome_the_rot.md` | The Rot | owed |
| `biome_gelatinous_slime.md` | The Slime | owed |
| `biome_lantern_deeps.md` | The Lantern Deeps | owed |
| `biome_the_chill.md` | The Chill, the hydrocarbon sea, and its crater | owed |
| `biome_sleeping_ice.md` | The Sleeping Ice | owed |
| `biome_abyss.md` | The Abyss | owed |
| `biome_auroral_umbra.md` | The Auroral Umbra | owed |

## Beside the pages

| file | what it is |
|---|---|
| `OPEN_CONFLICTS.md` | Each case where two sources disagree and no ruling settles it: both sides, and the pick the pages use until he rules |
| `TRIAL_2026-12-23.md` | The trial of the first page against search over the files |

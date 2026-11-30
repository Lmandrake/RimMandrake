# RIMMANDRAKE_CENSUS_OLD_RULINGS_EACH_CARRIED_TO_ITS_HOME

The owner's older rulings about the world live in old design files, and nothing shows which of them the project of
today still carries. On 2026-11-30 his ruling on the planetary wind (R4 of
`design/Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md`) was found bare: the ruling said that the world
definition must carry it, and the world definition did not; the canon file had no entry; one design text and the default
of Moving Dunes contradicted it. His words that day: "I am nervous that we just found bare canon that I had worked hard
on that appears to be 'not up to modern snuff.' Those old canon docs are important. How can we elevate them to proper,
modern project incorporation? That file you found is likely one of many that have similarly refined, important concepts
we will need."

This ticket is the first step only: a census. It measures the size and finds each bare ruling. It moves no ruling and
changes no design text.

## spec

Measured on 2026-11-30: `design/Jawa/` holds 418 markdown files, and 296 of them match a loose search for his words or
a ruling mark. The ledger's first owner event is of 2026-09-24, so `owner_rulings.py` cannot find a ruling older than
that date. The Designer's role file names canon only for creature names.

Scope, in this order:

1. The files that are lists of rulings: `design/Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md`,
   `design/Jawa/droid_ruling.md`, `design/Jawa/mods/mod_config_rulings.md`,
   `design/Jawa/research_review/droid_and_saber_rulings.md`, `design/RimMandrake/mod_audit/OWNER_RULINGS.md`,
   `design/RimMandrake/world_remake_2026-10-19/13_owner_rulings_2026-10-19.md`,
   `design/RimStarWars/canon_herd_lore/canon_herd_rulings.md`.
2. `design/Jawa/worldbuilding/` and `design/Jawa/reconciled_lore/`.
3. The other files of `design/Jawa/`.

Not in scope: `design/RimMandrake/standing_rulings.md`, `design/RimMandrake/biome_rulings.md`, `GUIDING_PRINCIPLES.md`,
`design/concepts/` and `design/specs/` (the homes of today), and the ledger.

For each ruling of his in scope (his words, or a statement marked as his ruling), one row of `rulings.csv`:

- the file and the line; the date of the ruling; his words (the first sentence, word for word);
- the subject: world physics, water, biome, creature, faction, history and lore, ship and campaign, technology,
  art, process;
- what the ruling says it amends or owes, if it says so;
- the home of today that holds the ruling, with its place: the world definition
  (`design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md`), `infrastructure/state/canon.yml`, `GUIDING_PRINCIPLES.md`,
  `design/RimMandrake/biome_rulings.md`, a mod's `design/concepts/<Mod>/design.md`, or none;
- one status:
  - CARRIED: a home of today states the ruling;
  - BARE: only the old file states the ruling;
  - CONTRADICTED: a text or a code file of today says otherwise (name the file and the line);
  - REPLACED: a later ruling of his changed it (name that ruling);
  - SLEEPS: the ruling is about faction work or other work that he has put to sleep.

Do not judge whether a ruling is good. Do not repair a text. Do not start faction work: a faction ruling gets its row
and the status SLEEPS or CARRIED.

## verify

- The outcome check of this ticket is `python3 design/specs/2026-11-30-old-rulings-census/old_rulings_census_accept.py`. It is red
  today (no `rulings.csv`), and its `--selfcheck` passes a good census and catches five planted faults. Do not change
  the checker to make a census pass: a fault in the checker is a finding, written on the page.
- `rulings.csv` has this header, in this order: `file,line,date,words,subject,amends,home,home_place,status,note`.
  `file` and `home` are repo paths. `words` are his words as the file holds them at `line`. `subject` and `status` are
  the words of the lists in `## spec`. The note of a CONTRADICTED or REPLACED row names what contradicts or replaces.
- `one_page.md` states `files in scope: N` and `files read: N`. N is the count of markdown files under `design/Jawa/`
  plus the lists of rulings outside it.

## criteria

- `design/specs/2026-11-30-old-rulings-census/rulings.csv` and `one_page.md` in the same folder.
- `one_page.md`: the counts by status and by subject; each CONTRADICTED row in full; the BARE rulings that FlowWorks,
  Pyrelands and Ignition would read first; what could not be read and why.
- `./publish` prints PUBLISHED. Close this item with the sha of the commit that lands the page.
- Level that is enough: each file in scope read once, one row for each ruling. Stop there. A doubt about a row is one
  word in its row, never a ticket.

## refs

file: design/Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md
file: design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md
file: infrastructure/state/canon.yml

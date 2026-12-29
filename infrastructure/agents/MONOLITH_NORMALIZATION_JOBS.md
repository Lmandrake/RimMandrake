# Monolith, job 3: normalize the whole game, one Opus 5.5 designer for each field

The user, Dec 28 2026, 10:51 PM PST: "Please go ahead and start any other whole game normalization runs required on Monolith now in the same manner. It's working very well, I'm pleased. For example, Faction equipment kits: what weapons, what armor, what clothing, what other equipment, silver, and anything else that the Factions need. Then there's the Star Wars racial definitions vs. racial distribution vs factions vs. religions/beliefs. Anything and everything like this, the normalizations of the whole game perspective. Start Opus 5.5 runs on this on Monolith and do the best you can. We can always tweak later using Fable if we need to. Take liberties and try even when you feel incomplete, I can always come back to it later. Let them run overnight while we test Archmagi's memories offline. Let the current damage/armor normalization run continue overnight too, expecting no contact with Archmagi. I authorize this."

## Do this first, before 11:45 PM PST

1. **Archmagi (the home desktop that holds the game) goes off at about midnight and stays off until morning.** HanSolo in this page is the repository Lmandrake/HanSolo; "the balance job" is `MONOLITH_BALANCE_JOB.md`, already running on Monolith. Fetch now whatever a job needs from it and Monolith does not hold. The def capture `2026-12-27T18-04-26Z` is on Monolith already, because the balance job uses it. After that, work only from Monolith's disk and GitHub. No job waits for Archmagi, asks it anything or stops because it is silent. The Conductor's answers come in the morning.
2. **The balance job goes on** in its own loop. Drop a note in its inbox: Archmagi is off tonight, and Fable's attack is already on `THE_FIGHT.md`.
3. **Start the jobs below** as you started the balance job: a detached loop each, fresh Opus 5.5 sessions at high effort until `DONE` or `STOP`, its own state folder with `PROGRESS.md` and `inbox/`, its own sparse HanSolo clone, one mind that decides and helpers that only read, count and draw.
4. Write in `MONOLITH_REPORT.md` which jobs run, and the account reading.

**How many at once.** Start the first two now, and the others as soon as those two have read their sources. The account ends on Dec 31 and what is left then is lost, so use it. Read the account every hour. When it cannot carry all jobs to their first full table, stop the lowest in this list first, at a pushed state. The balance job and the first two are the last to stop. The lore mending of `MONOLITH_LORE_JOB.md` ranks after the jobs of this page.

## The jobs, the most wanted first

### FACTION_KITS: what every person of every people wears, carries and owns
For each person kind of the thirteen peoples, the leaders, traders, caravans, guards, slaves and prisoners included: weapon, armour, clothing, headgear, tools, medicine, food and drink, drugs, implants, grenades and trinkets, animals and vehicles, and silver. Then for each people: what stands and lies in its homes (turrets, shields, stores), what its traders bring, what a crew loots from its dead, and what it will never let go.
- The test of a kit: a player who sees one figure knows the people, the rank and the danger before a name shows. Rich and poor differ inside one people. Nobody is naked by mistake, and nobody owns a thing that the budget of the kind cannot buy.
- Clothes fit the place: the heat, the sea floor, the dark, the dust.
- Start: HanSolo `concepts/Factions/kit/` (a page for each people, `proposed_kinds_*.json`), `concepts/Factions/ANSWERS.md` and `GARMENTS_WEARERS.md`, the newest build in `runs/Factions-20261223T230032Z`, `concepts/Balance/pass_2026-12/tables/kinds.csv` of the running balance job, `design/truestore/factions.md`.

### PEOPLES_AND_FAITHS: who they are, where they live, what they believe
Four tables that must agree with each other:
- **Each race:** body, size, health, age, heat and cold, senses, food, skills, the one feat that a human cannot do, the price it pays, names, voice. A race differs from a human in ways that a player notices in one fight and in one day of work.
- **Which race lives with which people,** with shares by rank. The user's own table wins over all prose: `race_faction_assignment.prefill.json` (`design/truestore/factions.md` cites its path; if it left the tree, `./old-designs find race_faction_assignment`).
- **What each people believes:** the faith's precepts, rites, roles, clothes, foods, what it honours and forbids, and how it judges the clan's deeds. On a world with one face always to the sun, each faith is a position on the sun's light (`design/truestore/factions.md:9`). Every precept must be one that the people's own kits, food and trade can keep.
- **Who hates, tolerates and trades with whom,** by race, people and faith.
- Start: HanSolo `concepts/Peoples/` (his answers of Dec 28; only Jawas are crew, any other person aboard is a slave), `concepts/JawaPeople/`, `design/truestore/factions.md` and `nine_gods.md`, and in RimMandrake the old pages `faction_religions_spec.md` and `faction_roster_v2.md` through `./old-designs`.

### ECONOMY: what everything costs, who sells it, and where the silver goes
Every price in the game by one law: materials, food, water, fuel, medicine, drugs, clothes, art, slaves, droids, animals, salvage, ship parts, stolen goods, quest rewards. Who sells and buys what and where; what silver a clan earns and spends in a season at each stage; what is always scarce; no trade loop that prints silver. Weapon and armour prices are the balance job's.
- Start: `design/truestore/trade_fuel_and_water.md`, HanSolo `concepts/Bazaar/` (`DIGEST_Prices.md`, `ANSWERS.md`), `concepts/Cuisine/`, the ticket `ECONOMY_TRADE_SWEEP_1`.

### LIVING_WORLD: every creature and plant, apart from the fight
For each creature: size, hunger, growth, breeding, herd, wildness, taming, training and work. Then what its body yields, how often each biome shows it, and what it does to the others there. Each biome's food web must feed itself for a year. Each plant: growth, yield, light, soil, use. A biome's nuisances are felt and never tedious. The giants stay a centrepiece. Hide, health and blows are the balance job's.
- Start: `design/truestore/creatures.md` and the biome pages, HanSolo `concepts/Bestiary/`, `concepts/ECOSYSTEM_GUIDE.md`, `concepts/Gardens/`, the ticket `BIOME_NUISANCE_NORMALIZATION_1`, `creature_normalization_doctrine.md` through `./old-designs`.

### THREAT_AND_PROGRESS: how danger and the clan grow together
Raids, visits, events, quests and rewards on one time line, with how often each comes and what it asks. The pillar is his: enemies grow more dangerous by what they can do, never by bigger numbers. With it the order in which technology opens: what is common, what a people holds, what only the Jawa know and what only the ship gives. Work, power and build costs of what the clan makes. Simulate a campaign's first years: no dead season, no wall that nobody passes.
- Start: `design/truestore/the_game.md`, `ways_to_win.md` and `the_story.md`, HanSolo `concepts/Factions/DIGEST_Raids.md` and `concepts/WAYS_TO_WIN.md`, the tickets `TECHPRINT_FACTION_GATING_1` and `EMPIRE_ESCALATION_LADDER_1`.

### Anything else of this kind
When you find a whole-game table that no job owns (stuffs and materials, medicine and sickness, furniture and beauty, droids at work, for example), add it to the nearest job, or start one more job when all five run well.

## The seams: one owner for each number
The jobs share people and things, so a number with two owners would be set twice. Each job reads the others' tables from main at the start of each session and never edits them.

| what | owner |
|---|---|
| damage, piercing, armour, hide, health of beasts, weapon and armour price | the balance job |
| which kind of person carries and wears what, and its silver | FACTION_KITS (it takes over `kinds.csv` when the balance job has pushed its last version; until then it writes its own table and lists each difference) |
| race, body, share of races, faith, relations | PEOPLES_AND_FAITHS |
| every other price, trader stock, reward value | ECONOMY |
| creature and plant life, how common, yields | LIVING_WORLD |
| timing, raid makeup, research order, build costs | THREAT_AND_PROGRESS |

A job that needs another owner's number changed writes one line in `SEAMS.md` of that job's folder: what, why, the number it wants. The owner answers there. No job waits for an answer: it goes on with its own guess, marked.

## How each job works
- **Truth first.** What the user ruled stands. Ask `./lore` before you call a thing open; his newest dated words win. Faction work is allowed and wanted. Every DLC is present. Nothing from outside Star Wars and the user's own world, except where he kept it.
- **Take liberties.** Where nothing is ruled, choose the most fun answer that fits, mark it PICK with one line of reason, and go on. Never stop at a gap, and never ask him tonight.
- **Write the law, then the rows.** First what a player should feel. Then a law that gives each number. Then every row by the law, with each exception argued. Hand over a program that takes a new thing and prints its row, so the next beast, people or item needs no new pass.
- **Canon as expectation.** What a person who knows the films expects is a check that passes or fails.
- **Prove it.** Write down the patterns that you expect, then draw the graphs, then name each outlier. Simulate where a thing runs over time. Say `measured`, `simulated` or `guess` of each claim.
- **A fresh Opus with no part in the design attacks it.** Repair and attack again.

## What each job hands over
In HanSolo `concepts/WholeGame/normalization_2026-12/<JOB>/`:
- `THE_LAW.md`: at most eight pages that he reads with pleasure, the feel first.
- `look.html`: the graphs and tables to look at, each with two sentences.
- `QUESTIONS.md`: at most six, taste or story only, each with your pick.
- `tables/`, `tools/`, `ATTACK.md`, `SEAMS.md`.
- The change as patches on a branch `normalization-<job>` with offline checks. **Nothing goes into a mod on main, and no game runs.** He sees the pages first.

HanSolo's commit guard (`harness/lean.py`) refuses a new file until the message names the order. End those commit messages with the line: `Ordered: 2026-12-28, "Start Opus 5.5 runs on this on Monolith and do the best you can."`

Push each finished part, at least once an hour, because the account may end without warning. Write a milestone in `MONOLITH_REPORT.md` for each job: the law stands, the rows stand, the attack is answered, done. **By 8 AM PST on Dec 29 write there one short section FOR THE USER, THIS MORNING:** for each job, the three things worth his look, the page to open, and what is still thin.

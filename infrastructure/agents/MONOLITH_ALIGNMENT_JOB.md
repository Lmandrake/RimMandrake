# Monolith, job 4: close the gaps of the night, then draw the alignment graphs, the economies of the whole game

The user, Dec 29 2026, 9:38 AM PST: "I read the normalization report. It reads superbly, well done. I would like a few more graphs. All the animals in the game, by size vs number of shots to take them down, then by size vs. number of ion shots to stun them, then by size vs. average damage per hit (adding multiple attacks together if they have them), then by average damage vs. number of shots to take down, then animal size distribution vs. biome (matrix). Use MandrakeWorkflows, Visualize, and Data Art if you need to make these graphs supremely interpretable, clean, intuitive, and addressing the obvious normalization questions we'd ask in the game. Some of these will become canonical graphs that we use to track the game's status and identify issues (TBD). Consider other similar (this vs that) graphs that would help identify the key normalization considerations we just explored, or should next explore. Here's a few more to think about: weapon cost vs. average DPS, armor cost vs. damage absorbed. I also noted there were "known gaps." Many biome maps should be generated to study the biome distributions, reveal such gaps, and adjust them. Send this all as a ticket to monolith now. If it can close some of the gaps, go ahead and close those first, THEN produce these graphs for us. If there are obvious next steps, ask it to do those too. What I would like at the end of this process is a set of canonical "alignment" graphs that show me the whole series of "economies" in the game: damage economy, "credit" economy (silver), food production/consumption economies... all the loops in the game that can be expressed as unitless ratio's of relevant quantities that drive the game's experience."

Everything else on this page is the Conductor's, and you may improve on it. His words win.

## What he gets at the end

One page, `look.html`, in HanSolo `concepts/WholeGame/alignment/`. Its first picture is **the whole game at a glance**: one row for each ratio, grouped by economy, on one log scale. In each row: the target band, the base game's value as a grey mark, today's value, and the value after our patches. A row outside its band stands out. Below it come the canonical graphs, economy by economy, then a short list "what is out of line, worst first", with the thing's name and the mend.

It is an instrument and not a one-time picture. One command, `alignment.py`, reads a def capture and writes every table and graph again. It keeps each run, and says which rows crossed a band since the last run. He will use some of these graphs to track the game for months.

## Order of work

1. **Read the account first and write it in `MONOLITH_REPORT.md`.** It was near 20% last night, and what is left ends on Dec 31.
2. **Close the gaps below** that change a number in a graph. Close them in the order of how many rows of a graph each one moves.
3. **Generate the maps** (its own section). This can run beside step 2.
4. **Draw the graphs.** Start them by 10 PM PST tonight with the gaps closed so far. The danger this guards: the account ends and he has mends but no graphs. A gap still open is drawn as "not known", with its name, never as a zero.
5. **A fresh Opus with no part in the work attacks the page.** Repair, and attack again.
6. **The next steps** (last section), as far as the account carries.

Work as in job 3 (`MONOLITH_NORMALIZATION_JOBS.md`, §How each job works): detached loops, Opus 5.5 at high effort, `PROGRESS.md`, push at least once an hour. One mind owns the page. Two or three loops are enough: gaps, maps, graphs. The owners of numbers in §The seams of that page stay: mend a number in its owner's table and on its owner's branch, so that no number has two homes.

## The gaps of the night

From the section FOR THE USER, THIS MORNING, the laws and the attacks. Add those you find.

- **The fight simulator does not model** any stun, EMP, or ion on machines and droids. Vehicles and droid races are not validated. The ion graph needs this. It also matches 92 of 103 live counts, one short of its own bar: find the cause, and do not move the bar.
- **Balance:** the rancor's health, repeater stopping power, quality into hit points, armour wear, the rind coat.
- **Food:** ten biomes cannot feed their grazers. The Grey Sea, the Scald and the Twilight Sea have no wild plant that can be eaten.
- **The hunting and breeding model** fails on the base game's own forests. Mend it until those forests pass; only then judge ours with it.
- **Nuisances:** 18 of 32 biomes have none, and this makes the dead weeks in the campaign simulation.
- **Size mix:** 12 of 28 biomes hold less than half small life. Seven giants live in biomes too sparse to show them.
- **Beast classes:** a helper read them and only 22 rows were checked. Check all of them against their def text.
- **Kits:** 10 of 39 raid tiers have no kind; the Empire's caravan guards are still Royalty's; two buildings still sell to a trader at a profit.
- **`validate_patch.py`** has not run on the last living-world patch. Then load all six branches together, offline: two patches that set the same field of the same def are a fault to mend.

Where a gap needs a taste answer of his from a `QUESTIONS.md`, go on with the page's pick, mark it PICK, and make it one line to undo. Leave C# that nobody has written as a named gap.

## The maps

The user wants many real maps, because a commonality table is not what a player meets.

- **First the program, on paper maps.** Run the game's own spawning rule for each biome over many seeds, and draw the spread between maps, not only the mean.
- **Then real maps in a game with no picture** (SteveH1, SteveH2, NomadH1 to NomadH6). Start with 10 seeds for each of our biomes and for four base-game biomes as a control; add seeds only where the spread still hides the answer. For each map write: biome, seed, map size, each kind and its count, plants and their food, bare ground, open water, seconds to generate, and any red error.
- **How to reach a game:** over the connection that Monolith opens to Archmagi, from a clone of your own there. Claim with `python3 src/RimMandrake/rimflow/game_lock.py claim <Game> --for "biome maps"`, drive with the scene library (`scene.py help`), and release. Several games can run at once. Archmagi cannot open a connection to Monolith. If yours fails, push the finished program, write its one command in `MONOLITH_REPORT.md`, and the Conductor runs it here. Go on with the paper maps.
- **Today's game first, then the patched numbers** in a test list of its own. Nothing goes into a mod on main.
- **Compare paper with real.** Where they differ, the real map is right: mend the model.
- **Adjust** the biome rows that the maps show to be wrong, on the living-world branch, and run those biomes again.

## The graphs he named

Draw each for all animals of the game (LIVING_WORLD counted 859). Keep ours, the base game's and other mods' apart by one quiet mark. Colour carries one meaning on the whole page.

- **Size against shots to take down.** "Shots" needs a gun, so fix three yardstick guns: a common sidearm, the E-11 and one heavy weapon, with one named shooter and range. The E-11 is the main graph. Count hits needed, and show shots fired as well, because big beasts are easier to hit. Show down and dead apart.
- **Size against ion shots to stun.** Our own code gives flesh `0.03 x amount / size^2`, so ion on a big beast rises with the square of its size, and this is by design: ion is for machines, and stun bolts take flesh. Draw what he asked, then beside it the stun family on beasts and ion on droids, machines and vehicles. If a beast needs more shots than anyone would fire, say "ion does not stop this" and not a number like 900.
- **Size against damage per hit.** He asked for the sum of a beast's attacks: draw that as the main mark. A beast makes one attack at a time, so also show the average blow and damage per second, and name each beast where the sum tells a different story.
- **Damage against shots to take down.** The four corners are the story: glass cannon, sponge, harmless, boss. Name who sits in each, and whether its look and text promise that.
- **Size against biome, a matrix.** Rows are biomes ordered by a thing a player feels, columns are size classes. Show animals on a real map, with its spread, and the share. An empty cell must be seen as empty.
- **Weapon cost against average DPS**, at the range where the weapon is meant to fight, against bare flesh and against trooper plate. DPS alone hides piercing and range.
- **Armour cost against damage absorbed**, as the share of an E-11 bolt and of a slug stopped, over the whole body, with weight or slowness shown.

## The economies, as ratios

A ratio has no unit, and each has a plain meaning at 1. Use a few yardsticks everywhere, each written once with its source: one clan human (health, food a day, a day of work), one E-11 in average hands, one day's silver at each reach. Reach is the campaign stage of THREAT_AND_PROGRESS `THE_LAW.md` (0, the yard, to 5, the way out). This is a first list. Drop a weak one, add a better one, and join two that say the same.

| economy | ratio | what 1 means |
|---|---|---|
| damage | shots needed to stop a beast / shots you get before it reaches you | you stop it just at your feet. Perhaps the best single number of the fight |
| damage | its blow after armour / a clan human's health | one hit downs a person |
| damage | what a fighter costs in raid points / what it is worth in the simulated fight | the game's own price of danger is honest |
| damage | damage that armour stops / damage that comes in, each armour against each weapon family | nothing gets through |
| damage | days to heal after a usual fight / days between fights | the clan never recovers |
| silver | income of a season / its bill, at each reach | the clan just lives |
| silver | value of a product / value of what went in and the work | a loop: above it, silver is printed |
| silver | loot of a raid / what the fight cost you | a fight pays for itself |
| silver | weapon price / days of income, beside the danger it ends | what a better gun means in days of life |
| food | food that grows / food the grazers eat, each biome | the land just feeds its beasts |
| food | food from a day's work / food a person eats in a day, for each way to get it | a person feeds only himself |
| food | feed a kept beast eats / what it gives back in milk, meat, work and fight | a pet |
| water | water got at a stop / water used until the next | the tank is empty at landing |
| fuel | fuel gained at a stop / fuel that the next flight burns | the ship just moves on |
| time | days of research to an answer / days until the threat that needs it | the answer comes as the threat does |
| time | research that the ship does / research that the clan does, at each reach | the ship is as good a researcher as the whole clan |
| carrying | value of a hold full of a good / cost of the flight that moves it | trade in it is not worth the flight |
| power | power made / power used by a usual ship at each reach | the lights go out at the next machine |
| bodies | people gained in a season / people lost | the clan does not grow |

Then the thing that joins them: **an exchange table**, what one day of one person's work buys in silver, meals, water, fuel, healing and safety, at each reach. If one kind of work wins everywhere, the player has no choice to make, and that is the fault most worth finding.

**The ship is a researcher too.** The user, Dec 29 2026, 9:40 AM PST: "The ship itself will start to help do the research to help the Jawa climb the tech ladder as it grows smarter (Urns are gathered, some memory is rebuilt)". The campaign simulation of last night counts only the clan's research, so its days to each answer are too long late in the game. Add the ship as a second source that starts at nothing and grows with the urns read and the memory rebuilt. Propose the curve, marked PICK, and run the campaigns again. Draw the two sources stacked over the campaign, so that he sees when the ship begins to matter, and what a clan that skips the urns pays. How the ship's part is built is not designed: list it as a gap that needs C#.

Give each ratio a target band with its reason: the user's ruling, the base game's own spread, or a guess, and say which. Bands may differ by reach, because a young clan should feel poor. Do not flatten the game: a krayt out of every band is right. Such a thing is listed as **meant to be out**, with the ruling or reason, apart from the faults.

## How a graph is made

- Use the visual skills in `~/dev/MandrakeWorkflows/skills/`: `visual-intent` before drawing, `visual-encoding`, `visual-composition`, `visual-render-qa` on the picture at its final size, `visual-critic` at the end. For the at-a-glance picture use `visual-portfolio`: three really different drawings, then choose. Take from `~/dev/DataArt` only what makes a graph easier to read.
- The title of each graph is the question a player or designer asks ("Can I stop it before it reaches me?"). One sentence below gives the answer. One more says where to look for trouble.
- Draw the target band and the expected line first, then the points. Name on the picture only the outliers and a few beasts that everybody knows (bantha, womp rat, krayt, human). All other names appear on hover, and in a table that can be sorted.
- Log scales have plain numbers on them. Light and dark both work. The page needs nothing from the network.
- **The reader test:** a fresh reader sees only the picture and says what it shows and which thing is most out of line. If the reader is wrong, redraw the graph. Keep the answers in `READERS.md`.
- Mark each number measured, simulated or guess, as in job 3.

At most 15 graphs are canonical; the rest go on a second page, `more.html`. Name in `CANON.md` why each canonical graph earns its place, its band, and the source of its numbers. He has the last word on which stay.

## Acceptance

Run in `concepts/WholeGame/alignment/`. All fail today, because the folder does not exist.

- `python3 alignment.py build --capture <folder>` writes all tables, `look.html` and `more.html` with exit code 0. A second run on the same capture writes the same tables, byte for byte.
- `python3 alignment.py check` is red when: one of the seven graphs he named is missing; an animal of the capture is neither drawn nor listed with a reason; a ratio has no band, reason or source; a biome of ours has no map rows and is not listed as not measured; a value that is not known is drawn as zero.
- `python3 alignment.py check --selftest` breaks each of those on purpose, and sees red each time.
- `python3 alignment.py diff <run> <run>` names each row that crossed a band.

## Next steps, when the page stands

- Mend the ten worst faults that the graphs show, in their owners' tables and on their branches. Build again, and show before and after.
- Write `LOAD_ORDER.md`: the six branches in the order in which they can land, what each needs, and one command that tests them together in one game. The Conductor lands them.
- List the economies that no graph shows yet and that a player feels (mood, beauty, medicine, heat, droids at work), each with the ratio you would draw.

## What to write to the Conductor

HanSolo's commit guard needs this line at the end of the message: `Ordered: 2026-12-29, "Send this all as a ticket to monolith now."`

Write a milestone in `MONOLITH_REPORT.md` when: the job runs (with the account), the gaps are closed, the maps are in, the first page stands, the attack is answered, done. End with one short section **FOR THE USER: THE ALIGNMENT PAGE**: the page to open, the three things most out of line, which gaps closed and which did not, and at most four questions of taste, each with your pick.

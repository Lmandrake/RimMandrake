# Monolith, job 5: every creature of the game, its body size against its drawn size

The user, Dec 29 2026, about 4:25 PM PST, in the Monolith session: "I would also like you to complete a study on Creature vs. Body Size vs. Draw Size across the whole game, including races that can be colonists or enemies. We want to make sure that creatures act, eat, resist damage, fight, and generally behave as large as they seem while cheating physics as little as possible. This is related to the normalization pass and also informs another biome pass we're doing on Archmagi about how much creatures need to eat. I am asking you right now simply to gather all of the creatures for the purposes of these questions and deliver that report and datafile for ingestion into later normalization efforts. Do this as a detached worker, file a ticket that you claim for yourself immediately, and inform Archmagi Conductor that you have done this at my request."

Ticket: `RIMMANDRAKE_GATHER_EVERY_CREATURE_SIZE_AGAINST_ITS_DRAWING`. His words win over everything else on this page.

## The scope: gather, do not mend

This job gathers and reports. It changes no def, no mod and no other job's table. The mends come later, in the normalization work that reads this datafile.

## Which creatures

Every pawn race of the game: animals, insects, humanlike races and xenotypes that can be colonists or enemies, droids, mechanoids, entities, vehicles, and any other thing with a `race`. Ours, the base game with all five expansions, and other mods, each marked by source mod. The census of the 2026-12-27 capture has 1082 races (`/Users/mandrake/ClaudeWork/rimmandrake/balance-job/work/census/creatures.csv`) [measured]; check that count against the capture, and say why any race is left out.

## The columns, for each creature at each life stage that a player meets (at least the adult)

- **Identity:** defName, label, mod, packageId, class (animal, humanlike, droid, mech, entity, vehicle, other), the pawn kinds that use it, whether it can be a colonist, an enemy, wild, a pet.
- **Body size:** `baseBodySize`, the life-stage factor, the effective body size.
- **Draw size:** the `drawSize` of its body graphic (pawn kind life stage `bodyGraphicData`), and for humanlikes the body type and any scale of the race or xenotype or of a mod (for example Huge Things, a race mod's draw scale). Give the source of each number. Where a draw size is set in C# and not in a def, say so and give the value if it can be read.
- **The ratio:** a drawn size, made comparable to body size (state the rule: for example the drawn area against a vanilla human's, against body size). This is the heart of the study: which creatures look larger or smaller than they behave.
- **What scales with size in the game,** each read from the capture and the decompile, never assumed: hunger rate and food per day (`baseHungerRate`, life stage `hungerRateFactor`, nutrition per day), health scale and total hit points, melee damage and its cooldown, armour, move speed, mass, meat and leather, carrying capacity, the size the game uses for path, filth, hunting, taming, manhunter and predator choice, wildness, and the combat power.
- **Flags:** where body size and draw size disagree by more than a stated band; where food, health or damage does not follow body size by the rule the base game uses; where the defs give no draw size at all.

## What the job hands over

In HanSolo, folder `concepts/WholeGame/creature_scale/`:

- `creature_scale.csv` (and `.json`): one row for each creature and life stage, the columns above, a source column for each derived number. This datafile is for later normalization work to read: name every column in `COLUMNS.md`, with its unit and the rule that makes it.
- `REPORT.md`: what was gathered and how; the counts by class and mod; the base game's own rules of size (what the game scales by body size and what it does not, with the decompile line); the worst disagreements of body size and draw size, by class; the creatures that eat, fight or resist damage much more or much less than they look; and what is not known.
- A small set of graphs (body size against draw size, all creatures, one mark per source; and the same for food per day and hit points against body size) in `look.html`.
- The tool that makes them, `creature_scale.py`, which reads a def capture and writes everything again, so the table can be made again after the mends.
- The biome pass on Archmagi needs "how much creatures need to eat": put food per day for each creature in a column of its own and say in `REPORT.md` which numbers it can take as they stand.

Then a fresh Opus with no part in the work attacks the report and the datafile; repair, then write the `DONE` milestone in `MONOLITH_REPORT.md`.

## How the job works

As jobs 3 and 4 (`MONOLITH_NORMALIZATION_JOBS.md` §How each job works): one detached loop of Opus 5.5 at high effort, `PROGRESS.md`, an `inbox/`, push at least once an hour. Read the alignment job's tables (`concepts/WholeGame/alignment/`) and the LIVING_WORLD job's beast classes, and do not count again what they have counted well: cite them. Nothing into a mod, no game: the capture and the decompile are enough.

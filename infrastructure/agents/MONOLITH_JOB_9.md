# Monolith, job 9, MASS_AND_STRENGTH: how heavy everything is, and how strong every body is

The user, Dec 31 2026, 6:14 PM PST: "Should we commission a mass normalization run on Monolith for everything in the whole game at this time? Only if that would be beneficial please."
The user, Dec 31 2026, 6:19 PM PST: "OH! That's another very important utility creatures / animal normalization pass required. How strong are animals REALLY? By body size, mass, draw size, etc. Let's make them be really as strong as animals are. I'd love to see those graphs too... that probably IS a monolith normalization pass, ya?"
The user, Dec 31 2026, 5:58 PM PST, on weights of goods and materials: "we do want realistic masses everywhere."

The Conductor says yes. The rules of work are those of `MONOLITH_NORMALIZATION_JOBS.md`, §How each job works: one detached loop, `PROGRESS.md`, a push at least once an hour, a fresh Opus that attacks the result. Monolith runs no game and changes no mod on main. Jobs 6 and 7 end first as they were told; this job starts beside them now.

## Read first

- HanSolo `concepts/GimmeAHand/WORDS.md`, `DESIGN.md` and `BUILD.md`: the mod that uses these numbers. Everybody has a strength, everything has a mass, people carry together, and beasts pull.
- HanSolo `concepts/GimmeAHand/MASSES.md` and `tables/`: the masses of today, measured from 16,197 ThingDefs. Fable writes the new plan for realistic masses there now. The Conductor's line in `MONOLITH_REPORT.md` says when that plan stands.
- Your own job 7 in HanSolo `concepts/WholeGame/creature_scale_mends/`: the body sizes and drawn sizes after the mend. Use the sizes after the mend, never the old ones.
- `design/truestore/creatures.md` and `design/truestore/technology_and_arms.md:38` (the sizes of peoples).

## Part A, now: how strong is an animal really?

1. Collect real measurements with their sources: what animals of every size and build carry on the back, pull for a whole day, pull for a moment, and lift with jaws, trunk or limbs. From insect to elephant: horse, ox, camel, donkey, dog, elephant, big cat, ape, ant, and the peoples' own porters. A number with no source is marked as a guess.
2. Find the laws: how strength grows with mass, and how build changes it (legs, hooves or pads, heavy or light frame, two legs or four, crawling, swimming, flying). A small animal is strong for its size, and a large one is strong in total.
3. Apply the laws to every creature of the game: strength to carry on the back, to pull for a day, to pull for a moment, and to drag prey. Each creature gets its build class, with one line why. Mark the creatures that can be tamed, the pack animals and the utility creatures. The user's words on a creature win over the law.
4. Peoples and droids stand in the same picture: a human, a Jawa, a Wookiee, a labour droid and a heavy hauler.
5. **Graphs, which he asks for by name.** One page, `look.html`, with few words and large pictures: real animals with the law through them; then our creatures on the same axes, today and after; body size against mass, against drawn size, against strength. Name the outliers on the picture, the worst first. Add one picture that anybody reads at once: what each beast pulls, drawn as wall sections or dead muffalos.

## Part B, when the Conductor's line says that the plan of the masses stands

Apply the rules of `MASSES.md` to every thing of the whole game: goods, ore, stone, metals, food, weapons, clothes, furniture, machines, buildings, wrecks, ship parts, droids, creatures, peoples.
1. One table with the mass of today, the mass after, the rule used, and the reason for each exception.
2. Check that the sums add up: a built thing weighs about what its recipe puts in. List each recipe that cannot agree, with a mend.
3. Show what changes for a player: one person's load, the trips for a wall and for a harvest, a caravan, a drop pod, a trader, a ship's hold.
4. Graphs again: mass against size on the ground for everything built, and the twenty things farthest off.
5. Write the result as data that one program in the mod reads at game start (a table of rules and exceptions), not as thousands of patches. Put it on the HanSolo branch `mass-and-strength`, checked with your tools.

Take today's balance tables of jobs 1 to 5 as given: where a new strength or mass changes a price, a raid or food, write the effect down and change nothing there.
At most three questions for the user, each a card with an example, what he gets and what he pays. Ask him no tuning number.

## Report

Write in `MONOLITH_REPORT.md` at the start, at the first graph page and at the end, and how much of the account is left. Push early: what is not pushed when the account ends is lost.

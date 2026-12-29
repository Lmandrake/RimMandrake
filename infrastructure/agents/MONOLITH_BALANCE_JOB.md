# Monolith, job 1: one deep pass over weapons, armour, hides and who carries what

The user, Dec 28 2026, 2:50 PM PST: "ALL that work on weapon normalization, armor normalization, armor systems (does it absorb damage? Does it subtract or take a ratio? Types of damage, multiple layers, what about creature hides, etc.)? There's a ton already written on this, the systems are there, but they need full normalization over the creatures in the game and the weapons and armors. The weapons themselves, assignment to the factions. That whole hairy mess needs a deep Fable Solo pass on it all to produce a realistic, lore-faithful, but FUN experience that makes players WANT th different weapons, make them worth trading for, makes them recognizably different from each other, and adds the kinds of battle play we are looking for. Then produce the visual graphs we were studying to convince ourselves we did a good job and interpret that data for the outliers and patterns we know SHOULD show up there. [...] I would love Monolith to grind on this."

**Who does it.** One mind designs the whole: Opus 5.5 at high effort. The user, 3:53 PM PST, Dec 28 2026: "I authorized Opus 5.5 to try the normalization job, even though I asked for Fable." Helpers only read, compute, simulate and draw; they decide no rule and no family.

**A second look by Fable, on Archmagi.** When the armour rule and the weapon families stand in `THE_FIGHT.md`, push them and say so in `MONOLITH_REPORT.md`, before you set the rows. A Fable run here reads those pages, attacks them, and answers on the same page. Go on with the simulator meanwhile; do not wait idle.

## What he added at 2:51 and 2:52 PM PST
"The question: do we know enough about all of our beastie to do a  good first pass at a full game normalization for all these things together? As we add more beasts, it becomes easier once we have just ONE stable version to extend."

"The normalization pass should be willing to do some deep lore research too, in terms of canon: we can't possibly match all that's been said, because it often contradicts. But if a heavy blaster rifle is commonly thought to be able to blast through a door (just an example) we better make sure it CAN. And there's overall expectations as well. Blasters ren't bullet guns. They should be much more dangerous. That means battle is fierce, swift, and armor is hugely important. Things like that."

So:
- **This is version 1.0 of the law, made to be extended.** Hand over a program beside the tables: it takes a new beast, gun, armour or turret (size, material of the hide, how it kills, people) and prints its row and its place in the graphs, and it says when the new thing breaks a pattern. A later addition never needs this pass again.
- **Every beast is in it.** Give each a hide of a named material, on purpose: "bare" is an answer that somebody chose, not a gap. Read its description and picture for that. Mark a row as a guess when the concept does not say.
- **Canon as expectation.** First write `WHAT_PEOPLE_EXPECT.md`: what a person who knows the films, shows and games expects of each weapon, armour, beast and droid, with the source page of each line, and how sure it is (seen on screen, common belief, one book). Where sources contradict, take the common belief and say so. Then make each expectation a check that passes or fails against the numbers. Examples: a heavy blaster rifle goes through an ordinary door; a trooper's plate and a Mandalorian's beskar are far apart; a bowcaster throws a man back. Doors, walls and cover are in the pass, because guns meet them.
- **Blasters are much more dangerous than bullets.** Battle is fierce and swift, and armour matters hugely. Measure it: how long a fight between two equal bands lasts, how many bolts a bare person, a trooper and a plated one take, and how much sooner the side without armour loses. A death must be one that the player could have prevented, by cover, armour or choice of the fight.

## Start here, in this order
1. `concepts/Arms/ANSWERS.md` in HanSolo: his seven answers of Dec 27. They win over every other page.
2. `design/truestore/technology_and_arms.md` (Weapons, Explosions) and `design/truestore/factions.md` (who holds which gun and turret).
3. HanSolo `runs/Balance-20261220T063104Z/outbox/FOR_THE_TALK.md` with its graphs and shots-to-kill table, and `concepts/Balance/WORDS.md`: ten open questions with measured numbers. **Counted with Yayo's Combat on. It is out since, so its counts on hides and worn armour are old; its method and axes are good.**
4. HanSolo `runs/Arms-20261220T003502Z`: what the game holds today (`outbox/LIVE_CHECK.md`, `ARSENAL.md`, `RAIDERS.md`, `LAWS.md`; mods `Arms` 0.4.1 and `ArmsDeeds`; `tools/`).
5. `design/RimMandrake/balance_paradigm.md` (axes 1 to 5, 8, 10, 12, 16, 18), `old-designs:design/Jawa/worldbuilding/setting_physics.md`, `creature_normalization_doctrine.md` and `beast_normalization_spec.md` beside it, `old-designs:design/Jawa/worldbuilding/review/turret_normalization_v1.md` (read it with `./old-designs show`), `old-designs:design/RimMandrake/kinetic_blast_weapons_design_2026-10-06.md`, HanSolo `concepts/Factions/kit/`.
6. Tickets that this pass answers or feeds: KINETIC_BLAST_WEAPONS_1, BIOME_NUISANCE_NORMALIZATION_1, WARSCAR_TURRETS_TRACK_1, WARCASKET_JUNKER_KINDS_BUILD_1; closed ones with the reasoning: STAT_NORMALIZATION_AUDIT_1, BEAST_DANGER_NORMALIZATION_1, THOROUGH_RETAG_WEAPONS_ARMOUR_1, TURRET_ROSTER_CURATION_1. Search `infrastructure/state/items/` for more, and list each one that you find with what this pass does to it.

The data of today's game: the newest folder in `DefDump/captures` on Archmagi (`/mnt/c/Users/Mandrake/AppData/LocalLow/Ludeon Studios/RimWorld by Ludeon Studios/DefDump/captures/2026-12-27T18-04-26Z`, 440 MB). Fetch it from Monolith over your own connection out. It was read from a running game, so patches and inheritance are in it.

## What he has settled: build on it, do not reopen it
- Each gun keeps its own strength; there is always a better gun to find. Price must agree with strength.
- Famous named guns are trophies. Guns from outside Star Wars leave, except those of the Junkers.
- The hide decides if a weapon works on a beast at all; the size decides how long the fight takes with a weapon that works (twice the size, about three times the fight).
- A personal weapon kills a bare person in one or two shots. Five shots of a typical blaster is the contract of advanced armour.
- The lightsaber cuts all life except the great hides, and is deadly to an untrained hand. The ground cannon is never simply bought.
- A turret grows with its size by the ruled scale. Bars are experiences, never numbers.

## What to decide, and write in plain words
1. **The rule of armour.** Say which it is: a chance to stop or halve (the plain game), a fixed amount taken off, a share taken off, or a gate that a weapon passes or not. Say what each layer does when several are worn, what each kind of damage meets (bolt, slug, blade, blunt, flame, ion, sonic, blast, acid, saber), what a hide does, what a droid's or a machine's plate does, what wear does to armour. Compare at least three rules by simulated fights and show which gives the best fights. Prefer the plain game's rule with our numbers if it is as good: each new rule of code must earn its cost. The rule must be one that a player can guess from the picture.
2. **What each weapon family is for.** For every family: the one fight where you want it and the one where you regret it, how it sounds and looks in use, who fears it. Two families with the same answer become one, or one of them changes. Say what kinds of battle play this gives (cover, closing in, fixing in place, breaking armour, taking alive, fire, panic, throwing things about).
3. **Why a player wants one.** For each people: what they sell, what they never sell, the one gun that you must steal, and what gun tells you who is coming before you see a face.
4. **Every number.** Every weapon, armour, hide, beast, droid, machine and turret in the capture gets its row by law, with the exceptions named and argued. No row is set by hand without a reason beside it.
5. **Who carries what.** Every person kind of every people, with nobody left bare-handed.

## Prove it
- A fight simulator in Python that follows the game's own damage code of 1.7. First show that it gives the game's own live counts of the Balance and Arms runs (the counts without Yayo's Combat) within their spread. A simulator that fails this proves nothing.
- Then the graphs that he studied, then and now and proposed, on the same axes: size against health and blow, guns by hit and piercing, what silver buys, hides and grades, worn armour, shots to kill by class, ten fights. Add one new graph: which weapon wins each kind of fight, to show that none wins all.
- **Write down first which patterns should show** (for example: price climbs with strength, no gun wins everywhere, twice the size is three times the fight, a rifle on a krayt goes on almost for ever), then read the graphs against that list. Each outlier gets a name and a verdict: a fault that is now mended, or a wanted surprise with its reason.
- A fresh agent with no part in the design attacks it: it looks for the one best gun, the useless gun, the armour that ends all choice, the cheap trick against a giant. Repair and attack again.

## What to hand over, in HanSolo `concepts/Balance/pass_2026-12/`
- `THE_FIGHT.md`: at most eight pages that he can read with pleasure. The feel first, then the rule of armour, then the families, then the peoples.
- `look.html`: the graphs, each with two sentences: what you see, and what it proves.
- `QUESTIONS.md`: at most six, only taste or story, each with your pick. Go on with your picks.
- `tables/`: every row old and new, with the law or the reason.
- The change itself as patches on a branch of the Arms mod, with its checks. Nothing goes to main or into a game: he sees the pages first, and then a game on Archmagi proves the fights.

Push each finished part. The account ends on Dec 31 at an hour that is not known, so work in this order: the rule and the families, the simulator, the rows, the graphs, the patches.

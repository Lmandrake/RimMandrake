# Utility creatures, Designer turn 2 (stage 1: what is the mod)

Run `rm-role-designer-1796520466`, 2026-12-05, PST. For the Conductor to serve as question cards. The asks are in
`record.json` (`a_root_2`, `a_command_size`). A fresh agent that did not write this page reviewed the asks and the page
before sending (the review line is at the end).

Nothing of the mod is built, so there is no look at a running mod to offer.

## What your answers to turn 1 settle (not asked again)

- A habit gives **use and risk together** (your "3+4"). Left unpenned and neglected, the animal is mostly peaceful, but
  now and then it works something near it, wanted or not.
- **These are powerful beasts.** A command is for a big, rough job; refined work is for colonists.
- **Control is where you keep it:** the digger penned on ground that it cannot dig, the feller penned away from trees
  that it can fell, or each given a penned part of the map to surrender to its nature.
- **Each nature runs both ways.** The feller now and then poops out a baby tree of a kind that it felled recently. The
  digger now and then fills a pit back in with the material that a dug pit dumps out. (FlowWorks already leaves gravel
  from a pit cut through stone or rubble, and gravel fills a pit back in a level.)
- **The first two animals are two new species of ours**, each with its own look and home biome.
- **The first digger, with no order, digs real pits outside the home area and also mines rock** (your "Both 2 + 3").

## Claim

Utility creatures adds powerful working animals, new species of ours, each with a nature. Left alone, each is mostly
peaceful, but now and then it works whatever is near it, wanted or not: the digger digs pits outside the home area and
mines rock; the feller fells trees. Each nature also runs the other way: the feller now and then leaves a sapling of a
kind it felled, and the digger now and then fills a pit back in with the dug material. Once trained, it takes a command
for a big, rough job, such as clear these trees or dig this pit, and does it much faster than a colonist. A command that
it cannot carry out now is refused at once, with the reason; an interrupted command is given up. Refined work stays
with colonists. The player gets meaningful change from these animals by control: training, the command, and where each
is penned, on ground it cannot work or in an area given over to its nature.

## Attack

The strongest reason that the Claim is wrong: it says "a big, rough job" (my words for your "dig a big pit" and "It is
not intended to be refined work"), and your card of 2026-11-27 says one click is
one job, **one pit square or one tree**, with no work area. Your new words, "One command could be to 'clear an area of
trees' or 'dig a big pit'", say otherwise. Both cannot be the rule. The Claim must not choose for you without saying so.

**The laziest build that passes the one-click rule:** to clear the trees by a new field, you click the feller, then a
tree, forty times, and every meal or nap drops the job in hand. That is not a powerful beast. **The laziest build that
passes an area command:** one drag over the trees, and the feller works the whole area, but a meal gives up the rest and
leaves half the trees standing, and nothing on the map shows which half was in the order.

## Picture, if each side wins

**One command, one area.** You drag a box over the trees by the new field and pick the feller. It works through the box
tree after tree, much faster than a woodcutter, and then it is free again. If it stops to eat, the rest of the box is
given up, and you drag again over what still stands. The digger is the same: one drag is the footprint of one big pit,
dug rough.

**One click, one tree.** You click the feller and one tree. It fells that tree and is free. For the stand of forty trees,
you click forty times. The animal is fast at each tree, but you pay a click per tree.

## Asks (two)

1. **a_root_2.** Is the paragraph under Claim the mod now? Say "yes", or change any word. I wrote it from your three
   answers to turn 1. It drops turn 1's "one job that you click" for one command on a big job (your "clear an area of
   trees", "dig a big pit"), and adds the pen, the unwanted work and the two consequences. The Claim's command line
   follows your answer to a_command_size: a "yes" here does not decide it.

2. **a_command_size.** You command the feller to clear the trees by a new field. What is one command? (a) One drag over
   an area: it fells every tree in the area, one after another, and is then free. A drag is not a standing work area;
   it ends when the trees are down. The digger's command is one drag over the footprint of one pit. (b) One click, one
   tree or one square, as your card of 2026-11-27 picked; a big clearing is many clicks. I recommend (a), from your
   words "One command could be to 'clear an area of trees' or 'dig a big pit'". What (a) costs: by your rule an
   interrupted command is given up, so a meal break leaves part of the area undone, and you drag again over the rest. It
   also removes one of the two costs that you named for the balance: "both the individual clicking and the possibility
   it isn't carried out".

## Held for stage 2 (drafted, not sent)

- Does the home-area rule also bound the digger's own rock mining, or only its pits (`ask_home_area_rock`)? A loose
  digger in a mountain base could tunnel through a wall.
- How the player tells our digger's rock mining from the megavole's trained Dig (`c_vanilla_dig_trainable`).
- One ordered dig: one dig step, or the full depth that a colonist digs (`ask_ordered_dig_result`).
- How the player sees that an animal takes commands: a trainable on the Animals tab, or any tamed adult of the species
  (`ask_training_form`).
- Struck: `ask_cutter_own_behaviour`, answered by your turn-1 words (the feller works trees near it and replants).

## Review

One fresh read (rm-judge acd476790ab008c28, fresh Opus, not the author): both asks pass. Fixes taken before sending:
a_root_2 no longer quotes "big, rough job" as your words (they are mine), and says that a "yes" to the Claim does not
decide a_command_size; a_command_size now quotes your balance answer, "both the individual clicking and the possibility
it isn't carried out", since an area command removes the first of those two costs.

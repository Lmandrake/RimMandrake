# Utility creatures, Designer turn 1 (stage 1: what is the mod)

Run `rm-role-designer-1796517945`, 2026-12-05, PST. For the Conductor to serve as question cards. The three asks are
in `record.json` (`a_root`, `a_which_animals`, `a_digger_habit`). A fresh agent that did not write this page reviewed
the asks and the page before sending (the review line is at the end).

Nothing of the mod is built, so there is no look at a running mod to offer.

## What your words already settle (not asked again)

- Animals only; droid work orders go to the droid mod.
- A digging animal digs with its own body and never needs a shovel.
- One click is one job: one pit square or one tree. The animal does it and is free again.
- An order that the animal cannot carry out now is refused at the click, with the reason on screen.
- An interrupted order is dropped. The player clicks again.
- The balance: a utility animal costs more to use than a colonist, and in return it is much faster and at a very high
  level from the start.
- The first version holds two animals: one digs, one fells trees.
- Each species is specified with you, one kind at a time. Your three digging rules are meta-rules that a species picks
  from.

## Claim

Utility creatures adds working animals. Each one lives by its own working habit on the map: a digger digs, a feller
fells. Once trained, it also does one job that you click, such as dig this square or fell this tree. It does that job
much faster than a colonist, at a very high level from the start, and then it is free again. An order that it cannot
carry out now is refused at the click, with the reason. An order that is interrupted is given up, and you click again.

## Attack

The strongest reason that the Claim is wrong: it promises a habit for each animal, and says nothing of what a habit
must give the player.

Your words settle that both animals have one. For the digger, 2026-11-27: *"They should naturally dig by themselves as
they desire. The training allows players to induce them to work where desired."* For the feller, you picked "Two
animals, dig and cut", whose stated cost was *"a second animal with its art, its own unordered behaviour to design"*.
What the feller's habit is waits for stage 2.

**The laziest build that passes the Claim as written:** a tamed animal with a "Dig here" button that turns a square into
a pit at once, and a "habit" that is one dust mark a day. It passes every word. Your meta-rule 3 allows marks only, so the
Claim cannot tell readable scrapes that you can trace to the animal from one dust mark a day. The Claim lacks a line on
what a habit must give the player.

A second attack, on the order alone: on a big dig, a 3 by 3 pit is nine clicks, and every meal or nap gives the order
up. Unless one ordered square takes a small part of a colonist's time, a player uses colonists and the mod goes unused.
That is the balance that you named, so the speed is a core line, not tuning.

## Picture, if each side wins

**A habit that gives the player something.** A colony keeps a digger by the river. Over a season, the ground past the
fields is pocked with its scrapes and burrow-starts; you can trace each one to it. When you want a pit for water, you
click it and a square, and it trots out and digs it in a fraction of a colonist's time. The feller lives near the tree
line, and its own work there changes the ground in a way that you can read. Each is a creature with a nature that you
put to use.

**A habit that is only a token.** The animals stand in the pen like any tamed animal, and a dust mark appears now and then.
They do nothing of note until you click one and a target. Then they work fast and come back. They are tools with legs.

The smallest version that keeps the first picture: both animals, each with its ordered job and one plain habit, each
habit behind its own Mod Settings switch.

## Asks (three)

1. **a_root.** Is the paragraph under Claim the mod? Say "yes", or change any word. You picked "Two animals, dig
   and cut", whose cost named the feller's "own unordered behaviour to design", so both animals have a habit. What must
   a habit give you that one dust mark a day does not? A phrase is enough, such as "something I can use", "a change I
   can read on the map" or "a risk I must manage".

2. **a_which_animals.** Picture the first time a player meets each of the first two animals. Which are they? (a) Two new
   species of ours, each with its own art, home biome and habit, specified with you one at a time. (b) Two animals that
   the player already has (vanilla, or a mod on our list) that gain the trained job. For example, vanilla Odyssey's
   megavole already mines rock that you mark for mining, once it is trained. No vanilla animal has a trainable that fells trees, so (b) needs a new
   trainable for the feller in any case. (c) One of each. In a phrase, what are they? I recommend (a),
   from your card's pick "Two animals, dig and cut", whose stated cost was "a second animal with its art", and your words
   "We will need to spec out many, many kinds of utility animals and their idiosyncratic behavior together". What (a)
   costs: two sets of art, a home biome for each, and a feller that must live where trees grow.
3. **a_digger_habit.** With no order, what does the first digger dig by itself, by your meta-rules? (a) Marks only:
   scrapes and burrow-starts that you can see, and a real pit only where you click. (b) Real pits on its own, never
   inside the home area. (c) Rock, as a colonist mines rock. I recommend (a) for the first digger: it is the only rule
   that can never flood or undermine a base, and the pit that you order still shows the real FlowWorks hole. On (c):
   it is close to vanilla Odyssey's trained Dig, by which the megavole mines only rock that you mark ("slow and
   inefficient"). A digger on (c) mines rock that nobody marked, beside the megavole, and must be told apart from it.

## Held for stage 2 (drafted, not sent)

- What the feller does with no order (`ask_cutter_own_behaviour`): it waits on a_root and a_which_animals.
- One ordered dig square: one dig step, or the full depth that a colonist digs (`ask_ordered_dig_result`).
- How the player sees that an animal takes orders: a trainable on the Animals tab, or any tamed adult of the species
  (`ask_training_form`).

## Review

Three fresh reads by agents that did not write this page (`stage1_review.json`):

- Round 1 (rm-judge a8d4d290d6b142af8, fresh Opus): a_which_animals and a_digger_habit pass; a_root struck, because its
  doubt ("the habit is only colour") was already answered by your words. Fixed: the Claim now uses your words "much
  faster" and "a very high level from the start", and no longer adds a sign for a given-up order.
- Round 2 (same reader): the two pass again; a_root struck again, because the fix said your words name no habit for
  the feller, and your pick "Two animals, dig and cut" named "its own unordered behaviour to design". Rewritten to ask
  only what a habit must give you.
- Round 3 (rm-judge ab46f4ccf8adff223, a new fresh Opus): a_root passes. Page fix taken: the Attack and the losing
  Picture no longer say that you would reject a marks-only habit, since your meta-rule 3 allows one.
- Struck before sending: the stage-0 drafts `ask_which_two_animals` and `ask_digger_meta_rule`, replaced by
  a_which_animals and a_digger_habit.

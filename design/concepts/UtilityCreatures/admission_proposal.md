# Utility creatures: admission proposal

This page is the input for the Designer's first touch on Utility creatures. It is a proposal, not a lock. The owner's
answers below are settled. The rest is open for the Designer and for him.

The whole record of the concept is `D:\Luke\dev\RimMandrake\design\pre_design_concepts\utility_creatures.md`. That file
holds his words with their dates, the source ticket, the dry-walk rehearsal and both design-talk passes, word for word.
This page does not repeat those words. It names what they settle and what stays open.

## How it came here

- 2026-10-25: his idea, filed as a v2 idea (`UTILITY_CREATURES_DESIGN_DIG_THIS_PIT_BOY`, ended 2026-11-26).
- 2026-11-26: the idea became a Pre-Design Concept.
- 2026-11-27, 9:25 PM PST: he picked it to flesh out now (OWNER:1795844069039574736).
- 2026-11-27, 9:51 PM PST and 11:59 PM PST: two design-talk passes with the Conductor, by card.
- 2026-11-28: admitted at intake by item `RIMMANDRAKE_FLESH_OUT_UTILITY_CREATURES_AND_SHARED_SPOTS_HIS_PICK`. The store
  rule says that a picked concept becomes a mod at the intake
  (`D:\Luke\dev\RimMandrake\design\pre_design_concepts\README.md`). Admission does not move it past intake.

## What his answers settle

Each line cites the OWNER event that carries his answer. The words are in the concept file.

- **Animals only.** Droid work orders belong to the droid mod (OWNER:1795854061455867739, "Droids go to the droid mod").
  His words on droids stay as input for that mod: a droid gets a skill from its modules together with its limbs and
  actuators, and takes work as a colonist does (OWNER:1795845538111727449).
- **No shovel.** A digging animal digs with its own body and never needs a shovel (OWNER:1795845538111727449). So the
  Shovels rule (nothing digs bare-handed) does not bind a digging animal. The dry walk's "a creature never digs without a
  shovel" and "refused when no shovel is in reach" are void.
- **The animal works by itself.** A digging animal digs by itself, where and when it desires, with no order. Training
  lets the player direct that work to a chosen place (OWNER:1795845538111727449).
- **One click, one job.** The player clicks one pit square or one tree. That animal does the job and is free again
  (OWNER:1795845540958282276).
- **Meta-rules for an animal's own digging.** His answer "3+1 and also standard mountain-type mining"
  (OWNER:1795854059200685877) names three meta-rules, which species pick from:
  - marks only on its own, and a real hole where the player orders one (option 3 of the card);
  - real holes, but never inside the home area (option 1 of the card);
  - mining of rock, as a colonist mines rock.
  A real hole is a true pit square of the FlowWorks kind: it has depth, can fill with rain and changes the ground.
- **Each species is its own.** "This will be different for specific species of animals, these are just the meta-rules
  as an example. We will need to spec out many, many kinds of utility animals and their idiosyncratic behavior
  together." (OWNER:1795854059200685877.) So each species is specified with him, one kind at a time.
- **First version: two animals, dig and cut.** One animal digs and one animal cuts trees (OWNER:1795854063779182180).

## What stays open (for the Designer, with him)

- Which two animals come first. A new or an existing animal. Read `design/RimMandrake/biome_rulings.md` (one biome per
  animal, roster holes, naming tier) before you propose one.
- For the digging animal: which meta-rule its own digging follows.
- For the tree-cutting animal: what its own, unordered behaviour is.
- How the player reads each behaviour on the map. No animal or pawn ever vanishes without a sign that the player can read
  (`design/RimMandrake/standing_rulings.md` §Direct Sun names that rule).
- How training is shown and taught (a new trainable, or another form), and what a refused or interrupted order does. The
  dry walk's two leaves marked "HIS WORDS DO NOT COVER THIS" (refused at the click; resumes the same order) are still
  not his answers.
- Where a real hole touches pits: read `infrastructure/state/items/closed/PIT_SUPERDEEP_COLLAPSE_1.md` and
  `design/RimMandrake/standing_rulings.md` §A pit is a SUPERDEEP cell before you design the hole.
- The Mod Settings: an on/off switch for each major feature, defaults that equal the shipped behaviour
  (`design/RimMandrake/standing_rulings.md` §Every mod ships superb Mod Settings).
- Offline simulation: yes or no, and why (the Designer writes the answer in `plan.md`).

## His card of 11:01 PM PST 2026-11-28: two rules of the order, and when the design starts

Three points went to him on a card. The whole card is on the ledger
(`python3 src/RimMandrake/rimflow/card_capture.py show RIMMANDRAKE_DESIGN_UTILITY_CREATURES_FIRST_TOUCH_TWO_ANIMALS`).

**What should the game do with an order that the animal cannot carry out at the moment of the click?** He picked "Refuse
at the click (Recommended)". The description, word for word: "Why: the player learns at once that nothing will happen.
Gets: a reason on screen at the click, and no order that sits forgotten. Costs: the player must click again after the
cause is gone, such as a wall removed. Recommended: it is the cheapest rule and never leaves a silent stuck order." Not
picked: "Accept it and wait", "Accept, go as near as it can".

**What should happen to an ordered job that the animal left unfinished?** The options were "It returns and finishes
(Recommended)", "The order is dropped" and "Back after needs, not danger". He typed his own answer, word for word:

"(2) and this makes using the animals more expensive than typical colonists: both the individual clicking and the
possibility it isn't carried out. Plus the animal requires training and maintenance. So why ever do it? Because the
animals should be exceptional at their tasks. Much faster and start at essentially a very high level compared to
colonists. That's the balance."

Option 2 was "The order is dropped". Its description, word for word: "Why: simplest to build and to read. Gets: no saved
order and no resume fault. Costs: the player must click again after each meal or nap, which on a long dig is many
clicks."

**When should the Designer start on Utility creatures?** He picked "After FlowWorks passes (Recommended)". The
description, word for word: "Why: it keeps your one-advancing-mod order as it stands. Gets: all account room stays on
FlowWorks and pipeline repair. Costs: no design text for Utility creatures until your FlowWorks walk passes.
Recommended: your order names one mod, and the account is nearly empty tonight." Not picked: "After the account reset",
"Tonight, after your reset".

What his words settle (the Conductor's reading):

- An order that the animal cannot carry out is refused at the click, with the reason on screen.
- An interrupted order is dropped. The animal does not return to it. The player clicks again.
- The balance, in his words: a utility animal costs more to use than a colonist (a click for each job, an order that
  may not be carried out, training and upkeep). In return the animal is exceptional at its task: much faster than a
  colonist, and at a very high level from the start.
- The rehearsal's leaf "an interrupted creature goes back and finishes the same order by itself" is not his design.
- The Designer's first run starts after FlowWorks passes his walk.

## Tier and names (a proposal)

The order engine passes the RimMandrake test: a medieval-tribe player would install it alone and understand it. So the
proposal is `src/RimMandrake/UtilityCreatures`, packageId `mandrake.rm.utilitycreatures`, namespace
`RimMandrake.UtilityCreatures`, prefix `RM_` (`design/NAMING_SCHEME_PLAN.md`). A species takes its own tier by the
engine-versus-content rule of that plan. The folder does not exist yet.

## What exists

- Code: none. Measured 2026-11-26 (the concept file's Code line). No `src/RimMandrake/UtilityCreatures` folder.
- A dry-walk rehearsal: `D:\Luke\dev\RimMandrake\design\concepts\_dry_walk\UtilityCreatures\`. Its answers are a
  stand-in model's, not his. Its plan (an order Gizmo, a saved per-pawn order record, a JobDriver per job, no work type)
  is input only.

## What must happen before it runs

- The Designer's first touch: item `RIMMANDRAKE_DESIGN_UTILITY_CREATURES_FIRST_TOUCH_TWO_ANIMALS`. Only the Designer's
  stages 1 and 2 send him questions.
- A readiness list for the mod (CLAUDE.md §No mod runs forward on a broken pipeline).
- A small list at `design/concepts/UtilityCreatures/version/small_list.json` when the first build nears.

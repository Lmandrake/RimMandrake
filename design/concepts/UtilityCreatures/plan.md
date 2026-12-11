# UtilityCreatures 0.1.0: plan

Two working beasts, the digger and the feller. Each takes one drag command for a big, rough job once trained, and each
has a nature that works what is near it, both ways. The bars are in `tree.json`, his reading is `sheet.md`, the scenes
are in `scenes.json`.

Early look: 0.1.0 (two new animals with art of their own, the command button and its drag, and the signs over the
animals and on the changed cells)

## Scope and sources

- Root: `root.md` (his card of 2026-12-05 9:50 PM PST, OWNER:1796536251217112774).
- The decisions behind each part are in `record.json` `decisions`, each with its source. The flagship call of this
  stage is `d_flagship_the_big_jobs` (CONDUCTOR:1796537674258581929, Evidence-for-Ask).
- Mod home (proposal, `admission_proposal.md`): `src/RimMandrake/UtilityCreatures`, packageId
  `mandrake.rm.utilitycreatures`, namespace `RimMandrake.UtilityCreatures`, prefix `RM_`.
- Build item: `RIMMANDRAKE_BUILD_UTILITY_CREATURES_FIRST_VERSION_TWO_BEASTS`, blocked until this design is locked.

## What is a first version here

Not a biome: the one promise of the root and what it strictly needs. The two species, their trainable and command,
their two natures (both ways), the signs, and the Mod Settings. Nothing else: no further species, no droid orders, no
work area or queue, no deeper dig.

## The one thing still with him: each species' look, name and home biome

His card picked two new species, "each specified with him in one design sitting per species"
(OWNER:1796520119857652043, `d_two_new_species`). Their behaviour is settled in this design and does not wait. Their
look, their name and their home biome come from those sittings, which the Conductor holds with him. The art lane and
the roster wait for the sittings; the build of the behaviour does not. Until a sitting has named a species, the build
uses working defNames `RM_UtilityDigger` and `RM_UtilityFeller` and a placeholder graphic, and no bar passes on a
placeholder (`two_beasts` is judged on the sitting's look). Read `design/RimMandrake/biome_rulings.md` before the
roster patch: one biome per animal, parse `<wildAnimals>` as elements, `animalDensity` set.

## Structure

- **Species.** Two ThingDefs (race) and PawnKindDefs, animal intelligence, tameable, each in the wild animal list of
  its home biome only. Neither carries Odyssey's `Dig` (R_NO_VANILLA_DIG).
- **Trainables.** Two new TrainableDefs, one per species (`specialTrainable`, prerequisite Obedience, after Obedience
  on the Animals tab, as vanilla Dig and AttackTarget sit; `d_training_trainable`).
- **The command.** One gizmo on a selected animal that has learned its trainable. The gizmo opens a drag designator,
  read like vanilla AttackTarget (R_COMMAND_LIKE_ATTACK_TARGET). On release, one validator decides accept or refuse
  and returns the reason (refuse: no tree in the area; a footprint cell that cannot be dug, refused whole,
  R_FOOTPRINT_REFUSED_WHOLE; no path; the animal downed, asleep, in a mental state, not ours). A refusal is a
  `RejectInput` message; nothing is stored.
- **The command record.** An accepted command is one saved record on the animal (`ThingComp` with `PostExposeData`):
  kind, cells, and the cells still to do. A JobGiver at the top of the animal's think tree gives the next job from it.
  The record ends when the cells are done or when any other job takes the animal (the give-up). A save and a load keep
  the record (`d_reload_not_interruption`). The give-up shows a short text over the animal and sets its inspect line.
- **The jobs.** `RM_FellTreeAnimal` fells one tree by the vanilla plant-cut yield rules (R_YIELD_AS_COLONIST).
  `RM_DigPitAnimal` runs FlowWorks' own dig steps on one cell down to the order's target depth (the deepest dragged square of an uneven area, or one level below a level area; never past the colonist dig depth that
  `RM_DigDepthMath.cs` gives under FlowWorks' setting, `d_ordered_pit_depth`), with FlowWorks' spoil, and no shovel
  (`d_no_shovel_body_digs`). Work speed comes from a stat on the species, set so that `C_SPEED` reads true.
- **The natures.** One rare-tick check per tamed or wild animal of the two species picks at most one own act when
  the act's dice roll and its conditions hold, in the animal's reach under vanilla pen rules (`d_feller_bounded_by_pen`,
  `d_digger_reach_pen_only`):
  - digger: one dig step on one soil cell outside the home area (R_OWN_PIT_ONE_STEP), or mine one natural rock cell, or
    fill one pit cell a level with one heap of spoil in reach (R_REFILL_A_LEVEL);
  - feller: fell one tree near it; or, when it remembers kinds it felled (a short saved list on the animal), leave a
    sapling of one of those kinds on a cell near it where that kind can grow (`d_sapling_where_it_grows`).
- **The signs** (R_SIGN_BOTH_WAYS): a text over the animal at the act, an inspect line on the changed cell or thing
  that names the animal for some days (a small map component keyed by cell), and the animal's inspect line naming its
  last own act. No letter.
- **Mod Settings**: commands on/off, digger nature on/off, feller nature on/off, the frequency of each nature, and the
  command work speed. Defaults equal the shipped behaviour; all off is a working game.

## Reuse

- FlowWorks' dig and fill steps, depth math and spoil (`src/RimMandrake/FlowWorks/Source/RM_DigDepthMath.cs`,
  `RM_DigSpoil.cs`, `RM_DigProgress.cs`, `RM_MapComponent_Excavation.cs`; spoil def
  `src/RimMandrake/FlowWorks/Defs/Pits/ThingDefs/RM_Gravel.xml`). FlowWorks is a hard dependency on the small list.
- Vanilla: AttackTarget's gizmo pattern, `TrainableDef`, pen rules (`PenMarker`, `AnimalPenUtility`), plant cut yield,
  rock mining yield, `MoteMaker.ThrowText`.

## Order

1. The offline kernels first, because `sees` of three bars and two checks name them: the validator with every refusal
   reason, the command record's state machine and its save round trip (`C_ORDER_KERNEL`), and the nature target
   picker with its bounds (`C_NATURE_KERNEL`).
2. Species defs with placeholder art, trainables, the gizmo and the designator.
3. The two command jobs on FlowWorks' steps and the plant cut.
4. The natures and the signs.
5. Mod Settings.
6. The proof script entry points `src/RimMandrake/UtilityCreatures/validation.py::sc_command_yard`,
   `::sc_left_to_nature`, `::sc_whole_season`, then the live plan (`version/live_plan.md`) and the live pass.

## Risks

- **FlowWorks' dig requires a shovel and a colonist.** The animal digs with no shovel (`d_no_shovel_body_digs`). The
  pit code may be reachable only through a pawn job that checks for a shovel. If so, the fix is in FlowWorks: a small
  contract (one dig step on one cell by a named digger, no tool check) in FlowWorks, and UtilityCreatures calls it
  (standing_rulings.md §A need that crosses two mods). That is a patch version of FlowWorks, on its own ticket, homed
  in FlowWorks.
- **The digger and the megavole.** Both are diggers in the same game. They stay apart by job: the megavole mines rock
  that the player marks; ours digs pits on command and mines only by its nature (R_NO_VANILLA_DIG).
- **A loose digger in a mountain base** can open a room or widen one until the roof caves. That is the cost that he
  accepted (OWNER:1796520133053919133). A pen with built walls holds it; a pen cut into rock does not.
- **Nature frequency is a tuning number.** `C_RATE` reads it; no bar pins it.

## Guiding principles

- Conditions, not biome (entry 1): every nature reads its conditions (diggable soil outside the home area, natural
  rock, spoil in reach, a tree near it, a cell where the felled kind grows). Only the species' wild spawn is biome
  data.
- In-world brake (entry 3): the pen, and the home area for the digger's own pits; the Mod Settings switch each nature.
- Load on every map (entry 5): one rare-tick check per animal of the two species; nothing on a map without them.

## offline simulation

Yes. The shipped C# kernels run against a fake map and a fake clock in offline selftests:

- the drag validator: every refusal reason of `refused_at_drag`, across trees and no trees, soil, rock and built floor,
  reachable and unreachable areas, and each animal state;
- the command record as a state machine: accepted, in progress, done, given up by each interruption of `given_up`, and
  a save round trip at each state;
- the nature target picker: the digger's own pits never in the home area, rock and refill bounded only by the pen,
  refill only with spoil in reach, the sapling only where the felled kind grows, nothing with a switch off.

It leaves out pathing, real job duration, art and the on-screen message, which the three live scenes read. No copy of
the logic is made; the kernels are the shipped code.

## Builder entry

Start from `tree.json` (eleven bars, five checks, eight rules) and `scenes.json` (three dense acceptance scenes; the
settings bar is decided offline and by one state read). Read the risk on FlowWorks' shovel check before step 3.

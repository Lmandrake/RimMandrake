# True Weight: the one decider of masses, pull, wagons and shuttle holds

Code: `src/RimMandrake/TrueWeight/Source/RM_TrueWeightMod.cs`, `src/RimMandrake/TrueWeight/Source/RM_Masses.cs`, `src/RimMandrake/TrueWeight/Source/RM_Designed.cs`, `src/RimMandrake/TrueWeight/Source/RM_Bodies.cs`, `src/RimMandrake/TrueWeight/Source/RM_Wagons.cs`, `src/RimMandrake/TrueWeight/Source/RM_Crafts.cs`, `src/RimMandrake/TrueWeight/Source/RM_Defs.cs`, `src/RimMandrake/TrueWeight/Source/RM_WeightProof.cs`, `src/RimMandrake/TrueWeight/Source/Kernel/RM_MassKernel.cs`, `src/RimMandrake/TrueWeight/Source/Kernel/RM_DesignKernel.cs`, `src/RimMandrake/TrueWeight/Source/Kernel/RM_StrengthKernel.cs`, `src/RimMandrake/TrueWeight/Source/Kernel/RM_RoomKernel.cs`, `src/RimMandrake/TrueWeight/tools/make_data.py`, `src/RimMandrake/TrueWeight/tools/make_designed_data.py`, `src/RimMandrake/TrueWeight/live_trueweight.py`.
Tests: `src/RimMandrake/TrueWeight/selftest_trueweight.py` (offline, the kernel), `src/RimMandrake/TrueWeight/live_trueweight.py` (a running game, every promise again and the sections below).

What it is: one mod that reads every def once at the start, and writes what things weigh, what beasts carry and pull, what a caravan with wagons can move, and what a shuttle holds. No other mod of ours writes a mass. Gimme A Hand reads the mass from here and owns what a person lifts by hand. The laws come from the folder `concepts/WholeGame/mass_and_strength/` of the HanSolo repository (`~/hansolo`); the picks made while building are in its `BUILD_STATE.md`.

## PROMISES

- **a-thing-weighs-what-went-into-it.** A good weighs its real kilograms, a built thing weighs its recipe, and the 117 machines whose recipe was far too heavy take fewer units and weigh that smaller recipe. A full bottle, bucket or barrel is weighed by Flow Works (`RM_StatPart_LiquidMass`): this mod adds nothing to it. The game's number equals the column `massAfter` of `src/RimMandrake/TrueWeight/tests/things.tsv` within 1 %, or within one unit of the stuff.
- **a-designed-thing-costs-and-weighs-what-its-size-says.** 231 things (pyramids, wrecks, rugs, barriers) and three goods have a recipe and a mass that were designed from their size. Recipe and mass of a thing stand in one row of `src/RimMandrake/TrueWeight/Defs/RM_DesignedRecipes.xml`, so neither is used without the other. The rows are written after every mod has loaded, so no load order is asked; a row whose thing or whose goods are not in the game is left out without a red line. One switch puts the recipes of their own mods back.
- **a-beast-is-as-strong-as-its-body.** A creature's mass is 60 kg x its kind's density x the cube of its body size; its pack and its pull follow from that mass and its build.
- **the-team-sets-what-a-wagon-moves.** The caravan window's number is what the hitched beasts move on a road, never more than the wagons hold. The packs of the beasts that are free come on top. Each beast does one thing.
- **an-orbital-hold-counts-places.** A shuttle of the air is limited by weight, an orbital one by weight and by places: a full stack is one place.

## LIFE CYCLES

- The start of the game: read the defs, write the numbers. Each change in the settings screen puts every def back first, and then writes again; off and on again leaves the same numbers.
- A reward or raid loot that the game picks under a limit of mass counts with the base game's masses, so it never comes out empty.

## DOES NOT SURVIVE

- A mod that changes a def's mass while the game runs: the next change in the settings writes our number over it.

## ACCEPTS

- Soft ground makes a full wagon slow and never stops it. The caravan window shows the road's number.
- The price of a thing whose recipe changed stays as it was. A designed thing is the exception: its price follows its new recipe, else a cheap recipe would sell at the old dear price.

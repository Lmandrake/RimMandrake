<!-- status: live -->
# The big mods: which part ships where

Mandrake accepted this plan on 2026-12-23 at 9:36 AM PST (`S20261223T173642Z-e603`): "I accept your mod_consolidation_2026 plan. That's now what's going to happen, so let's start working that way and get ready for the bigreset today."

The mods ship as about twenty big mods, in place of the 122 mods of the roadmap. Each big mod is built as small parts, and it ships as one.

- **The list of the parts:** `src/big_mods.json`. That file is the one record of where a mod folder ships. The table below is for reading. `python3 src/RimMandrake/Utils/big_mods.py show` prints the list, and says for each part if it can join today.
- **The check:** `python3 src/RimMandrake/Utils/big_mods.py check`.
- **The joining tool:** `python3 src/RimMandrake/Utils/deploy_custom_mods.py --compose <group>`. Page: `design/specs/2026-12-23-join-any-big-mod/boundary.md`.

## The decisions

### A big mod holds one tier

Every part of a big mod has the tier of that big mod: general (`RM_`), Star Wars (`RSW_`) or campaign (`RUT_`). A player can then take FlowWorks or Inhabited with no Star Wars in it, and a second Star Wars scenario can take the Star Wars mods whole. The cost is accepted: about twenty mods, and one theme in two places (general Kinetic Arms beside Star Wars Technology).

A new build gets its tier on its first day. After the world save is made, no tier and no def name changes. The parts whose names carry another tier today are listed below; they get new names before that save.

Enforced by: `src/RimMandrake/Utils/big_mods.py` (`check`, run at `./publish`).

### A part joins after it passes his walk

A part is built, tested and walked alone, in its own folder. When it has passed his walk, it joins its big mod. A finished part does not wait for an unfinished one. Each joined big mod then gets one walk of its own, because what a builder tested alone is not exactly what ships.

A pass counts for the build that he walked. When the folder in `src/` is older than that build, the part stays out until the walked build lands.

Enforced by: `src/RimMandrake/Utils/big_mods.py` (`ready`).

Baroque Biomes is the exception: its list joins all of its 32 entries today, walked or not. That was so before the plan, and it stays so.

### Small parts share a build and a walk

A part with a headline of its own keeps its own build and its own walk. Small parts share one build and one walk for each handful: the small folders of the campaign become five or six builds.

Enforcement: none, the Conductor decides when a build starts which parts share it.

### Where the shared biome code ships

- **Creature Behaviors ships in Core.** It is code with no content, it needs none of our other mods, and mods outside the biomes use it.
- **The rest of the shared biome code stays inside Baroque Biomes** until a passed mod outside the biomes needs a part of it: Environmental Hazards, Explosive Plant Growth, Wreckage, Bones, Sea Shores and Deep Diving. That part then moves to its own home.
- **Windswept and Direct Sun ship in Weather and Fire**, which Baroque Biomes requires.

Two of these moves are not made yet. Creature Behaviors and Windswept (folder `MovingDunes`) still ship inside Baroque Biomes, because neither has passed his walk in its new home. Direct Sun has no folder yet: its code is inside Creature Behaviors and Ignition.

### What stays alone

FlowWorks, Droidworks (with the droid voices), Living Faces, Explosive Knockback and Gimme Some Slack each ship alone.

### Baroque Basics is the home of changes to the base game itself

Mandrake named it on 2026-12-31 (`S20261231T090150Z-82ca`): it "will likely include more than just graphics but some improvements too". Its first part is Repaint, which is pictures only: a painting takes the place of the game's own picture at the same path, with no switch between the two. Machine Looks (`design/concepts/MachineLooks/plan.md`) gives one thing several styles, and stays on hold until its design pass with him. Shared Work Spots moved here from the mods that ship alone.

### Joined, never melted

Each part keeps its folder, its tests, its own program file and its own settings screen. Only Baroque Biomes has a shared settings screen. No new one is built.

## Every mod's home

| Big mod | Tier | What goes in |
|---|---|---|
| Baroque Biomes | general | all 24 biomes; Environmental Hazards, Explosive Plant Growth; Hostile Flora, Minerals, Tile Features, Pyrinth, Bones, Wreckage, Sea Shores, Deep Diving, Huge Things, Ship Vermin |
| FlowWorks | general | FlowWorks |
| Weather and Fire | general | Windswept, Ignition, Direct Sun, Weather Suite |
| Living Creatures | general | Watchers, Utility Creatures, Proximity Hatch |
| Inhabited | general | Inhabited, The Bazaar, Property, Aftermath, Raid Redesigner, Colony Visibility, Stranded, Traces, Structure Injections |
| Shipworks | general | Gravship Landing, Acoustic Scanner, Keel Hoist, Mine Shaft, Deep Drill, Solar Mirrors, Atmospheric Base |
| Salvage | general | Wrecked Machines, Assailant Salvage |
| Graffiti and Looks | general | Graffiti, Luminous Pigment, Flame Statues, Rust Chrome, Painted Clothes |
| Baroque Basics | general | Repaint (the game's own pictures painted again), Machine Looks (several styles for one thing; on hold), Shared Work Spots |
| Kinetic Arms | general | Kinetic Arms, Warcasket |
| Core | general | Creature Behaviors, Oracle, Lore Stages, the draw-order rule, the general fixes |
| Living Faces | general | the face engine, human and mechanoid faces |
| Two alone | general | Explosive Knockback; Gimme Some Slack |
| Droidworks | Star Wars | Droidworks, droid voices |
| Star Wars Technology | Star Wars | Arms, Balance, Jawa Ion Weapons, Bacta, Desert Vehicle Reskin |
| Star Wars Cuisine | Star Wars | Cuisine, Cold Storage |
| Star Wars Bestiary | Star Wars | Bestiary, Sarlacc, Shokk, Brain Worms, Gizka Stowaway |
| Peoples and Factions | Star Wars | Factions, the faces of Star Wars species and droids, Star Wars Races, Sith Line, Jawa Voice, Jawa Rules, Trophy Craft, Imperial Graffiti, the Star Wars building plans and fixes |
| The Utinni Campaign | campaign | the 17 mods under "The Utinni campaign" on the roadmap (Empire Pursuit to Research Retag), First Landing, Deep Desert Tribes, Beskar Armorer, Ship Shields, Propane Lake, Restraining Bolts, Droid Repair Jobs, Pawn Flavor, Sacred Marks, Utinni Statues, Menu Shell, Landmark Art, the campaign's patches, and the Ash'karr halves of Inhabited, Weather Suite, Aftermath, Lore Stages and Structure Injections |
| Never shipped | none | seven test tools |

A part moves between big mods in minutes: move its line in `src/big_mods.json`. Three parts are least sure. Restraining Bolts and Droid Repair Jobs sit in the campaign because their folders do; they join Droidworks if a second Star Wars scenario would want them unchanged. Deep Desert Tribes sits in the campaign for the same reason.

## Names to settle before the world save

None is left: since 2026-12-23 each part has the names of its own tier, and `big_mods.py check` prints no exception. Two parts of The campaign's patches went to a general home and kept their general names: the visceral beast (Cauldron) and a moss (Cracked Lands). The slime genes are the campaign's own list of visitors' genes, so they have campaign names.

## Rulings of 2026-09-08 that still stand

- A def that moves to another tier gets the name prefix of that tier. The change is made before the world save.
- A general mod holds real machinery with content of its own. Never make an empty general mod where the base game is already the engine.
- Jawa Voice stays whole, in the Star Wars tier.

## How a big mod is joined

1. Write the walk of each passed part in `src/big_mods.json`, and land the build that he walked.
2. Run `big_mods.py collisions <group>`. It names each path, def and settings class that two parts ship.
3. Run `biomes_compose_sweeps.py --group <group>`. It names each place that calls a part by its old id.
4. Join it on a test game: `deploy_custom_mods.py --instance <game> --compose <group> --apply`. First move each part's own folder out of that game's `Mods` folder; the tool refuses, by name, when a part with defs still stands there.
5. After his walk of the joined mod, set `joined` to true. From then on its parts are no longer deployed alone, and each guard in our other mods follows.

Join before the world save is made: a joined part's old id leaves the mod list.

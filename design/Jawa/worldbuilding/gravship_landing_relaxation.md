# The gravship landing rule: the ship crushes ordinary things

- **Built:** `src/RimMandrake/GravshipLanding` (packageId `mandrake.rm.gravshiplanding`). The rule is in `Source/Kernel/RM_CrushKernel.cs`; the facts it reads from the map are in `Source/RM_LandingJudge.cs`; the touchdown is in `Source/RM_Crusher.cs`; the patches are in `Source/Patches_LandingRule.cs`.
- **Tests:** `src/RimMandrake/Utils/selftest_gravshiplanding_fuzz.py` (family `crush`), `src/RimMandrake/GravshipLanding/validation.py` (chain `landing_rule`), and one real flight: `src/RimMandrake/GravshipLanding/prove_landing_crush.py`.
- The gate facts below were read in the source of RimWorld 1.7.

## The user's words

2026-12-25:

> "We must ensure that the Utinni vessel when landing can utterly crush most things without inconvenience so that it can land in complex ecosystems like this. Only really HUGE things that have structural trunks like a size 6 or higher tree, mountain rock, lava, etc. can threaten it. Machines get destroyed, smaller plants are crushed, boulders are pressed into the ground (all of this just reads "destroyed" in the game, not tracked). Of course you can't land on a great bole or on significant bodies of water, though extending a little over them is ok. Otherwise we have to make big panding pads in every distant jungle, and that makes no sense."

2026-09-05:

> "We absolutely need mods that let the ship just plop down on top of small barriers and blockages or a ship that size will never find clear landing. Major mountains should be a no no as is deep water or lava but otherwise it should just crush stuff and be done with it. Also we should let it take off even if the thrusters are blocked. The grav engine just goes straight up before the thrusters are even needed."

## The rule

The rule reads properties of a thing, never a def name, so it works in every biome and with every mod.

| under the hull | the ship |
|---|---|
| machines, buildings, walls, ruins, turrets, conduits, items, chunks, corpses | crushes it: gone, with no rubble and no drops |
| a plant with no trunk, at any size | crushes it |
| a tree drawn less than 6 cells wide now | crushes it |
| a tree drawn 6 cells wide or more now | **refuses**, and names it |
| a rock of 9 joined cells or fewer, with no mountain above it | crushes it: a boulder |
| any larger rock mass, or a cell under a thick mountain roof | **refuses** |
| a thin rock roof or a built roof | removes it |
| the heart of a great bole, and its heartwood | **refuses** |
| lava, shallow lava too | **refuses** |
| water that a person can wade | lands, as in the base game |
| deep water under 10% of the hull or less | lands |
| deep water under more than 10% of the hull | **refuses** |
| a steam geyser | crushes it |
| a thing that nothing can destroy | **refuses**, and names it |
| a casket or a pod with a living person inside | **refuses** |
| a person or an enemy at the choice of place | **refuses**, as in the base game |

The agent's readings of the user's words, each open to correction:

- **Size** is the size that the plant is drawn at now, not the size of its def. The sapling of a giant is crushed if it is small.
- **A trunk** is a plant that the game calls a tree, or that is cut for wood, or that no roof can cover. A very large leaf plant has no trunk and is crushed.
- **Mountain rock and boulders.** The September words let the ship land on "small barriers"; the December words stop it at "mountain rock". The rule joins them: a rock of 9 joined cells or fewer with no mountain above it is a boulder. Anything larger is mountain rock.
- **Great roots** lie flat, are ground that bears weight, and have no trunk. The ship lands on them.
- **A great trunk beside the hull stays standing.** The ship may stand under its crown, never on its trunk. The base game removes every tree within two cells of the hull; the rule keeps the great ones.
- **A great bole** refuses because of what it is made of: its heartwood is a large rock mass, and its core is an impassable thing that draws nothing and holds a roof.

## What this gives in a full-grown jungle

Measured in a game on 2026-12-25, on eight full-grown maps of our jungle biome Greentide (`RM_Greentide`). The hull was 20 by 20 cells, and 100 places were asked on each map:

- **With the default of 6 cells, almost no place outside the arrival clearing let the ship down: 0 of 100 on seven maps and 1 of 100 on one.** Nearly every tall tree of Greentide is drawn 7 to 11.5 cells wide, and one trunk under the hull is enough to refuse. The base game's rule, which crushes every tree, gave 29 to 66 places.
- With the trunk limit at 12 cells, 31 to 58 places let the ship down (seven maps).
- With Vanilla Gravship Expanded the hull is a disc of 252 cells. Three full-grown maps gave 0, 0 and 15 places with the default, and 47 to 57 with the trunk limit at 12 cells.
- On two maps where the trees had not grown, the rule gave 85 and 91 places and the base game's rule 67 and 54.
- **A new map always keeps one clearing for the ship.** The mod takes the great trunks out of that clearing, and the ship may land there: seen on each map that was asked. No landing pad is needed.
- A map that already stood before the ship came (a map that a caravan opened, for example) keeps no clearing. In a full-grown jungle the ship will probably find no place there with the default. Nobody has yet flown the ship to such a map in a test.

## What the player sees

- The ghost shows each refused cell in red. The message names what refuses, up to three things.
- Before the confirm, a panel over the button lists what the landing destroys of the player's own things and of a quest's things. The same things have a yellow outline. A quest hears "destroyed" and can fail, so a quest thing is marked.
- The confirm asks the rule once more. When something now refuses, the ship stays in the air and the player chooses again.
- People, and the animals of the player and of friends, are moved out from under the hull at touchdown. **The base game destroys a colony animal that stands there**; the rule does not.
- Ground under fog is not refused for the fog. If the fog hides something that refuses, the message says only that the area is undiscovered.

## Mod Settings

| setting | default |
|---|---|
| Crush what is in the way | on |
| Trees this wide stop the ship | 6 cells |
| Hull that may hang over deep water | 10% |
| Largest rock that counts as a boulder | 9 cells |
| Thrusters are never blocked | on |
| Reveal the outdoors before choosing a landing spot | on |

"Crush what is in the way" off gives the base game's rule back.

## How the base game decides (1.7)

- `RimWorld.Designator_MoveGravship.IsValidCell` (private static) is the one gate. `ValidGravshipLocation` asks it about each hull cell. The confirm button checks only that the marker is on the map.
- The gate refuses any roof, any fog, and each building whose def does not say `canLandGravshipOn`. The default of that field is false, so nearly every building refuses. The gate lets plants of every size, chunks and items through.
- The ground test is the `Walkable` affordance. Deep water and deep lava have none and refuse. **Shallow lava has it, so the base game lets the ship land on shallow lava.** The rule refuses it by the terrain's own `dangerous` field.
- Some living ground of our biomes (deep mud, for example) has no `Walkable`, so the base game refuses it. The rule lets the ship down on ground that is passable, is not water and does not burn.
- `GravshipPlacementUtility.PlaceGravshipInMap` destroys what stands on each foundation cell. That method never clears the roof, because the base game's gate lets no wall and no roof under the hull. `RM_Crusher` clears both first.
- A blocked thruster gives no range, and a ship with no range cannot launch. `CompGravshipThruster.IsBlocked` and `IsOutdoors` are the two answers that the setting "Thrusters are never blocked" opens. `Building_GravEngine.CanLaunch` is not patched: a forced yes there gives a ship with range 0.

## Other mods on the same gate

- **Our mod owns the rule.** Its patch runs first and answers alone.
- **Land On Anything** (`nep.landonanything`, Workshop 3545384484) does the same work with other limits, and damages the ship. Our mod replaces Land On Anything, which is on none of our lists.
- **Vanilla Gravship Expanded** (`vanillaexpanded.gravship`) lets the ship land on anything that can be destroyed and then asks for a "crash landing" with damage. Our rule answers the two checks `HasIndestructibleBuilding` and `GetBlockingThingsInCell` of Vanilla Gravship Expanded with "nothing there", so the ship takes no damage. That mod also turns off the base game's clearing on a new map. Our mod then makes the clearing itself (`Patch_ReserveGravshipArea`); without it a ship over a full-grown jungle had no place to land. The two mods were run together in a game (2026-12-25, 19 of 19 rows of `prove_landing_crush.py --live --cutscene`, through that mod's own button).
- Five other Workshop mods name the class `Designator_MoveGravship`: JustFKLanding, BTD Gravship Blueprints, Ocean Biome, GravTide, and Vanilla Gravship Expanded Chapter 2. None of them is on our lists.

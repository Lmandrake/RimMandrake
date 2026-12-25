# Floating creatures: which creatures bob and drift

A creature that holds itself up by gas, by its own lightness in water, or in space is drawn slowly bobbing and drifting. This page
is the census of 2026-12-25 over the 626 creature defs in `src/`, one line for each creature whose text speaks of floating.

- The rule: the creature's own text says that it floats by itself. A winged flyer has its own system
  (`skills/rimworld-modding/references/flight.md`) and stays out. A swimmer stays out, unless its text says that it hangs in the water.
- The feature: `RM_FloatExtension` on the race, in `src/RimMandrake/CreatureBehaviors/Source/RM_Floating.cs`. A new floater needs
  that one line and a line here.
- Enforced by: `src/RimMandrake/Utils/selftest_float_motion.py` (the list and the defs say the same).

| creature | medium | reason |
|---|---|---|
| `RM_Suush` | air | Cauldron. A globe that floats above the ground on a gas bladder and never lands. |
| `RM_Garsulix` | air | Cauldron. "A floating, veined gas sac" that drifts toward prey. |
| `RM_InfectedAerofleet` | air | Contagion, the blistered bulloo. "Nothing but a floating ball of gas", now full of spore. |
| `RM_OcularJelly` | air | Contagion, the zhool. A gas-filled bell that trails its tendrils through the canopy. |
| `RM_Gawpsack` | air | Contagion. A drifting bag at canopy height; its sink before a Burn adds to this motion. |
| `RM_Blisterfloat` | air | Contagion. Skin blisters hanging under a gas bladder. |
| `RM_Dwommo` | air | Gelatinous Slime. A bladder of lighter-than-air gas; it floats over the body and does not walk. |
| `RM_Drifter` | air | Lantern Deeps. A bladder that floats on methane a hand's breadth above the floor. |
| `RM_Galuush` | air | Lantern Deeps. One vast bladder that hangs in its chamber. |
| `RM_Bulloo` | air | The Forge. Gas-filled, drifts on the hydrogen that it makes. |
| `RM_ColossalAerofleet` | air | The Forge, the greater bulloo. A bulloo grown to enormous size. |
| `RSW_Beldon` | air | Star Wars Bestiary. The gas-filled giant of Bespin's air. |
| `RM_Maalu` | water | Grey Sea. A jelly bell that drifts, sagging and tilting, "never quite going down". |
| `RM_Corrik` | water | Grey Sea shore. A translucent bladder that rides the shore current. |
| `RM_Noohm` | water | The Scald, the saal. A bell on a bubble-line that rides the steam columns. |
| `RM_Bladderboil` | water | The Scald. A sac that swells and hangs high in the boil. |
| `RM_Eesh` | water | The Scald. A swimmer whose text says that it hangs in the rising water. |
| `RM_Fessu` | water | The Chill. A paper-thin crystal thing that drifts edge-on through the fuel. |
| `RM_Oovu` | water | The Chill. A jelly bell that rides high in the fuel, tipping and righting. |
| `RM_Lunoowa` | water | Twilight Sea. A drifting sheet that is taken for falling waveglass. |
| `RM_DancingSkresh` | water | Twilight Sea. A bell that keeps itself aloft a body-height above the floor. |
| `RM_Pallu` | water | Twilight Sea. A saucer-sized floater of the light columns. |
| `RM_Loohn` | water | Twilight Sea. A hunter whose text says that it hangs patient in the murk. |
| `RM_Vaulisk` | left out | Twilight Sea. Its false lamp hangs "steady and never breathing": the stillness is the sign that tells a diver. |
| `RM_Hollu` | left out | Twilight Sea. It sinks from the lid and lies on the floor; it no longer floats. |
| `RM_Liiru` | left out | Twilight Sea. It swims upright by its own curves. |
| `RM_Lanternwhale` | left out | The seas. A swimmer; nothing says that it hangs. |
| `RM_Starmaw` | left out | The seas. A swimmer; nothing says that it hangs. |
| `RM_Heemin` | left out | The Chill. It swims. |
| `RM_Shoal` | left out | Lantern Deeps. Many bodies that graze and drift together; nothing says what would hold them up. |
| `RM_Skivvik` | left out | Ship Vermin. It crosses space, but it steers with wings and lives clinging to a hull. |
| `RSW_Mynock` | left out | Star Wars Bestiary. A winged flyer. |
| `RUT_EmperorVulture` | left out | The ulvassk. Hot air helps it, but it soars on vanes, lands, and has real flight. |
| `RM_FeverSwarm` | left out | Miasma. A swarm of winged insects. |
| `RM_FireWasp` | left out | Pyrelands. A winged insect. Pyrelands has no floater. |
| `RM_Vrisk` | left out | Blue Desert. A winged flyer that rides the Haze. Blue Desert has no floater. |
| `RM_Fubbum` | left out | Gelatinous Slime. It walks on broad flat feet; "drifts" is its gait. |

No creature lives in open space yet, so nothing uses the medium `space`.

# Explosive Knockback: next version (after 0.1.0)

Divergent work: anything that shifts or extends the 0.1.0 vision (`../vision.md`). Each entry is a pre-written ticket with its acceptance test, who proposed it, when, and why it was not taken now. **Protected: append-only for agents; removing an entry is his call.** Nothing here changes a 0.1.0 bar.

**Opened as Design Version 0.2.0 on 2026-11-24** (`../VERSION.json`, `../vision.md` §0.2.0). The three entries below are its scope; each keeps its record here. The bruise entry's rule changed on his words of 2026-11-24 (see the entry).

*Empty at entry on 2026-11-13: no open judge gap sorted as next version.* His melee-shove idea was ruled to belong to FlowWorks and is listed there.

## The carried thing flies its own trajectory (rimflow `RIMMANDRAKE_FLING_KNOCKBACK_CARRY_ON_OWN_ARC`)

- **Proposed by:** the owner, 2026-11-14, answering journal question 7: *"For today have them hold it. Next version it should go flying independently of the person holding it. Different trajectories."*
- **Why not 0.1.0:** his own word, "for today have them hold it". 0.1.0 flies the pawn with what it carries (`flyWithCarriedThing: true`); sc_pawn_arc checks it still holds the stack after landing.
- **Acceptance test:** a kernel case gives the pawn and its carried stack separate plans by their own mass (the lighter stack goes farther; a stack over the light-goods limit drops on the takeoff cell); in a revised sc_pawn_arc the colonist's hands are empty on the launch tick, the stack flies in its own goods flyer on a different drawn path, lands on its own planned cell with its count unchanged and no duplicate, and the colonist lands empty-handed. Control: a colonist carrying nothing flies as in 0.1.0. Full text in the item.

## A thrown pawn landing on a pawn bruises both (rimflow `RIMMANDRAKE_BRUISE_KNOCKBACK_LANDING_ON_PAWN`)

- **Proposed by:** the owner by card, 2026-11-14, journal question 8: "Bruise in the next version".
- **Why not 0.1.0:** the card's choice. 0.1.0 keeps the harmless landing (journal line `land_on_pawn`, no damage).
- **Changed 2026-11-24, his words** (OWNER:1795565769863524396): *"Thrown pawn lands on another bruises both, and the bruising should be proportional to the size of the thing that hit you (BIG creature on small creature really hurts small creature, big creature relatively unaffected, tune to common sense elephant/rat, person on dog or dog on person, etc.)"*. The entry had scaled the bruise by the thrown pawn's mass only.
- **Acceptance test:** a kernel function gives each of the two pawns a Blunt amount from the mass of the other against its own: far larger for the lighter of an unequal pair, near nothing for the heavier, small and equal for a like pair, and 0 on an empty cell; live, a colonist thrown onto a small animal and onto a large one shows each case, and the `land_on_pawn` line carries both amounts. Full text in the item.

## Our own blast show replaces Extra Explosion Effects (rimflow `RIMMANDRAKE_ABSORB_EXTRA_EXPLOSION_EFFECTS_OWN_FLECKS`)

- **Proposed by:** the owner by card, 2026-11-12 about 4:5x PM PST: Extra Explosion Effects → "Absorb the idea into Knockback" (OWNER tsn 1794530931586663595). On his Gimme Some Slack walk of 2026-11-20, the note on the item made the donor's soot and crater flecks the art bar: our soot, scorch and crater must be a significant improvement on them.
- **Why not 0.1.0:** the 0.1.0 vision (`../vision.md`) holds no blast visuals. This adds a part, so it is Divergent. Entered here by the ticket sweep of 2026-11-22 by the obvious reading. The Conductor confirms the split.
- **Acceptance test:** `proof/absorb_blast_show_check.py` (red on base at filing: A1, A3, A4, A5). Our own FleckDefs and textures pass the art judge. A one-blast live look shows both kept mods (Better Explosions, Dynamic Effects Forge) loaded, with no doubled show. Full text in the item.
- **Changed 2026-11-24, his words** (OWNER:1795565769863524396): *"Let's drop all those mods and replace them with SO MUCH BETTER stuff."* This replaces his card of 2026-11-12 that kept Better Explosions and Dynamic Effects Forge: all three explosion-visual mods leave the lists when our show ships, so no stacking with a kept mod is designed. The design, its ranked set and its art list: `design/specs/2026-11-24-knockback-blast-show/design.md`.

## The test hooks go into Explosive Knockback (rimflow `RIMMANDRAKE_BUILD_MOD_TRACE_AND_RESET_HOOKS_BY_REFLECTION`)

- **Proposed by:** the Bridge v2 build order (`design/specs/2026-11-23-bridge-v2/06_build_order.md`, "first use in Explosive Knockback and FlowWorks when each next advances"), filed 2026-11-24 6:41 PM PST by the ticket that built the hooks.
- **What:** compile `src/RimMandrake/_Shared/TestHooks/RMTestHooks.cs` into `src/RimMandrake/ExplosiveKnockback/Source/RimMandrake_ExplosiveKnockback.csproj` (its RELEASE build too); an `[RMReset]` and an `[RMDigest]` hook over the per-scene state that the mod keeps (the builder lists each static cache, counter and pending callback first); `RMTrace.Emit` at the branches that a scene must tell apart, first in the storeroom bomb pit. Contract and rules: `design/specs/2026-11-23-bridge-v2-mod-hooks/boundary.md`.
- **Why not now:** a mod converts its scenes when it next advances, as a planned change of its next version; no current bar moves. The hooks are test apparatus: they add no bar and no player-facing behaviour. A helper's recommendation: the version in which this mod's scenes move onto the scene library. The Conductor decides the version at filing.
- **Acceptance test:** live, `jawa/mod_hooks action=list` lists the mod with build `RELEASE`, `trace` yes, a reset hook, a digest hook and no problem; `action=prove step=clean`, one scene act that dirties the state, `step=dirty` reads `digestProven` true; `action=reset` then reads `verified`. Offline: `python3 src/RimMandrake/Utils/run_selftests.py --only src/RimMandrake/bridgetools/selftest_test_hooks.py` stays green. Red at filing: the mod's csproj does not compile `RMTestHooks.cs`.

## A lit pool of chemfuel throws like any harmful blast (rimflow `RIMMANDRAKE_PROVE_LIT_CHEMFUEL_BLAST_THROWS_WITH_KNOCKBACK`)

- **Proposed by:** the owner, 2026-11-26 (OWNER:1795663708692199732): *"RULING: Lighting Chemfuel like that is an Explosion that should work with Explosive Knockback. We should verify they play nice together and that it would blow everyone back."*
- **Why not 0.2.0:** 0.2.0 passed his walk on 2026-11-26 before this ruling. Today FlowWorks burns a lit pool with no explosion, so the explosion is FlowWorks work; this mod owes only the check that the throw follows. Record: `record.json` d_chemfuel_is_explosion.
- **Acceptance test:** none yet, because FlowWorks first decides which explosion a lit pool makes. When it does, the check is a live scene: colonists stand beside a pool of chemfuel, one fire lights it, and each colonist is thrown away from the pool. The control is the same pool lit with Explosive Knockback's master switch off, where nobody is thrown.

## A blast bigger than one cell throws over a bigger range, a whoosh (rimflow `RIMMANDRAKE_DESIGN_KNOCKBACK_WHOOSH_FOR_BLASTS_OVER_ONE_CELL`)

- **Proposed by:** the owner, 2026-11-26 (OWNER:1795663740423093535): *"The \"blowback\" range of setting a whole moat of chemfuel on fire should be bigger than the squares of the moat itself (expanding air) similar to igniting gas vapors in the air. So that's a new ticket for Explosive Knockback: what happens when something bigger than 1 square blows up? Let's make sure it has a REALLY big range of \"whoosh\" knocking things back (needs some design work to well define this)."*
- **Why not 0.2.0:** it is new design (his words: "needs some design work"), and it came after 0.2.0 passed. It extends the gas chain (d_gas_per_clump) and the chemfuel ruling above. Record: `record.json` d_big_blast_whoosh_next.
- **Acceptance test:** none, because the rule is not defined yet. The design pass writes the test with the bars.

### Design draft of the whoosh (2026-11-27)
- `design/specs/2026-11-27-knockback-big-blast-whoosh/design.md` (Designer pass of work bundle WB-mod-FlowWorks-20261127-063415): one whoosh event over the set of burning cells, a push from the nearest burning cell through the open air (walls block, an open door weakens), reach that grows with the burning area, one visible wave and one sound; proposed bars with their cheapest tests; three questions for him with recommendations.

## After the 0.2.0 pass: a thrown colonist is not sent back to its haul (the owner's card of 2026-11-27)

- **His decision:** card of 2026-11-27 9:51 PM PST, "Leave it for hauling". The thrown colonist takes its next job by priority. The stack it carried lands on its own path and waits for any hauler, as in the passed 0.2.0. His words on the card before it, 9:25 PM PST: "I don't read this as a fault. A colonist hauling something loses the haul... it flies out of their hand and lands awhile later. Sounds great! what's the problem?"
- **No new version.** No Design Version 0.2.1 opens for this. No bar moves. The tag `mod/ExplosiveKnockback/v0.2.0` stays on its pass commit.
- **What was done:** rimflow `RIMMANDRAKE_REVERT_KNOCKBACK_HAUL_WALKBACK_HE_LIKES_THE_SCATTER` took out the walk-back code of 11fffbf13b (the colonist waited for its stack to land and was given the haul back). The game code equals 0.2.0 again. The verdict of scene `sc_pawn_arc` no longer needs the haul back: it reads the flight, the landing cell, the stun and a job after the stun, so a colonist that walks away passes. The offline selftest `selftest_explosiveknockback_no_haul_back_for_stack_in_flight.py` keeps the walk-back out.
- **Kept from 0.2.0:** the haul memory (`RM_PawnFlyerPatches.Hauling`, `ResumeHaul`). It still gives the haul back when the stack is on the map at the landing: a stack too heavy to fly, dropped on the start cell, or a stack that came down before the colonist.

## Ignition owns soot; Explosive Knockback uses Ignition's soot when loaded (Ignition fork HIS-2, 2026-12-01)

- **Proposed by:** the owner, about 9:48 PM PST 2026-12-01, answering fork `HIS-2` of `design/specs/2026-12-01-ignition-absorb-census/one_page.md`: *"2) Ignition owns soot, explosive knockback uses it if it's loaded or ignores it (doesn't have it) if not"*
- **What:** Ignition owns soot on buildings, floors and pawns (`RM_MapComponent_Soot`, `RM_KnockbackSoot`, `RM_FE_Charred`, census rows `C004`, `C005`, `X002`, `X003`). When Ignition is loaded, Explosive Knockback uses Ignition's soot contract on blasts; when Ignition is not loaded, Explosive Knockback ignores soot (it has no soot of its own).
- **Why not 0.2.0:** 0.2.0 already passed with `blast_show_soot_on_things` and `blast_show_soot_on_pawns`. Neither bar moves today, and no version opens now. When Explosive Knockback next advances after Ignition is a sound home, soot leaves Explosive Knockback and those two passed bars and their tests move to Ignition with the soot (preserving saved defNames `RM_KnockbackSoot` and `RM_FE_Charred`).
- **Acceptance test:** none yet (moves with the Ignition integration pass). When built: with Ignition loaded, a blast applies building/floor and pawn soot through Ignition's soot contract (and the moved `blast_show_soot_on_things` / `blast_show_soot_on_pawns` checks pass in Ignition); without Ignition loaded, Explosive Knockback blasts run cleanly with no soot and no errors.

## Explosive Knockback keeps its blast and planned air wave; Ignition takes smoke, lingering air, and hot-blast ignition (Ignition fork HIS-4, 2026-12-01)

- **Proposed by:** the owner, about 9:48 PM PST 2026-12-01, answering fork `HIS-4` of `design/specs/2026-12-01-ignition-absorb-census/one_page.md`: *"4) Explosive Knockback keeps what it has, but anything about smoke or lingering effects in the air go to Ignition (as well as lighting things on fire after a hot explosion washes past, unlike now)"*
- **What:** Explosive Knockback keeps what it has (its blast show — flash, fireball, sparks, debris, ripple, craters, shake — its throws, and its planned expanding air wave `RM_KnockbackWhoosh`, census rows `D015`, `D016`). Everything about smoke (`DrawSmoke`, census row `C001`) and about effects that linger in the air goes to Ignition, as does lighting what can burn after a hot explosion washes past (which does not happen today). Explosive Knockback notifies Ignition that a blast or wave happened; Ignition decides smoke, lingering air effects, and hot-blast ignition.
- **Why not 0.2.0:** 0.2.0 already passed (`blast_show_smoke` stays untouched in 0.2.0 today), and no version opens now. The handoff runs at Explosive Knockback's next version once Ignition is a sound home.
- **Acceptance test:** none yet (written with the Ignition integration pass). When built: Explosive Knockback fires its blast notification on explosions and whoosh waves while keeping its throws, blast show, and whoosh push; with Ignition loaded, Ignition owns blast smoke, lingering air movement, and ignition of burnable targets washed by a hot blast; without Ignition loaded, Explosive Knockback runs its blast show and throws cleanly with no smoke/air simulation of its own.

## Handoff checks for the Ignition air and soot work

When the first [Ignition design](../../../Ignition/plan.md) has a proven build, scope the next version's
AirWave, SmokeSource and AshAndBurn handoffs. The current passed version keeps its implementation and proof.

- Carry `blast_show_smoke`, `blast_show_soot_on_things` and `blast_show_soot_on_pawns` with the applicable
  cases of `T_BLAST_SHOW_OFFLINE` and `sc_blast_show`. Check the same blast with Ignition present and absent.
  With it present, require visible lingering smoke and optional deposits on buildings, floors and pawns from
  one notice. The absent arm keeps the push and immediate show, with the delegated smoke and soot absent.
- Keep `sc_blast_show` on the native instant flash, sound and throws where it already reads them. Use matched
  open/closed door lanes and one declared gas or liquid group with duplicate delivery to prove one push
  handoff, no cross-wall effect and ignition only on eligible exposed fuel. See the
  [Ignition blast scene](../../../Ignition/scenes.json) and [contracts](../../../Ignition/contracts.md).

## The air wave: input for 0.4.0 (moved from the 0.3.0 scope page, 2026-12-05)

His card of about 11:35 PM PST 2026-12-05 (`OWNER:1796542557322476758`) picked "Handoff now, wave next": "The wave is
0.4.0, built once on Ignition's signal." The blocks below are the wave's part of the 0.3.0 scope page as it stood before
his answer, unchanged. Nothing here is opened. 0.4.0 also takes the read of Ignition's flash signal and the removal of
the reach into the Cauldron's gas by name (`RM_KnockbackCompat.cs`); the wave must know which cells caught, and FlowWorks
sends that through Ignition from its third version.

The five recommendations that the page gave him for the wave: the wave is the reason to open its version; a large gas
cloud throws as far as a liquid fire can, with reach set by the fuel; the wave bends through an open doorway; the wave
has its own strength setting; the version waits until FlowWorks can report the cells that catch.

### A wave of air from a large fire

A moat or gas cloud that catches together sends out a wave. The wave is the **whoosh**, a push of moving air. It follows the shape of the fire. A pawn inside a ring flies away from the near bank, toward the middle. Where equal pushes meet, the pawn jolts in place.

A wider fire of the same fuel reaches farther. The wave bends through open doors and gaps and weakens along the way. Closed doors, walls and tight diagonal corners stop it. The wave pushes without dealing damage. Usual landing impacts still apply. A shield belt can stop a damaging blast. The air push spends none of its charge.

Gas still bursts clump by clump. A lone clump keeps its gentle shove. Liquid fuel keeps its own fire and blast damage. Standard blasts keep their existing throws. The wave and its own bursts share a throw decision for each pawn or good. The stronger eligible throw wins. A save during a wave keeps pending throws. Fuel running out ends the source of the wave. Explosive Knockback tells Ignition when a blast or wave happens; Ignition owns smoke, lingering air effects, and lighting what can burn after a hot explosion washes past (owner 2026-12-01, `HIS-4`). A map with no active wave gains no extra cell scans or chores.

**Size.** Large. This adds a timed push through open air, links it to existing throws, and gives it a visible edge.

**Needs.** FlowWorks reports where and when chemfuel or astrofuel catches, with the fuel at each cell. The current FlowWorks notices report a location and a count. Explosive Knockback owns the shared rules. FlowWorks declares its fuel sources and reports the cells when both mods are present. The Cauldron supplies vent gas through the existing ignition hook. Gas works with FlowWorks absent. FlowWorks keeps its own fire when Explosive Knockback is absent. [Fuel notices](../../../../../src/RimMandrake/FlowWorks/Source/RM_LiquidFire.cs#L1671) · [Whoosh study](../../../../specs/2026-11-27-knockback-big-blast-whoosh/design.md) · [Cross-mod rule](../../../../RimMandrake/standing_rulings.md#a-need-that-crosses-two-mods-the-acting-mod-owns-the-contract-the-items-mod-declares--owner-2026-11-29)

His words on the wave:

> "The "blowback" range of setting a whole moat of chemfuel on fire should be bigger than the squares of the moat itself (expanding air) similar to igniting gas vapors in the air. So that's a new ticket for Explosive Knockback: what happens when something bigger than 1 square blows up? Let's make sure it has a REALLY big range of "whoosh" knocking things back (needs some design work to well define this)."

- **IN** Build the wave (`RIMMANDRAKE_DESIGN_KNOCKBACK_WHOOSH_FOR_BLASTS_OVER_ONE_CELL`). It gives a large fire reach beyond the fire's edge. [Backlog](README.md#L42)
- **IN** Use the whoosh draft for the wave's shape, shelter, throw and timing. The draft gives the owner choices above and a cheap test plan. [Backlog](README.md#L48)

### The look and sound of the wave

Bent air and dust show where the push is now. The wave ends where the push ends. The player hears a shared blast cue as the wave starts. The existing flash and fire still show where the fuel catches.

**Size.** Medium, within the wave block. The front must match the push on screen and share its sound and shake across the burning area. **Needs.** Explosive Knockback's blast art and an existing RimWorld blast sound for the first look. **Recommendation.** IN with the wave. Its visible edge helps players read the push. [Whoosh study](../../../../specs/2026-11-27-knockback-big-blast-whoosh/design.md#6-the-look-and-the-sound-of-the-shockwave)

### The wave's Mod Settings (as proposed)

Players get a default-on **Large fires push with a wave** switch. Keep the existing master switch and plain switches for the major features. These cover throws, flying goods, rebounds, storage, impact damage, gas, pits, shields and blast effects. The master switch stops the wave. The gas switch stops gas waves. The wave switch leaves ordinary throws on. Keep tuning under the switch it serves. Explain that the fire switch controls the default flame throw. Weapon overrides retain their own tuning. With every switch off, vanilla fire and explosions still play normally.

### The bars proposed for the wave

- When a large patch of fuel catches together, the wave throws pawns and loose goods beyond the burning edge.
- A wider fire of the same fuel sends the wave farther.
- Pawns fly away from the nearby fire. They jolt in place where balanced pushes meet.
- The wave weakens through an open door. A sealed room shelters the pawns and goods inside.
- Bent air and dust reach a pawn as it moves. The visible wave ends where the push ends.
- The wave reads as a shared sound and shake. Pawns and goods move without repeated launches from its own bursts.
- A large wave passes while the game keeps moving smoothly.
- A wave continues after a reload and throws the pawns and goods it was about to reach.
- The player can turn the wave off in Mod Settings and still see ordinary blasts and gas clumps.

### Offline simulation for the wave

**Yes.** The wave has many shapes and timing cases. A live game is slow for the full range. Run the shipped planner against a fake map grid and clock. Cover ignition, joins, travel, launch, expiry and reload. Vary isolated cells, trenches, rings, pools, gas clouds and separate fires. Vary fuel from a weak flash to a large burning area. Place targets near, far, inside, behind walls and where waves meet. Vary open doors, diagonal gaps, easy-to-move goods, heavy pawns and switch states.

Check reach, direction, shelter, arrival, repeated launches and switch-off offline. Reuse the existing throw tests for mass, storage, pits and ordinary blasts. Check live that the real map reads the same air paths. Use a small staged moat for the visible push. Use a separate large-moat frame check with the wave off as the control. Use a small Cauldron gas scene with FlowWorks absent for that combination. Reload once during wave travel to see the pending throws. Save a pawn in flight and compare its actual landing before and after a reload. Those checks need RimWorld for fuel events, flight, save data, sound, pictures and frame time. Stage each claim with the smallest mod list it needs. A raid adds no evidence for these bars. [Whoosh study](../../../../specs/2026-11-27-knockback-big-blast-whoosh/design.md#9-each-bars-cheapest-test) · [Test table](../test_table.md)

### Pictures to draw for the wave

- Draw a curved strip of bent air with soft ends. Use the existing air ripple for the first in-game draft.
- Draw low dust streaks that lift along the wave on bare soil and sand.
- Draw loose snow and leaf wisps for the wave on snow and grass.
- Draw a small ground puff for a pawn jolted where pushes meet.

Use transparent edges and RimWorld's painted look. Draw the pieces so they can follow a trench, a ring or an open doorway. These shapes give art a starting point before the bars lock. Use the same boundary for the art and the push. Bring the moat scene to the owner's early look for the wave and sound. [Whoosh art study](../../../../specs/2026-11-27-knockback-big-blast-whoosh/design.md#6-the-look-and-the-sound-of-the-shockwave)

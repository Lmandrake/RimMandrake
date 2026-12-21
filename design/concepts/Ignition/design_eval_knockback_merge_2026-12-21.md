# Design evaluation: is Explosive Knockback part of Ignition? (2026-12-21)

Line `RIMMANDRAKE_DESIGN_EVALUATION_IS_EXPLOSIVE_KNOCKBACK_PART_OF`, written by a detached BENCH run on the Conductor's
order. This page is a design evaluation. This page changes no code, no locked bar and no next-version entry.

His words (2026-12-21, 12:56 PM PST, said.py S20261221T205656Z-4753): *"I'm starting to wonder if Explosive Knockback
is merely part of Ignition. That's worth a design evaluation by you."* His words at 1:07 PM PST: *"The reason I ask
about Ignition is because Ignition is also about high wind and its interactions with fire, and that's the whoosh too."*

**Answer in one line.** Keep two mods. Make the whoosh a short outward pulse of local wind in Ignition's existing wind
model (the mirror of the fire-weather inflow that Ignition already builds), and keep the throw (who is pushed, how far,
the bruise, the knock-down and the landing) in Explosive Knockback, which reads the pulse through one push notice.
This answer is option D below. Option D moves the whoosh (the wave of the EK 0.4.0 plan) out of the Explosive Knockback 0.4.0 plan, which his card of
2026-12-05 put there, so the move is his call or the Conductor's mindful call.

## What was read

- Explosive Knockback (EK): `design/concepts/ExplosiveKnockback/plan.md`, `version/VERSION.json` (0.3.0, locked
  2026-12-06, 72 locked bar ids), `version/next_version/README.md` (the 0.4.0 whoosh entry and the handoff entries
  `HIS-2`, `HIS-4`), `design/specs/2026-11-27-knockback-big-blast-whoosh/design.md`, and
  `src/RimMandrake/ExplosiveKnockback/Source/` (14,867 lines of C# with self-tests and proof scenes; 54 setting
  controls in `RM_KnockbackMod.cs`).
- Ignition: `design/concepts/Ignition/plan.md`, `contracts.md`, `version/VERSION.json` (0.2.0, locked, 28 locked bar
  ids) and `src/RimMandrake/Ignition/Source/` (21,641 lines; 29 setting controls in `RM_IgnitionSettings.cs`).
- The chemfuel blast that he saw: `src/RimMandrake/FlowWorks/Source/RM_LiquidFire.cs` `RM_IgnitionBlasts` (one Flame
  `GenExplosion.DoExplosion` when a chemfuel body is first lit; EK throws from it at fire's half strength).
- The mods that declare against EK: `src/RimMandrake/KineticArms/` (the grav-ram and the palm thumper set
  `RM_KnockbackExtension`; `About.xml` lists EK).

## 1. Shared mechanisms and single-owner mechanisms

| Mechanism | Explosive Knockback | Ignition | Shared? |
| --- | --- | --- | --- |
| **Air reach through a room** (walls and shut doors stop air, open doors and gaps weaken it) | None today: who a blast pushes is vanilla's explosion cell set (line of sight), read in `RM_Patch_DamageWorker_ExplosionKnockback.cs` on `DamageWorker.ExplosionDamageThing`; the walk in `RM_KnockbackMath.cs` is the thrown body's flight path, not air. The 0.4.0 whoosh draft adds an air flood of its own (design.md §4 steps 1-2). | `RM_BlastAftermathKernel.Reach` in `RM_BlastKernel.cs` (an open door passes 0.5) and room exchange in `Game/Air.cs` (an open door passes 1.0). Ignition alone already has two door numbers. | **Would be duplicated.** Built as drafted, the EK whoosh flood would be a third air-reach rule beside Ignition's two. |
| **Blast event identity** (one notice per explosion, no double handling) | `KbExplosionLedger.TryAdd` (each thing thrown once per blast id). | `RM_BlastDeduplicator` (each blast handled once per event id). Ignition hears every explosion itself (`RM_KnockbackShowPlan.cs` line 13). | **Yes, parallel.** Both mods patch the same vanilla explosion and each keeps its own ledger. |
| **Pressure / the whoosh** (air pushed out by a large burning area) | Planned for EK 0.4.0 (`RM_KnockbackWhoosh`, next_version README §A wave of air from a large fire). Not built. | Local fire weather is **built**: `Game/FireWeather.cs` computes each burning area's column and its inflow, and the inflow is a `FireInflow` local wind source (`Kernel/RM_WindKernel.cs`) that plumes, readers and the fire edge all read (bar `fire_weather`, switch `fireWeatherEnabled`). | **Yes, in substance.** Both are air moving because fuel burned: the whoosh is the outward pulse, the fire weather inflow is the steady draw that follows. He names this link at 1:07 PM. |
| **Wind** (bearing, gusts, calm, the vector at a cell) | None. EK reads no wind. | `RM_WindKernel.cs`, `Wind.cs`; the Wind contract. | Ignition only. |
| **Heat** (hot air that lights fuel, heat that hurts) | None of its own. Blast damage is vanilla's. | Hot blast lights exposed fuel (`IgniteStrength`), hot walls, shimmer, embers. | Ignition only. |
| **Gas flash** (a combustible gas cloud catching) | The gas chain: a burst per clump, a one-cell shove (`RM_KnockbackCompat.cs`, reaching the Cauldron's gas by name until 0.4.0). | The GasSource and AirWave contracts publish one flash notice per real group. | **Yes, in transition.** EK 0.4.0 was already to read Ignition's flash notice. |
| **Impulse** (throw decision by mass and force, flight, landing, impact, rebound, pits, shields, storage, containers, goods in flight) | All of it: `RM_KnockbackPlan.cs`, `RM_KnockbackMath.cs`, `RM_ThingFlyer_Knockback.cs`, `RM_PawnFlyerPatches.cs`, most of the 72 bars. | None. Contract AirWave: "Explosive Knockback owns the push"; `Blast.cs`: "Ignition throws nothing." | EK only. |
| **Instant blast show** (flash, fireball, sparks, debris, ripple, shake, scar) | `RM_KnockbackShow.cs`, `RM_KnockbackShowPlan.cs`. | None. | EK only. |
| **Blast aftermath** (smoke, soot, lingering air, hot-blast ignition) | None since 0.3.0 (his `HIS-2` and `HIS-4` rulings of 2026-12-01). | `Blast.cs`, `RM_SootKernel.cs`, blast smoke. | Ignition only, by his ruling. |

**Reading of the table.** The two mods share the *air*: reach through rooms, event identity, the gas flash and the
coming whoosh. Everything else in EK is the *body in motion* (the impulse and its consequences), which Ignition does
not touch and which works on blasts that have no fire at all: a frag grenade, a mortar shell, KineticArms' grav-ram and
palm thumper. Everything else in Ignition is *fire and air over time* (wind, moving fire, embers, smoke, breathing, ash,
heat), which EK does not touch. The overlap is real and it sits in one place: the whoosh and the air reach it needs.

## 2. Options

### Option A: merge Explosive Knockback into Ignition

- **Cost.** Large. Move 14,867 lines of EK source, self-tests and proof scenes into Ignition; change the packageId
  `mandrake.rm.explosiveknockback`, the namespace and the Scribe class names of the map component and both flyers;
  re-point KineticArms' `RM_KnockbackExtension` declarations and its About.xml dependency; merge 72 locked EK bars into
  Ignition's 28-bar version; re-run the EK offline suites (T_KERNEL, T_FUZZ, T_SITUATION_MAP_OFFLINE,
  T_BLAST_SHOW_OFFLINE) and every live EK scene under the new assembly. The merge itself builds none of his asks: the
  whoosh's builder still designs and builds the whoosh after the move.
- **Risk.** High. Both versions are locked (EK 0.3.0, Ignition 0.2.0); a merge reopens both and every proven bar must be
  proven again in a 36,000-line mod. Save break of in-development saves (no player saves exist; the risk is to our
  staged fixtures and keepers). Coupling: a defect in wind or smoke would hold back a knockback fix, and a frame-time
  fault would have one larger suspect.
- **The player's view.** One mod named for fire and air that also throws people from a frag grenade. A player who wants
  knockback must take the whole fire, smoke, breath, ash and wind simulation and its cost; KineticArms' kinetic weapons,
  which have no fire, would need it too. A player who wants Ignition without knockback must find its switch.
- **Mod Settings result.** About 83 controls on one page (54 from EK, 29 from Ignition), with throws, storage,
  containers and pits beside wind, ash and red sun. Mitigable by groups, but the page is the hardest to read of the
  three options.

### Option B: keep two mods, joined by one shared air-reach kernel

- **What moves.** The whoosh's *source* moves from the EK 0.4.0 plan to Ignition: grouping a large burning area into
  one event, its reach, its direction field, its timing, its heat. The whoosh's *throw* stays in EK: Ignition publishes
  one push notice on the AirWave contract (cells, direction, strength, arrival tick, cause), and EK's existing
  `KbPlanner.Decide` turns it into throws, knock-downs and bruises, as the whoosh draft already planned (design.md §4
  step 6: "it adds no second thrower").
- **What is shared.** One Verse-free air-reach kernel under `src/RimMandrake/_Shared/` (the existing pattern:
  `<Compile Include>`, internal, each assembly its own copy, as `_Shared/AirHeat` and `_Shared/SettingsKit` are). The kernel
  replaces `RM_BlastAftermathKernel.Reach` and the whoosh draft's own flood, so the whoosh and Ignition's hot blast
  share one rule for walls, shut doors, open doors, gaps and diagonal corners. The kernel is a shared *air* kernel, not a shared
  throw kernel: the throw kernel is the whole of EK, and sharing it would be option A by another name.
- **Cost.** Medium. One new shared file with its offline test (the two existing Reach rules have different door numbers;
  the builder picks one number and the cases of both suites re-run). Ignition gains the whoosh event and field (the work
  already sized "Large" for EK 0.4.0 moves rather than grows). EK 0.4.0 shrinks to "throw from a push notice" plus the
  fold of a whoosh plan with per-cell blast plans. KineticArms does not change.
- **Risk.** Low to medium. A contract between two mods can drift; the contracts.md census check and one live scene with
  each mod present and absent decide it. The locked versions stay locked; both changes are next-version work.
- **The player's view.** Two mods with plain names. With both: a lit trench whooshes, the air pushes and burns, people
  are knocked down or thrown, and the fire behind it roils. With Ignition alone: the whoosh burns and is seen and heard,
  nobody flies. With EK alone: every blast throws as today, and a lit chemfuel body throws from FlowWorks' one blast.
- **Mod Settings result.** Ignition gains one switch, *Large fires send out a whoosh of hot air* (default on), and a
  reach tuning under it. EK gains one tuning, *Whoosh push strength*, under its master switch: the whoosh is moving air
  with its own strength, not a flame blast at half (the whoosh draft's own recommendation, design.md §12 question 2).
  All switches off on both pages: vanilla fire and explosions play.
- **Precedent and its limit.** EK and Ignition already link `_Shared/SettingsKit`; EK links
  `_Shared/HarmonyResilience`. Each assembly holds its own copy, so two mismatched mod versions can run two versions of
  the shared rule.

### Option C: keep them as they are

- **Cost.** Lowest now. EK 0.4.0 builds the whoosh as drafted, with its own air flood and its own heat-free push.
- **Risk.** Medium. The planned wave is already "built once on Ignition's signal" (his card of 2026-12-05,
  next_version README §The air wave: input for 0.4.0) and already notifies Ignition for hot ignition, so C is closer
  to B than its name says. The fault it keeps: the whoosh's air flood in EK would be a third air-reach rule beside
  Ignition's two, and the pulse would not be part of the wind that plumes, embers and the fire edge read, although the
  inflow after it is. Two such rules are the "two deciders of one fact" fault of `CODE_REVIEW_STANDARD.md`.
- **The player's view.** Unchanged from today. The whoosh and the fire after it are made by two mods that do not share
  a picture of the air.
- **Mod Settings result.** EK gains the proposed *Large fires push with a wave* switch; Ignition unchanged. Two switches
  on two pages can each half-disable one whoosh.

### Option D: the whoosh is a pulse of local wind in Ignition; EK throws from it (recommended)

Raised by the second reader (see the end of this page), and verified in the source.

- **What it is.** Ignition already turns a burning area's heat into a `FireInflow` local wind source. The whoosh is
  the same source run the other way for a short time when a large area catches at once: a strong outward pulse whose
  reach grows with the burning area, carried by Ignition's existing air (walls and shut doors stop it, open doors weaken
  it). Ignition publishes the pulse once on the AirWave contract as a push notice (cells, direction, strength, arrival
  tick, cause). EK throws from the notice with its existing `KbPlanner.Decide` (the draft's "no second thrower",
  design.md §4 step 6), folded with any per-cell blast throw.
- **Cost.** Medium, smaller than B: no new shared kernel. The draft's event rules (design.md §3) and the reach and
  timing rules (design.md §4 steps 3, 4 and 7) move to Ignition; EK 0.4.0 shrinks to "throw from a push notice" and
  the fold. Ignition's two door numbers (0.5 in `Reach`, 1.0 in `Air.cs`) still need one ruling, inside Ignition.
- **Risk.** Low to medium. A contract between two mods can drift; the contracts.md census check and one live moat
  scene with each mod present and absent decide it. A save during a wave must keep the pending push notices on
  Ignition's side and the pending throws on EK's (the draft accepted losing in-flight wave throws, design.md §11; the
  split makes the boundary a place where they can be lost twice). The frame-time bar `whoosh_no_hitch` and the reach
  default (design.md §8) belong to Ignition under D.
- **The player's view.** As B. The whoosh bends the smoke and embers the same instant it pushes people, because it is
  the same wind they read; the roiling inflow follows it.
- **Mod Settings result.** As B: Ignition's whoosh switch and reach; EK's whoosh push strength.
- **What is lost.** With EK alone, the "REALLY big whoosh" that he filed for EK on 2026-11-26 cannot happen; EK alone
  keeps FlowWorks' one blast per lit body.

## 3. Recommendation: option D (option B's split, without a new shared kernel)

Evidence for a two-mod split (B or D) over A:

- **EK's core works without fire.** KineticArms' grav-ram and palm thumper declare `RM_KnockbackExtension` and depend on
  EK (`src/RimMandrake/KineticArms/About/About.xml`); a frag grenade and a mortar shell throw with no fuel and no wind.
  Under A, a fire-free kinetic weapon mod would need the whole fire and air simulation.
- **The owner already drew this line.** On 2026-12-01 (`HIS-4`) he moved smoke, lingering air and hot-blast ignition
  to Ignition and kept the throws in EK: *"Explosive Knockback keeps what it has, but anything about smoke or lingering
  effects in the air go to Ignition"*. Today: *"these are topics for Ignition to implement, not Explosive Knockback. So
  Explosive Knockback is good here."* A erases the line. **But** HIS-4 also kept EK's *planned* wave
  (`RM_KnockbackWhoosh`) in EK, and his card of 2026-12-05 made the wave EK 0.4.0. Moving the wave's air to Ignition
  (B or D) changes that assignment: it is his call or the Conductor's mindful call, logged.
- **The overlap is narrow and concrete.** Section 1 finds one shared fact (air reach) and one shared event (the
  whoosh). Putting the whoosh's air in Ignition removes the would-be third air rule; a merge moves about 14,900 lines to
  remove the same overlap.

Evidence for D over B and C:

- **His 1:07 PM reason fits D exactly.** *"Ignition is also about high wind and its interactions with fire, and that's
  the whoosh too."* Under D the whoosh *is* wind in Ignition's model, the outward twin of the built `FireInflow`.
- **D needs no new air rule.** B adds a `_Shared` kernel with per-assembly copies; D uses Ignition's air, which already
  exists, and EK reads a notice, as the AirWave contract already says ("Explosive Knockback owns the push").
- **C keeps the whoosh outside the wind** that bends the smoke and embers right after it, and builds a third air rule.

What would change this recommendation: if KineticArms and every fire-free blast were dropped from the game, EK's
reason to stand alone would be weaker, and A would cost the move only. If he reads "the whoosh for more than one square
of anything is acceptable" as "what I saw is enough" (one blast per lit body), the wave is not wanted at all and the
cheapest answer is option F: light heat, bruise and knock-down on FlowWorks' existing blast, no wave.

## 4. Who owns each of his asks under option D

| His ask (2026-12-21) | Owner | How |
| --- | --- | --- |
| The chemfuel whoosh does some heat damage. | **Ignition** | The whoosh pulse carries heat; Ignition applies a light Burn to exposed pawns over a heat threshold, through the same air reach that lights fuel. FlowWorks' blast is a vanilla Flame explosion (`RM_LiquidFire.cs`, `DamageDefOf.Flame`), which may already burn pawns inside its radius: not read live; a live read of Burn hediffs decides how much is owed. |
| The chemfuel whoosh does some bruise damage. | **Explosive Knockback** | A push notice above the knock threshold gives a light Blunt (bruise) through the existing impact path; scaled well below a throw into a wall. |
| The whoosh may knock people over briefly, far less than a throw into a wall. | **Explosive Knockback** | A brief knock-down (a short stun on the spot, or a one-cell jolt) from a push notice; the existing wall-impact scale stays the comparison. One mod decides the body's reaction, so a thrown pawn never also takes a second knock-down from Ignition. **Gap:** with Ignition alone, the whoosh burns but nobody is bruised or knocked over; this ask is met only with both mods. |
| A whoosh over more than one square is acceptable. | **Ignition** (the pulse), **EK** (the throw) | Ignition groups the burning cells into one whoosh event and its reach; EK throws from it. The whoosh draft's event rules (design.md §3) carry over to Ignition. His words read two ways: "a multi-cell wave is welcome" (the reading here) or "what I saw is enough"; the second makes option F the answer. |
| The fire after a whoosh is VIOLENT: twisting, roiling, heating the area massively. | **Ignition** | Moving edge, fire weather and heat: a burst of local fire weather and strong local heat after a large catch. His words already assign it. |
| Ignition draws light smoke after a blast. | **Ignition** | Blast smoke is Ignition's since 0.3.0 (`RM_BlastKernel.cs`, `SmokePerRadius`); tune it light for a chemfuel whoosh. His words already assign it. |

The camera ask of the same message (point the camera at a burning vent gas place for the brown square question) is a
live-game act outside this evaluation; it is not done here.

## Next steps (recommendations for the Conductor; nothing here is enacted)

- Decide (his call or a logged mindful call) the move of the whoosh from EK 0.4.0 to Ignition. The move changes his card
  of 2026-12-05 ("The wave is 0.4.0, built once on Ignition's signal") and the wave part of HIS-4.
- If moved: write the whoosh pulse into Ignition's next-version list, with the frame-time bar `whoosh_no_hitch` and the
  reach default, and a matching EK 0.4.0 entry ("throw from an Ignition push notice, with its own push strength"). EK's
  next_version README is append-only for agents; its whoosh entry stays until he rules on it.
- The three open questions of the whoosh draft (design.md §12: big gas clouds, fire at half, round corners) stand under
  D; D answers question 3 (moving air round corners) by using Ignition's air.
- Ignition owes one door-transmission ruling (0.5 in `Reach`, 1.0 in room exchange) whichever option is taken.

## Second opinion and what changed

Codex is held for art jobs only (stop ct_001265, his order of 2026-12-20), so `gpt_consult.py` refused the consult
and sent it to another provider. A fresh Opus reader (rm-consult) that did not write this page read the draft and the
source. The reader verified the line counts, setting counts, bar counts, quotes, `Blast.cs` "Ignition throws nothing" and
KineticArms' dependency on EK. Folded in from its findings: local fire weather is built, not planned; HIS-4 and the
2026-12-05 card kept the wave in EK, so the move is a decision; EK's push set today is vanilla's line of sight, not an
air walk; Ignition has two door numbers; the whoosh is not "fire at half"; option C was drawn too weak; the Ignition-
alone gap for the bruise and knock-down; the reading of "more than one square"; options D (wind pulse) and F (no wave);
the frame-time owner and the save boundary. Not taken: a runtime query of Ignition's AirWave from EK for ordinary
blasts (EK's ordinary throws follow vanilla's explosion cells, and that is not a duplicate air rule).

## 1. STRONGEST

- **One wind, plainly readable.** Smoke, fire and ash agreeing gives the player one rule to learn and makes the whole suite coherent.
- **Fire with a head and flanks.** Direction creates tactical choices without needing several classes of fire.
- **Fuel-specific plumes with readable ground exposure.** The player can identify the source and choose where to work, fight or retreat.
- **Breaks, wet lines and manual back-burning.** These turn fire into terrain the player shapes, rather than another damage source.
- **Bounded ember spotting.** Visible landing points create urgent secondary threats and give prepared yards a purpose.
- **One ignition order with a thrown brand.** One deliberate action can serve grass, liquid and gas without adding a cupboard of tools.
- **A rhythmic vent that can be capped or flared.** It offers observation, exploitation and permanent mitigation in one landmark.
- **Ash fall, burial and existing footprints.** One storm can change movement, expose stories and leave recovery work without needing roof collapse.

## 2. CUT OR DEFER

- **Full controlled-burn automation:** defer until manual burning works; coordinating ignition, flank defence and retreat is substantial AI work.
- **Crawling, breath holding, oxygen depletion and back-draught:** defer together; each depends on a credible indoor model and safe rescue behaviour.
- **Silent lethal gas and sleepers who never wake:** cut the special sleep rule; it manufactures helpless losses to justify detectors.
- **Burning roofs and roof loads:** defer; roof materials, damage, access and sweeping are a separate construction system.
- **Crown fire and terrain funnel acceleration:** defer; first prove that ordinary directional fire offers enough decisions.
- **Fire-made weather:** defer beyond the core loop; finite fuel eventually ending a catastrophe does not make it playable.
- **Soot cleaning, clogged machines, self-heating stacks and empty-tank maintenance:** defer; these mostly add recurring obligations.
- **Permanent lung damage:** defer; it can turn one missed warning into years of reduced usefulness.
- **The fire kit, hand-tool catalogue and production buildings:** reduce sharply; most add inventory and recipes before adding distinct decisions.
- **World smoke, faction responses and raider fire tactics:** defer; they introduce another simulation scale and unresolved AI dependencies.
- **Named fires and bespoke art tales:** defer; useful flavour, but neither proves the fire game.
- **Combustible “dry ash”:** reject the generic rule; define combustible dust or residual fuel explicitly.
- **Burn-to-glass, cracked stone and slagged metal:** defer; ordinary grass fires should not become universal material-processing machines.

## 3. MISSING

- **Defence priorities:** mark the hospital as essential and the shed as expendable; crews concentrate effort where the player chooses.
- **Emergency hauling:** select medicine, fuel and animals to move before the front arrives; limited time forces a salvage choice.
- **Suppression reserves:** see how long stored water will last and reserve part for an escape lane instead of spending everything on the perimeter.
- **Exposure-aware job acceptance:** a rescue preview shows whether the pawn can reach clean air; automatic work stops before the return trip becomes impossible.
- **Emergency isolation:** one order cuts selected pumps, fuel feeds and ignition-capable machinery while leaving essential services running.
- **A short incident replay:** scrub through the wind shift, failed break and first spot fire to understand why the defence failed.

## 4. ENGINE

- **The Field:** memory is the easy part. Transport, byte rounding, active-cell bookkeeping and mesh updates determine cost and behaviour.
- Its main risk is numerical behaviour becoming gameplay: gas disappearing through rounding, drifting at update-dependent speeds or crossing stale barriers.
- **Plumes and Rooms:** cluster merging, wind history and obstacle handling are harder than the formula suggests. Room splits and merges must preserve contents.
- “Cost does not grow with the map” is false once rendering, deposition and spatial sampling are included. Shared formulas also do not guarantee that pictures communicate exposure.
- **Vanilla Stretched:** adding wind atop vanilla diffusion and dissipation can produce unstable balance and patch conflicts. Existing gas processing is not free capacity.
- Its “cannot” list is too absolute. Harmless smoke grenades and different rendering are policy or implementation choices, rather than consequences of four packed channels.
- **The Kernel:** perimeter cost omits burning interiors. Fuel consumption, damage, heat, extinguishing, path danger and compatibility still need representation.
- The room graph also needs open-ground nodes, pit topology and rebuilding rules. Its size is not merely the room count.
- **Set Pieces:** cheap authoring becomes expensive interaction handling. Overlapping events, doors, shelters, saving and cancellation still need consistent rules.
- Use them for incoming threats and presentation. Do not let event geometry override the protection afforded by a sealed room.
- **Prototype Plumes and Rooms first**, with vanilla `Fire` retained. Test a wind turn, a cliff, a doorway and a room split before adding layers.
- Choose a field if those tests require so many exceptions that the plume model stops being simpler.
- **Ash choices:** the sand grid couples materials; a separate grid duplicates integration; a ledger creates competing writers. Prototype ash over existing sand before choosing.
- **Code claims:** the accessible decompile supports the smoke-fleck gate, saved instigator and fuel-driven growth. Investigate Pyrelands’ spread restrictions before blaming vanilla extinction. [Fire source](https://raw.githubusercontent.com/IlyaChichkov/RimworldDecompiled/main/RimWorld/Fire.cs)
- Vacuum handling does not establish oxygen consumption or instant ship ventilation. Those remain new systems. [FireUtility source](https://raw.githubusercontent.com/IlyaChichkov/RimworldDecompiled/main/RimWorld/FireUtility.cs)
- Pin the exact 1.6 build and verify the 7,500-cell sweep, gas mutation APIs, glow behaviour and sand integrations. “Clearing, hiding and prints for free” is unproven.
- Moving code between mods need not lose saves. Preserve serialized type identities and keys, or supply migration; changing ownership is not itself the failure.

## 5. BOUNDARIES

- Pick **Whole Fire as a standalone mod**, delivered in narrow stages. Keep its internal fire, air and ash systems separable.
- Small Engine leaves competing fire laws. Two Mods adds dependency and fallback combinations before either system exists. Air in FlowWorks makes unrelated consumers depend on a large liquid mod.
- Packaging inside Baroque Biomes undermines the stated standalone use. Direct Sun need not share Ignition’s packaging decision.
- **Burning-liquid row:** assign ownership per fuel reservoir, rather than per cell. Liquid, flooring and furniture can legitimately burn together.
- That agreement must cover fuel consumption, heat, emission, suppression and extinction. A “this cell burns” report is insufficient.
- **Buckets and sprinklers row:** Ignition supplies fire-response rules; FlowWorks must still own liquid movement caused by suppression.
- **Pit and sluice rows:** depth alone does not establish gas containment. A liquid firebreak also stops being complete protection once vapour and embers can cross it.
- **Gas tap and geyser rows:** general capping can be Ignition’s tool. Source cycles, allowable extraction and condensate yields should remain with their source owners.
- **Acid-air row:** the exclusion is arbitrary. Airborne corrosive material should share transport while retaining its own injury rules.
- **Lungs and weather rows:** share exposure sampling without converting every dose into one smoke illness. Preserve chemical, radioactive, spore and explicitly nonlethal outcomes.
- **Screens and Watchers rows:** integration is required. Screens need transport barriers or sinks; readers need access to air outside vanilla’s grid.
- **Blast-column rows:** dramatic visible smoke need not automatically become harmful. Make harmful residue depend on what exploded or burned.
- **Footprints row:** keep the reusable track engine in Creature Behaviors. Ignition declares ash as a surface; standalone footprints then require a dependency or shared component.
- Pyrelands loses its **ecological timing** most painfully: burn cadence, regrowth, ash fertility and creature behaviour currently form one experience.
- Preserve those relationships alongside saves and approved presentation. Keep old serialized names where practical; test the showcase jointly.
- “Move the look byte for byte” cannot coexist with burying previously visible plants. Preserve the approved appearance where applicable, then explicitly review the new burial behaviour.

## 6. FIRST VERSION

- Pick **Fire you can fight first**, with enough of **See it first** to make smoke legible.
- Include shared wind, head and flanks, coarse dryness, explicit fuel exhaustion, a thrown brand and grouped smoke plumes.
- Include cleared breaks, manual back-burning, visible ember landings and reliable retreat. Smoke needs visible ground exposure and a simple recoverable effect.
- Demonstrate the same fire twice: an unprepared barn loses; a prepared defence survives at a cost. Include one genuine wind change.
- Add a tar-smoke comparison through one adapter. Wet lines can demonstrate FlowWorks integration, but basic defence must work without it.
- Keep out oxygen, room layers, custom roofs, gas plumbing, ash storms, permanent injuries, automatic burn crews and raid balance.
- Retain Pyrelands’ existing implementation until replacement behaviour passes. Do not migrate it merely to stage the walk.

## 7. RISKS AND CONTRADICTIONS

- The engine matrix mixes independent air, fire and ash choices. A field does not prevent efficient fire, and a graph does not automatically provide crown fire.
- Plumes and Rooms promises layers and back-draught from room fill values. Those features need additional state and exchange rules.
- “The black is safe” conflicts with hot ash, rekindling and smoke. Say **low fuel**, then evaluate current heat and exposure separately.
- A pit must not automatically upgrade a flash into a blast. Confinement needs an explicit rule the player can read.
- Two Mods gives wind to Air while promising wind-shaped fire without Air. That requires another dependency or another wind implementation.
- “No forecasts” conflicts with arrival-time alerts and predictive fire maps. Decide which estimates the player may receive.
- “Every damaging ember is drawn” conflicts with camera culling. Every landing must remain simulated and discoverable, including offscreen.
- One smoke illness conflicts with different gas chemistry and protection. Dust filtration, chemical protection and supplied air need distinct meanings.
- Standalone claims hide dependencies on Odyssey sand, Moving Dunes, Creature Behaviors, FlowWorks and the unshipped Direct Sun.
- Ash from local fires and ash that buries yards need different source budgets. Ordinary burning must not create implausible volumes or endless harvestable ash.
- Independent default-on switches create many unsupported combinations. Define what happens to existing gas, ash, jobs and adapters when a system is disabled.
- “Everything off is vanilla” is a separate compatibility promise once defs, dependencies and saved state have changed.
- Two models proposing similar ideas is not evidence of play value or feasibility.
- **Measure unknown 1:** can players read the threat and execute two distinct successful defences without constant drafted micromanagement?
- **Measure unknown 2:** what are tick time, frame time and allocation spikes during a large burn, at fast speed, across multiple loaded maps?
- **Measure unknown 3:** do mass and protection remain consistent through wind turns, doors, room rebuilding, suppression, sand overlap and save/load?

## 8. IMPROVED SHAPE

- **Core loop:** read wind and fuel; prepare breaks and refuges; choose what to defend; fight or redirect fire; recover from its trace.
- Use directional fire, bounded spotting and one readable smoke-exposure model.
- Make preparedness reduce labour and losses visibly.
- **Signature moment one:** the wind turns; embers cross the break; the cleared yard saves the house.
- **Signature moment two:** a vent coughs; the player clears the area, lights the seep and leaves a controlled flare.
- **Signature moment three:** ash buries the yard; clearing reveals fresh tracks around the refuge.
- First prove wind, plume appearance and ground exposure in a small technical prototype.
- Then build the playable fire defence and owner walk.
- Next add one vent and its mitigation tools.
- Then solve mixed ground cover and deliver the ash storm.
- Migrate Pyrelands behaviour by behaviour, with its ecology and saves preserved.
- Add indoor rescue only after room exchange and pawn safety work.
- Leave planetary weather, industrial chores and faction fire warfare for later decisions.
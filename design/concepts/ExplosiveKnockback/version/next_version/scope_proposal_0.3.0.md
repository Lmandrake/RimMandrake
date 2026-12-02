# Explosive Knockback 0.3.0 scope proposal

**His answer (about 9:53 PM PST 2026-11-30, ledger `OWNER:1796104415515303327`):** after his words on Pyrelands (*"most
of what the next wave was going to be was about fire and wind, and that all seems like it belongs in Ignition now"*) he
said: *"Similar for Explosive Knockback needs Ignition too."* Explosive Knockback 0.3.0 is not opened. **His 2026-12-01
rulings (`HIS-2` and `HIS-4`) settled the split:** Explosive Knockback keeps what it has (its blast show, its throws,
and its planned air wave `RM_KnockbackWhoosh`) and tells Ignition when a blast happens; Ignition owns soot (*"2)
Ignition owns soot, explosive knockback uses it if it's loaded or ignores it (doesn't have it) if not"*), blast smoke,
lingering effects in the air, and lighting what can burn after a hot explosion washes past (*"4) Explosive Knockback
keeps what it has, but anything about smoke or lingering effects in the air go to Ignition (as well as lighting things
on fire after a hot explosion washes past, unlike now)"*). The non-Ignition entries of this page stay on the next-version
list of Explosive Knockback (`design/pre_design_concepts/ignition.md`).

## Your decisions

- **Should the wave from a large fire be the reason to open this version?**

  **Recommend yes.** Players can see the push reach past the fire. The cost is a new throw system and a live look.
- **Should a large gas cloud throw people as far as a liquid fire can?**

  **Recommend yes, with reach set by the fuel.** Gas clouds gain the same visible wave. The cost is a stronger push than today's clump shove.
- **Should the wave bend through an open doorway?**

  **Recommend yes.** Players can shelter behind closed doors and walls. The cost is checking where air can pass.
- **Should the wave have its own strength setting?**

  **Recommend yes.** Players can tune the air push independently of flame blasts. The cost is another setting to explain.
- **Should the version wait until FlowWorks can report the cells that catch?**

  **Recommend yes.** Players get the moat and gas wave together. The cost is coordinating the two mods.

## Recommended version

- A broad fire sends a visible wave past its burning edge. The wave pushes people and goods away from the nearby fire.
- Open doors let the wave through with less force. Closed rooms give shelter.
- Mod Settings lets players turn off the wave. Reloading a pawn in flight preserves the landing's impact.

Proposal for owner review. The pass record confirms the baseline. [Current version](../VERSION.json) · [Pass](../passes/0.2.0.json) · [Vision](../vision.md) · [Review rule](../../../../RimMandrake/standing_rulings.md#mod-design-versions-use-semantic-versioning--owner-2026-11-13)

## Problems

### A landing can bruise someone after a reload

A pawn lands without bruising anyone when its throw has impact damage set to none. A mid-flight reload can turn that landing into a bruise. The map saves the source of the throw and loses its impact value.

**Size.** Small. Save the value with the flight and check the landing. **Needs.** Explosive Knockback and RimWorld save and load. The existing impact test supplies a projectile set to do no impact damage. [Test table](../test_table.md)

- **IN** Preserve landing impact through save and load (`RIMMANDRAKE_SAVE_KNOCKBACK_LANDING_IMPACT_FACTOR_ACROSS_RELOAD`). The current save code still loses it. [Polish](../polish.md#L38) · [Map state](../../../../../src/RimMandrake/ExplosiveKnockback/Source/RM_MapComponent_Knockback.cs#L215) · [Landing](../../../../../src/RimMandrake/ExplosiveKnockback/Source/RM_PawnFlyerPatches.cs#L274)

## Divergent changes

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

### Throws and blast effects already in play

- **DROPPED** Carried goods fly on their own path (`RIMMANDRAKE_FLING_KNOCKBACK_CARRY_ON_OWN_ARC`). The passed build already gives the pawn and stack separate paths. [Backlog](README.md#L9)
- **DROPPED** Pawns bruise each other by size (`RIMMANDRAKE_BRUISE_KNOCKBACK_LANDING_ON_PAWN`). The passed build already uses each pawn's mass to judge the other's bruise. [Backlog](README.md#L15)
- **DROPPED** The replacement blast show (`RIMMANDRAKE_ABSORB_EXTRA_EXPLOSION_EFFECTS_OWN_FLECKS`). The pass already uses our effects with the donor mods out of the list. [Backlog](README.md#L22)
- **DROPPED** Close-range throws from lit chemfuel (`RIMMANDRAKE_PROVE_LIT_CHEMFUEL_BLAST_THROWS_WITH_KNOCKBACK`). FlowWorks now makes that blast and the live check saw it throw a nearby pawn. [Backlog](README.md#L36) · [Live result](../../../FlowWorks/version/in_game/chemfuel_blast_20261127/run_0231_final_PASS.json)
- **DROPPED** Hauling after a throw. The current build leaves an airborne stack for any hauler, as you ruled. [Backlog](README.md#L51)
- **DROPPED** Remove forced walk-back (`RIMMANDRAKE_REVERT_KNOCKBACK_HAUL_WALKBACK_HE_LIKES_THE_SCATTER`). The code and scene verdict already changed in `aeb2e0ad344`. [Backlog](README.md#L55)
- **DROPPED** Gas misses a pawn on a cover (`RIMMANDRAKE_SHOVE_PAWNS_STANDING_ON_COVERS_IN_BURNING_GAS`). The planner now allows the shove on an intact cover. [Polish](../polish.md#L12)
- **DROPPED** A pawn hits through a sandbag (`RIMMANDRAKE_STOP_KNOCKBACK_HIT_ACROSS_SANDBAG_NO_CONTACT`). The current path check clears the hit when the sandbag stops contact. [Polish](../polish.md#L13)
- **DROPPED** Dark haze beside a gas chain (`RIMMANDRAKE_FIND_DARK_HAZE_EAST_OF_GAS_CHAIN`). The old note describes smoke and donor effects from before our blast show. [Polish](../polish.md#L16)
- **DROPPED** Gas skips intact covers (`RIMMANDRAKE_NOTE_KNOCKBACK_GAS_SKIPS_PAWN_ON_INTACT_COVER`). The current live cover check passed. [Polish](../polish.md#L18)
- **DROPPED** Rebounds claim to keep speed. The current wording already describes the distance left in the throw. [Polish](../polish.md#L21) · [Bar history](../bars.md)

His words on the carried stack, the bruise and the blast show, in the order of the backlog:

> "For today have them hold it. Next version it should go flying independently of the person holding it. Different trajectories."

> "Bruise in the next version"

> "Thrown pawn lands on another bruises both, and the bruising should be proportional to the size of the thing that hit you (BIG creature on small creature really hurts small creature, big creature relatively unaffected, tune to common sense elephant/rat, person on dog or dog on person, etc.)"

> "Absorb the idea into Knockback"

> "Let's drop all those mods and replace them with SO MUCH BETTER stuff."

His words on lit chemfuel:

> "RULING: Lighting Chemfuel like that is an Explosion that should work with Explosive Knockback. We should verify they play nice together and that it would blow everyone back."

His words on hauling:

> "Leave it for hauling"

> "I don't read this as a fault. A colonist hauling something loses the haul... it flies out of their hand and lands awhile later. Sounds great! what's the problem?"

## Work that adds no bar

### Polish for craters and scars (smoke and soot move to Ignition)

A crater could lose the bright specks baked into its picture. Scorches could read as burns on stone. Under his 2026-12-01 rulings (`HIS-2` and `HIS-4`), blast smoke and soot (on buildings, floors and pawns) belong to Ignition and move there at Explosive Knockback's next version, so smoke and soot art polish belong to Ignition rather than Explosive Knockback.

**Size.** Medium. Several pictures would need paint and a new in-game look. **Needs.** Existing Explosive Knockback art. The art judge kept the shipped look.

- **LATER** Touch up the old blast art. Keep this version's art time for the wave that shows reach. [Polish](../polish.md#L31) · [Art verdict](../art/blast_show_art_verdict_2026-11-24.json)

### Repeatable blast scenes

Players see the same storeroom and blast. Tests gain a way to clear scene state, check that it cleared, and read which throw path ran.

**Size.** Medium. The release build needs the shared hooks, a list of state to reset, and proof that reset works. **Needs.** The shared Bridge scene library and its test hooks. The storeroom scene uses FlowWorks pits. The scene already uses the library. The mod's project still lacks the shared test hooks.

- **IN** Add reset, state check and trace hooks to the release build (`RIMMANDRAKE_BUILD_MOD_TRACE_AND_RESET_HOOKS_BY_REFLECTION`). Prove a dirty scene resets cleanly, starting at the storeroom pit. [Backlog](README.md#L29) · [Shared hooks](../../../../specs/2026-11-23-bridge-v2-mod-hooks/boundary.md)
- **IN** Remove the scene runner's stale comment when its source changes. The scene runner already ran live. [Polish](../polish.md#L42)
- **LATER** Add SteveDesktop routes for save-in-air and frame checks (`RIMMANDRAKE_DECIDE_KNOCKBACK_FRAME_ROW_HIS_CARD_SET_IT`). Both checks already passed through local live routes. [Polish](../polish.md#L32) · [Visit results](../in_game/visit_3/SUMMARY.md)

The ledger also has a proposed item for pit tests that leave settings changed (`RIMMANDRAKE_RESTORE_FLOWWORKS_PIT_PROOF_SETTINGS_FOUR_NEW_LEAKS`). Its code and test scripts belong to FlowWorks. The shared check lists those leaks as known. **Recommendation.** DROPPED from this scope. [Shared check](../../../../../src/RimMandrake/Utils/proof_restore_check.py#L61)

### Throw settings and the rebound check

Players gain the settings below. The supporting tests check the settings that reach the throw planner and tell poor staging from a bad rebound.

**Size.** Small. Extend the settings check and correct the label on an existing scene outcome. **Needs.** Explosive Knockback tests.

- **IN** Check `Rules()` against the settings it carries (`RIMMANDRAKE_CHECK_KNOCKBACK_RULES_MAPPING_OFFLINE_LIKE_KERNEL`). The current sweep can miss a hard-coded rebound setting. [Polish](../polish.md#L36)
- **IN** Class a rebound scene with an unlaid test as invalid. The rebound ruling is settled and the script still calls missing staging a failure (`RIMMANDRAKE_RULE_REBOUND_NEAR_WALL_OUTFLIES_FIRST_LEG`). [Polish](../polish.md#L46)
- **DROPPED** Calculate the distance left without trusting the flyer (`RIMMANDRAKE_CROSSCHECK_KNOCKBACK_REBOUND_LEFT_FLYER_GRADES_ITSELF`). The scene now derives it from the planned and flown distances. [Polish](../polish.md#L37)
- **DROPPED** Restore the old blind test path (`RIMMANDRAKE_AUTOBUILD_EXPLOSIVEKNOCKBACK_FOURTEEN_BARS_LEFT`). The test already points to the archive and the table records a pass. [Polish](../polish.md#L30) · [Test table](../test_table.json)
- **DROPPED** Retake the old Cold Reader exam (`RIMMANDRAKE_RETAKE_KNOCKBACK_EXAM_NO_SCENARIO_READS_LEAF`). The exam already passed after the wording change. [Polish](../polish.md#L15) · [Bar history](../bars.md)
- **DROPPED** Prove shake decay (`RIMMANDRAKE_TEST_JOLT_DECAY_DOC_PROMISES_UNTESTED`). The old note names a comment and gives no player defect or bar. [Polish](../polish.md#L14)
- **DROPPED** Expand the fire switch to unknown damage types (`RIMMANDRAKE_NOTE_KNOCKBACK_FIRE_SWITCH_MISSES_UNPATCHED_FIRE`). The code still has that limit and the entry names no affected source. [Polish](../polish.md#L17)

### Walk signs and retired checks

Players reading the walk sign see what the scene shows. The retired raid checks and the haul verdict add no work here.

**Size.** Small. Edit the sign when copying the walk script. **Needs.** The next local walk save.

- **IN** Say that the blast kills and throws pawns. The old sign gives a fixed count that the walk did not match. [Polish](../polish.md#L50)
- **DROPPED** Count throws when a vanilla shelf breaks in the raid scene. Save-in-air and frame checks replaced that run. [Polish](../polish.md#L19)
- **DROPPED** Check the spread order in the raid scene. The clump check belongs in the dedicated gas scene. [Polish](../polish.md#L20)
- **DROPPED** Reopen the old polish bundle (`RIMMANDRAKE_REWORD_KNOCKBACK_REBOUND_LEAF_THEN_RETAKE_WHOLE_EXAM`). This line records work judged for the passed version. [Polish](../polish.md#L27)
- **DROPPED** Reopen the prior out-of-scope check bundle. The notes already set aside the shake, fire type and raid checks. [Polish](../polish.md#L28)
- **DROPPED** Restore the Outer Rim weapon check. Your ruling cut the check. [Polish](../polish.md#L29)
- **DROPPED** Keep testing for the same haul (`RIMMANDRAKE_REVERT_KNOCKBACK_HAUL_WALKBACK_HE_LIKES_THE_SCATTER`). The verdict already checks for work after landing and stun. [Polish](../polish.md#L52)
- **DROPPED** Rework haul memory (`RIMMANDRAKE_CLEAR_KNOCKBACK_HAUL_MEMORY_STATIC_OUTLIVES_GAME`). The static remains, and ordinary landing clears its entry. The note gives no play failure. [Polish](../polish.md#L11) · [Haul code](../../../../../src/RimMandrake/ExplosiveKnockback/Source/RM_PawnFlyerPatches.cs#L162)

Your words on the polish list and the retired checks:

> "Include all polish items too, but judge each of them first as relevant or not (or card me if you don't want the responsibility)"

> "Drop one gas check."

> "Drop No check throws thing... we will own all our own weapons."

### The open hunt for goods that seem to disappear

The home list returned no open tickets under `mod:ExplosiveKnockback`. The separate hunt remains open (`RIMMANDRAKE_HUNT_KNOCKBACK_GOOD_UNMOVED_LONG_BATCH_THREE_SIGHTINGS`). Proof logs showed a colonist from the test save hauling the staged goods. The staging fix forbids those goods and leaves haul targets available. The fixed batches saw no repeat haul. A stack merge on the fixed build still needs a staging check. The hunt ruled out settings leaking between scenes.

**Size.** Small to carry the logging into a visit. **Needs.** A live proof build and a long batch from a regular visit. **Recommendation.** Follow the existing hunt. Read the goods' holder, stack count and landing when a new sighting occurs. The hunt adds no bar. The current evidence supports opening the scope without a separate hunt run. Check the passed visit against the ledger's closure condition. [Hunt ledger](../../../../../infrastructure/state/ledger/events/BENCH.jsonl) · [Hunt result](../in_game/road_back_2026-11-25/evidence/hunt_batches_2026-11-26/HUNT_STEP.md) · [Pass](../passes/0.2.0.json)

## Conversion and Mod Settings

The conversion list has no Explosive Knockback row. The current planner already reads force, mass, obstacles, storage, shields and cell depth. The gas hook reads ignition. FlowWorks provides pits and hoses when present. The blast art reads damage, ground and weather. The wave adds burning fuel and a path through open air. Test each interaction where those conditions occur. [Conversion list](../../../../specs/2026-11-21-guiding-principles/conversion_list.md) · [Guiding principles](../../../../../GUIDING_PRINCIPLES.md) · [Bar history](../bars.md)

Players get a default-on **Large fires push with a wave** switch. Keep the existing master switch and plain switches for the major features. These cover throws, flying goods, rebounds, storage, impact damage, gas, pits, shields and blast effects. The master switch stops the wave. The gas switch stops gas waves. The wave switch leaves ordinary throws on. Keep tuning under the switch it serves. Explain that the fire switch controls the default flame throw. Weapon overrides retain their own tuning. With every switch off, vanilla fire and explosions still play normally.

**Size.** Small. The mod already uses physical conditions and already has a settings screen. **Needs.** The wave switch and a pass over the existing labels and defaults. **Recommendation.** IN. The conversion applies when the mod advances. [Current settings](../../../../../src/RimMandrake/ExplosiveKnockback/Source/RM_KnockbackMod.cs#L260) · [Settings rule](../../../../RimMandrake/standing_rulings.md#every-mod-ships-superb-mod-settings--owner-2026-09-12)

## The bars proposed

- When a large patch of fuel catches together, the wave throws pawns and loose goods beyond the burning edge.
- A wider fire of the same fuel sends the wave farther.
- Pawns fly away from the nearby fire. They jolt in place where balanced pushes meet.
- The wave weakens through an open door. A sealed room shelters the pawns and goods inside.
- Bent air and dust reach a pawn as it moves. The visible wave ends where the push ends.
- The wave reads as a shared sound and shake. Pawns and goods move without repeated launches from its own bursts.
- A large wave passes while the game keeps moving smoothly.
- A wave continues after a reload and throws the pawns and goods it was about to reach.
- Pawns land with the same impact after a mid-flight reload as they do in uninterrupted play.
- The player can turn the wave off in Mod Settings and still see ordinary blasts and gas clumps.
- The player can turn each major feature off. The game still plays normally with all features off.

## Offline simulation

**Yes.** The wave has many shapes and timing cases. A live game is slow for the full range. Run the shipped planner against a fake map grid and clock. Cover ignition, joins, travel, launch, expiry and reload. Vary isolated cells, trenches, rings, pools, gas clouds and separate fires. Vary fuel from a weak flash to a large burning area. Place targets near, far, inside, behind walls and where waves meet. Vary open doors, diagonal gaps, easy-to-move goods, heavy pawns and switch states.

Check reach, direction, shelter, arrival, repeated launches and switch-off offline. Reuse the existing throw tests for mass, storage, pits and ordinary blasts. Check live that the real map reads the same air paths. Use a small staged moat for the visible push. Use a separate large-moat frame check with the wave off as the control. Use a small Cauldron gas scene with FlowWorks absent for that combination. Reload once during wave travel to see the pending throws. Save a pawn in flight and compare its actual landing before and after a reload. Those checks need RimWorld for fuel events, flight, save data, sound, pictures and frame time. Stage each claim with the smallest mod list it needs. A raid adds no evidence for these bars. [Whoosh study](../../../../specs/2026-11-27-knockback-big-blast-whoosh/design.md#9-each-bars-cheapest-test) · [Test table](../test_table.md)

## Pictures to draw

- Draw a curved strip of bent air with soft ends. Use the existing air ripple for the first in-game draft.
- Draw low dust streaks that lift along the wave on bare soil and sand.
- Draw loose snow and leaf wisps for the wave on snow and grass.
- Draw a small ground puff for a pawn jolted where pushes meet.

Use transparent edges and RimWorld's painted look. Draw the pieces so they can follow a trench, a ring or an open doorway. These shapes give art a starting point before the bars lock. Use the same boundary for the art and the push. Bring the moat scene to the owner's early look for the wave and sound. [Whoosh art study](../../../../specs/2026-11-27-knockback-big-blast-whoosh/design.md#6-the-look-and-the-sound-of-the-shockwave)

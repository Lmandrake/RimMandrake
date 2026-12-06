# Explosive Knockback 0.3.0 scope

**Your answer (card, about 11:35 PM PST 2026-12-05, ledger `OWNER:1796542557322476758`).** Question: "When should the
air wave be built?" You picked **Handoff now, wave next**. Its description, word for word:

> Why: Knockback is the smallest handoff and the first real mod on Ignition. 0.3.0: soot and smoke move out, a reload no
> longer loses a landing bruise, test hooks go in. The wave is 0.4.0, built once on Ignition's signal. Costs: the wave
> waits, likely weeks. Recommended: the wave is not built twice.

Your earlier rulings that this version carries out (2026-12-01, `HIS-2` and `HIS-4`): *"2) Ignition owns soot, explosive
knockback uses it if it's loaded or ignores it (doesn't have it) if not"* and *"4) Explosive Knockback keeps what it
has, but anything about smoke or lingering effects in the air go to Ignition (as well as lighting things on fire after a
hot explosion washes past, unlike now)"*.

Explosive Knockback 0.3.0 is open and its bars are locked on this answer ([VERSION.json](../VERSION.json)). The air wave
is not in it: its blocks, your words on it, its proposed bars and its pictures are on the
[next-version list](README.md) as input for 0.4.0.

## Your decisions

Nothing on this page waits for you.

## What I decided for you (each is logged; say so if one is wrong)

- **Explosive Knockback 0.3.0 builds when part one of Ignition 0.2.0 has green offline tests on main.** It does not wait
  for the rest of Ignition 0.2.0 or for your walk of Ignition. The three versions (Ignition 0.2.0, this one, Pyrelands
  0.3.0) go to one joint walk. (The Conductor's design decision.)
- **The reach into the Cauldron's gas by name stays in 0.3.0.** The handoff plan said to remove it now. The Cauldron is
  held, and it cannot yet tell Ignition that its gas flashed. If Explosive Knockback stopped reading the Cauldron
  today, a burning gas cloud would throw nobody, and passed bars need that throw. The reach goes in 0.4.0, with
  the wave, when the gas flash comes through Ignition's signal.
- **Explosive Knockback does not require Ignition.** By your ruling it has no soot and no smoke without it. The flash,
  the fireball, the shake, the air ripple, the scars and every throw stay its own on any mod list.

## The version

- With Ignition loaded, a blast shows one smoke and one soot, Ignition's. Today it shows two of each (measured
  2026-12-05).
- With Ignition absent, a blast still flashes, shakes, scars and throws. It leaves no smoke and no soot, and logs no
  error.
- A pawn saved in mid-flight lands with the same impact after a reload as in uninterrupted play.
- The mod gains the shared test hooks, so a blast scene can be reset and read between runs.

## The handoff: smoke and soot leave

Explosive Knockback's own blast smoke and its soot on walls, floors and pawns are removed. Three passed bars go to
Ignition 0.2.0 with their tests: `blast_show_smoke`, `blast_show_soot_on_things` and `blast_show_soot_on_pawns`
([Ignition 0.2.0 scope](../../../Ignition/version/next_version/scope_proposal_0.2.0.md)). Explosive Knockback needs no
call into Ignition for them: Ignition hears every explosion itself and lays the smoke and the soot. The three Mod
Settings switches for smoke and for soot (`Smoke`, `Soot on things`, `Soot on pawns`) leave Explosive Knockback's
screen, and its duration slider covers scars alone; Ignition has its own switches.

**Size.** Small. Code and defs are removed, and the settings screen loses three switches. **Needs.** Part one of Ignition
0.2.0 (soot on built things and on pawns is new there). **Check.** The same blast on the joint list with Ignition, and
on Explosive Knockback's own list without it.

## Problems

### A landing can bruise someone after a reload

A pawn lands without bruising anyone when its throw has impact damage set to none. A mid-flight reload can turn that landing into a bruise. The map saves the source of the throw and loses its impact value.

**Size.** Small. Save the value with the flight and check the landing. **Needs.** Explosive Knockback and RimWorld save and load. The existing impact test supplies a projectile set to do no impact damage. [Test table](../test_table.md)

- **IN** Preserve landing impact through save and load (`RIMMANDRAKE_SAVE_KNOCKBACK_LANDING_IMPACT_FACTOR_ACROSS_RELOAD`). The current save code still loses it. [Polish](../polish.md#L36) · [Map state](../../../../../src/RimMandrake/ExplosiveKnockback/Source/RM_MapComponent_Knockback.cs#L215) · [Landing](../../../../../src/RimMandrake/ExplosiveKnockback/Source/RM_PawnFlyerPatches.cs#L274)

## Work that adds no bar

### Polish for craters and scars (smoke and soot move to Ignition)

A crater could lose the bright specks baked into its picture. Scorches could read as burns on stone. Under his 2026-12-01 rulings (`HIS-2` and `HIS-4`), blast smoke and soot (on buildings, floors and pawns) belong to Ignition and move there at Explosive Knockback's next version, so smoke and soot art polish belong to Ignition rather than Explosive Knockback.

**Size.** Medium. Several pictures would need paint and a new in-game look. **Needs.** Existing Explosive Knockback art. The art judge kept the shipped look.

- **LATER** Touch up the old blast art. Keep this version's art time for the wave that shows reach. [Polish](../polish.md#L31) · [Art verdict](../art/blast_show_art_verdict_2026-11-24.json)

### Repeatable blast scenes

Players see the same storeroom and blast. Tests gain a way to clear scene state, check that it cleared, and read which throw path ran.

**Size.** Medium. The release build needs the shared hooks, a list of state to reset, and proof that reset works. **Needs.** The shared Bridge scene library and its test hooks. The storeroom scene uses FlowWorks pits. The scene already uses the library. The mod's project still lacks the shared test hooks.

- **IN** Add reset, state check and trace hooks to the release build (`RIMMANDRAKE_BUILD_MOD_TRACE_AND_RESET_HOOKS_BY_REFLECTION`). Prove a dirty scene resets cleanly, starting at the storeroom pit. [Backlog](README.md#L29) · [Shared hooks](../../../../specs/2026-11-23-bridge-v2-mod-hooks/boundary.md)
- **IN** Remove the scene runner's stale comment when its source changes. The scene runner already ran live. [Polish](../polish.md#L40)
- **LATER** Add SteveDesktop routes for save-in-air and frame checks (`RIMMANDRAKE_DECIDE_KNOCKBACK_FRAME_ROW_HIS_CARD_SET_IT`). Both checks already passed through local live routes. [Polish](../polish.md#L31) · [Visit results](../in_game/visit_3/SUMMARY.md)

The ledger also has a proposed item for pit tests that leave settings changed (`RIMMANDRAKE_RESTORE_FLOWWORKS_PIT_PROOF_SETTINGS_FOUR_NEW_LEAKS`). Its code and test scripts belong to FlowWorks. The shared check lists those leaks as known. **Recommendation.** DROPPED from this scope. [Shared check](../../../../../src/RimMandrake/Utils/proof_restore_check.py#L61)

### Throw settings and the rebound check

Players gain the settings below. The supporting tests check the settings that reach the throw planner and tell poor staging from a bad rebound.

**Size.** Small. Extend the settings check and correct the label on an existing scene outcome. **Needs.** Explosive Knockback tests.

- **IN** Check `Rules()` against the settings it carries (`RIMMANDRAKE_CHECK_KNOCKBACK_RULES_MAPPING_OFFLINE_LIKE_KERNEL`). The current sweep can miss a hard-coded rebound setting.
- **IN** Class a rebound scene with an unlaid test as invalid. The rebound ruling is settled and the script still calls missing staging a failure (`RIMMANDRAKE_RULE_REBOUND_NEAR_WALL_OUTFLIES_FIRST_LEG`). [Polish](../polish.md#L44)
- **DROPPED** Calculate the distance left without trusting the flyer (`RIMMANDRAKE_CROSSCHECK_KNOCKBACK_REBOUND_LEFT_FLYER_GRADES_ITSELF`). The scene now derives it from the planned and flown distances. [Polish](../polish.md#L35)
- **DROPPED** Restore the old blind test path (`RIMMANDRAKE_AUTOBUILD_EXPLOSIVEKNOCKBACK_FOURTEEN_BARS_LEFT`). The test already points to the archive and the table records a pass. [Polish](../polish.md#L30) · [Test table](../test_table.json)
- **DROPPED** Retake the old Cold Reader exam (`RIMMANDRAKE_RETAKE_KNOCKBACK_EXAM_NO_SCENARIO_READS_LEAF`). The exam already passed after the wording change. [Polish](../polish.md#L15) · [Bar history](../bars.md)
- **DROPPED** Prove shake decay (`RIMMANDRAKE_TEST_JOLT_DECAY_DOC_PROMISES_UNTESTED`). The old note names a comment and gives no player defect or bar. [Polish](../polish.md#L14)
- **DROPPED** Expand the fire switch to unknown damage types (`RIMMANDRAKE_NOTE_KNOCKBACK_FIRE_SWITCH_MISSES_UNPATCHED_FIRE`). The code still has that limit and the entry names no affected source. [Polish](../polish.md#L17)

### Walk signs and retired checks

Players reading the walk sign see what the scene shows. The retired raid checks and the haul verdict add no work here.

**Size.** Small. Edit the sign when copying the walk script. **Needs.** The next local walk save.

- **IN** Say that the blast kills and throws pawns. The old sign gives a fixed count that the walk did not match. [Polish](../polish.md#L48)
- **DROPPED** Count throws when a vanilla shelf breaks in the raid scene. Save-in-air and frame checks replaced that run. [Polish](../polish.md#L19)
- **DROPPED** Check the spread order in the raid scene. The clump check belongs in the dedicated gas scene. [Polish](../polish.md#L20)
- **DROPPED** Reopen the old polish bundle (`RIMMANDRAKE_REWORD_KNOCKBACK_REBOUND_LEAF_THEN_RETAKE_WHOLE_EXAM`). This line records work judged for the passed version. [Polish](../polish.md#L27)
- **DROPPED** Reopen the prior out-of-scope check bundle. The notes already set aside the shake, fire type and raid checks. [Polish](../polish.md#L28)
- **DROPPED** Restore the Outer Rim weapon check. Your ruling cut the check. [Polish](../polish.md#L29)
- **DROPPED** Keep testing for the same haul (`RIMMANDRAKE_REVERT_KNOCKBACK_HAUL_WALKBACK_HE_LIKES_THE_SCATTER`). The verdict already checks for work after landing and stun. [Polish](../polish.md#L50)
- **DROPPED** Rework haul memory (`RIMMANDRAKE_CLEAR_KNOCKBACK_HAUL_MEMORY_STATIC_OUTLIVES_GAME`). The static remains, and ordinary landing clears its entry. The note gives no play failure. [Polish](../polish.md#L11) · [Haul code](../../../../../src/RimMandrake/ExplosiveKnockback/Source/RM_PawnFlyerPatches.cs#L162)

Your words on the polish list and the retired checks:

> "Include all polish items too, but judge each of them first as relevant or not (or card me if you don't want the responsibility)"

> "Drop one gas check."

> "Drop No check throws thing... we will own all our own weapons."

### The open hunt for goods that seem to disappear

The home list returned no open tickets under `mod:ExplosiveKnockback`. The separate hunt remains open (`RIMMANDRAKE_HUNT_KNOCKBACK_GOOD_UNMOVED_LONG_BATCH_THREE_SIGHTINGS`). Proof logs showed a colonist from the test save hauling the staged goods. The staging fix forbids those goods and leaves haul targets available. The fixed batches saw no repeat haul. A stack merge on the fixed build still needs a staging check. The hunt ruled out settings leaking between scenes.

**Size.** Small to carry the logging into a visit. **Needs.** A live proof build and a long batch from a regular visit. **IN.** Follow the existing hunt. Read the goods' holder, stack count and landing when a new sighting occurs. The hunt adds no bar. The current evidence supports opening the scope without a separate hunt run. Check the passed visit against the ledger's closure condition. [Hunt ledger](../../../../../infrastructure/state/ledger/events/BENCH.jsonl) · [Hunt result](../in_game/road_back_2026-11-25/evidence/hunt_batches_2026-11-26/HUNT_STEP.md) · [Pass](../passes/0.2.0.json)

## Entries already built or dropped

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

## Conversion and Mod Settings

The conversion list has no Explosive Knockback row: the mod already works by physical conditions (force, mass,
obstacles, storage, shields, cell depth). Every switch of 0.2.0 stays except the three for smoke and for soot
(`Smoke`, `Soot on things`, `Soot on pawns`), which go to Ignition with the effects; the duration slider covers scars
alone. No new switch: this version adds no player-facing feature. The master switch and the
plain switch for each major feature keep their defaults. With every switch off, vanilla fire and explosions play
normally. [Current settings](../../../../../src/RimMandrake/ExplosiveKnockback/Source/RM_KnockbackMod.cs#L260)

## The bars

Two new bars. Three bars leave to Ignition. The other seventy bars of 0.2.0 stay.

- **Landing impact survives a reload** (`landing_impact_survives_reload`). A pawn thrown by a blast lands with the same
  impact after a save and reload in mid-flight as it does in uninterrupted play.
- **Smoke and soot are Ignition's** (`blast_smoke_and_soot_are_ignitions`). With Ignition loaded, a blast shows one
  smoke and one soot. With Ignition absent, the blast still flashes, shakes, scars and throws, and leaves no smoke and
  no soot.

Changed words, same experience: `blast_show_scales_with_damage` no longer lists smoke and the reach of soot among the
parts of the show, and `blast_show_switches_off_clean` no longer counts the smoke and soot switches.

| Bar | Its red-first check (named here, built by the builder) |
| --- | --- |
| `landing_impact_survives_reload` | Offline: a save round trip of the flight's impact value (red today: `landingImpactFactor` is not saved). Live: the save-in-air scene, a throw set to do no impact damage, reloaded in flight, with a pawn walked into the landing cell (red today: it bruises). |
| `blast_smoke_and_soot_are_ignitions` | Offline: the show's plan holds no smoke and no soot part (red today). Live: `sc_blast_show` on the joint list with Ignition, and on the mod's own list; the readings of `doubled_effects.md` are the red (two smokes, two soots). |

## Offline simulation: yes or no, and why

**No new simulation.** This version removes two effects and saves one more value. The shipped planner already runs
offline against a fake map; the save round trip of the impact value joins those cases. One live blast with Ignition and
one without decide the handoff, and one save in flight decides the landing: each is a cheap live look.

## Pictures to draw

None. The smoke and soot pictures go to Ignition with the effects.

Early look: none. This version shows the player nothing new.

## Not in this version

- The air wave from a large fire, its look and sound, and its switch: 0.4.0 ([next-version list](README.md)).
- The read of Ignition's flash signal, and the removal of the reach into the Cauldron's gas by name: 0.4.0, with the wave.
- A burning thing thrown by a blast that lights what it lands on: on Ignition's next-version list.

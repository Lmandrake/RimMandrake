# UtilityCreatures 0.2.0 scope proposal

Written 2026-12-14 about 11:30 AM PST by the Designer, a detached helper on the line
`RIMMANDRAKE_BRING_HIM_UTILITYCREATURES_S_NEXT_VERSION_SCOPE`. This page opens nothing and locks nothing.
The user picks the scope: his words of 2026-12-14, 11:23 AM PST: "Make sure to ask me design decisions to pick the next versions. That is not an automated process."

## Why this version, and what it must prove

The user's words, 11:12 AM PST 2026-12-14: "let's design the next versions of working mods with meaningful tests in
place so we can validate that we still can do what we used to succeed at. It's possible the crystallization hurt our
process somehow. Let's design the next versions of those three done mods and let them take the time instead."

UtilityCreatures 0.1.0 passed on 2026-12-11 (`design/concepts/UtilityCreatures/version/passes/0.1.0.json`, the
user's walk: "Station 5+6: excellent! ... full pass, and done with walk."). The mods that reached the live stage after
it fail there again and again. So 0.2.0 has two jobs:

- **A test of the pipeline.** The version goes through every stage of today's pipeline (design, build, offline tests,
  one blind round, the live plan on the quiet range, the live pass, the user's walk) with no hand step. Where the
  pipeline fails, the version shows the stage and the cause.
- **A version worth playing.** It gives the player the two changes that the user asked for at the 0.1.0 walk and that
  0.1.0 does not do: an animal that is not over-focused into harm, and a command that a passing reason does not stop.

For that, the version must be small (three new bars), must change code the old bars read (so the old bars are proved
again, not only re-read), and must not wait on new art or on a sitting with the user.

**Version number: 0.2.0 (MINOR).** Blocks 1 and 2 add bars, so the change is Divergent.

## The recommended scope, in one look

| block | what the player sees | size | recommendation |
|---|---|---|---|
| 0. Baseline on today's pipeline | nothing (a test of the pipeline) | small, no code | **IN, first** |
| 1. The command yields to a real need, and only to a real need | a badly hurt beast leaves its command and rests; the give-up line names the real cause | small to medium | **IN** |
| 2. A shared stand of trees is cleared, not given up | a feller that shares its stand with a colonist or another feller finishes the job | small | **IN** |
| 3. Tests that read what the bars say | nothing (stronger checks) | medium | **IN** |
| 4. Fake-game tests for the other game-side files | nothing | medium to large | LATER |
| 5. The two species' real look, name and home | two new animals of their own | large, NEW ART | LATER (0.3.0); **the user decides** |
| 6. Work animations | the beast moves while it works | medium, NEW ART | LATER, after block 5 (the user's word) |
| 7. Further species | new beasts | large each, NEW ART | LATER; **the user decides** each |
| 8. Kinds of spoil and their volume | dirt, rock and so on from a dig | large | OUT of UtilityCreatures (FlowWorks, the user's v2.0.0) |

Recommended scope: **blocks 0, 1, 2 and 3.** Three new bars. Expected time to pass: days, not weeks.

## Block 0. Baseline: re-prove 0.1.0 on today's pipeline before any new code

- **What it is.** Before the build of block 1 starts, run the 0.1.0 live plan (`design/concepts/UtilityCreatures/version/live_plan.md`,
  four scenarios) on the current build of 0.1.0 through today's quiet range (`src/RimMandrake/UtilityCreatures/range_scenes.py`).
  Also run the offline selftests of the mod (`src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_*.py`).
- **Why first.** The user suspects that the pipeline's recent changes ("the crystallization") broke what used to work.
  A version that passed four days ago, re-run with no code change, separates a pipeline fault from a mod fault. A
  scene that passed on 2026-12-11 and fails now, on the same mod build, is a pipeline fault by construction.
- **What decides it.** PASS: every 0.1.0 scenario reads as it read at the pass (`version/in_game/visit_3/rows.jsonl`).
  FAIL: a scenario that passed then and fails now; that row names the stage of the pipeline that changed, and the
  pipeline fixes it in its own run (`standing_rulings.md` §The pipeline fixes its own defects).
- **What it needs.** The open port item `RIMMANDRAKE_PORT_UTILITYCREATURES_SCENES_ONTO_QUIET_RANGE` reads "Left:
  rehearse on the current range (stale since c397b1266a)". The baseline is that rehearsal, so the port item closes
  in the same step.
- **Size.** Small: no code, one rehearsal and one run of four scenarios on one free game.
- **Not a bar.** It moves no bar and adds none.

## Block 1. The command yields to a real need, and only to a real need

- **The user's words (2026-12-11, walk station 2, `OWNER` event of 21:53Z on
  `RIMMANDRAKE_OFFER_HIM_THE_UTILITYCREATURES_WALK_AND_STAGE`):** "I don't much care about the precise job interrupt
  logic: pick something consistent with vanilla and stick with it. Clearly we don't want to frustrate players here: if
  they're interrupted for stupid reasons, it's wrong. If they're uninterruptable and even die because they're too
  over-focused on work, that's also wrong."
- **What 0.1.0 does.** The command sits at `Animal_PreMain` in the think tree, above vanilla's medical rest, rescue,
  seek-allowed-area and lay-egg givers. The driver yields by itself only to hunger below 25% and rest below 15%
  (`src/RimMandrake/UtilityCreatures/Source/RM_JobDrivers.cs`, `NeedsUrgentBreak`). The interruptions that vanilla
  forces (downed, a mental state, fleeing) already end the command, with their own give-up texts
  (`RM_OrderKernel.FormatGiveUpText`). A wound is in neither list. So a badly hurt digger digs on until a need takes it (Polish list, `version/polish.md`, line on `ThinkTreeDefs_UtilityCreatures.xml`). This is the
  "over-focused" case of the user's words.
- **What the player sees in 0.2.0.**
  - A beast that becomes badly hurt during a command leaves the command and goes to rest, as a vanilla animal with
    the same wound does.
  - The give-up line over the beast and on its inspect pane names the real cause: hurt, hungry, exhausted, or
    "commands switched off" when the player turns the commands off in Mod Settings. Today the switch-off case reads
    "Gave up digging: interrupted" (Polish list; `version/in_game/visit_3/polish.md`).
  - A beast that is fed, rested and well works its command through to the end.
  - When a command ends, the beast does no further step of the dropped work (today a step queued behind a handler's
    forced Wait can still run once: Polish list, line on `RM_Patch_InterruptDropsCommand`).
- **The rule (consistent with vanilla, as the user asked).** The command yields to exactly what makes vanilla stop a
  tame animal's own work for its body: hunger, exhaustion, an urgent need of medical rest
  (`HealthAIUtility.ShouldSeekMedicalRestUrgent`), a serious temperature injury, downed, a mental state, fleeing
  danger. It yields to nothing else. One kernel table holds the rule.
- **Two proposed bars (an agent's words, for the lock):**
  - `yield_to_real_need`: "A player whose digger or feller is badly hurt in the middle of a command sees it leave the
    work and rest, and a player whose beast is well sees it finish the command."
  - `giveup_names_cause`: "A player who reads a beast's give-up line reads the real cause: hurt, hungry, exhausted,
    or commands switched off."
- **Size.** Small to medium: one kernel function and its table, one change in the job giver and the two drivers, the
  text of each give-up reason, two new give-up reason values (hurt; commands switched off). No art, no new def but the reason text.
- **Recommendation: IN.** It is the user's own ask from the walk, it touches the command code that the command bars of 0.1.0
  read, and it is small.

### How block 1 is tested

| part | reading |
|---|---|
| Experience that passes | A trained digger mid-pit takes a bad wound; it stops digging, its command line reads that it gave up because it is hurt, and it goes to rest. A healthy digger beside it, on the same order, finishes the pit. |
| PASS reading | The hurt digger's command record is inactive with the reason for medical rest within 2,500 ticks of the wound, and its next job is a rest job (`LayDown` or vanilla's patient job). The healthy control's record ends `Completed`. The switch-off case reads a reason that names the switch. After any give-up, no `RM_DigPitAnimal` or `RM_FellTreeAnimal` job of that command starts again. |
| FAIL reading | The hurt digger is still in `RM_DigPitAnimal` 2,500 ticks after the wound; or the healthy control gives up; or a give-up line reads "interrupted" for a cause that the mod knows; or a dropped command's job starts after the drop. |
| Offline check | Extend `C_ORDER_KERNEL` (`Source/SelfTest/OrderKernelChecks.cs`): the yield table over each body state (hungry, exhausted, medical rest urgent, temperature injury, downed, mental state, fleeing, none) gives the right reason, and "none" yields nothing; each reason maps to its own text and only `OtherJob` reads "interrupted". Fake clock, shipped kernel code. Plus block 3's fake-game compile of the two driver seams. |
| Live scene | Kind A. One bay of the command yard: two trained diggers on two level footprints, one wound put on one digger by the bridge 600 ticks after the drag. Deterministic: the wound and its time are staged. The same scene switches commands off on a third command and reads its line. Cheapest test that decides: one bay, one run, about 6,000 ticks. |
| Old checks it can break | `given_up`, `inv_interrupted_dropped`, `whole_utility`, `C_COMMAND_THINK_ORDER`, `C_COMMAND_OVER_FORCED_WAIT` (the handler's Wait must still not drop a command), `C_SPEED` (a healthy beast's time), `settings`. |

## Block 2. A shared stand of trees is cleared, not given up

- **What 0.1.0 does.** When every tree left in the order is reserved by another pawn, the feller gives the command up
  with "remaining trees are reserved" (`src/RimMandrake/UtilityCreatures/Source/RM_JobGivers.cs`, `TreesReserved`).
  In the Test Pilot sitting of 2026-12-10, run 4 of `sc_command_yard`, the ordered feller gave up at 750 ticks this
  way while every tree of the stand fell (item `RIMMANDRAKE_CATCH_UTILITYCREATURES_TREE_MISS_BY_COLONIST_LOG`). The
  likely cause, per that item: an untamed feller's nature took a tree of the ordered stand.
- **Why it is a fault the player meets.** A colonist cutting in the same stand, or a second feller, makes the command
  give up although the job gets done. That is an interruption "for stupid reasons" in the user's words of 2026-12-11.
- **What the player sees in 0.2.0.** A feller ordered to clear a stand that a colonist or another feller also cuts
  goes on with the trees that are free, waits beside a tree that another pawn is cutting, and ends the command as done
  when the stand is clear, whoever felled the last tree. A feller's own nature never takes a tree inside another
  feller's active order.
- **One proposed bar (an agent's words, for the lock):**
  - `shared_stand_cleared`: "A player who orders a feller to clear a stand that a colonist or another feller is also
    cutting sees the stand cleared and the order end as done."
- **Size.** Small: the stand state in the order kernel (a tree felled by another pawn counts as done; a reserved tree
  is waited on, never a reason to give up), one exclusion in the nature target picker, the job giver's wait.
- **Recommendation: IN.** Small, the user's rule, and it removes one known cause of flake in the old live scene.

### How block 2 is tested

| part | reading |
|---|---|
| Experience that passes | The player orders a feller over six trees and designates two of them for a colonist's cut at the same time. All six fall, and the feller's order ends as done. |
| PASS reading | All trees in the rectangle are gone; the command record ends `Completed`; no `TreesReserved` give-up shows; the feller's last job ends within 2,500 ticks of the last tree falling. A loose feller beside the stand starts no `RM_FellTreeAnimal` on a tree inside the order while the order is active. |
| FAIL reading | The command gives up while a tree stands or after the stand is clear; or the feller still stands in a wait job 2,500 ticks after the stand is clear; or a loose feller's nature fells a tree inside the active order. |
| Offline check | Extend `C_ORDER_KERNEL`: the stand state machine with trees felled by others, reserved trees, and an empty stand. Extend `C_NATURE_KERNEL`: the target picker skips a tree inside an active order's area. Fake map, fake clock, shipped kernel code. |
| Live scene | Kind A. One bay: six oaks, one trained feller ordered over them, one colonist with two of the six designated at the drag tick, one untamed feller penned beside the stand with the pen gate open to it. Cheapest test that decides: one bay, one run, about 10,000 ticks. |
| Old checks it can break | `clear_trees` (every tree felled, wood as a colonist's), `inv_exceptional_at_task` (the feller's time; read it only on the stand that nobody shares), `given_up`, `feller_nature` and `inv_cutter_own_behaviour` (the nature still fells trees outside orders), `C_RATE`, `whole_utility`. |

## Block 3. Tests that read what the bars say

Nothing here changes what the player sees. Each part makes an old or new check read the thing its bar names, so the
pipeline's verdicts on this mod can be believed. This is the "meaningful tests in place" of the user's words.

- **The nature signs as a state read.** The fresh judge's look `walk_nature` read COULD NOT LOOK on `digger_nature`
  and `feller_nature` because the look packet cannot read the sign map component or the inspect lines
  (`version/in_game/visit_3/strange.jsonl`). Add a state read of each act's sign: the changed cell's inspect line names
  the animal, and the animal's inspect line names its last act (Polish list, line on `digger_nature`). Then the trace
  part of the two nature bars is decided by a program, not left to the user's walk.
- **The wild home is checked.** Both home-biome patches use `<success>Always</success>`
  (`src/RimMandrake/UtilityCreatures/Patches/WildAnimals_UtilityCreatures.xml`), so a renamed biome leaves a species
  with no wild home and no error. Add an offline check that both patches find their biome in the defs of the small
  list (Polish list, line on `two_beasts`).
- **The refusal for a beast of no utility role.** Add the one assertion that a drag from a pawn of no utility role is
  refused (`RM_RefusalReason.NotUtilitySpecies`); only the blind lane caught the planted fault in 0.1.0 (Polish list,
  line on `OrderKernelChecks.cs`).
- **Fake-game tests for the files that blocks 1 and 2 change.** `version/mutation_census.json` found that planted
  faults in seven game-side files do not turn any offline test red (`version/next_version/README.md`). For the two
  files that this version changes, `RM_JobGivers.cs` and the command parts of `RM_JobDrivers.cs`, compile them against
  a small fake of the game's types and test the yield and the stand wait offline. The pattern exists:
  `src/RimMandrake/MandrakePatches/Scenario/SouthDrawsFront/Stubs.cs`.
- **The live scenes read what they say.** Three faults of the 0.1.0 scenes on the Polish list: the handler pick
  fails when a backstory disables Handling (take the retry helper `_handler` from
  `version/in_game/visit_1/walk_save.py`); the three home-area oaks are missing from the staged yard, so a felling in
  the home area is never shown; the backfill is read only as gravel going from 5 to 4 (also read the pit's depth and
  the "Pit refilled" sign).
- **Size.** Medium: four small offline checks, one fake-game project for two files, three scene repairs.
- **Recommendation: IN.** These parts make the version's verdicts true. Without them, a pass of 0.2.0 says less than
  the user asked for.
- **How it is tested.** Each new check is written to go red first: plant the fault (no sign line; a renamed biome; a
  role-less drag accepted; a yield removed from the driver) and show the check red, then green on the real code. The
  red-first readings are the version's offline evidence. No new live scene: the scene repairs ride in the scenes of
  blocks 0, 1 and 2.
- **Old checks it can break.** `sc_command_yard`, `sc_left_to_nature` and `sc_whole_season` change, so their 0.1.0
  readings must be read again on the repaired scenes. That is the point of block 0 running first: the baseline is the
  0.1.0 reading before the scenes change.

## Later and out

### Block 4. Fake-game tests for the other five game-side files (LATER)

`RM_CompUtilityCreature.cs`, `RM_Designator_UtilityCommand.cs`, `RM_MapComponent_UtilitySigns.cs`,
`RM_UtilityCreaturesProof.cs` and `UtilityCreaturesMod.cs` (`version/next_version/README.md`). The player sees
nothing. The 0.1.0 live scenes read these files, and 0.2.0 does not change them. Medium to large. Recommendation:
LATER, in the version that next changes one of these files. The user may move it IN if the pipeline check needs
a larger offline part.

### Block 5. The two species' real look, name and home (LATER, 0.3.0; the user decides)

- **What the player would see.** Two animals of their own in place of the bear graphic that both species use today
  (`src/RimMandrake/UtilityCreatures/Defs/ThingDefs_Races/Races_UtilityCreatures.xml`), with names and home biomes
  from a sitting with the user, one sitting per species (`design/concepts/UtilityCreatures/plan.md` §The one thing
  still with him). The pass of 0.1.0 holds `two_beasts` without a certificate (`version/passes/0.1.0.json`).
- **NEW ART.** Two creature sheets through the art lane, judged beside canon.
- **Only the user decides:** the look, the name and the home biome of each species. The choice in plain words: "Do we
  hold the two species sittings now and put the new art in 0.2.0, or keep 0.2.0 small and give the species their own
  version, 0.3.0?"
- **Recommendation: 0.3.0.** The art lane has its own schedule and the sittings wait on the user. Either would hold
  0.2.0 for days or weeks, and 0.2.0's job is to show quickly whether the pipeline can still pass a mod. The user
  also said at the walk that this "isn't even the precise creature or art for what we'll use yet".

### Block 6. Work animations (LATER, after block 5)

The user's words, walk station 1, 2026-12-11: "we'd like to have little animations of the creatures while they work,
but NOT right now as this isn't even the precise creature or art for what we'll use yet". NEW ART. It waits for
block 5's final art.

### Block 7. Further species (LATER; the user decides each)

The user's words, 2026-11-28: "We will need to spec out many, many kinds of utility animals and their idiosyncratic
behavior together." Each species is a sitting with the user, and NEW ART.

### Block 8. Kinds of spoil and their volume (OUT of this mod)

The user's words at the FlowWorks rewalk, 2026-12-12: "In Utility Animals mod then, the digging animal should make
this same spoil, and the tree cutter should make wood. ... In fact, let's just put all that in v2.0.0." For
UtilityCreatures, 0.1.0 already does this: the digger's pit drops FlowWorks' spoil (`RM_JobDrivers.cs`, FlowWorks'
`DigDiscovery.OnCut`), its refill carries spoil into the pit under FlowWorks' `fillCostsSpoilEnabled`, and the feller
leaves wood as a colonist's cut leaves (`clear_trees`). Kinds of spoil (dirt, rock) and their volume are FlowWorks'
model, in the user's v2.0.0. When FlowWorks changes its spoil, UtilityCreatures takes it through FlowWorks' own dig
and fill steps with no change of its own.

### Already done after the 0.1.0 walk (no work owed)

- The special training is the last entry of the Train list (the user's walk words of 2026-12-11; commit `822d1cd0d5`).
- An ordered dig flattens an uneven area to its deepest square, or lowers a level area one level (commit
  `edde382c95`; bar `dig_pit`).
- The digger's speed: the user's words of 2026-12-11, "Approve current digger speed."

## Offline simulation: yes

- **Form:** the shipped C# kernels (`src/RimMandrake/UtilityCreatures/Source/Kernel/`) run against a fake map and a
  fake clock in the offline selftests, as in 0.1.0. New in 0.2.0: the two changed game-side files compile against a
  small fake of the game's types (block 3).
- **States and inputs it varies:** the yield table over each body state and the settings switch; every give-up reason
  and its text; the stand of an order with trees free, reserved by another pawn, felled by another pawn, and all gone;
  the nature picker with and without an active order over the tree.
- **What it leaves out:** pathing, real reservations, the hurt beast's walk to its rest, real job time and the text
  on screen. The live scenes of blocks 1 and 2 read these.
- **Why yes:** the command is a state machine with many cases, and each live run costs a game. The offline cases
  decide the logic in seconds, so the live scenes only confirm the game side.

## In-world brake and added load (guiding principles 3 and 5)

- No block adds a mechanic that spreads, grows or accumulates. The natures' brakes (the pen, the home area, the
  switches) do not change.
- Added load on every map: none on a map without the two species. On a map with them, the yield check runs inside the
  check that the drivers already make every 60 ticks on a beast with an active command. The nature picker reads the
  active orders of the map's fellers, which are at most a few.

## Early look

No mark. The version changes rules and the text of one line; no new art, drawing code or new screen.

## What the user decides on this page

- Which blocks open 0.2.0: blocks 0, 1, 2 and 3 (recommended), with the three bars `yield_to_real_need`,
  `giveup_names_cause` and `shared_stand_cleared` drafted from the bar text above at the lock, or another set.
- Whether block 4 moves IN (recommended: no).
- The species question of block 5, with the recommendation 0.3.0.
- The Conductor writes his answer into `version/VERSION.json` as `scope_answer` and opens the version on it.
- The blind round of 0.2.0 challenges only the checks of the three new bars (`CLAUDE.md` §Each mod version gets one
  blind round, on new tests only). Every old bar is proved again by its old checks in the live pass.

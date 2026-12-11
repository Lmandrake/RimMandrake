# RIMMANDRAKE_CATCH_UTILITYCREATURES_COMMAND_DROP_BY_JOB_LOG

UtilityCreatures: name the job that drops a commanded digger's order (giveUp OtherJob), then fix it test first.

## refs
- `design/concepts/UtilityCreatures/version/in_game/visit_2/rows.jsonl`, the `sc_command_yard` row (UNMEASURED, UNRESOLVED, with each tried theory)
- `design/concepts/UtilityCreatures/version/in_game/visit_2/evidence/hunt/` (the traced runs, the trace script, the no-food experiment)
- `src/RimMandrake/UtilityCreatures/Source/UtilityCreaturesMod.cs` (RM_Patch_InterruptDropsCommand), `Source/Kernel/RM_OrderKernel.cs` (ClassifyInterruption), `Source/RM_JobGivers.cs` (JobGiver_RM_UtilityCommand)

## spec
A Kind C hunt (opened in UtilityCreatures in-game visit 2). On build 43ca46b63eb, 2 of 10 valid runs of
`python3 src/RimMandrake/UtilityCreatures/validation.py --scene sc_command_yard` on ArchSmall showed the commanded digger
give its command up with `giveUp OtherJob` ("Gave up digging: interrupted") while its needs were topped up: once in the
changed dig-depth section (depth 1 of 6), once in the hunger section (OtherJob in place of Hunger). 8 runs PASS every claim.

Five theories were tested in the visit, one change each, and none explains it: the nature urge of 43ca46b6 starting
mid-command (TryEvaluateNature returns before StepUrge while HasActiveCommand); a path error making vanilla start Wait
(no warning for the digger in Player.log); a hungry digger with no food in reach (every plant removed live: still Hunger);
25-tick against 250-tick advances (both PASS); the first run after a game launch (PASS).

An untested lead: FlowWorks' JobGiver_RM_AnimalDrink sits at Animal_PreMain with insertPriority 100, above the
command giver (90), and takes an animal whose RM_Thirst is under 0.3; the scene tops thirst up every 1,000 ticks, so it
is unlikely, and visit 1 recorded a thirst give-up as 'interrupted' (visit_1/strange.jsonl). The job log tells it apart.

Next step: run `design/concepts/UtilityCreatures/version/in_game/visit_2/evidence/hunt/diag_trace_script.py` under
python.exe from the repo root (copy it to `Transient/uc_v2/` first; `DIAG_STEP=100000` keeps the scene's own 250-tick
advances), with vanilla's "T: Toggle Job Logging" on the digger, until a give-up reads OtherJob. The digger's StartJob line
in the Player.log slice names the job def and its jobGiver. Then fix the cause test first: a red case on the parent build,
green on the fix. If the job is one the command should yield to, give it its own give-up reason and sign instead of
"interrupted".

## verify
`python3 src/RimMandrake/UtilityCreatures/validation.py --scene sc_command_yard` reads PASS on the fixed build, the
caught job is named in this item's notes, and the offline test of the fix is red on the parent and green on the fix.

## criteria
- the job def and jobGiver that ends the command are named from a caught run's job log
- the cause is fixed test first, or classed as a cause outside the mod with its record
- sc_command_yard is run again on the fixed build in the next UtilityCreatures in-game visit

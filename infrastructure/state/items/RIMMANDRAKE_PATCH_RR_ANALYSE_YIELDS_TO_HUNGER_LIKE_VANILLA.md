# RIMMANDRAKE_PATCH_RR_ANALYSE_YIELDS_TO_HUNGER_LIKE_VANILLA

Research Reinvented (workshop 2868392160) keeps a colonist in its RR_Analyse or RR_Research job until the task is finished. In ResearchReinvented.dll 1.6, the research toil of JobDriver_Analyse and of JobDriver_ResearchRR has `ToilCompleteMode.Never`, no expiry and no override check. Vanilla research ends every 4000 ticks, and hunger gets its turn then. With Research Reinvented, a colonist can starve at the bench beside food (WreckedMachines journey run 7, ArchBig, 2026-12-13).

The fix is built and tested at 6cafd85543 and was reverted at ab30060236: MandrakePatches is not on `mod_pipeline.advancing`, so its game work does not start.

## spec
When MandrakePatches is on the advancing list, restore 6cafd85543 (`git show 6cafd85543 -- src/RimMandrake/MandrakePatches`), rebuild with winbuild.py and land it. The fix is a pass-through Harmony postfix on both MakeNewToils methods. For each toil that is Never and has a tickIntervalAction, it adds the check that vanilla JobDriver_Reading runs: every 600 ticks, CheckForJobOverride at minimum priority 9.1. It has a default-on Mod Settings switch, "Researchers stop to eat (Research Reinvented)", with a status line. Then run one fresh read and the live day of play.

## verify
1. `python3 src/RimMandrake/MandrakePatches/selftest_mandrakepatches.py`: the rr_yield_check lines are ok. They are red on main now and green at 6cafd85543.
2. Live: use the WreckedMachines small list and the save wm_whole_journey_start, with the harness food top-up off and RM_WM_AutomatedSmelterKludging chosen. Every colonist's food stays above 0 while RR_Analyse runs, and the vitals latch never reads starving. Red before the fix: Xavier's food went from 0.08 to 0.00 (/mnt/d/ClaudeWork/scratch/wm_rr_exp2.log).

## criteria
- rr_yield_check is green on the landed source, and its planted breaks are reported
- in the live run, a hungry colonist leaves RR_Analyse to eat and takes the analysis up again with its progress kept

## refs
file: src/RimMandrake/MandrakePatches/Source/ResearchYieldsToHunger/ResearchYieldsToHunger.cs
file: src/RimMandrake/MandrakePatches/Source/CaiFogOff/RM_PatchesMod.cs
file: src/RimMandrake/MandrakePatches/selftest_mandrakepatches.py

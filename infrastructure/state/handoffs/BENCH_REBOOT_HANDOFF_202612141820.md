# BENCH_REBOOT_HANDOFF_202612141820 — READ FIRST on wake (detached run, compaction mid-run)

Written by the detached run of `RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED` (seat BENCH, clone `/home/mandrake/rm/runs/clones/RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED.det`) after a context compaction. The run goes on; this file holds what a successor needs if it does not.

## The one thing to carry forward

No route took a quiet reading after a clock advance or before a verdict. scene.py's calm is opt-in and runs only at open, and every census reads only the current map. The fix puts the reading in `RimBridge.call` (`src/RimMandrake/Utils/rimbridge_client.py`) through `src/RimMandrake/Utils/site_watch.py`, and scene_judge and maturation's row recorders gate on it. Page: `design/RimMandrake/quiet_enforcement_2026-12-14.md` (§1 cause written; §2-§5 owed).

## What the owner should see

- The cause, measured: ExplosiveKnockback's 35 saves came from one fresh quicktest map, which `Transient/sitting/runner_sit.py` of the EK staging run made on Steve1 at 4:01 PM 12-14. The map holds an ancient danger room with a three-mech `LordJob_SleepThenAssaultColony` lord at 163,180, and no route read it. Ignition's range kept a fleshbeast lord on map 0, and LeaningScrub's kept three sleeping-mech lords on maps 13, 14 and 30, which the census of the current map could not see.
- Over 7 days, 509 scene.py runs: 237 took no calm, 272 took a calm at open only, and 0 took a reading after an advance or before the verdict. The runs outside scene.py could not be counted.

## What is half-done, and where it stops

- `RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED` — closed at a4bbbcf9d2 (live proof on Steve1, fresh read sealed with its repair 3547c17d08). Result: `Transient/RESULT.md` in the line's clone.
- The companion with `jawa/site_census` runs on Steve1 only; NEXT: deploy it to ArchBig, ArchSmall, Steve2 and Steve3 when each is next stopped: `python3 src/RimMandrake/bridgetools/build.py --gm --apply --instance <Game>`.

## Traps learned

- The old census read only the current map. (filed: lessons 20261215T022027Z-BENCH-census-reads-current-map-only)
- A fresh quicktest map holds sleeping mechs. (filed: lessons 20261215T022031Z-BENCH-quicktest-map-holds-sleeping-mechs)
- quiet_site read and list_pawns missed a lord's sleeping mechs. (filed: lessons 20261215T030624Z-BENCH-pawn-list-misses-lord-held-sleepers)

## Running detached runs

None started by this run. Steve1, Steve2 and Steve3 were held by staging runs (EK, FlowWorks/Pyrelands, DirectSun); never take a game from them.

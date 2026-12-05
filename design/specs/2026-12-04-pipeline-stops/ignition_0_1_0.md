# Ignition 0.1.0: pipeline stops from its lock to 2026-12-04

The count that the owner agreed to as the test of convergence (about 6:05 PM PST 2026-12-04, suggestion 3 of `design/specs/2026-12-04-convergence-report/report.md`): each time the advancing mod waited on a pipeline fault. Record: `design/concepts/Ignition/version/pipeline_stops.json`. Read it again with `python3 src/RimMandrake/rimflow/pipeline_stops.py count Ignition`. The Maturation page shows the count beside the mod. Page of the tool: `design/specs/2026-12-04-pipeline-stops/boundary.md`.

**12 pipeline stops**, and 1 wait that the record cannot class, from the lock (2026-12-01 11:56 PM PST, `stage_record.json` seeded) to 2026-12-04 6:40 PM PST. MEASURED from the sources named in each row; a stop that no source names is not here.

How the rows were read: the ledger's `file` events whose id names IGNITION since the lock, the Conductor log, and the fault table of the convergence report. The time of a row from an item is the item's file time, an estimate of when the wait began; the rows of 2026-12-04 from the fault table carry the Conductor's own estimate of the hour.

| time (Pacific) | kind | class | what | source |
|---|---|---|---|---|
| 2026-12-02 01:14 | refused launch | pipeline | readiness NOT READY on one row: the live judge service had no fixer runner after a sound judge refusal | item RIMMANDRAKE_WIRE_FIXER_AFTER_JUDGE_REFUSAL_ON_LIVE_PATH_IGNITION_WAITS; Conductor log 2026-12-02 1:14 AM PST |
| 2026-12-02 16:50 | refused launch | pipeline | readiness NOT READY: five start blockers on the Work Desktop branch outside-review/ignition-start-blockers had to be landed | items RIMMANDRAKE_LAND_IGNITION_START_FIXES_BY_CLAUDE_READ_READINESS, RIMMANDRAKE_LAND_IGNITION_START_BLOCKERS_THEN_READ_READINESS_AGAIN; Conductor log 2026-12-03T00:50:29Z |
| 2026-12-02 18:58 | pause by the tick | pipeline | the first blind-cycle look stopped on a room wall; the pause was cleared by hand when the fix landed | items RIMMANDRAKE_FIX_IGNITION_BLIND_LOOK_STOPPED_ON_ROOM_WALL, RIMMANDRAKE_CLEAR_IGNITION_PAUSE_WHEN_ROOM_WALL_FIX_LANDS |
| 2026-12-03 07:41 | pause by the tick | pipeline | the blind-round look refused under a judge brief that was not calibrated; one look was granted by hand after recalibration | items RIMMANDRAKE_RECALIBRATE_LOOK_JUDGE_BRIEFS_IGNITION_PAUSED_ON_UNTESTED, RIMMANDRAKE_GRANT_IGNITION_ONE_LOOK_WHEN_JUDGE_BRIEFS_READ_CALIBRATED |
| 2026-12-03 13:51 | hand act | pipeline | the report-card gate and the plan disagreed on whether the blind round comes before live pass 2; the Conductor had to rule | item RIMMANDRAKE_RULE_BLIND_ROUND_BEFORE_IGNITION_LIVE_PASS_TWO_GATE_SAYS_FIRST |
| 2026-12-03 20:45 | hand act | pipeline | a refused judge link (shelter and shimmer read COULD NOT LOOK with every row PASS) needed the Conductor's reading | item RIMMANDRAKE_READ_IGNITION_JUDGE_LINK_CLASSING_TELL_HIM; its close (2026-12-04T05:19:34Z) records the run's class JUDGE PROGRAM WRONG, fixed in d762a805 and 59fcc55905 |
| 2026-12-03 22:33 | pause by the tick | unclassed | the dn_calm_air scenario paused; who left the game in that state was not named; the cause was slow def reads in a scene process (fixed 012ba550ac in the mod's scene code and the shared Utils/game_defs.py), so mod and pipeline share it | item RIMMANDRAKE_START_TEST_PILOT_IF_IGNITION_PAUSE_UNNAMED; its close (2026-12-04T08:51:24Z) |
| 2026-12-04 09:00 | rerun of checks that no change touched | pipeline | a changed neighbour mod made the pipeline throw away 10 passed scenarios; all 17 checks ran again (about 70 minutes of ArchSmall) | design/specs/2026-12-04-convergence-report/report.md fault table, row 1 |
| 2026-12-04 14:00 | rerun of checks that no change touched | pipeline | each live check declared the whole C# source folder as what it reads, so any change sent all 17 checks back; Ignition was held until the narrowing landed | items RIMMANDRAKE_NARROW_IGNITION_LIVE_READS_BEFORE_VISIT_TWO_PASS, RIMMANDRAKE_LIFT_IGNITION_HOLD_WHEN_READ_NARROWING_LANDS; report.md fault table row 2 |
| 2026-12-04 13:00 | false ceiling | pipeline | the stage spend ceiling read 250.0M spent against a real 9.0M; ArchSmall sat free 25 minutes | report.md fault table row 3 |
| 2026-12-04 13:30 | pause by the tick | pipeline | the tick paused Ignition on a bug of its own (the report cards); one repair run, about 15 minutes | report.md fault table row 4 |
| 2026-12-04 13:45 | refused launch | pipeline | a second repair run started for the same bug after its fix had landed (770,127 weighted tokens) | report.md fault table row 5 |
| 2026-12-04 14:30 | hand act | pipeline | the Conductor's 30-minute hold on Ignition (deliberate, to save a pass); a launch it refused was counted as spent, which made the false ceiling | report.md, the paragraph under the fault table |

By kind: false ceiling 1, hand act 3, pause by the tick 3, refused launch 3, rerun of checks that no change touched 2 (pipeline rows only).

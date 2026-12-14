# MACBENCH_HANDOFF_202612140155 — READ FIRST on wake

Follows `MACBENCH_HANDOFF_202612090025`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
RimMandrake is a PUBLIC repo; a chronicle scan copied private-class ledgers into public main this session. Every chronicle source copy that holds budgets, spend, other projects' material or infrastructure detail goes to jpl-private `projects/RimMandrake/chronicle/<machine>/`, and `chronicle/WORK_LAPTOP_SEARCH.md` now says so. (filed: lessons 20261214T015401Z-MACBENCH-rimmandrake-public-repo-chronicle-source-copies)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- The moved ledger copies stay readable in public history from `930bc75744`; removing them needs a history rewrite, which only the owner can order.
- The project's earliest record is this repo's own history from 2026-08-05 (it began at `~/GDrive/Personal/Rimworld/`). The Cowork chat transcripts of that time are gone; Cowork's 25 memory notes from them are in jpl-private `projects/RimMandrake/chronicle/work_laptop/claude_desktop_govcloud_2026-08-21/`, and 5 Work Desktop GovCloud sessions in `.../work_desktop/claude_desktop_govcloud/`.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `WRECKEDMACHINES_ACCEPTED_JSON_CASE_COLLISION` — origin/main tracks both `ACCEPTED.json` and `accepted.json` in 4 `src/RimMandrake/WreckedMachines/art_source/Redraw_2026-12-13/<Machine>/` folders (Autoloom, AutomatedCannery, ConveyorCrematorium, ConveyorOven; added by the redraw commits 15:48-16:12 2026-12-13), so every Mac checkout shows them modified forever and `pull --rebase` refuses there; NEXT: from a Linux seat, `git rm` the lowercase `accepted.json` of each (after diffing it against `ACCEPTED.json`) and add a guard that refuses case-colliding paths at ./publish

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- `./publish` on the Work Laptop stops on a missing `control.db`; land with plain git there. (filed: lessons 20261214T015402Z-MACBENCH-publish-work-laptop-stops-with-control)

## Commits

```
284079dc0d RIMMANDRAKE_STOP_GAME_TIME_ON_READINGS_THAT_CANNOT_COUNT: main() runs the wait-for-a-change promise test by its name
6912433f3c RIMMANDRAKE_STOP_GAME_TIME_ON_READINGS_THAT_CANNOT_COUNT: no visit job runs where its rows cannot count; census of the 496 COULD NOT LOOK rows
8dabb73bd7 ledger: OPS_SCRATCH_DIRT_MEASURE_AT_START_SANF note
dd97dd0c9f conversations: catch-up 1 record(s)
98418657ed ledger: detached run on RIMMANDRAKE_FIND_ALL_STAGING_FAULTS_IN_ONE_PASS_OFFLINE_FIRST ended
f7c3179085 OPS_SCRATCH_DIRT_MEASURE_AT_START_SANF: bundle state and lesson (dead git maintenance.lock)
8e6525a912 ledger: RIMMANDRAKE_FIND_ALL_STAGING_FAULTS_IN_ONE_PASS_OFFLINE_FIRST direct
86c96c34d7 Offline stage check records written again on the build of the fresh reader's repair db54c84926
6e1934787f ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_0D3C22E7 note
9dbe4283cb ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_21BD2E50 raise
db54c84926 Offline stage check: refuse missing sources and unread cast evidence
6a3cf629fe ledger: ops_watch alarm(s) note:SCRATCH_DIRTY_END:disk.scratch_dirty_end, note:SCRATCH_DIRTY_START:disk.scratch_dirty_start
e8df7804e7 polish: selftest_tick_names reads its steward kinds from item_name, so a new kind is checked without a hand edit
629e58a685 Repair fresh-read findings in SteveDesktop test queue
f5d4487c85 ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
432e7aa236 ledger: RIMMANDRAKE_REDRAW_WRECKEDMACHINES_LEVELS_SMELTER_IS_PROTOTYPE note
749cc70491 ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_0D3C22E7 note
b496ae3213 ledger: RIMMANDRAKE_SHOW_DIRECTSUN_REPAIRED_SCENES_BOTH_WAYS_LIVE note
ba14bcec7b ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_CAD2A7F4 note
df3d01291a ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_26641D01 note
... 8345 more: git log --oneline f6c68283ba..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Uncommitted (replace each marker below with whose it is — yours, another agent's, generated):

```
M src/RimMandrake/WreckedMachines/art_source/Redraw_2026-12-13/Autoloom/ACCEPTED.json   not an edit: a case collision with a tracked `accepted.json` (see the half-done pointer); left untouched
 M src/RimMandrake/WreckedMachines/art_source/Redraw_2026-12-13/AutomatedCannery/ACCEPTED.json   not an edit: a case collision with a tracked `accepted.json` (see the half-done pointer); left untouched
 M src/RimMandrake/WreckedMachines/art_source/Redraw_2026-12-13/ConveyorCrematorium/ACCEPTED.json   not an edit: a case collision with a tracked `accepted.json` (see the half-done pointer); left untouched
 M src/RimMandrake/WreckedMachines/art_source/Redraw_2026-12-13/ConveyorOven/ACCEPTED.json   not an edit: a case collision with a tracked `accepted.json` (see the half-done pointer); left untouched
?? infrastructure/state/lessons/20261214T015401Z-MACBENCH-project-s-earliest-record-2026-08.md   mine, committed with this handoff
?? infrastructure/state/lessons/20261214T015401Z-MACBENCH-rimmandrake-public-repo-chronicle-source-copies.md   mine, committed with this handoff
?? infrastructure/state/lessons/20261214T015402Z-MACBENCH-publish-work-laptop-stops-with-control.md   mine, committed with this handoff
```


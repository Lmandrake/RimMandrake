# MACBENCH_HANDOFF_202612082335 — READ FIRST on wake

Follows `MACBENCH_HANDOFF_202612031934`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
A readiness list or certificate that reads red after pipeline-only commits is usually stale stamps, not a mod regression: rerun the zero-token checks (maturation.py certificate <Mod> --run) before any verdict. On 2026-12-08 all five mods (Ignition, WreckedMachines, Graffiti, DirectSun, FlowWorks) went from NOT READY back to READY that way (ab2f90570d); the flaw is filed as RIMMANDRAKE_RESTAMP_PARKED_MOD_CERTIFICATES_AFTER_PIPELINE_EDITS. (filed: lessons)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- RIMMANDRAKE_RULE_RETIRED_GREEN_BARS_FORTY_OLD_ITEMS_OWE: 40 old items owe only the old north-star GREEN bars; no standing ruling retires that trial, so none was dropped. A Conductor or owner ruling decides.
- All five mods read READY but stay off under the 2026-12-07 game-work pause; switching any on is the owner's or the Conductor's act.
- Two real mod defects outside any bar: Ignition's sound path Misc/Fire/BurningLoop resolves to no file and its paint list lacks mandrake.rm.ignition; FlowWorks' hose replay harness does not build (Replay.Sources.props lacks Hose/ReelCoverGrid.cs).
- The tip-check fix c21d8d9564 got no independent fresh read: the reader skips files already flagged.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `RIMMANDRAKE_MOVE_WRITERS_TO_HANDOFF_FORM_SINGLY` — incident writer repaired at d1488ef4954, shadow count restarted 22:07:40Z, ticket waits until 2026-12-09T15:00Z; NEXT: read the 06:20 PST rm-close-check assessment and close the ticket if census --check holds.
- `RIMMANDRAKE_PAIR_RUNNER_DATA_WITH_HELD_CODE` — fixed at 84ec3749e0 (closed), but the runner's verified pointer was at 7f34abb2ce; NEXT: confirm ~/rm/dispatch's verified pointer has moved past 84ec3749e0 and dfa3b227ca.
- `HANDOFF_FIX_RESTART_TWENTY_SECONDS` — not stale, left ready; NEXT: on its next close pass --live unit=rm-metronome.timer max_age=10m.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- ./publish fails from the Mac because the Mac has no control.db; publish from an Archmagi clone (filed: LESSONS a7e9d6f53b)
- A slim scratch clone holds no PNGs, so mod tests that read images read falsely red there (filed: LESSONS, slim-clone lesson)
- selftest_game_lock.py fails about 30 cases on the Mac because the lock reads holder identity from /proc (see: ledger note on RIMMANDRAKE_FIX_TIP_CHECK_RED_BC9943D7) (filed: lessons)

## Commits

```
d416bccb1e ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_C29B92B3 close
9dd59d3c5b RIMMANDRAKE_FIX_TIP_CHECK_RED_C29B92B3: route _not_covered_limit and _blind_cycles_per_version through PC.limit
9fed07cf35 seat_dirt: land 1 safe path(s) left in the seat clone (conversation records, appended ledger lines, filed item prose, settled concept folders)
3619a2f2a6 outside-reviewer: PREFLIGHT on Archmagi
212c96dcc4 ledger: DISPATCHER notes (2)
c9ac6f7b61 Close RIMMANDRAKE_WRITE_READINESS_LISTS_FOR_ADVANCING_MODS_BEFORE_REOPEN at ab2f90570d
171813200b ledger: file RIMMANDRAKE_RESTAMP_PARKED_MOD_CERTIFICATES_AFTER_PIPELINE_EDITS with its acceptance test
ab2f90570d Readiness lists for the five advancing mods, read after zero-token reruns: all five READY
381923dd78 ledger: DISPATCHER notes (1)
67a8013029 ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_C29B92B3 note
af9639d238 ledger: live sweep OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ kept, RIMMANDRAKE_CUT_PUBLISH_WAIT_SMALL_PUBLISHES_SKIP_SLOT_RECORDS_FRESH kept
d88fbb6214 seat_dirt: land 1 safe path(s) left in the role clone Operations (conversation records, appended ledger lines, filed item prose, settled concept folders)
ea0d584ce4 ledger: DISPATCHER notes (1)
9dd08bbb23 outside-reviewer: PREFLIGHT on Archmagi
7a026d6728 ledger: DISPATCHER notes (1)
25b33c497b ledger: ops_watch alarm(s) OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ
a79da69385 ledger: live sweep OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ kept, RIMMANDRAKE_CUT_PUBLISH_WAIT_SMALL_PUBLISHES_SKIP_SLOT_RECORDS_FRESH broken
a2be848fe7 ledger: DISPATCHER notes (1)
ce0aaa5ee6 outside-reviewer: mark stage-ceiling boundary clean
47feca37d7 ledger: ops_watch alarm(s) OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ, note:TIMER_FAILED:timers.failed_units
... 8232 more: git log --oneline 07e20625d7..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.


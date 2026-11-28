# Work bundle WB-pipeline-read-other-20261128-132152 (pipeline:read-other)

State, 2026-11-28. Worker seat BENCH, detached clone RIMMANDRAKE_READ_FIX_9F2563855F_WITH_FRESH_EYES.det.

## Plan

One group: the fresh reads of 12 files for 5 reader tickets. Five read-only Opus readers (rm-builder, told not to
read the fix diffs) each read one slice once and return findings; the worker fixes each Problem test-first, then
marks each file clean (or flags it) and closes each ticket whose `fresh_reader.py holds` check holds.

## Done

- All 5 tickets claimed. Five read-only Opus readers read the 12 files once; 4 Problems, each fixed test first:
  - 9F2563855F: selftest_designer_stage.py lacked a test of the lifted-block clause: 44156054cb (+ polish 4b95553a1e). Page CLEAN, selftest FLAGGED.
  - D783E44B0E: --sites exit code untested: 8cef3064fc (selftest_sync_test_mods.py). sync_test_mods.py FLAGGED.
  - F171E38DB5: rain alert read the roof at the pawn's square; stays/ours untested: bdece401b4 (+ polish 4a42c218b2). RM_PitRainAlert.cs and RM_PitRoomMath.cs FLAGGED, live_pit_rain_alert.py CLEAN.
  - 24E7960ED4: returns_home passed with one of several swept colonists back: 28c2b903f1. extensions_rivers.py FLAGGED; the 5 river/quarry C# files CLEAN.
  - 813F47F2A3: RM_PlacerWorks.cs CLEAN.
- Reader nits written to design/concepts/FlowWorks/version/polish.md and design/specs/2026-11-22-steve-idle-takeable/polish.md.
- Live: the returns_home and pit-rain live rows are UNRUN in this run (see the close notes).

## Next

- Nothing. All 5 tickets closed (ff79574556, 287efde7e3, a1db68b676, a88aaa770a, 4d217aa5f6); the bundle end files the fresh reader of the fixes.

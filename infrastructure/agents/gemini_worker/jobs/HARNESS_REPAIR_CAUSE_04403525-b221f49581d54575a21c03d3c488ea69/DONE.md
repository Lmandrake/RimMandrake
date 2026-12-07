# HARNESS_REPAIR_CAUSE_04403525 — DONE (Mon Dec 7 06:40:05 PST 2026)

## Classification
**CLASS: HARNESS** (staging defect in `one_ash_one_smoke_harm` inside `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-2/repo/src/RimMandrake/Pyrelands/ignition_handoff_live.py`, introduced in `e57034cfca`).

### Measured sighting evidence
Read from Archmagi `/mnt/d/ClaudeWork/rimmandrake/testq/done/J20261207T100741Z-90bd6a.json` and SteveDesktop `/mnt/d/RimTest/testq.b/attempts/J20261207T100741Z-90bd6a.a1/modcheck.log` + `/home/mandrake/rm/runner_b/Transient/modcheck/Pyrelands_20261207T101703Z.json`:
1. `one_ash_one_smoke_harm` placed its 7x7 smoke shelter at `(mw // 2, mh // 2)` = `(125, 125)`, right on the colony centre where site colonists stand (`validation.py:96`).
2. `V._open_ground(t, (121, 121, 21, 9))` called `jawa/destroy_batch` at tick `381501`, which explicitly skipped 1 pawn (`"pawnsSkipped": 1`, `"1 pawn(s) left alone"`) — colonist `Human75828` (Raptor).
3. Five ticks later (`381506`), `one_ash_one_smoke_harm` called `jawa/make_empty_room` on `122,122,7,7`. `JawaBenchDebugGems1.cs:232` runs `GenDebug.ClearArea(r, map)`, which destroys every `Thing` in `r` with `DestroyMode.Vanish`, including pawns, leaving no corpse.
4. Immediately after `make_empty_room` (call 25, tick `381506`), `jawa/list_pawns` showed 4 colonists (`Human75831`, `Human75834`, spawned `Human81907`, spawned `Human81910`) — `Human75828` was already gone. At tick `381521` the monitor recorded `departed: subjectId 75828 Raptor left the spawned set`, and `_comp`'s post-row vitals check reported `UNMEASURED: RESTART (damage to the test, not a verdict): Human75828 died during the row (cause UNREAD: the pawn is on no list, corpses included); hostiles on the map: none`.

## Fix (test first)
Changed files in `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-2/repo`:
- `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-2/repo/src/RimMandrake/Pyrelands/ignition_handoff_live.py`
  - Added off-centre default pad `PAD_SMOKE_HANDOFF = (160, 160)`, pure helpers `smoke_shelter_geometry(anchor)` and `pick_smoke_pad(size, avoid, ...)`, and `_smoke_avoid_cells(t, V)` (reads living pawns via `jawa/list_pawns` and undestroyable things in `V.RUIN_NOT_A_RUIN` via `jawa/list_things`; refuses unreadable/truncated reads with `V._unmeasured`).
  - Updated `one_ash_one_smoke_harm` to anchor on `pick_smoke_pad` via `V._pad`, clear with `V._open_ground(t, geo["clear"])`, and build the 23 steel walls + 1 non-corner steel door via `jawa/build_batch` and roof all 49 cells via `jawa/set_roof_batch` — never calling `jawa/make_empty_room` (`GenDebug.ClearArea`). Verifies `survived == 24` and `cellsFailedVerify == 0 and cellsOutOfBounds == 0`, stopping with `V._unmeasured` otherwise.
- `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-2/repo/src/RimMandrake/Pyrelands/selftest_pyrelands_handoff_regressions.py`
  - Added 5 regression tests driving `one_ash_one_smoke_harm` against a faithful fake bridge where `jawa/make_empty_room` models `GenDebug.ClearArea` (vanishing pawns in rect) and checking `V.vitals_damage(pre, post)`.

## Verification (`[measured]`)
- **Red before fix:** `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/Pyrelands/selftest_pyrelands_handoff_regressions.py -v` -> `FAILED (failures=3, errors=2)` (`rc=1`), reproducing the exact `Human75828 died during the row (cause UNREAD: the pawn is on no list, corpses included)` failure.
- **Green after fix:**
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/Pyrelands/selftest_pyrelands_handoff_regressions.py -v` -> `Ran 11 tests in 0.016s — OK` (`rc=0`).
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/Pyrelands/selftest_pyrelands_site.py` -> `PASS: 0 failure(s)` (`rc=0`).
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/Pyrelands/selftest_pyrelands_frames_subject.py` -> `19 checks, 0 FAIL` (`rc=0`).
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/Pyrelands/selftest_pyrelands_smoke_weather_live.py` -> `116 checks, 0 failed` (`rc=0`).
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/Pyrelands/selftest_pyrelands_self_contained.py` -> `PASS ... 9 of 9 mutants red` (`rc=0`).
  - `python3 src/RimMandrake/Utils/time_budget_lint.py` -> `RESULT: GREEN` (`rc=0`).
  - `python3 src/RimMandrake/Utils/could_not_look_lint.py` -> 0 new hits in changed files.
- **Negative control (Archmagi):**
  - `python3 ~/rm/bench/src/RimMandrake/Utils/testq/retest.py passed J20261207T100741Z-90bd6a HARNESS_REPAIR_CAUSE_04403525` -> `FAIL: J20261207T100741Z-90bd6a still carries the cause: invalid_run: UNMEASURED: RESTART (damage to the test, not a verdict): Human# died during the ` (`rc=1`).

## Untested / Follow-up for Archmagi
- **Live re-run (`testq.py submit Pyrelands --chains one_ash_one_smoke_harm ...`) is UNTESTED from Work Desktop** (per Work Desktop worker rules: no live game, no commit/`./publish`, no ledger writes). After the outer worker runs the fresh read and lands these edits with `./publish`, Archmagi should record the `CLASS: HARNESS` note on `HARNESS_REPAIR_CAUSE_04403525`, attach the regression check if shaping, and submit the targeted re-run.
- **Separate blocking fault also present on `one_ash_one_smoke_harm`:** `J20261207T100741Z-90bd6a.a1` (and subsequent runs `J20261207T111425Z-9fa5fb`, `J20261207T124924Z-631a5c`) also hit `modal_stuck: blocking window VEF.Factions.Dialog_NewFactionSpawning open 30 s` (`quietSite`: `no UI target labelled 'Do nothing'`). That fault is tracked separately under open ticket `HARNESS_REPAIR_CAUSE_4C678AD7` and was deliberately left out of this change.

## Output files
- `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-2/repo/src/RimMandrake/Pyrelands/ignition_handoff_live.py`
- `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-2/repo/src/RimMandrake/Pyrelands/selftest_pyrelands_handoff_regressions.py`
- `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-2/repo/infrastructure/agents/gemini_worker/jobs/HARNESS_REPAIR_CAUSE_04403525-b221f49581d54575a21c03d3c488ea69/progress.md`
- `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-2/repo/infrastructure/agents/gemini_worker/jobs/HARNESS_REPAIR_CAUSE_04403525-b221f49581d54575a21c03d3c488ea69/DONE.md`

# Lean live visits: a quiet test range, rehearsed scenes, the smallest rerun, and "to his eye"

Design Version of the in-game visit (Stage 6 of the Maturation Pipeline) that this page builds towards: **0.2.0**.
Convergent on `design/specs/2026-11-13-maturation-pipeline.md` §4 Stage 6. The user and the Conductor agreed this
design in the sitting of 2026-12-10; the user's words are on the items that the last section names.

## Why

Measured 2026-12-10 on three in-game visits (Utility Creatures 0.1.0, Pyrelands 0.3.0, Gimme Some Slack 0.4.0):

- The visits found ten real mod faults that no offline test had found. The stage is worth its cost.
- Most of the hours went elsewhere. Utility Creatures: all four scene commands failed before their first game call.
  Pyrelands: the test site lit a wildfire at each reload, and the whole first pass ran twice; 26 readings that did not
  pass were scene or tool faults, 2 were mod faults. Gimme Some Slack: one fix to one file ran all 234 checks again
  (the change relation named 159), and the visit then held a game for 3.5 hours for two picture looks.
- SteveDesktop's two games returned COULD NOT LOOK for 295 of 528 readings: the lane there has no model, and a scene
  that fails while it stages cannot be repaired there.
- Utility Creatures passed 7 of 7 at 4:20 AM and waited over 6 hours for a run slot for the fresh reads of its fixes.

## The rules of a live scene

1. **Cover.** The scenes of a mod cover its capabilities. Where a capability has a range, the scene is a grid over the
   range (water depths against pit depths).
2. **Diagnostic.** Each bar has its own reading in its scene. A red reading names one bar. A scene whose one reading
   decides many bars is not allowed.
3. **Few.** The mod has the fewest scenes that satisfy rules 1 and 2. One scene that decides several bars, each with
   its own reading, is preferred. Two scenes that exist only to walk the same code path are a fault.
4. **Spoiled is not failed.** When an early reading in a scene fails and a later reading can no longer be read, the
   later reading is recorded `spoiled_by` the earlier one. Readings in a scene are in an order that puts independent
   readings first.

## Part A: the quiet test range

A **range** is one saved map for one mod and one mod list. It is built once and loaded for each visit.

- **Bays.** Each scene has a bay: a walled area on bare stone, with a gap of non-flammable floor between bays. A scene
  declares what it disturbs (`fire`, `smoke`, `wind`, `weather`, `time`, `temperature`, `explosion`, `liquid`, `none`).
  A bay that disturbs `fire`, `smoke` or `explosion` has a firebreak ring and stands apart. Bays that disturb `none`
  stand together.
- **Quiet.** Incidents are off. No wild animal, visitor or raider can reach a bay (walls; the map outside the walls is
  cleared at build). Weather, season, time of day and outdoor temperature are pinned unless the scene declares
  that it disturbs them. A cast pawn has frozen needs unless the scene reads a need.
- **The null run.** Before a range is saved, and after each load, the range runs with no scene act for a stated
  number of ticks. It passes only when nothing changes: no fire, no hostile, no downed pawn, no new thing, no error
  line, no weather change. A null run that fails is a SITE fault, found before any scene runs.
- **The interferer list.** Each scene's contract names its interferers. `scene.open` reads them before the scene
  stages and refuses with the name of the interferer that is present.
- **The fingerprint.** A range save records the hash of the mod list and of each def that the save holds (terrain,
  things, policies, pawn kinds). A load compares them. A range that is stale is built again by its program; no
  visit loads a stale range.
- **One layout for tests and for his walk.** The walk map is the range with its station signs. See Part E.

## Part B: the rehearsal

A scene is rehearsed when it is written, at the build stage, before the visit.

- The rehearsal asks only: does the scene stage in its bay, run, and give a reading for each of its bars? It gives no
  verdict on the mod.
- A rehearsed scene is saved in the range. A visit does not build it again.
- A rehearsal records the wall time of each scene and, where it is cheap, a red reading on a planted fault.
- Any free game takes a rehearsal, ArchBig, ArchSmall, Steve1 or Steve2, with a driver that has a model (item
  `RIMMANDRAKE_LET_MODEL_DRIVERS_HOLD_STEVEDESKTOP_GAMES`).
- `report_cards.py live-gate <Mod>` reads OPEN only when each scene of the live plan has a rehearsal record on the
  current range.

## Part C: the smallest rerun

After a change, only the checks that the change touches run again. The cause of the full reruns is the work of item
`RIMMANDRAKE_FIND_WHY_VISITS_RERUN_ALL_CHECKS_AFTER_FIX`; its findings page decides the rule (a smallest cover of the
changed members is the Conductor's proposal). A full rerun "to be safe" is a fault.

## Part D: the outcome "to his eye"

A judge look or a live check may end as **TO HIS EYE**: all that a program can measure passes, and what is left is
taste, tuning or behaviour that no program can measure and that the user closes with a brief look at his walk.

- **Who grants it.** A judge, or the Conductor. Never the run that built the check or the scene.
- **When.** Every program reading of the check passes. No error is open on it. No reading is UNRESOLVED. The record
  states the cost so far (runs of the check, hours).
- **Never for a fault.** A check with a failing reading, or a cause that is not known, is not eligible.
- **What the user gets.** One station on his walk with a floating label: one yes-or-no question, what the program
  measured, and the judge's own leaning. The look takes under a minute.
- **What it counts for.** The check does not hold the Stage 6 exit. The bar is decided at his walk. His "no" starts a
  live fixer at once (the rule for walk faults).
- **Counted.** `./now` and the walk brief show the number of TO HIS EYE checks of each mod version. No number is a
  limit; a rising number is the Conductor's signal.
- **Kept.** His answer, with the pictures, is kept as a reference pair for the judge of the next version.

## Part E: walk stations

- A station is a scene's bay. A station exists only when a bar or an open issue is decided there.
- Stations are grouped by what they deal with. The groups are laid in a line. The numbers rise in the order in which
  he walks them. A signpost at the start lists the groups with their number ranges.
- Each station has a floating label with its number, its question, and its open issues (TO HIS EYE included).

## Part F: paperwork beside

- The fresh read of a mod fix that is made in a visit starts when the fix lands, as its own job, beside the visit.
  Any provider with capacity and capability takes it. No provider is named in the code.
- The fresh reads and the re-read of `build_state.md` do not hold the walk's preparation. They hold the version's pass tag.
- The judge beside the live game stays as it is: the game is up and waits while the judge looks, the builder repairs
  and the judge looks again. This loop starts before every other job but an emergency fix.

## Part G: every mod on the shared library

Every mod's live tests move to the scene library, the range and the rehearsal. No mod keeps its own staging code. The
order is the order in which mods next reach a live visit. A port is done when the mod's scenes are rehearsed on its range.

## Offline simulation: yes or no, and why

Yes, for Parts A, C, D, E and F: the bay layout, the interferer check, the fingerprint compare, the rerun set, the
outcome's eligibility and the station order are pure functions of records. No, for the null run and the rehearsal:
they exist to find what only a running game shows.

## The build jobs

| part | item |
|---|---|
| A, B | `RIMMANDRAKE_BUILD_QUIET_TEST_MAPS_SAVED_AFTER_REHEARSAL` |
| B (games) | `RIMMANDRAKE_LET_MODEL_DRIVERS_HOLD_STEVEDESKTOP_GAMES` |
| C | `RIMMANDRAKE_FIND_WHY_VISITS_RERUN_ALL_CHECKS_AFTER_FIX` |
| D | `RIMMANDRAKE_ADD_TO_HIS_EYE_OUTCOME_FOR_UNMEASURABLE_CHECKS` |
| E | `RIMMANDRAKE_LAY_WALK_STATIONS_GROUPED_IN_WALKING_ORDER` |
| F | `RIMMANDRAKE_RUN_FIX_READS_BESIDE_THE_VISIT_ANY_PROVIDER` |
| G | `RIMMANDRAKE_PORT_EVERY_MOD_SCENE_TO_LIBRARY_AND_RANGE` |
| skills | `RIMMANDRAKE_UPGRADE_LIVE_TEST_SKILLS_FOR_QUIET_RANGE` |

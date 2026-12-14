# The quiet range's gate is read for each scene; one interferer no longer holds a mod's 80 checks

## why
LeaningScrub (Stage 6, visit 1) has zero PASS or FAIL rows after 60 finished rehearsals in 26 hours on Steve1. The
study `design/RimMandrake/leaningscrub_rehearsal_study_2026-12-14.md` (001ec96af72c) counts 66 root faults, 2 of them
MOD. The visit waits on 11 clean nulls over all 24 maps of one save: one downed pawn on one map refuses every scene.
One fingerprint covers every scene module, so a fix to one scene makes all seven stale. `range_live.py --scene` stages
every scene and skips only the other reads. 12 roots come from a generated cast, wildlife or map.

The Conductor decided route (c) of the study with a saved cast (Conductor record of 2026-12-14 5:42 AM PST).

## what
1. `scene_range.record_reading` (visit purpose) and `range_live.read_gate`: a null interferer on a map that one scene
   owns (`owner_scene` in the record) refuses only that scene. An interferer with no map, a game-wide log error, or one
   on map 0 refuses all scenes, as now. A scene whose own nulls are clean and whose fingerprint is current reads
   FIXTURE_READY for a visit of that scene's checks; `maturation.py live-row` for a check reads the gate of the scenes
   that the check's deciding bars exercise.
2. The fingerprint is split by scene: a change to one scene's module and its repo imports makes that scene stale and
   leaves the others current; a change to shared range code makes all stale.
3. `range_live.py rehearse <Mod> --scene <S>` builds, stages and saves only the maps of scene S.
4. A cast fixture: the cast is staged once, healed, its apparel locked, wild animals cleared on every range map, and
   saved; a later rehearsal stages from that save and generates no pawn or animal again. A rehearsal that had to
   generate says so in its record.
5. A range whose scenes share one map (WreckedMachines: bays on one map) attributes an interferer by bay rect; an
   interferer outside every bay rect refuses all.
6. The pages `design/specs/2026-12-10-quiet-range/boundary.md` and `design/specs/2026-12-12-range-check-acceptance/boundary.md`
   state the new promises before the code, with the study's evidence and its evidence against (8 of 66 roots crossed
   scenes). Offline simulation: yes, the gate is a pure function of the rehearsal record and is tested on recorded
   records.

## acceptance test
Acceptance test: python3 src/RimMandrake/Utils/run_selftests.py --only selftest_saved_range selftest_range_live (the new cases below, red before and green after)
`python3 src/RimMandrake/Utils/run_selftests.py --only selftest_saved_range selftest_range_live` with new cases, each
red before the change:
- the recorded null summary of LeaningScrub r51b (every dirty null on map 3, vine_rooms) reads FIXTURE_READY for six
  scenes and refused for vine_rooms; today it refuses all seven;
- the recorded r50 summary (one dirty null on map 2) refuses only home_routes_expedition;
- the recorded r49 summary (a game-wide load error) refuses all seven;
- a change to one scene module makes one scene stale; a change to scene_range.py makes all stale;
- `--scene S` stages only the maps of S (a staging spy counts the scenes);
- a rehearsal from a cast fixture calls no pawn or animal generator.
Run before the work and see them fail. Mutation: the attribution reads every map as every scene's (all refuse again).

## notes
- Do not stop or take the game of the running LeaningScrub driver
  (rm-detached-bench-rimmandrake-drive-leaningscrub-in-game-a-1797186343), the DirectSun driver or the
  WreckedMachines port. Their recorded rehearsal outs are the fixtures:
  `/mnt/d/RimTest/data/waitalive/...-1797186343/{r49,r50,r51b,r52}/out` on SteveDesktop (about 1 GB each; cut the null
  summaries out, commit only the cut).
- One fresh read of the fix (`fresh_reader.py read --fix <sha> <path>...`).
- Live proof after landing, when a game is free: one `--scene` rehearsal of a LeaningScrub scene, with its wall time
  beside the 136 min of r50, recorded on this item. Until then the item reads NOT SEEN LIVE.

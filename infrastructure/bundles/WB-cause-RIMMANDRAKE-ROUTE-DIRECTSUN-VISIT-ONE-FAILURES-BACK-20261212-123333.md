# Work bundle WB-cause-RIMMANDRAKE-ROUTE-DIRECTSUN-VISIT-ONE-FAILURES-BACK-20261212-123333

Cause: RIMMANDRAKE_ROUTE_DIRECTSUN_VISIT_ONE_FAILURES_BACK. Seat BENCH. Clone
`/home/mandrake/rm/runs/clones/RIMMANDRAKE_SHOW_DIRECTSUN_REPAIRED_SCENES_BOTH_WAYS_LIVE.det`.

## Members and state (segment 1 ended 2026-12-12 ~06:35 PST, for a context reload)

| item | class | state |
|---|---|---|
| RIMMANDRAKE_SHOW_DIRECTSUN_REPAIRED_SCENES_BOTH_WAYS_LIVE | REAL (game-up) | claimed; blocked in practice on the range port below: `maturation.py live-row` refuses every row until `range_live.py check DirectSun` reads OK (report_cards.acceptance_gate) |
| RIMMANDRAKE_PORT_DIRECTSUN_SCENES_ONTO_QUIET_RANGE | REAL, taken by this run (nobody held it; visit 1 had ended) | claimed; code landed; rehearsal INCOMPLETE (below) |

## What is landed

- 16d2d86410 live plan names only the 18 live checks (live-gate DirectSun reads OPEN).
- 482cd6b3dc range.json (5 scenes, 18 runs), `src/RimMandrake/CreatureBehaviors/direct_sun_range_scenes.py` (every run starts
  in its read; `S.KEEP_TILES`; `DIRECTSUN_PLANT=<run>:<row>`), three chains for the old scripts, selftest_direct_sun_range.py;
  range_live.range_mods (a homed mod loads its homes); modset_builder.driver_ok (no list write under another live driver).
- 120cc94a6a fresh reader's repair (keep_tree only on the crowns run; range restore and modset refusal tests).
- 6f5bef2d85 fresh_read_beside reads a homed mod's files as that mod.
- f543c32ae1 air_heat_row waits from the tick it reads (the range clock overshoots its aim).
- b68aa71e3f range settings writes carry the driver; band_drawn reads mapPosition; crops shift by open_layout;
  need_open_grows (open crop at rate 0 is UNMEASURED). 351b99de2c fresh reader's test repair.
- The crops "missing sown plants" message names the missing slots (landed with this state file).

## session.checkpoint

- Game: ArchBig (instance a), held by this run's claude pid 744668 until the segment ends (then FREE). Mod list: the DirectSun
  tier (20 mods, md5 b68f79cb, written by BENCH 05:14 PST; `modset_builder.py --restore-own BENCH` puts back the flowworks list).
  Deployed build: game-repair DirectSun --game ArchBig read "nothing to deploy" at 05:16 PST (repo 6f5bef2d85; no mod code
  changed since).
- Range: `RM_Range_DirectSun_EMPTY` (43x43 settlement stage) on ArchBig; the rehearsal record is INCOMPLETE (no saved range yet).
- ArchBig's settings deviation record was reverted (entries []) at ~06:00 PST.

## Rehearsal readings (second full rehearsal, Superfast, ArchBig, ~06:15-06:30 PST)

ds_mountain_camp_and_light (793 s): band_drawn PASS, readouts PASS, panels PASS; mountain_bulk FAIL (low: outcrop lee reads
mountain cause; a valid reading, class it at the visit); band_takes FAIL (foil: mountainShadeEnabled off, panel 1700 vs 1636);
crops UNMEASURED (low Plant_Rice: missing sown plants: rerun names the slot); camp UNMEASURED (low_hot: no hot-tile herd dash
observed). The other four scenes were not reached (a scene with an unread bar stops the rehearsal).

## Next

1. Land the crops message; rehearse `--scene ds_mountain_camp_and_light` (diagnostic) on a free game; fix crops sowing (which
   slot) and the camp's herd dash (the quiet profile's `wild` control, or no herd on that tile) offline, test first.
2. Diagnostic rehearsals of the four other scenes, then the full rehearsal to COMPLETE; publish
   `design/concepts/DirectSun/version/range_rehearsal.json`.
3. Then the both-ways showings: `DIRECTSUN_PLANT=<run>:<row> range_live.py visit DirectSun --game <g> --scene <scene>` for the
   planted FAIL, the same without the plant for the PASS, each recorded with `maturation.py live-row` and `red-seen`.

## Lessons filed

- infrastructure/state/lessons/20261212T130444Z-BENCH-never-chain-game-state-change-after.md

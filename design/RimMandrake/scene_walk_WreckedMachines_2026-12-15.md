# WreckedMachines: every live check walked, repaired and shortened, 2026-12-15

Line `RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_4`, the Conductor's night order on his words of 11:14 PM PST
2026-12-14 ("First, go through every test in every mod and remove any redundant, wasteful, or otherwise unneeded pauses and
delays. Two, for the tests that fail, I want you to walk through ... and diagnose what's going on ... THEN we need to
really, seriously move to saved maps that are tightly controlled for testing purposes for all future tests.").
Clone `RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_4.det`, seat BENCH, Archmagi.

## What stood before this run

- Verdicts: 27 of 27 live checks PASS on build 39935886ad (visit 1, ArchBig, `old-designs:design/concepts/WreckedMachines/version/in_game/visit_1/rows.jsonl`), each check alone on a fresh debug map, the two journeys on the start save `wm_whole_journey_start`.
- The quiet range: no standing save (`range_saves.json` lists none). The last rehearsal (ArchSmall, Ultrafast, `scratch/scene_ranges/WreckedMachines/rehearsal.json`) read INCOMPLETE; the save `RM_Range_WreckedMachines` it wrote was never taken as standing.
- Walls (MEASURED, per scenario; no record splits a scenario's wall by check): smelter_comes_home 2,269 s, wrecks_in_the_world 5,771 s, ancient_factory_floor 465 s, switches_off 180 s, from_saves_of_play 301 s (`range_rehearsal.json`).
- No keeper save of any scenario (`sitting_step.py list WreckedMachines`), no `keeper_contracts.json`.

## Part 2: the waits (offline, landed)

`validation._until` (7cf305bb66) plays the clock once, at most N ticks, and stops on the tick a game condition turns true:
on the quiet range one `s.run(until=<tree>, limit=N)`, on a direct session one `jawa/safe_advance` with `until`. A run stopped
by anything but its condition or its end is UNMEASURED. It replaced these stop-and-read loops:

| check | before | after |
|---|---|---|
| levels (`_wait_level`: sc_repair_cancelled, sc_uninstall_during_repair) | a stop each 15,000 ticks, up to 15,000 past the change | one run, ends on the swap tick |
| sc_no_handouts take-apart (3 repeats) | 6 stops a quarter day, up to 20 quarter days, 60 level reads a quarter day | one run per 20 machines, ends on the last one's tick |
| sc_carry_wreck_home uninstall, install | 40 stops of 250 ticks; a fixed half day (30,000 ticks) | two runs; the jobs seen recorded by the game each tick they change |
| sc_repair_on_machine | 32 stops of 2,500 ticks | two runs (to the work, the mid-repair save and reload, to the swap); "stands" recorded each tick |
| sc_repair_cancelled `_cancel_at_stages` | up to 240 stops of 250 ticks, each reading every repair | one run per stage reached, ends on its tick |
| sc_forge_plasteel | 60 stops of 1,000 ticks | one run, ends on the first plasteel |
| sc_uninstall_during_repair | 60 x 500, 5 x 1,500, 5 x 2,000 | three runs |
| sc_repair_needs_ground | 24 x 2,500, 8 x 1,000, 24 x 2,500 | three runs (floor laid: `cell.terrain` all) |
| sc_caravan_wreck_home uninstall | 40 x 500 | one run |

Left as they were, each with its reason: the study and bench-research waits (the bar reads the study rising over days; the
base game's analysis record has no field path a condition can read without guessing); sc_component_gate's refurbish loop
(it samples the cell for frames each 2,500 ticks: the sampling is the claim); sc_marks_agree's PowerOn wait (about six
stops of 100 ticks); the caravan's travel (a pawn on the world map stands on no map a condition can read).

## Part 1: the failures found in the records (offline)

- **The last rehearsal's three unread bars (HARNESS, fixed 3e1d46cda1).** smelter_comes_home read inv_ancient_component_source,
  last_repair_needs_component and only_by_repair UNMEASURED: sc_no_handouts' control asked `jawa/thing_set_sample` for 25
  runs of the trader Orbital_Exotic and the call passed the bridge's 60 s window. `_sample` now asks again in halves down
  to one run; the selftest's case was red before the fix and green after.
- **from_saves_of_play "range environment pins expired during the scene" (an earlier rehearsal).** The range now renews the
  pins at a long run's own status polls (`range_live.py`, the watched hand call), so a single long clock run keeps them.
- **The live gate was shut by an art record (fixed 0481aa9240).** `report_cards.py live-gate WreckedMachines` refused: the
  offline certificate read red. T_ONBOARDING_COMPLETE had read red since 2026-12-14 17:36Z, before this run. The redraw of
  the Kludged psychic emanator (f7c7caf378, Codex) has a fresh Gemini KEEP for its exact file, but that verdict stood only in
  `infrastructure/state/delegated/2026-12-14/RM_WM_PsychicEmanator_Kludged.json`, not in the mod's `evidence/art` record.
  New record `evidence/art/PsychicEmanator_Kludged_2026-12-14.json`; the stale slot is deleted from `PsychicEmanator.json`.
  `maturation.py certificate --run` restamped six stale runs, and `red-seen` proved sc_text_names_no_setting red again on
  the changed validation.py. The certificate reads green and the gate reads OPEN. Lesson 20261215T114820Z.
- **The game lock gave a game to two runs (HARNESS, fixed 7228fdd9eb and ff5cb8a326).** A `game_lock.py wait` run under
  `waitalive.py` recorded `systemd --user` (pid 292) as its holder, because its job runs in its own session. Every run then
  read "already held by this process tree", and a run that claimed ArchBig could be driven beside another. waitalive now
  passes the caller's driver pid to its job, and driver_lock never names systemd or init as a holder. A twin run landed
  the same `_tree` stop in game_lock.py first (ff5cb8a326); this run's copy was dropped before landing.

## The live walk

IN PROGRESS (stopped 06:28 PST by a stop order for the user's own sitting). Every game was held by another night walk
from 00:10 to 04:08 PST; ArchBig was claimed at 04:08 and released at 06:30.

- **The rehearsal (ArchBig, Ultrafast, build 5f6e840071, 04:35-06:20 PST).** The null run PASSes. The standing save
  `RM_Range_WreckedMachines` is made, confirmed and adopted in `range_saves.json`. INCOMPLETE: 36 of 38 bar readings PASS.
  inv_wreck_found_in_world and wreck_comes_home read UNMEASURED from sc_caravan_wreck_home. Scene walls, before (the
  rehearsal of 2026-12-13) and now: ancient_factory_floor 465 s / 287 s; smelter_comes_home 2269 s / 2254 s;
  wrecks_in_the_world 5771 s / 419 s; switches_off 180 s / 112 s; from_saves_of_play 301 s (it did not finish) / 3150 s.
- **sc_caravan_wreck_home (HARNESS, fixed e898d8239c).** "no cell beside the crew at (471, 9) took the install blueprint".
  On the saved range, of the 800 nearest cells asked, 750 open cells cannot reach the map edge and 37 are bay walls. The
  bays fill the south of the build area, so the search stopped at its first ask. Refuted: map_info read another map; the
  no-build edge alone. The search now asks on in chunks of 800; live on the saved range it finds 112 cells in 3 asks.
  Owed: the scene rerun on the range (`range_live.py rehearse WreckedMachines --game <G> --speed Ultrafast`).
- **Speed.** WreckedMachines has no `scene_speeds.json`, so a rehearsal plays at Normal (53 ticks/s measured) and its
  staging takes hours. This rehearsal ran at Ultrafast by `--speed`, so its readings count for no bar.
- Owed: the per-check direct runs with the telemetry split, repeats of any non-pass, the captures and a fresh judge, the
  SITTING keeper saves with `keeper_contracts.json`, and two loads of each save with one verdict.

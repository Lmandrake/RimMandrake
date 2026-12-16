# DirectSun blind-room outcome, 2026-12-15

Item: RIMMANDRAKE_AFTER_THE_ROOM_WORKER_RIMMANDRAKE_BLIND_JUDGE.

The requested outcome already happened. This audit changes no production code or control switch.
The historical stop-clear act `clear-DirectSun-1797011320` records the room repair in the dispatcher.
The room worker closed at `6304e7fa55ca`. That commit precedes the sealed PASS at `8e774e6bc0e0`.
The independent judge fork `5ce63864-3c22-41f7-adc7-9cabe0c0084c` ran the twelve offline commands
inside `/home/mandrake/rm/runs/judge_rooms/DirectSun/blind_round/loop-6y3eic9k`.
The original tool call is `toolu_01T7f8ksS6Ph5wx7NDa7HJJ3`; its twelve JSON result rows below
are extracted from the original transcript, not from a new test run.

The historical red is the valid sealed REFUSE `LOOK-DirectSun-blind_round-1-b1cf40` at
`4516a78b51a4`, with 18 missing-file clauses. The later PASS `LOOK-DirectSun-blind_round-1-a45fa4`
has 21 passed clauses, no missing-file clauses and no refusals. The follow-up PASS
`LOOK-DirectSun-blind_round-1-ed13e9` at `641db93e0fab` includes `inv_settings` and `inv_shade_haze`.
Together the two PASS records cover all 18 clauses missing in the original sealed result.
The ticket's historical stop description said 21 bars; the first sealed result itself has 18 missing-file clauses.
All three seals were recomputed with `judge_beside.valid_seal`; all three commits stand on current origin/main.
The current control reading is `DirectSun: may run: waiting`, with a separate account hold.
No new judge, game or bridge was launched for this audit. No later hold was cleared.

## Reproduce the evidence audit

```
python3 /home/mandrake/rm/runs/conductor_jobs/df05a8717b16457daaf565f158c63818/audit.py
```

The audit reads `design/concepts/DirectSun/version/judge_looks/verdicts.jsonl` from current origin/main,
recomputes the seals, checks commit ancestry and clause coverage, and reads the original tool results.
Audit output: `/home/mandrake/rm/runs/conductor_jobs/df05a8717b16457daaf565f158c63818/evidence.log`.
Original transcript: `/home/mandrake/.claude/projects/-home-mandrake-rm-runs-judge-rooms-DirectSun-blind-round-loop-6y3eic9k/5ce63864-3c22-41f7-adc7-9cabe0c0084c.jsonl`.

## Actual output

```text
ORIGIN_MAIN: ae98742c84da66d7d93f7323ba9664fe55a09e1f
SEALED: LOOK-DirectSun-blind_round-1-b1cf40 4516a78b51a4217fdc648d842f202d925288dc4d 2026-12-11T13:49:55Z REFUSE scope=37 missing=18 refusals=4 valid_seal=True
SEALED: LOOK-DirectSun-blind_round-1-a45fa4 8e774e6bc0e02f0a347b88d15b20741c93c740da 2026-12-11T20:29:50Z PASS scope=21 missing=0 refusals=0 valid_seal=True
SEALED: LOOK-DirectSun-blind_round-1-ed13e9 641db93e0fab4428ae643aa7d2279e2c1ff5691b 2026-12-11T22:27:21Z PASS scope=15 missing=0 refusals=0 valid_seal=True
WORKER_REPAIR: 6304e7fa55ca precedes the sealed PASS; the two sealed PASS records cover all 18 original missing clauses
TRANSCRIPT: /home/mandrake/.claude/projects/-home-mandrake-rm-runs-judge-rooms-DirectSun-blind-round-loop-6y3eic9k/5ce63864-3c22-41f7-adc7-9cabe0c0084c.jsonl
ROOM: /home/mandrake/rm/runs/judge_rooms/DirectSun/blind_round/loop-6y3eic9k
ACTUAL_OUTPUT: {"command": "python3 src/RimMandrake/Utils/selftest_sun_heat.py --require \"direct sun: a shadow is h / tan E long; none beside a wall at E 85, about 4 h at E 14\"", "last": "71/71 passed", "rc": 0, "result": "PASS", "test": "C_cast_length"}
ACTUAL_OUTPUT: {"command": "python3 src/RimMandrake/Utils/selftest_sun_heat.py --require \"C_mountain_fake_map\"", "last": "71/71 passed", "rc": 0, "result": "PASS", "test": "C_mountain_fake_map"}
ACTUAL_OUTPUT: {"command": "python3 src/RimMandrake/Utils/selftest_sun_heat.py --require \"C_band_rebuild_equal\"", "last": "71/71 passed", "rc": 0, "result": "PASS", "test": "C_band_rebuild_equal"}
ACTUAL_OUTPUT: {"command": "python3 src/RimMandrake/Utils/selftest_sun_heat.py --require \"C_light_share\"", "last": "71/71 passed", "rc": 0, "result": "PASS", "test": "C_light_share"}
ACTUAL_OUTPUT: {"command": "python3 src/RimMandrake/Utils/selftest_sun_heat.py --require \"direct sun: the model takes no biome input (same E, same offset and shade in every biome)\"", "last": "71/71 passed", "rc": 0, "result": "PASS", "test": "C_no_biome_input"}
ACTUAL_OUTPUT: {"command": "python3 src/RimMandrake/Utils/selftest_sun_heat.py --require \"C_no_condition_lengthens\"", "last": "71/71 passed", "rc": 0, "result": "PASS", "test": "C_no_condition_lengthens"}
ACTUAL_OUTPUT: {"command": "python3 src/RimMandrake/Utils/selftest_sun_heat.py --require \"C_settings_defaults\"", "last": "71/71 passed", "rc": 0, "result": "PASS", "test": "C_settings_defaults"}
ACTUAL_OUTPUT: {"command": "python3 src/RimMandrake/Utils/selftest_sun_heat.py", "last": "71/71 passed", "rc": 0, "result": "PASS", "test": "T_SUN_HEAT"}
ACTUAL_OUTPUT: {"command": "python3 src/RimMandrake/Utils/selftest_direct_sun.py", "last": "ALL PASS", "rc": 0, "result": "PASS", "test": "T_DIRECT_SUN"}
ACTUAL_OUTPUT: {"command": "python3 src/RimMandrake/Utils/selftest_planet_fixed_sun.py", "last": "PASS selftest_planet_fixed_sun: 136/136", "rc": 0, "result": "PASS", "test": "T_PLANET_FIXED_SUN"}
ACTUAL_OUTPUT: {"command": "python3 src/RimMandrake/Utils/selftest_shade_lessons.py", "last": "RESULT PASS (0 fail)", "rc": 0, "result": "PASS", "test": "T_SHADE_LESSONS"}
ACTUAL_OUTPUT: {"command": "python3 src/RimMandrake/Utils/selftest_tree_crowns.py", "last": "ALL PASS", "rc": 0, "result": "PASS", "test": "T_TREE_CROWNS"}
HISTORICAL_CLEAR: {"at": 1797011320.7254813, "id": "clear-DirectSun-1797011320", "kind": "clear", "mod": "DirectSun", "recorded": 1797011321.712974, "what": "a stop was cleared by hand (was: a stop of card look(s) rm-card-look-directsun-1-4516a78b51a4 recorded up to now is answered)", "why": "Conductor: the look of 7:16 AM PST 2026-12-11 stopped because 21 of 37 bars could not look in the judge's room; the room fix (2ff6a4935f and the room worker's two commits before it) is live in the dispatcher's clone since the hand move of the verified pointer to db497e0e3159 at 9:47 AM PST; a fresh look runs the checks in the new room"}
HISTORICAL_CLEAR: {"at": 1797023106.7550836, "id": "clear-DirectSun-1797023106", "kind": "clear", "mod": "DirectSun", "recorded": 1797023107.4769778, "what": "a stop was cleared by hand (was: not stopped)", "why": "the two bars repaired at 8fb7f8ba51 by the Conductor decision (inv_settings, inv_shade_haze); certificate OK at 6676dd5ad4"}
HISTORICAL_CLEAR: {"at": 1797228765.783657, "id": "clear-DirectSun-1797228765", "kind": "clear", "mod": "DirectSun", "recorded": 1797228768.3439667, "what": "a stop was cleared by hand (was: not stopped)", "why": "Conductor, Troubleshooter: visit 2 stopped with no exit block because its last driver's continuation (6:57 to 7:01 PM PST) landed no work commit; since then a sitting recorded all 18 checks PASS beside planted FAIL, changed two scenes, and assertion 1c2712e529 left exactly those 2 owed (sc_creature_lee_moves, sc_readouts_name_cause). The tick should start one driver for the 2 checks, which writes the visit's exit block. The stop reason is spent: nothing waits on the dead continuation."}
CURRENT_CONTROL: DirectSun: may run: waiting (waiting: account switch: refused: ACCOUNT GATE (./acct can-use): the account steven is out (notice since 2026-12-15T16:44:00-08:00): the fleet is stopped and nothing starts until an account resets (./acct status shows it); it would have launched: road-back item RIMMANDRAKE_REBUILD_DIRECTSUN_WALK_SAVE_AND_VERIFY_LOOK_READY (of 1 open, caused by RIMMANDRAKE_ROUTE_DIRECTSUN_VISIT_TWO_FAILURES_BACK) gets one fixer run) | dispatch tick (2026-12-15 10:16 PM PST): account_hold (wait) for 111 min: waiting: account switch: refused: ACCOUNT GATE (./acct can-use): the account steven is out (notice since 2026-12-15T16:44:00-08:00): the fleet is stopped and nothing starts until an account resets (./acct status shows it); it would have launched: road-back item RIMMANDRAKE_REBUILD_DIRECTSUN_WALK_SAVE_AND_VERIFY_LOOK_READY (of 1 open, caused by RIMMANDRAKE_ROUTE_DIRECTSUN_VISIT_TWO_FAILURES_BACK) gets one fixer run | waits on: account hold | build provider: gemini | steward provider: gemini | blind provider: claude | in-game provider: claude | drivers now: ArchBig FREE; ArchSmall FREE | in-game visit 3 runs 19 of 19 checks: sc_sun_by_height, sc_lee_of_solids, sc_creature_lee_moves (the change since 1a7f384038 touches it (RM_LureAwning.xml, RM_MapComponent_ShadeGrid.cs, RM_MountainShadeMath.cs, RM_ShadeOverlay.cs)); sc_sun_stands_still, sc_cover_at_two_heights, sc_crown_disc_and_felling, sc_crops_in_shade, sc_whole_mountain_camp, sc_band_takes_heat_and_light (the change since 1a7f384038 touches it (RM_MapComponent_ShadeGrid.cs, RM_MountainShadeMath.cs, RM_ShadeGear.xml, RM_ShadeOverlay.cs)); sc_mountain_bulk_and_height, sc_mountain_band_drawn, sc_panels_in_shade, sc_animals_dash, sc_colonist_shade_path, sc_sand_glare, sc_air_heat_not_cooled, sc_settings_each_off (the change since 1a7f384038 touches it (RM_MapComponent_ShadeGrid.cs, RM_MountainShadeMath.cs, RM_ShadeOverlay.cs)); sc_readouts_name_cause, sc_drawn_shade (the change since 1a7f384038 touches it (RM_LureAwning.xml, RM_MapComponent_ShadeGrid.cs, RM_MountainShadeMath.cs, RM_ShadeGear.xml, RM_ShadeOverlay.cs)); 0 keep their PASS | Conductor assertions: 0 stand (not run again), 0 lapsed since, 18 decided by a run's own row
ACCEPTANCE PASS: historical independent blind judge ran all 12 offline room commands, each rc=0; 21 clauses sealed PASS; current DirectSun may run
```

## Scope still owed elsewhere

The walk-save rebuild and live verification remain on
RIMMANDRAKE_REBUILD_DIRECTSUN_WALK_SAVE_AND_VERIFY_LOOK_READY.
The historical room outcome proves this ticket only; the historical PASS does not certify the current live game.
No outside evidence file needed for this outcome was unreadable.

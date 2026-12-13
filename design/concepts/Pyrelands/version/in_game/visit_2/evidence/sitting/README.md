# Test Pilot sitting on sc_burn_line_walks (visit 2 of Pyrelands 0.3.0), 2026-12-12, ArchBig, tier pyrelands, build 2331ead2cfcc

Item RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO. Runs: `../run_burn_line_t1..t6.log`, `../run_burn_line_t3_plant.log`,
`../run_burn_rain_ends_t1..t2.log` (chains burn_line and burn_rain_ends, Conductor's call 2).

## What each run read

| run | watch (burn_line_walks_hourly) | cause, class |
|---|---|---|
| t1 | UNMEASURED: no numpy | python.exe on Archmagi had no numpy; installed. HARNESS (machine) |
| t2 | UNDECIDED "model is stale": head 200.8 at hour 1 against 8 to 41 | the reader took every fire on the map as the watched Burn; fire-hawks lit blazes at (179,59) and (203,123), 175 and 199 cells off (Ignition's fire-start marks: pyrelands_firehawk, lit 2,121 ticks after the light). The Burn alone at hour 3: 754 fires, head 37.4. HARNESS |
| t3 | UNMEASURED: monitor disarmed mid-advance | an explicit `jawa/vitals action=arm` lives 30 minutes and safe_advance does not renew it. HARNESS (the sitting's own arm) |
| t3_plant | FAIL: no fire at hours 2, 3 | planted PYRE_PLANT_FRONT_OUT=1: red as wanted |
| t4 | FAIL: no fire at hours 1 to 3 | the Burn was lit at (8,126) inside ground that burn_line_present had burned minutes before (0.855 of the 10-cell box); it died at its lit cell. SITE (chain order) |
| t5 | UNDECIDED: 8 of 9 readings in band; hour-3 fires 485 against 141 to 360 | the model's map is 0.22 scarred, the fixture fresh. Wind at the light 0.16 |
| t6 | UNDECIDED: head 41.0 at hour 3 against 74.9 to 130.6 (model on the game's fresh map) | open: wind at the light 5.86. See the question |

Rain (burn_rain_ends_a_burn): t1 SITE (the decider rolled black rain before the Burn's draw; out at 4.05 h, share added 0.138).
t2 valid: rain at 3.71 h (model 3.8), every fire out 1.14 h later (model 0.64), share added 0.077 (model 0.012 to 0.033): UNDECIDED.

## Repairs landed with this folder (validation.py, selftest_pyrelands_burn_watch.py 73 checks, 8 planted faults caught: mutations.txt)

- `burn_own`: the watch reads the fires joined to the lit cell by the ground burned since the light; other fire is counted
  as `others` and named from Ignition's fire-start marks.
- `_burn_line_present` ends at the first relit fire and puts the map out (it burned about 6,100 cells before the watch).
- `lit_ground` / `lit_site`: a Burn lit on ground burned before the light reads UNMEASURED (SITE) before an hour is spent.
- The one recalibration: `model_watch` and `model_rain_end` run the model on the game's own burned share at the light
  (`scars`), and the envelope leaves out a model Burn that dies (`living_runs`). No physics number changed.

## The open question for the Conductor (a second disagreement after the one recalibration: call 2's rule)

On a calm wind at the light the game and the fresh-map model agree (t5: 119/240/485 fires, head 7.9/14.5/24.2; model's five
unobstructed seeds 150/310/470, head 8.0/15.5/24.0). On a strong wind at the light they do not: the game's Burn walked 37.4
(t2, wind 5.62) and 41.0 cells (t6, wind 5.86) in three hours where the model says 75 to 131. The rain end disagrees too
(t2 rain: 0.077 of the ground against 0.012 to 0.033, 1.14 h to no fire against 0.64).
Two things the model does not hold, each measured here:
1. The wind moves inside the watch. `wind_series1.json`: over three game hours on this map Ignition's wind ran 1.28 to 2.11
   in strength and swung 34 -> 80 -> 47 degrees; the model freezes the wind read at the light. The reads at the light were
   0.16, 0.16, 0.096, 5.19, 5.62, 5.86, 6.91: two groups, on one fixture hour.
2. Fire-hawks. Neither pyre_burn_rain_sim.py nor pyre_burn_sim.py has a fire-hawk; in every run the hawks lit one to three
   blazes of their own inside three hours (t6 hour 3: 681 fires of the Burn, 701 of other fire). The player loses the whole
   burned share; the model that decides "never a flood" counts the Burn's alone.
Recommendation: feed the model the wind as a series read during the watch (a model input, as `scars` is), and give the flood
model a fire-hawk term or hold hawk spread off in the model's calibration runs only; then one more watch on each wind group.
The bar is unchanged in every option.

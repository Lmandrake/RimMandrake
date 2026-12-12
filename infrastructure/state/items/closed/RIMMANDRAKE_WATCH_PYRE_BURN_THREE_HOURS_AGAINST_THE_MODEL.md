# RIMMANDRAKE_WATCH_PYRE_BURN_THREE_HOURS_AGAINST_THE_MODEL

Caused by RIMMANDRAKE_ROUTE_PYRELANDS_VISIT_ONE_FAILURES_BACK_RUN_THREE (steward of Pyrelands 0.3.0 in-game visit 1,
2026-12-11). Line: `sc_burn_line_walks` (bar `burn_line_walks`). Lowest stage that can show it: the game (Stage 6, game
only). Needs: game-up.

The steward run did the offline half of the Conductor's call 2 on `sc_burn_line_walks` (ledger note on
RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO, 2026-12-11T14:52Z): `src/RimMandrake/Pyrelands/pyre_burn_rain_sim.py`
(Ignition 0.3.0's edge kernel and the Burn's rain) and section 4 of `selftest_pyrelands_burn_ecology.py` (T_BURN_ECOLOGY,
now a decider of `burn_line_walks`) decide the flood clause, "never out for long" and the carpet. What is left is the live
part of the call, which the steward may not drive (its brief bars the bridge).

## spec

1. Re-point `sc_burn_line_walks` in `design/concepts/Pyrelands/version/test_table.json` (and `test_table.md`,
   `exercises.json`, `pilot_throwaway/make_test_table.py`): do NOT run the check as written again (8 game hours, then 4
   game days, then 4 days with the wind off). Its live part becomes two readings, written as chains in
   `src/RimMandrake/Pyrelands/validation.py` and tested offline against a fake bridge first:
   a. The short fire watch, which calibrates and decides nothing by its length: the first 3 game hours of one Burn lit by
      the mod's own arrival path (PyrelandsFireFront), one capture an hour, reading the head's distance downwind of the
      lit cell, the front's width across the wind and the fire count. State both readings first
      (`src/RimMandrake/Utils/two_readings.py`): WORKS = each within 0.80 to 1.25 of the model's value for that hour
      (`BurnRain(...).run(3)`'s `reads`: `head`, `width`, `fires`, on the game's wind strength and bearing read at the
      light); outside the band it reads UNDECIDED "the model is stale", never a FAIL of the mod. Then put the fire out; no
      hours 4 to 8.
   b. Once for the mod version, the Burn's rain ends one Burn: hours to the rain, hours to no fire, share added; stop
      when the fire count reads zero. Compare with the model's `summary()` (`rain_hour`, `out_after_rain`, `added`).
2. Run both on a free game (small list, tier pyrelands); record rows with `maturation.py live-row`.
3. If (a) or (b) disagrees with the model after one recalibration of `pyre_burn_rain_sim.py`, bring the readings back to
   the Conductor (his call).
4. The walk: his look at the burn front station decides whether it reads as a natural grass fire; the walk brief
   carries the model's numbers for that Burn.

Offline simulation: yes, already built (T_BURN_ECOLOGY section 4); this item is its live calibration.

## verify

`python3 src/RimMandrake/Pyrelands/selftest_pyrelands_burn_ecology.py` stays green; the new chains' offline tests pass
against a fake bridge; the live rows are recorded on a free game.

## criteria

- `sc_burn_line_walks` no longer runs the eight-day check (no four game days, no wind-off arm).
- The 3-hour watch reads the head's distance, the front's width and the fire count hourly, each against the model's value,
  with both readings stated first; outside 0.80 to 1.25 reads UNDECIDED, never a FAIL of the mod.
- One rain-ends-a-Burn reading records hours to the rain, hours to no fire and the share added.

## Acceptance test

The live watch row of `sc_burn_line_walks` reads WORKS on its two readings (head, width and fire count each within 0.80 to
1.25 of the model's hour), and the one rain-ends-a-Burn row records hours to the rain, hours to no fire and the share
added. Command (the chain names are the fixer's): `python.exe src/RimMandrake/Utils/northstar_driver/cli.py run --mod
Pyrelands --plan src/RimMandrake/Pyrelands/northstar_plan.py --no-record --chains burn_line`. Red now: the chain still runs
the eight-day check the Conductor forbade (`grep -n "R6_SHARE_DAYS" src/RimMandrake/Pyrelands/validation.py`).

## refs

file: src/RimMandrake/Pyrelands/pyre_burn_rain_sim.py
file: src/RimMandrake/Pyrelands/selftest_pyrelands_burn_ecology.py
file: src/RimMandrake/Pyrelands/validation.py
file: design/concepts/Pyrelands/version/test_table.json
file: design/concepts/Pyrelands/version/in_game/visit_1/SUMMARY.md

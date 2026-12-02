# Ignition simulator boundary

The simulator takes a synthetic 250 × 250 map, a dryness in [0, 1], a wind strength and bearing, and a seed. The
clock advances in ten-game-tick steps. Wind strengths are experimental scalar values. Fire and smoke run in Python
without RimWorld. Pillow is needed only to render the data.

| Files | Promise and test |
| --- | --- |
| sim/model.py | One clock and a continuous wind vector, `test_shared_map_clock_and_continuous_wind` |
| sim/model.py | Nonfuel stops ignition and spent cells turn to burned ground, `test_barriers_and_fuel_exhaustion` |
| sim/model.py | Spark sight lines include corner cells, `test_barrier_line_checks_corner_cells` |
| sim/vanilla.py | The reference rings and size gate are present, `test_vanilla_ring_and_size_gate` |
| sim/gas.py | Wind drifts smoke while stone blocks it, `test_smoke_moves_downwind_and_respects_a_stone_wall` |
| sim/scenarios.py, sim/render.py, sim/draw.py | Six shared frames per scenario, `test_six_shared_frames` |

The model approximates vanilla growth with phased batches and schedules attempts on the shared clock. Fuel exhaustion,
wind, spotting and smoke concentrations are experimental. It has one room per fixture, no pawn jobs, no health
calibration, and no timing claims about the game. The strips need a visual check after rendering.

| Files | Promise and test |
| --- | --- |
| sim/kernel.py | An oblique wind and a turn move the active edge, `test_kernel_follows_an_oblique_wind_and_turn` |
| sim/kernel.py | A bare strip stops direct spread, `test_kernel_direct_edge_stops_at_break` |
| sim/field.py | The local field transports smoke through an open door, `test_field_finds_door_but_not_sealed_wall` |
| sim/rooms.py, sim/plumes.py, sim/field.py | Roof-to-floor fill with a one-hearth open-door window, `test_campfire_vent_capacity_and_layering` |
| sim/plumes.py | New emissions turn and earlier emissions retain a spatial trail, `test_plumes_leave_old_smoke_in_place_when_wind_turns` |
| sim/rooms.py | A burned door opens the vent path, `test_a_burned_door_vents_like_an_open_door` |
| sim/plumes.py | A steady hard wind still shows a connected plume near its source, `test_very_hard_wind_does_not_turn_a_steady_plume_into_dots` |
| sim/experiments.py | Water crews have independent finite reservoirs, `test_crew_budget_is_local_and_refills` |
| sim/experiments.py | The range tests distinguish extinction, outrunning and line pressure, `test_regimes_and_pressure_distinguish_calm_from_fast_dry` |
| sim/model.py, sim/kernel.py | Live links heat newly exposed fuel after a wet strip drains, `test_a_live_edge_heats_fuel_when_a_wet_line_drains` |
| sim/experiments.py | Back-burning can save ground after temporary water drains, `test_backburn_can_hold_after_the_wet_strip_drains` |
| sim/vanilla.py, sim/kernel.py | Both fire rules allow a long-ember attempt on the same elapsed clock, `test_both_engines_offer_the_same_long_ember_ticks` |
| sim/gas.py | A burning wall without a room sends smoke into passable air, `test_wall_smoke_has_an_exit_without_a_room` |
| sim/rooms.py | A breach on the east wall vents east, `test_an_east_wall_breach_vents_outside` |
| sim/plumes.py | Puff merging bounds state and conserves mass and centroid, `test_puff_budget_keeps_mass_and_centroid` |
| sim/plumes.py | A room's intake immediately reduces indexed plume density, `test_puff_index_reflects_an_immediate_door_withdrawal` |

`sim/metrics.py` counts the specified workloads and `sim/picks.py` creates the three decision sheets. The numeric
results and fixed framing are checked against the reproduced output and inspected on the rendered images.

## Conditional long embers

`sim/ember_extreme.py` takes the proof's steady east wind and uniform grass dryness. It uses the same defence lane
and control and breach checks in `sim/experiments.py`. A trajectory callback in `sim/model.py` and `sim/vanilla.py`
can record where the coal went and whether it lit fuel. Legacy trials can leave the rule and callback off.

- A fire in qualifying wind and fuel gives its sign before launch. The sign drops in a lull.
  `test_warning_tracks_fire_and_wind_before_the_first_launch`.
- Fresh fuel heats before it can throw a long ember.
  `test_fresh_fuel_must_warm_even_while_an_old_front_can_launch`.
- Crossing a line, lighting a spot and losing protected ground are distinct readings.
  `test_crossing_is_distinct_from_ignition_and_from_direct_breach`.
- The combined rule allows a reference walk before the first crossing and loss in the witness bin.
  One step below, the back-burn holds and there is no long ember.
  `test_extreme_crosses_after_a_walker_can_clear_and_neighbour_does_not`.
- Short embers can light fuel without jumping the whole strip.
  `test_short_embers_can_light_fuel_but_do_not_jump_the_strip`.
- Recording a trial leaves the legacy breach checkpoint alone.
  `test_passive_recording_preserves_the_proof_reading`.
- A prebuilt wide break holds outside the extreme and against short embers. In the witness extreme the first
  spot over the break breaches it. `test_prebuilt_wide_break_holds_until_long_spotting_crosses`.

`sim/ember_picks.py` shows the grid and two matched runs with the break already in place. It uses Pillow and the
existing plume renderer. Crossing and ignition have no flight time in this model. The walking comparison is
geometric, and neither smoke nor pawn behaviour changes the scored results. The images need a visual check.

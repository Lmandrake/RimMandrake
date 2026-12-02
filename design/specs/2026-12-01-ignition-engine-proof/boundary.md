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

# Ignition 0.2.0: the dense live plan

Written before any live run of this plan (owner, 2026-12-03: *"I want dense overlapping minimal live test scenarios as a
prerequisite before any live testing."*). Updated for Ignition 0.2.0 (27 locked bars, folding blast smoke/soot into
`dn_steady_works`, incoming fire into `dn_turn_north`, and foam path, fire sense and fire-start mark into one dense
`dn_fire_rules` scenario, plus map-wide `dn_ash_storm` and joint-list `dn_each_effect_once`).

version: 0.2.0

## Scenarios

The machine-read summary of the plan (`src/RimMandrake/rimflow/live_plan.py`). Each member scene's rows, with the reading that means PASS and the reading that means FAIL of each row, are written below under its scenario.

| scenario | runs | bars | PASS reads | FAIL reads |
|---|---|---|---|---|
| dn_calm_air | sc_cover, sc_breathing, sc_shelter, sc_shimmer | cover, breathing, shelter, shimmer | every row of each member scene reads PASS on its readings (the rows listed under dn_calm_air below) | any row of a member scene reads FAIL, or a staged row is INVALID |
| dn_steady_works | sc_hot_wall, sc_fan, sc_fire_orders, sc_blast | hot_wall, fan, fire_orders, blast, blast_show_smoke, blast_show_soot_on_things, blast_show_soot_on_pawns | every row of each member scene reads PASS on its readings (the rows listed under dn_steady_works below) | any row of a member scene reads FAIL, or a staged row is INVALID |
| dn_steady_front | sc_black | black | every row of each member scene reads PASS on its readings (the rows listed under dn_steady_front below) | any row of a member scene reads FAIL, or a staged row is INVALID |
| dn_fire_weather | sc_fire_weather | fire_weather | every row of each member scene reads PASS on its readings (the rows listed under dn_fire_weather below) | any row of a member scene reads FAIL, or a staged row is INVALID |
| dn_turn_north | sc_plumes, sc_ash, sc_whole_fire, sc_incoming_fire_upwind | plumes, ash, whole_fire, incoming_fire_from_upwind | every row of each member scene reads PASS on its readings (the rows listed under dn_turn_north below) | any row of a member scene reads FAIL, or a staged row is INVALID |
| dn_turning_wind | sc_turning_wind | turning_wind | every row of each member scene reads PASS on its readings (the rows listed under dn_turning_wind below) | any row of a member scene reads FAIL, or a staged row is INVALID |
| dn_fire_edge | sc_fire_edge | fire_edge | every row of each member scene reads PASS on its readings (the rows listed under dn_fire_edge below) | any row of a member scene reads FAIL, or a staged row is INVALID |
| dn_embers | sc_embers | embers | every row of each member scene reads PASS on its readings (the rows listed under dn_embers below) | any row of a member scene reads FAIL, or a staged row is INVALID |
| dn_red_sun | sc_red_sun | red_sun | every row of each member scene reads PASS on its readings (the rows listed under dn_red_sun below) | any row of a member scene reads FAIL, or a staged row is INVALID |
| dn_fire_rules | sc_foam_path_through_fire, sc_fire_sense, sc_fire_start_mark | foam_path_through_fire, fire_sense, fire_start_mark | every row of each member scene reads PASS on its readings (the rows listed under dn_fire_rules below) | any row of a member scene reads FAIL, or a staged row is INVALID |
| dn_ash_storm | sc_ash_storm | ash_storm | every row of each member scene reads PASS on its readings (the rows listed under dn_ash_storm below) | any row of a member scene reads FAIL, or a staged row is INVALID |
| dn_each_effect_once | sc_each_effect_once | each_effect_once | every row of each member scene reads PASS on its readings (the rows listed under dn_each_effect_once below) | any row of a member scene reads FAIL, or a staged row is INVALID |
| sc_settings | sc_settings | settings | every row of each member scene reads PASS on its readings (the rows listed under sc_settings below) | any row of a member scene reads FAIL, or a staged row is INVALID |

## Matrix

| bar | decided by |
|---|---|
| turning_wind | dn_turning_wind |
| fire_edge | dn_fire_edge |
| embers | dn_embers |
| fire_weather | dn_fire_weather |
| fire_orders | dn_steady_works |
| hot_wall | dn_steady_works |
| plumes | dn_turn_north |
| shelter | dn_calm_air |
| breathing | dn_calm_air |
| cover | dn_calm_air |
| fan | dn_steady_works |
| blast | dn_steady_works |
| blast_show_smoke | dn_steady_works |
| blast_show_soot_on_things | dn_steady_works |
| blast_show_soot_on_pawns | dn_steady_works |
| ash | dn_turn_north |
| ash_storm | dn_ash_storm |
| each_effect_once | dn_each_effect_once |
| foam_path_through_fire | dn_fire_rules |
| fire_sense | dn_fire_rules |
| incoming_fire_from_upwind | dn_turn_north |
| fire_start_mark | dn_fire_rules |
| black | dn_steady_front |
| red_sun | dn_red_sun |
| shimmer | dn_calm_air |
| settings | sc_settings |
| whole_fire | dn_turn_north |
| ember_look | offline: T_EMBER_LOOK_OFFLINE, offline: T_EMBER_MOVES_SMOOTHLY |

## The count: 10 scenarios for 18 locked bars

The earlier plan ran 19 scenes for 22 tests: about one staged map and one load for each bar. This plan runs **10
scenarios**. A scenario is one session on one stage map in one load. `scenes/dense.py` stages several member scenes side by side on that map and plays them on
one clock. Each member keeps its own staging, readings and rows, and reads and acts at the same local ticks as it would
alone (`selftest_ignition_scenes.py` DenseTests P1 to P4, each seen red on a planted fault). So one load decides up to
four bars at the same time.

Why 10 and not fewer:

- **One scripted weather history per map.** The mod's wind is dynamic: the weather wind's strength and bearing wander, with gusts and lulls, and local sources (fire inflow, fans) are read per cell (`WindAt`). The limit is the staging: a scene scripts the weather input (`RM_IgnitionFixture_WindScript_*`), and that input is one value for the whole map at one moment. A scene holds still the weather history that its bar
  needs. True calm (cover, breathing, shelter, shimmer), a steady wind (hot wall, fan, orders, blast, fire weather,
  black), a wind that turns north (plumes, ash, whole fire), and the three histories that each belong to one bar
  (turning wind: ordinary, gust, calm, settled turn and hold; fire edge: calm, then wind, then the turn; embers: calm, then
  a ramp to a held gale) cannot share a map. That gives 6 scenarios.
- **Red sun reads the whole sky.** The redness is one map-wide read of the thickest pall. Any other member's smoke on the
  map changes that reading. +1.
- **Settings switch everything off.** The settings bar runs its whole session with every Ignition switch off, which would
  switch off every other member's effect. +1.
- **Broad fires apart from small stations.** In the steady wind, the broad fires (fire weather, black) throw ember arcs and
  pull inflow 10 cells past their edge (`RM_FireWeatherRule.ReachBeyondEdge`). Those would reach the readers and fuel of
  the hot wall, fan, orders and blast stations. One split. +1.
- **Fire weather reads the strongest column on the map.** Its bar reads the map's single strongest fire column
  (`columnX`, `columnZ`), so any larger fire on the same map is read instead. Live pass 1 met this: the black lane in the
  same scenario was the stronger column. +1.

A smaller set would need a new wind history that replaces a decided scene's timeline. That is a rewrite of checks that
already passed live (turning wind 33/33, fire edge 30/30, settings, shelter and blast SUCCESS), for one load saved each.

## What every scenario holds still (Minimum Force)

- The weather is a scripted wind fixture (`RM_IgnitionFixture_WindScript_*`). Every member of a scenario stages the same
  script at the same tick, so the members share one forcing. Fires burn only the fuel staged in a station: the stage map
  is bare granite with fertility 0, so a fire cannot cross the margin between stations.
- Members stage in the listed order. The station allocator places them first-fit from the map's low corner. Under a +x
  wind, the first-listed member is the most upwind, so the hot wall's upwind far side and the black arms stand clear of
  other members' smoke. Margins are 8 cells (calm) or 12 cells (fire) on every side.
- The dense stage save `RM_Stage_<Game>_dense` (200 x 200, `stage_map.py make <game> --kind settlement --size 200 --save
  RM_Stage_<Game>_dense`) is made in morning daylight. Shimmer and red sun read Direct Sun, so a night start is INVALID.

## Staging faults of the batch logs (b3 to b10), designed out

- Hot wall: the far air was read after the bar's own touch log lit. The far air is now polled before either touch log
  lights (`956ce473`). A reader that stood beside the lit log was moved (b8).
- Breathing: vanilla auto-roof closed the player-built lane walls, so a lane became one sealed store. The lanes are now
  natural granite (`236a5708`). The retreat arm is held on arrival. The mask is the vacsuit helmet, which this list can
  wear (`7939e400`).
- Cover: the banks drifted because no wind script was staged. The calm script is now staged (`956ce473`).
- Fire orders: the rag was read before it landed. The read now polls (b8). The water carriers are held.
- Shelter: the keepers left their doors. They are now held on the doors (`756f9ce0`).
- Ash: the fall spread under the burial depth before the payloads were read. The staged fall was raised (`956ce473`).
- Fan: the unpowered block stood in conduit range. It now stands off it. The weather wind no longer flushes a
  dead-end corridor, because a mod law was added: walls cast a lee (`b0ce5834`).
- Black: the station needs a map 142 cells long. The dense save is 200 x 200.
- Pass 1 (2026-12-03): a judged run that opened with corpse links read COULD NOT LOOK; `dense.finish` plays one settle
  run first. Ash keeps Moving Dunes' sand eligibility (plan.md §Scope), so sc_ash stages its stacks out of the home
  area (`RM_IgnitionFixture_OutsideHome`; the fresh read of 0187fe65, 2026-12-04).
- Rows that no bar needs are not reported (`DROPPED` in each scene; each has a `record:` line on `polish.md`).

## Planted faults

Every row's predicate is seen FAIL offline on named wrong games (`PLANTS` in each scene; `selftest_ignition_scenes.py`).
Each scene also has the absent-runtime fault (every row that needs a promised name FAILs). So this plan has **no
live planted run**. The settings scene's own live plants (`all_off_but_<switch>`) are a second check of the same rows.
They run only if a settings row reads differently live than offline, and then all of them in one load.

## How a pass is run and recorded

- One deploy of the small list (`version/small_list.json`), with Ignition and Baroque Biomes (Moving Dunes) at
  `e0cb9cb7` or later. The pass takes one free game (ArchSmall first, then ArchBig).
- A pass is one run of each of the 10 scenarios, in the order of the matrix. No code or scenario changes inside a pass.
- Each member scene's verdict is recorded as its own test row with `maturation.py live-row` (test id = the scene id). The
  row carries the evidence path of the scenario's run folder (`readings.json` holds every member's readings and rows).
- The first scenario run of the pass also keeps the early-look save and grid key (`plan.md` line 12; `early_look.py`).
- Each scenario prints `TICK RATE`: the game ticks played per wall second, reads excluded. This is the live reading of the perf rows of
  `build_state.md`. It decides no bar.
- After the pass, every non-pass row is classed MOD, HARNESS or SITE. All repairs are made offline as one batch. The next pass runs only
  the scenarios whose inputs the repairs changed.

## The matrix: locked bars against scenarios

Columns: **1** dn_calm_air; **2** dn_steady_works; **3** dn_steady_front; **4** dn_fire_weather; **5** dn_turn_north; **6** dn_turning_wind; **7** dn_fire_edge; **8** dn_embers; **9** dn_red_sun; **10** sc_settings. `D` the scenario decides the bar (its member scene's rows); `+` it also reads the bar (an interaction scene).

| bar | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| turning_wind |  |  |  |  |  | D |  |  |  |  |
| fire_edge |  |  |  |  |  |  | D |  |  |  |
| embers |  |  |  |  |  |  |  | D |  |  |
| fire_weather |  |  |  | D |  |  |  |  |  |  |
| fire_orders |  | D |  |  |  |  |  |  |  |  |
| hot_wall |  | D |  |  |  |  |  |  |  |  |
| plumes |  |  | + |  | D |  |  |  |  |  |
| shelter | D |  | + |  |  |  |  |  |  |  |
| breathing | D |  | + |  |  |  |  |  |  |  |
| cover | D |  |  |  |  |  |  |  |  |  |
| fan |  | D |  |  |  |  |  |  |  |  |
| blast |  | D |  |  |  |  |  |  |  |  |
| ash |  |  |  |  | D |  |  |  |  |  |
| black |  |  | D |  |  |  |  |  |  |  |
| red_sun |  |  |  |  |  |  |  |  | D |  |
| shimmer | D |  |  |  |  |  |  |  |  |  |
| settings |  |  |  |  |  |  |  |  |  | D |
| whole_fire |  |  |  |  | D |  |  |  |  |  |

## 1. dn_calm_air

Command: `python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_calm_air` (its bay of the quiet range, staged by `src/RimMandrake/Ignition/scenes/range_scenes.py`)

What it stages: true calm (every member stages RM_IgnitionFixture_WindScript_Calm; sc_shimmer stages no script and takes the calm). Smoke banks on a shot line, breathing lanes with smoke and gas, sealed and vented rooms beside an outdoor plume, and the shimmer court, side by side on one map.

Map: the dense stage save `RM_Stage_<Game>_dense` (200 x 200). Members stage in this order, first-fit from the low corner (the first is the most upwind under a +x wind), margin 8:

- `sc_cover` (bar `cover`): station 40 x 71 at map cell (1, 1); weather WindScript_Calm
- `sc_breathing` (bar `breathing`): station 31 x 37 at map cell (57, 1); weather WindScript_Calm
- `sc_shelter` (bar `shelter`): station 40 x 26 at map cell (104, 1); weather WindScript_Calm
- `sc_shimmer` (bar `shimmer`): station 34 x 24 at map cell (160, 1); weather none staged

Timeline: one clock for all members; each member plays, reads and acts at the same local ticks as alone (dense.py P1). The longest member plays 113040 ticks offline (a polling member ends sooner live).

### sc_cover: bar `cover`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_none_before`: no turret had found a target before the crossing order
- `staged_start_on_line`: every crosser stood on its start cell on its line at the crossing order
- `staged_on_crossing`: every smoke-covered crosser stood on its crossing cell at +1200
- `staged_power`: every turret was unpowered before the crossing order and powered after it
- `staged_turrets_search`: every turret searched gas-blockably after the crossing order
- `staged_reports`: every turret's shot report was made after the crossing order
- `staged_smoke_on_line`: head-height smoke stands on the line in the ignition, overlap and shift lanes
- `staged_native_on_line`: native BlindSmoke stands on the line in the native and overlap lanes
- `staged_native_only`: the native lane's line holds no Ignition smoke and the ignition lane's no native gas
- `staged_offline`: the offline bank stands off the line and leaves the line clear
- `staged_overhead`: the overhead bank is over the line in the overhead layer and absent at head height
- `staged_clear`: the clear lane's line holds no smoke and no native gas
- `staged_shift_moved`: after +1500 the shift bank left the line and stands 3 cells south
- `clear_baseline`: the clear lane's report: smoke factor 1, source clear
- `ignition_worsens`: an eligible shot through Ignition smoke: factor < 1, source Ignition, hit chance under clear
- `native_response`: a shot through native BlindSmoke: factor < 1, source BlindSmoke
- `one_response`: Ignition smoke gives the same one smoke factor as native BlindSmoke
- `overlap_no_second`: overlapping native and Ignition smoke: source both, the one factor (never multiplied)
- `offline_clear`: the offline bank leaves the clear report and targeting: factor 1, source clear, crosser found
- `overhead_clear`: the overhead bank leaves the clear report and targeting: factor 1, source clear, crosser found
- `turret_blocked_native`: the native turret searched after the crossing and never found the crosser
- `turret_blocked_ignition`: the ignition turret searched after the crossing and never found the crosser
- `turret_blocked_overlap`: the overlap turret searched after the crossing and never found the crosser
- `clear_acquires`: the clear turret found this lane's crosser after the crossing
- `shift_returns`: the shift turret found nothing while the bank stood and found the crosser after it moved
- `report_matches_targeting`: in every lane a clear report goes with a found target and a smoked report with none

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `ignition_ignored`, `map_wide_penalty`, `no_reacquire`, `overlap_multiplies`, `report_without_targeting`, `two_responses`.

### sc_breathing: bar `breathing`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_gear`: the mask stops lung dose, the goggles stop eye irritant and no lung dose, u wears nothing
- `staged_baseline`: u, m, g and cu start with clean lungs and eyes
- `staged_lungless`: the militor reads lungless
- `staged_refuges`: the refuges of the smoke, gas and weather lanes are breathable (harm under the avoid level)
- `staged_blind`: native BlindSmoke stands at bu and at ou
- `staged_field`: the smoke field stands at u and at ou
- `staged_clear`: the clear lane reads no smoke and no hazard at cu
- `staged_retreat_ordered`: r was warned and the retreat order was issued
- `staged_refuge_held`: lane 0's refuge is still breathable when r's recovery and w's avoidance are read
- `smoke_distress`: harmful smoke: u has a lung dose, eye irritant and a symptom stage
- `gas_distress`: harmful gas: gu has a lung dose and a symptom stage
- `weather_distress`: weather smoke: wu has a lung dose
- `smoke_warns`: smoke warns: r and u each have a warning letter
- `gas_warns`: harmful gas warns too (not a smoke-only warning)
- `warn_before_collapse_smoke`: the smoke lethality arm was warned before it collapsed
- `warn_before_collapse_gas`: the gas lethality arm was warned before it collapsed
- `smoke_lethal`: sustained smoke reaches a death the map records as smoke
- `gas_lethal`: sustained harmful gas reaches a death the map records as gas
- `retreat_dose_falls`: in the refuge r's dose falls
- `retreat_eases`: in the refuge r's symptom stage eases
- `retreat_recovers`: r recovers (episode closed) and has not collapsed
- `new_episode_warns`: after true recovery, r's re-entry warns again (a later warning)
- `mask_window`: the mask lowers the lung dose against matched exposure
- `goggles_eyes`: the goggles lower the eye irritant against matched exposure
- `goggles_not_mask`: the goggles do not match the mask's breath benefit
- `lungless_no_dose`: the lungless militor takes no dose (at the comparison and at the end)
- `blind_no_lung`: native BlindSmoke alone adds no lung dose
- `overlap_no_double`: BlindSmoke over the smoke field does not double-charge: ou's dose is positive and under 1.5 x u's (halfway to double)
- `worker_avoids`: the uncommanded worker's own AI left the plume and it never collapsed
- `clear_worker_keeps`: the clear-air worker had no smoke-induced job change
- `clean_air_clean`: clean air: cu has no dose, no eye irritant, stage 0 and no warning

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `blind_harms`, `clear_worker_forced`, `goggles_seal_lungs`, `late_warning`, `lungless_dosed`, `no_recovery`, `overlap_doubles`, `smoke_only_warning`.

### sc_shelter: bar `shelter`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_roofs`: every room's roof was laid
- `staged_fuel`: the three campfires have fuel
- `staged_tar`: the dirtier hearths burn tar (smoke material Tar at the hearth)
- `staged_doors_open`: every held door is an open port at +1200 and +3000
- `staged_doors_shut`: the shut doors are shut ports at +1200 and +3000
- `staged_vents_are_ports`: the chimney and the smoke hole are room ports
- `staged_outside`: the outside banks stand before E, I and J, and C's outside is cleaner than each of them
- `staged_dirtier`: the tar room with its door alone is smokier than the campfire room with its door (dirtier)
- `clean_room_clear`: the clean shut room J stays clear at head height and reads no breathing hazard at its door
- `source_fills_roof_first`: the closed source room D holds more smoke under its roof than at head height at +150
- `roof_lets_fill`: D's head-height smoke rises from +150 to +3000 (the roof never blocks an internal source)
- `door_clears_ordinary`: the open clean door clears the campfire room C to under half of the shut room D
- `shut_trapped`: with its only port shut, D holds more head-height smoke than the open room C
- `dense_door_no_clear`: the same hearth and door onto a dense bank (E) hold more smoke than onto clean air (C)
- `chimney_vents`: the working chimney clears the tar room G to under half of the door-only tar room F
- `hole_vents`: the working smoke hole clears the tar room H to under half of the door-only tar room F
- `admit_front`: the open door admits the outside plume into I: smoke at the door cell, at least as much as far in
- `admit_breath`: I's breathing-height read at the door cell is positive
- `admit_rises`: I's head-height smoke in the middle rises from +150 to +3000

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `chimney_decorative`, `door_admits_nothing`, `door_ignores_outside`, `fills_floor_first`, `hole_decorative`, `roof_blocks_source`, `shut_room_leaks`.

### sc_shimmer: bar `shimmer`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_sun`: Direct Sun reads on both sunlit patches and none under the canopy
- `staged_patch_heat`: source heat reads on both hot patches and none on the cool patch
- `staged_sources_hot`: the walled fire, the active stove and smelter and the foreign source read hot
- `staged_idle_cold`: the idle stove and smelter read no heat
- `staged_power`: the active appliances are powered and the idle ones are not
- `staged_campfire`: the walled campfire has fuel
- `staged_smoke`: the smoke hazard stands at both samples
- `staged_pulse_cold`: the foreign source is cold at the late sample
- `staged_watcher`: the colonist stands at his cell (within one cell)
- `sunny_hot_ripples`: shimmer shows over the hot sunlit patch
- `shaded_hot_sharp`: no shimmer over the hot shaded patch
- `cool_sunny_sharp`: no shimmer over the cool sunlit patch
- `fire_wavers`: shimmer shows over the hot fire
- `stove_wavers`: shimmer shows over the hot stove
- `smelter_wavers`: shimmer shows over the hot smelter
- `foreign_wavers`: shimmer shows over the hot foreign
- `idle_stove_sharp`: no shimmer over the idle stove
- `idle_smelter_sharp`: no shimmer over the idle smelter
- `narrow_sunny`: no shimmer three cells past the sunny source's edge (narrow, local)
- `narrow_fire`: no shimmer three cells past the fire source's edge (narrow, local)
- `narrow_stove`: no shimmer three cells past the stove source's edge (narrow, local)
- `narrow_smelter`: no shimmer three cells past the smelter source's edge (narrow, local)
- `narrow_foreign`: no shimmer three cells past the foreign source's edge (narrow, local)
- `pulse_fades`: the foreign source's shimmer falls below one tenth once it is cold
- `smoke_not_shimmer`: no shimmer over the smoke hazard at either sample
- `pawn_sharp`: no shimmer over the colonist's cell

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `broad_blur`, `cold_loops`, `no_fade`, `shade_ignored`, `smoke_shimmers`, `stove_only`, `sun_only`.

## 2. dn_steady_works

Command: `python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_steady_works` (its bay of the quiet range, staged by `src/RimMandrake/Ignition/scenes/range_scenes.py`)

What it stages: one steady ordinary wind toward +x (RM_IgnitionFixture_WindScript_Steady). The hot wall first (its far face is upwind, and the first station is the most upwind one), then the fan corridors, the fire orders and the blast, downwind of it in that order.

Map: the dense stage save `RM_Stage_<Game>_dense` (200 x 200). Members stage in this order, first-fit from the low corner (the first is the most upwind under a +x wind), margin 12:

- `sc_hot_wall` (bar `hot_wall`): station 30 x 27 at map cell (1, 1); weather WindScript_Steady
- `sc_fan` (bar `fan`): station 24 x 55 at map cell (55, 1); weather WindScript_Steady
- `sc_fire_orders` (bar `fire_orders`): station 40 x 80 at map cell (103, 1); weather WindScript_Steady
- `sc_blast` (bar `blast`): station 36 x 26 at map cell (1, 80); weather WindScript_Steady

Timeline: one clock for all members; each member plays, reads and acts at the same local ticks as alone (dense.py P1). The longest member plays 30120 ticks offline (a polling member ends sooner live).

### sc_hot_wall: bar `hot_wall`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_fire_stone`: the near fire against the stone run burns at the hot sample
- `staged_out_stone`: the near fire against the stone run is out at the cool sample
- `staged_fire_metal`: the near fire against the metal run burns at the hot sample
- `staged_out_metal`: the near fire against the metal run is out at the cool sample
- `staged_campfire`: the mild control's campfire has fuel
- `staged_near_at_wall`: the near pawn still stands at the stone run's face (within one cell)
- `far_heat_stone`: the stone run's far face is warmer at the hot sample than before lighting
- `heat_builds_stone`: heat crosses the stone run over time (early far face cooler than hot)
- `heat_bounded_stone`: the stone run's far-face heat stays inside 0..100
- `cue_local_stone`: the stone run shows the hot-face cue at its heated middle, weaker at its end
- `cools_stone`: the stone run's far-face heat and cue recede below one tenth once the fire is out
- `wall_intact_stone`: the stone run's middle cell keeps its hit points
- `far_heat_metal`: the metal run's far face is warmer at the hot sample than before lighting
- `heat_builds_metal`: heat crosses the metal run over time (early far face cooler than hot)
- `heat_bounded_metal`: the metal run's far-face heat stays inside 0..100
- `cue_local_metal`: the metal run shows the hot-face cue at its heated middle, weaker at its end
- `cools_metal`: the metal run's far-face heat and cue recede below one tenth once the fire is out
- `wall_intact_metal`: the metal run's middle cell keeps its hit points
- `near_pawn_distress`: the near pawn receives radiant wall heat and wall-caused stress at the hot sample
- `foil_safe`: the distant foil receives no radiant heat and no stress at any sample
- `touch_fuel_lit`: sustained heat lit fuel touching a far face (stone or metal)
- `distant_unlit`: the distant fuel is neither lit through the wall nor burned
- `mild_no_danger`: the mild near-side heat warms its far face less than the stone fire does and lights nothing
- `no_stress_after`: after cooling the near pawn carries no wall-caused stress

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `distant_lit`, `foil_heated`, `instant_heat`, `mild_ignites`, `no_cooling`, `stone_only`, `unbounded`, `wall_damaged`.

### sc_fan: bar `fan`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_released`: every gas puff ended its finite release by +60 (the source adds nothing after)
- `staged_matched_blind_on_open`: blind_on_open and blind_off_open start with matched mass (within a quarter)
- `staged_matched_blind_on_sealed`: blind_on_sealed and blind_off_sealed start with matched mass (within a quarter)
- `staged_matched_tox_on_open`: tox_on_open and tox_off_open start with matched mass (within a quarter)
- `staged_matched_tox_on_sealed`: tox_on_sealed and tox_off_sealed start with matched mass (within a quarter)
- `staged_powered`: every powered fan pushes at +600
- `identity_blind`: BlindSmoke stands outside the powered open outlet and no other kind is there
- `through_exhaust_blind`: the powered open corridor puts more BlindSmoke outside than the unpowered one
- `toward_exhaust_blind`: powered airflow carries more BlindSmoke to the far cell than the unpowered corridor
- `exhaust_accounts_blind`: the powered open corridor holds less BlindSmoke than its sealed twin while BlindSmoke stands outside (the loss went out the exhaust)
- `sealed_no_transfer_blind`: the sealed powered corridor has no BlindSmoke outside at +600 or +1800
- `sealed_no_sink_blind`: the sealed powered corridor keeps at least nine tenths of the sealed unpowered corridor's BlindSmoke mass at +1800 (no extra sink)
- `sealed_redistributes_blind`: the trapped BlindSmoke still reaches the sealed corridor's far cell
- `native_decay_blind`: both sealed BlindSmoke corridors hold less at +1800 than at +60 (native decay goes on)
- `identity_tox`: ToxGas stands outside the powered open outlet and no other kind is there
- `through_exhaust_tox`: the powered open corridor puts more ToxGas outside than the unpowered one
- `toward_exhaust_tox`: powered airflow carries more ToxGas to the far cell than the unpowered corridor
- `exhaust_accounts_tox`: the powered open corridor holds less ToxGas than its sealed twin while ToxGas stands outside (the loss went out the exhaust)
- `sealed_no_transfer_tox`: the sealed powered corridor has no ToxGas outside at +600 or +1800
- `sealed_no_sink_tox`: the sealed powered corridor keeps at least nine tenths of the sealed unpowered corridor's ToxGas mass at +1800 (no extra sink)
- `sealed_redistributes_tox`: the trapped ToxGas still reaches the sealed corridor's far cell
- `native_decay_tox`: both sealed ToxGas corridors hold less at +1800 than at +60 (native decay goes on)
- `unpowered_no_push`: no unpowered fan pushes
- `forced_flow`: the local flow mid-corridor runs harder toward the outlet with the fan powered than off
- `facing_changes_drift`: the reversed fan turns the mid-corridor drift back (x below the unpowered corridor's) and puts less ToxGas outside than the forward fan
- `weather_outside`: outside the fans' reach the local vector follows the weather bearing (within one eighth)
- `carrier_RotStink`: RotStink moves out the powered open outlet as itself (no other kind there)
- `carrier_DeadlifeDust`: DeadlifeDust moves out the powered open outlet as itself (no other kind there)

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `facing_ignored`, `identity_swapped`, `sealed_leaks`, `sealed_sink`, `smoke_only_adapter`, `unpowered_drives`. Dropped rows (no bar needs them; `polish.md` record): `off_ambient_blind`, `off_ambient_tox`.

### sc_fire_orders: bar `fire_orders`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_wind`: the steady wind blows (the upwind side is the safe side)
- `staged_grass_wetted`: the water job wetted the burning grass cell
- `staged_twin_burns`: the unwetted grass twin was burning in the first sample
- `direct_shows_now`: the direct order runs at once: curJob is RM_IgnitionLightFire on the order's tick
- `direct_lit`: the direct target lit
- `direct_safe_side`: the pawn lit from the upwind (west) side next to the target, though it started downwind
- `unreach_refused`: the unreach order shows a visible refusal with reason 0
- `unreach_unlit`: the unreach target stays unlit
- `wet_refused`: the wet order shows a visible refusal with reason 1
- `wet_unlit`: the wet target stays unlit
- `unreach_job_completes`: the unreachable job is over (curJob no longer RM_IgnitionLightFire), not stalled
- `nonfuel_refused`: the bare target is refused with reason 2 (not fuel) and stays unlit
- `nonfuel_no_job`: no RM_IgnitionLightFire job was started for the bare target (none at once, none later)
- `twin_lights`: the dry eligible twin lights and shows no refusal
- `rag_grated_reaches_spill`: the rag aimed at the grated deck lights the dry spill below it
- `rag_grated_aim_unlit`: the fuel-less deck surface at the aim stays unlit
- `rag_solid_blocks`: through the solid deck the spill and the deck both stay unlit
- `rag_dry_spill_lit`: the rag lights the dry spill on the ground
- `rag_wetspill_unlit`: the wet landing lights neither its spill, its cell nor its 8 dry grass neighbours
- `rag_sub_unlit`: the submerged landing lights neither its spill, its cell nor its 8 dry grass neighbours
- `rag_inert_unlit`: the inert landing lights neither its spill, its cell nor its 8 dry grass neighbours
- `rag_solid_ring_unlit`: none of the 8 dry grass neighbours below the solid deck lit
- `declared_ignites`: the declared hot source lights the dry grass beside it
- `inert_declared_no_ignition`: the declared inert source lights nothing
- `undeclared_no_ignition`: an attempt with no source declaration lights nothing
- `grass_water_suppresses`: a sample where the wetted grass fire is out while its unwetted twin burns
- `grass_wet_stays_out`: once out, the wetted grass cell does not relight beside its burning twin

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `animation_only_aim`, `below_wetness_veto`, `fake_declared_ignition`, `inert_lights_neighbours`, `nearest_side`, `nonfuel_queued`, `silent_stall`, `through_solid_deck`, `water_ignored`. Dropped rows (no bar needs them; `polish.md` record): `floating_follows_declaration`, `staged_floating_lit`.

### sc_blast: bar `blast`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_door_shut`: the shed's door is shut
- `staged_clean`: before the blast no notice was handled and no soot lies at the read cells
- `notice_once`: the hot notice sent twice with one identity is handled once
- `open_fuel_lit`: hot air lit the exposed hay
- `shielded_unlit`: the hay behind the shut door is not lit
- `inert_unlit`: the inert granite stack is not lit
- `soot_reached`: soot lies at the reached open cells east and north and on the non-fuel foil
- `shelter_clean`: no soot and no head-height smoke inside the shut shed
- `doorway_attenuated`: soot inside the open doorway is less than in open ground at the same distance
- `smoke_is_blast`: the smoke beside the blast is blast smoke
- `smoke_downwind`: the lingering smoke is denser downwind than upwind
- `harmless_no_wake`: the harmless blast leaves no soot, smoke, fire or hot notice
- `replay_no_extra`: the replayed notice adds no handled notice
- `fresh_serviced`: a fresh hot notice is handled
- `push_owned`: the push consumer receives the blast's push once, and the replay adds none
- `no_throw`: the loose granite stack did not move
- `flash_once`: two valid flashes make exactly two flash events
- `inert_gas_inert`: the undeclared gas with a spark lights nothing and lays no soot

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `door_leaks`, `doorway_open_field`, `harmless_wakes`, `ignition_throws`, `inert_gas_flashes`, `inert_lit`, `no_dedup`, `smoke_static`.

## 3. dn_steady_front

Command: `python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_steady_front` (its bay of the quiet range, staged by `src/RimMandrake/Ignition/scenes/range_scenes.py`)

What it stages: one steady ordinary wind toward +x (RM_IgnitionFixture_WindScript_Steady) and the five matched black arms. The escape halves (sc_air_and_escape) were removed after live pass 1: each of its rows repeated a decision of sc_black (bar black) or sc_whole_fire (bar whole_fire). Kept apart from dn_steady_works: a broad front's inflow and its ember arcs would reach the small stations' readers and fuel.

Map: the dense stage save `RM_Stage_<Game>_dense` (200 x 200). Members stage in this order, first-fit from the low corner (the first is the most upwind under a +x wind), margin 12:

- `sc_black` (bar `black`): station 40 x 140 at map cell (1, 1); weather WindScript_Steady

Timeline: one clock for all members; each member plays, reads and acts at the same local ticks as alone (dense.py P1). The longest member plays 11260 ticks offline (a polling member ends sooner live).

### sc_black: bar `black`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_black_spent`: every arm's black is spent ground at T_FLEE (burnedTick >= 0 on every cell)
- `staged_black_left`: every black keeps at least one cell with no plant regrown on it (a regrown cell is not black: Fire.cs FuelRegrown), at T_FLEE and the hot black again when cool
- `staged_animal_held`: each animal waits (a player Wait) at its start (12, 10) when the field is lit, every cell of its black under 12.59 cells away (vanilla's flee never lands nearer) in every arm
- `staged_animal_flees`: each animal's first job after the field is lit is the fire flee (Flee), in every arm
- `staged_hot_still_hot`: the hot black's flame left it under 900 ticks before T_FLEE (still hot, not burning)
- `staged_route_smoke`: the smoky_route black qualifies (some cell) and is clean (hazardHead < 0.18), and harmful smoke lies on every cell where a shortest walk to it crosses row 13
- `staged_dest_smoke`: harmful smoke (hazardHead >= 0.18) lies over the smoky_dest black
- `safe_clear`: the shared read: every cell of the clear black that is still spent (no plant regrown on it) qualifies (cool, breathable, connected)
- `unsafe_disconnected`: no cell of the walled-off black qualifies
- `unsafe_hot`: no cell of the still-hot black qualifies
- `unsafe_smoky`: no cell of the smoky_dest black under harmful smoke (hazardHead >= 0.18) qualifies
- `hot_requalifies`: every still-spent cell of the hot black qualifies once cool (T_FLEE + 4000)
- `clear_animal_uses_black`: the fleeing animal's flee destination is a cell of the clear black that qualified at T_FLEE
- `disconnected_animal_avoids`: the fleeing animal's flee destination is not on the disconnected black
- `hot_animal_avoids`: the fleeing animal's flee destination is not on the hot black
- `smoky_route_animal_avoids`: the fleeing animal's flee destination is not on the smoky_route black
- `smoky_dest_animal_avoids`: the fleeing animal's flee destination is no cell of the smoky_dest black that does not qualify (under its harmful plume)
- `fire_live`: the clear arm's field still burns at the window's end

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `black_only_sole_exit`, `dead_fire`, `disconnected_selected`, `harmful_smoke_qualifies`, `hot_black_chosen`, `moving_fire_off`, `never_requalifies`, `route_smoke_ignored`, `scar_always_safe`, `scripted_escape`, `smoke_ignored`, `spent_cell_left_out`

Repaired after live pass 1 (2026-12-03; the pass-1 readings are in run dir `20261203T114408_dn_steady_front_ArchSmall_48264`): SITE: every colonist ran BeatFire (the station lay in the auto home area) and the tame muffalo never fled (vanilla: only a wild animal flees fire, at 60 fires within 10 cells): now `RM_IgnitionFixture_OutsideHome` over the station, a wild muffalo, the whole field lit at once, 9 rows clear of the blacks. SITE: the hot black was still burning at T_FLEE (lit 600 ticks before; a grass cell took about 2200 ticks to burn out) and the field's plume lay on it at T_FLEE + 4000: now every hot cell is lit 2500 ticks before T_FLEE. HARNESS: `unsafe_smoky` and the smoke staging rows read any trace of smoke as smoke cover; they now read the harm line that blackSafe itself reads. MOD: a walled-off black read connected because a cell that burned and grew back counted as open ground (fixed in `RM_BlackSafetyKernel.OpenGroundCell`, offline test `black/regrowth_inside_a_walled_black_does_not_open_it`).

Repaired after live pass 3 (2026-12-04; the pass-3 readings are in run dir `20261203T230401_dn_steady_front_ArchSmall_56176`): SITE: `staged_worker_flees` read INVALID because the held workers stood at (12, 13), where the air read 0 when they were let go (lastStage 0 in every arm). The field's plume reached only z 8 to 9: at z 8 it read clear 0.0427, disconnected 0.0514, hot 0.0480, smoky_route 0.0655, smoky_dest 0.0552; at z 9 at most 0.035. A cough (lastStage 1) starts when the eye reading, which moves toward the air at 0.35 per second, reaches 0.05, so air under 0.05 never gives one. Each worker now starts at (12, 8) in that plume, held with a player Wait, and is let go at its first cough or at sample 14 (RELEASE_BY, counting from 0). The clear worker's walk north (x 12..14, z 9..14) read 0 to 0.035 against 0.18, so `staged_worker_route_clean` holds. If an arm's worker does not cough (pass 3 read the clear and hot starts under 0.05), `staged_worker_flees` reads INVALID and that arm's worker row reads INVALID through its own staging gate, never FAIL. HARNESS: pass 3's worker clause accepted any retreat at or after the release, so a retreat begun later from elsewhere counted (the smoky_route worker's roof-building walk, lastAvoidTick 7140, retreated to the hot arm's black). Now the retreat must start at the first breath sample after the release (0 < lastAvoidTick - release <= 60), while the worker stands at its start, and the rows read the retreat job's own destination (targetA), not where the worker stood. `hot_worker_avoids` is gated on the retreat starting under 900 ticks after the hot black burned (5720 in pass 3, so before 6620); a worker let go at the deadline misses that, so the row may read INVALID. Its offline test is the BlackTests kernel cases (IsSafeBlackCell with heat, ResidualHeat), and `hot_animal_avoids` decides live the same still-hot filter of BlackRefugeFor. SITE + HARNESS: `hot_animal_avoids` read FAIL because the hot animal's vanilla flee (no safe black within 18 cells, so Ignition kept vanilla's target) ended on the hot black about 13 cells out, and the row read where the animal stood, which cannot tell vanilla's walk from Ignition's choice. Now each animal waits 5.1 to 10.8 cells from every cell of its black, nearer than vanilla's animal flee ever lands (24 - 10 - 1.41 cells), and the rows read the first flee job's own destination (targetA, which Ignition's postfix sets), so only Ignition's choice can put an animal's destination on a black. The route smoke now lies on row 13 from tar upwind of every crossing (x 9..11), and the smoky_route black must qualify, so `smoky_route_animal_avoids` reads the route-air test alone.

Repaired after live pass 4 (2026-12-04; the pass-4 readings are in run dir `20261204T023641_dn_steady_front_ArchSmall_26728`): the worker clause leaves the live scene. `staged_worker_flees` read INVALID in passes 2, 3 and 4: the field's plume at a held worker's cell stayed too thin to make it cough, so no worker row was ever decided. The Conductor's advice of 3:56 AM PST 2026-12-04 applied the rule "the cheapest test that decides the bar is the test". The worker clause (a colonist's smoke retreat goes onto black ground only when the black qualifies and its route and air are safe) is decided offline by `black/smoke_retreat_never_ends_on_unsafe_black` (BlackTests, `selftest_ignition.py --only black`). That test runs `RM_BlackSafetyKernel.SmokeRetreat`, the shipped choice of `Breathing.CleanAirNear`, over one case per arm of this scene: clear, disconnected, hot, smoky_route, smoky_dest, plus a qualifying black in hazy air and one beside a flame. MOD, found by that test's first run: when no black refuge in clean air was near, the retreat's ground fallback took the nearest clean-air standable cell, and that cell could be the still-hot black (and a qualifying black behind a smoky route). Fixed: with the moving fire on, burned ground is a retreat destination only through the refuge test. The worker cast, its staging and its eight rows are removed (`polish.md` record). The animal rows keep this live scene: only the game runs vanilla's animal flee, which Ignition's postfix redirects.

## 4. dn_fire_weather

Command: `python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_fire_weather` (its bay of the quiet range, staged by `src/RimMandrake/Ignition/scenes/range_scenes.py`)

What it stages: one steady ordinary wind toward +x (RM_IgnitionFixture_WindScript_Steady): four matched arms of a broad hot front. Alone: its bar reads the map's strongest column (columnX, columnZ), so any other fire on the map can be that column (live pass 1: the black lane was).

Map: the game's ordinary stage save `RM_Stage_<Game>_settlement` (100 x 100). Members stage in this order, first-fit from the low corner (the first is the most upwind under a +x wind), margin 4:

- `sc_fire_weather` (bar `fire_weather`): station 56 x 56 at map cell (1, 1); weather WindScript_Steady

Timeline: one clock for all members; each member plays, reads and acts at the same local ticks as alone (dense.py P1). The longest member plays 6360 ticks offline (a polling member ends sooner live).

### sc_fire_weather: bar `fire_weather`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_background`: the steady background wind blows before and through the fire
- `staged_broad_front`: the front is broad: frontCellCount reaches the 12-cell ignition line in a hot sample
- `staged_arms_burned`: the broad, roofed and small patches burned (burnedTick at each centre >= 0)
- `staged_roof`: the roofed arm stands under a roof (roofGrid at its centre names a roof)
- `staged_cool_smokes`: the cool source emits smoke over its cell
- `before_no_draw`: before ignition every broad near reader reads the background (deviation <= 1/10 of it)
- `column_lofts`: the broad front raises a column (columnStrength > 0, broad loft > 0) at peak
- `column_coherent`: the column's centre stands over the broad patch (grown by the 3-cell reader distance)
- `inflow_broad_W`: the W near reader's air is drawn toward the broad fire (draw > 0) at peak
- `inflow_broad_E`: the E near reader's air is drawn toward the broad fire (draw > 0) at peak
- `inflow_broad_S`: the S near reader's air is drawn toward the broad fire (draw > 0) at peak
- `inflow_broad_N`: the N near reader's air is drawn toward the broad fire (draw > 0) at peak
- `far_background_hot`: the far reader keeps the background bearing and strength at peak
- `far_background_cool`: the far reader keeps the background when the front has cooled
- `draw_weakens`: the broad loft is weaker when cool than at peak (cool < max over the hot samples)
- `near_returns`: every broad near reader deviates less from the background when cool than at peak
- `small_smaller_loft`: the small fire lofts less than the broad front at peak
- `roof_damps_loft`: the roofed patch lofts less than the open broad front at peak
- `small_draws_less`: the small arm's mean draw over its 4 readers is less than the broad's
- `roof_draws_less`: the roof arm's mean draw over its 4 readers is less than the broad's
- `cool_no_loft`: the cool smoke source raises no loft at peak
- `cool_no_inflow`: the cool source's readers read the background (deviation <= 1/10 of it) at peak
- `smoke_follows_flow`: the tracer plume heads along the measured local flow (within one quarter)
- `smoke_bends_toward_heat`: the tracer plume heads closer to the fire at peak than before ignition
- `flow_bends_at_tracer`: the tracer's local flow is drawn toward the fire (draw > 0) at peak

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `global_override`, `never_cools`, `no_inflow`, `roof_no_damp`, `small_same`, `unconditional_column`. Dropped rows (no bar needs them; `polish.md` record): `ember_follows_flow`, `staged_ember_aloft`.

## 5. dn_turn_north

Command: `python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_turn_north` (its bay of the quiet range, staged by `src/RimMandrake/Ignition/scenes/range_scenes.py`)

What it stages: ordinary wind toward +x, turning toward +z at +1500 (RM_IgnitionFixture_WindScript_TurnNorth): the plumes, the ash fall and burial, and the whole fire with its crew and sweep.

Map: the dense stage save `RM_Stage_<Game>_dense` (200 x 200). Members stage in this order, first-fit from the low corner (the first is the most upwind under a +x wind), margin 12:

- `sc_plumes` (bar `plumes`): station 40 x 32 at map cell (1, 1); weather WindScript_TurnNorth
- `sc_ash` (bar `ash`): station 24 x 26 at map cell (65, 1); weather WindScript_TurnNorth
- `sc_whole_fire` (bar `whole_fire`): station 40 x 30 at map cell (113, 1); weather WindScript_TurnNorth

Timeline: one clock for all members; each member plays, reads and acts at the same local ticks as alone (dense.py P1). The longest member plays 15360 ticks offline (a polling member ends sooner live).

### sc_plumes: bar `plumes`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_fuel`: the campfire has fuel
- `staged_materials`: tar smoke reads material Tar at the tar source and grass smoke reads Grass at the lit patch
- `staged_banks`: both weather banks stand at +150
- `staged_under_deck`: both decks hold under-deck smoke over the common source
- `staged_roofs`: both rooms' roofs were laid
- `staged_ports`: the doorway is an open port and the shut door a shut port
- `staged_shut_exposed`: the shut room's door faces the bank (smoke in front of it at +1200)
- `staged_door_forbidden`: the shut door carries the player's forbid at +150 and +2700 (no colonist paths through it)
- `staged_door_unopened`: no pawn approached or passed the shut door before +2700 (its last friendly touch is still -9999)
- `campfire_downwind_ord`: the campfire ring's heading lies within a quarter of the lane flow (ord)
- `campfire_downwind_turned`: the campfire ring's heading lies within a quarter of the lane flow (turned)
- `plume_turns`: the ring heading moves by more than two eighths with the wind turn
- `campfire_thins`: the campfire plume thins downwind: 2 cells > 6 cells > 0
- `grass_thinner_than_tar`: grass smoke reads thinner than tar smoke at matched distance and time
- `bank_travels`: the weather bank's centroid moves within a quarter of the measured lane flow
- `bank_reaches_doorway`: the bank reaches the open doorway
- `open_room_rises`: the open room's middle rises from +150 to +1200
- `open_room_breath`: the open room's breathing-height read is positive at +1200
- `shut_room_clean`: the shut room's middle reads no smoke and no hazard at +1200 and +2700
  (repair 2026-12-03: pass 1 read 0.0096 at +2700 with the shut door standing open beside two colonists, a SITE fault; the lighter is now held at station (2, 2) by a Goto at +450 and a Wait at +1200, and a FAIL of this row reads INVALID when `staged_door_unopened` is INVALID: the room was not sealed)
- `grate_passes`: smoke passes the grate: positive above it
- `grate_agrees`: above the grate the breathing-height hazard is positive with the drawn smoke
- `solid_blocks`: nothing above the solid deck's centre: smoke 0 and hazard 0
- `draw_hazard_agree`: around the turned plume, a ring cell has drawn smoke exactly where it charges a hazard

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `bank_static`, `decorative_plume`, `draw_without_hazard`, `no_density_contrast`, `no_thinning`, `shut_room_leaks`, `solid_leaks`. Dropped rows (no bar needs them; `polish.md` record): `campfire_small`.

### sc_ash: bar `ash`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_stacks`: the marked stacks have their counts (A, B, C, R, S1, S2)
- `staged_seedling`: the potato is a very small seedling (less than a quarter grown, the growth a player reads) and the bush is a low plant with its own show-through depth
- `staged_sand`: each sand fixture buried its meal in one Moving Dunes cache (P2)
- `staged_overlap`: ash really lies over S2's sand cache (P2)
- `staged_shovel_in_pack`: the sweeper carries a shovel in his pack (P1), so FlowWorks' shovel rule lets him clear sand
- `staged_clear_ended`: the sweeper's sand clear of S2 had ended (his job no longer ClearSnow) when K4 read it; a FAIL or UNMEASURED of `sand_reveals_S2` reads INVALID when it is INVALID
- `staged_sweep_ended_K1`, `staged_sweep_ended_K2`, `staged_sweep_ended_K3`: the sweeper's ash sweep had ended (his job no longer RM_SweepAsh) when K1, K2 or K3 read; a FAIL or UNMEASURED of a row read at that sample (`sweep_recovers_A`, `sweep_restores_travel`, `dry_control_C`, `B_waits_for_rain` at K1; `sand_keeps_S2` at K2; `no_sand_payload_K3` at K3) reads INVALID when its sample's row is INVALID
- `staged_matched_plants`: grass and seedling lie under matched ash (depths within one eighth of each other, P3)
- `drift_east`: before the turn ash lands downwind: the east ring's mean beats the west's and the north's
- `drift_turns`: after the turn the north ring gains more than the south ring and more than the east ring
- `roof_lane_clear_P1`: the roofed lane stays clear (every cell 0) while each matched exposed cell has ash (P1)
- `roof_lane_clear_P2`: the roofed lane stays clear (every cell 0) while each matched exposed cell has ash (P2)
- `mound_marks_A`: one visible mound marks A: its contentIds hold A's ThingID, A is off the map and one drawn RM_AshMound stands on the cell (P3)
- `mound_marks_B`: one visible mound marks B: its contentIds hold B's ThingID, B is off the map and one drawn RM_AshMound stands on the cell (P3)
- `mound_marks_C`: one visible mound marks C: its contentIds hold C's ThingID, C is off the map and one drawn RM_AshMound stands on the cell (P3)
- `covered_no_mound`: no mound (cache or drawn) by the roofed stack R, which still lies loose there (control, P3)
- `ash_slows`: ash on A's path adds path cost; a clean cell adds none (P3)
- `grass_shows`: ordinary ash leaves the grass visible (P3)
- `seedling_hidden`: the same ash covers the very small seedling (P3)
- `bush_hidden_deep`: deeper ash (more than at the grass) hides the bush (P3)
- `bush_alive`: the hidden bush stays alive: one Plant_Bush stands there under the ash and after the rain
- `bush_reappears`: the bush shows again once the rain has lowered the ash
- `sweep_recovers_A`: sweeping recovers A: no mound (cache or drawn), the same ThingID loose once, the same count
- `sweep_restores_travel`: after the sweep A's cell adds no ash path cost
- `dry_control_C`: the untouched marked stack C stays buried under its mound (cache and drawn RM_AshMound) after A's sweep (control)
- `B_waits_for_rain`: B, not yet cleared, stays buried under its mound (cache and drawn RM_AshMound) after A's sweep
- `rain_recovers_B`: rain recovers B: no mound (cache or drawn), the same ThingID loose once, the same count
- `rain_restores_travel`: after the rain B's cell adds no ash path cost
- `once_A`: the rain neither duplicates nor removes the recovered A
- `sand_keeps_S2`: sweeping the ash over S2 clears the ash but leaves the sand cache hidden and the meal buried
- `sand_reveals_S2`: clearing S2's sand gives the same meal exactly once and no mound
- `no_sand_payload_K3`: sweeping ash does not open, copy or consume the sand-only cache S1, nor make a mound

Sand depth (no row; `K4.S2.sand`, `K3.S1.sand`, `K5.S1.sand`, vanilla `map.sandGrid.depthGrid[x,z]`): it re-classes a FAIL only where it names the cause. `sand_reveals_S2` reads INVALID when the clear left S2's sand above Moving Dunes' reveal depth (0.25); `no_sand_payload_K3` reads INVALID when S1's sand fell to the reveal depth (Ignition writes no sand after staging, so that cause lies outside the mod). An unread depth leaves a FAIL a FAIL.

Repair notes (2026-12-03, pass 1 `20261203T115233_dn_turn_north_ArchSmall_60084`): `mound_marks_A/B/C`, `dry_control_C`, `B_waits_for_rain` were SITE (the staged walls grew the home area over the stacks, and the dune home-area exemption, which plan.md keeps for ash, kept them loose; 0187fe65 dropped the exemption from the mod instead, and the fresh read of 0187fe65 on 2026-12-04 restored it and put `RM_IgnitionFixture_OutsideHome` over the sc_ash station). The rain rows (`bush_reappears`, `rain_restores_travel`; `rain_recovers_B`, `once_A`, `no_sand_payload_K5` passed with no rain) were SITE: `RM_IgnitionFixture_RainWhole` (kind Rain) had no case in Fixtures.cs, so no rain fell (K5 depths equal P3's); the case now holds vanilla Rain from placement to +4000 and K5 reads at +4500, which washes about 0.8 against the 0.63 B and the 0.245 the bush need. `seedling_hidden` is MOD (Moving Dunes gives Plant_Potato show-through depth 0.55, so the very-small-crop rule is never reached; fix proposed in RM_AshKernel.HidesPlant). `sand_reveals_S2`: the ClearSnow order answered success false with its reason lost; the scene now keeps the reply and the sweeper's job either side (`diag.K4.*`), for the next live pass.

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `bush_killed`, `decorative_mound`, `invisible_mound`, `missing_mound`, `mound_left_after_sweep`, `no_slowdown`, `rain_duplicates`, `replacement_supplies`, `roof_ignored`, `sand_clear_refused`, `static_deposition`, `sweep_opens_sand`.


Repaired after live pass 4 (2026-12-04; the pass-4 readings are in run dir `20261204T024301_dn_turn_north_ArchSmall_50740`, against pass 3's `20261203T231055_dn_turn_north_ArchSmall_27568`). K1 read at the same tick (7800) in both passes, so the K4 wait of 5a451250 did not move the K1 rows. SITE: when idle, the sweeper wandered (vanilla `JobGiver_WanderColony`) to map (5, 8), 66 cells off the station. A's sweep was still walking and working at the fixed +1200 K1 read (path cost 12.0; a `Mote_ProgressBar` on A and C left those reads unbound). The S2 order then cut the sweep, so A was never recovered (`once_A`). Now the sweeper is held with a player Wait from the start and after each order, and K1 to K4 read when the ordered job has ended (polled every 60 ticks up to 2400). HARNESS: K4 read 3 ticks after the clear ended (`ClearSnow` Succeeded at 10677). A sand cache opens only on its own rare tick (`Thing_BuriedCache.TickRare`, every 250 ticks), so the cache still stood. K4 now reads 300 ticks after the clear ends. UNRESOLVED, not classed: S1's sand-only cache opened between K3 and K5 (`no_sand_payload_K5`). It stayed shut through K5 in passes 1 to 3. Ignition writes no sand after staging, and opens only ash caches (`RM_DunesAdapter`, the ash provider). The stage save's sand-clear area is empty, and no traced pawn ran a `ClearSnow` job there. No reading could name the cause, so the scene now reads vanilla's sand depth on S1 and S2. The bridge path reader learned to index a Unity NativeArray for this (`JawaBenchPathCore`, reviewed indexer; promise `a-native-array-is-read-by-cell-through-its-reviewed-indexer`).

Repaired after the fresh read of 169c559a2d7 (2026-12-04, offline): a sweep or clear order that the game refused left the sweeper on his Wait, the first poll read "not the order", and the reads went on as if the job had run (the K3 control `no_sand_payload_K3` could pass with no sweep). Each order's job is now read at once after the order (`K1.job_started` to `K4.job_started`; vanilla `TryTakeOrderedJob` starts an ordered job on an interruptible pawn in the same call). PASS needs `staged_sweep_started_K1` to `K3` to read `RM_SweepAsh` and `staged_clear_started` to read `ClearSnow`; any other job makes that staged row INVALID, and a FAIL or unread row of that order reads INVALID.

After live pass 5 (2026-12-04, run dir `20261204T055353_dn_turn_north_ArchSmall_6872`, build a52e2766ff7): every staged order started and ended (`K1.job_started` to `K3.job_started` RM_SweepAsh, `K4.job_started` ClearSnow), and 38 of 39 rows read PASS. `no_sand_payload_K5` read INVALID for the second pass running: S1's sand-only cache opened between K3 and K5 because vanilla sand on its cell fell from 0.986 (K3) to 0.225 (K5), under Moving Dunes' reveal depth 0.25. No pawn ran a sand clear there (the only `ClearSnow` in the trace is the ordered K4 clear at S2, ticks 8162 to 9662). Ignition writes the sand grid only once, when the SandCache fixture stages it. Vanilla's own decay (1/180 a visit, a visit every ~1667 ticks) explains about 0.02 of the fall; what removed the rest is outside the mod under test and not measured. The row is removed (`polish.md` record): the ash bar names no sand, and the separation of ash from sand caches stays decided by `no_sand_payload_K3` and `sand_keeps_S2`. The K5 reads of S1 stay as diagnostics. The kept run is judged again with the repaired check (`scene.py judge`); dn_turn_north does not run again.
### sc_whole_fire: bar `whole_fire`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_payload`: the marked stack is there with its count
- `staged_exposed`: the crew is really exposed when the order is given (lung dose above 0 for both, O)
- `staged_front_at_break`: the fire reached the break (a cell of the bank's last column burned by END)
- `ran_east`: before the turn the lit cells lie east of the ignition more than north or south of it (P1)
- `turned_north`: after the turn the newly lit cells lie north of the earlier lit cells more than east of them (P2)
- `front_continues`: the same front still has cells at P1 and P2
- `footprint_spent`: every cell burned by P1 keeps its burn tick at P2 and END (the spent footprint does not reburn)
- `break_holds`: the break holds: no cell of the far bank burns (END)
- `smoke_follows_P1`: before the turn the east probes read more smoke than the north probes (P1)
- `smoke_follows_P2`: after the turn the north probes read more smoke than the east probes (P2)
- `plume_carries_P2`: the turned plume carries the fire's smoke out: the north probes read at least a tenth of the densest smoke over the bank (P2)
- `crew_no_collapse_A`: crew A never collapses (lastStage below 4 at every sample)
- `crew_sheltered_A`: crew A ends inside its refuge and Mobile (END)
- `crew_no_collapse_B`: crew B never collapses (lastStage below 4 at every sample)
- `crew_sheltered_B`: crew B ends inside its refuge and Mobile (END)
- `shut_entry_detour`: with its clean entry shut, B reaches the refuge through its far door: seen east of the refuge before it is first inside, and later than A
- `refuge_clear_P1`: both refuges read under an eighth of the plume probes' mean smoke inside (P1)
- `refuge_clear_P2`: both refuges read under an eighth of the plume probes' mean smoke inside (P2)
- `refuge_clear_T`: both refuges read under an eighth of the plume probes' mean smoke inside (T)
- `refuge_clear_END`: both refuges still read under an eighth of the plume's smoke at P2 (END)
- `no_invented_tar`: before its declaration the tar cell has no tar smoke, no burn and no ember
- `tar_declared`: once declared, the tar source's smoke reads as tar (T)
- `native_loop`: the lighter is still Mobile after the fire (END)
- `mound_marks_payload`: one mound marks the marked stack: its contentIds hold the ThingID, the stack is off the map (END)
- `sweep_recovers_payload`: the sweep recovers the same stack once with the same count, and no mound (SW)

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `break_jumped`, `crew_collapsed`, `crew_left_refuge`, `footprint_reburns`, `front_never_lit`, `invented_tar`, `prescripted_front`, `replacement_payload`, `shut_door_ignored`, `smoke_held_over_fire`, `smoke_in_refuge`.

## 6. dn_turning_wind

Command: `python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_turning_wind` (its bay of the quiet range, staged by `src/RimMandrake/Ignition/scenes/range_scenes.py`)

What it stages: the wind readers through ordinary wind, a gust, calm, a settled turn and a held bearing (RM_IgnitionFixture_WindScript_Turn). Alone: no other bar is decided under this wind history.

Map: the game's ordinary stage save `RM_Stage_<Game>_settlement` (100 x 100). Members stage in this order, first-fit from the low corner (the first is the most upwind under a +x wind), margin 4:

- `sc_turning_wind` (bar `turning_wind`): station 34 x 22 at map cell (1, 1); weather WindScript_Turn

Timeline: one clock for all members; each member plays, reads and acts at the same local ticks as alone (dense.py P1). The longest member plays 7260 ticks offline (a polling member ends sooner live).

### sc_turning_wind: bar `turning_wind`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_fire_lit`: the campfire has fuel (the plume's source burns)
- `gust_lifts_sock`: sock leans more in the gust than in ordinary wind, and more in ordinary than in calm
- `calm_slack_sock`: sock is slack in true calm (calm lean <= ordinary lean / 10)
- `faces_flow_ordinary_sock`: sock faces the measured lane flow in ordinary wind (within one eighth)
- `faces_flow_turned_sock`: sock faces the measured lane flow in turned wind (within one eighth)
- `foil_no_turn_sock`: sock keeps its heading through the held-bearing gust (within one eighth)
- `foil_gust_lifts_sock`: sock leans more in the held-bearing gust than after the turn
- `gust_lifts_vane`: vane leans more in the gust than in ordinary wind, and more in ordinary than in calm
- `calm_slack_vane`: vane is slack in true calm (calm lean <= ordinary lean / 10)
- `faces_flow_ordinary_vane`: vane faces the measured lane flow in ordinary wind (within one eighth)
- `faces_flow_turned_vane`: vane faces the measured lane flow in turned wind (within one eighth)
- `foil_no_turn_vane`: vane keeps its heading through the held-bearing gust (within one eighth)
- `foil_gust_lifts_vane`: vane leans more in the held-bearing gust than after the turn
- `gust_lifts_turbine`: turbine leans more in the gust than in ordinary wind, and more in ordinary than in calm
- `calm_slack_turbine`: turbine is slack in true calm (calm lean <= ordinary lean / 10)
- `faces_flow_ordinary_turbine`: turbine faces the measured lane flow in ordinary wind (within one eighth)
- `faces_flow_turned_turbine`: turbine faces the measured lane flow in turned wind (within one eighth)
- `foil_no_turn_turbine`: turbine keeps its heading through the held-bearing gust (within one eighth)
- `foil_gust_lifts_turbine`: turbine leans more in the held-bearing gust than after the turn
- `gust_lifts_spray`: spray leans more in the gust than in ordinary wind, and more in ordinary than in calm
- `calm_slack_spray`: spray is slack in true calm (calm lean <= ordinary lean / 10)
- `faces_flow_ordinary_spray`: spray faces the measured lane flow in ordinary wind (within one eighth)
- `faces_flow_turned_spray`: spray faces the measured lane flow in turned wind (within one eighth)
- `foil_no_turn_spray`: spray keeps its heading through the held-bearing gust (within one eighth)
- `foil_gust_lifts_spray`: spray leans more in the held-bearing gust than after the turn
- `calm_vector_zero`: true calm: the map reads calm and the lane vector is zero
- `foil_calm_vector_zero`: the held-bearing calm is true calm too
- `readers_agree_ordinary`: the four readers agree on one heading in ordinary wind (within one eighth)
- `plume_trails_ordinary`: the plume trails along the lane flow in ordinary wind (within one quarter)
- `readers_agree_turned`: the four readers agree on one heading in turned wind (within one eighth)
- `plume_trails_turned`: the plume trails along the lane flow in turned wind (within one quarter)
- `turn_is_seen`: the settled turn moves every reader's heading by more than two eighths
- `prevailing_no_lock`: the registered prevailing bearing is in force and the turn still reached its own bearing

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `calm_forced_lean`, `foil_rotates`, `plume_upwind`, `prevailing_locks`, `readers_frozen`, `turbine_own_axis`.

## 7. dn_fire_edge

Command: `python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_fire_edge` (its bay of the quiet range, staged by `src/RimMandrake/Ignition/scenes/range_scenes.py`)

What it stages: calm, then ordinary wind toward +x, then the turn (RM_IgnitionFixture_WindScript_EdgeDay): prepared breaks, the crew and the flank that becomes the head. Alone: its 64 x 64 station and its wind day are its own.

Map: the game's ordinary stage save `RM_Stage_<Game>_settlement` (100 x 100). Members stage in this order, first-fit from the low corner (the first is the most upwind under a +x wind), margin 4:

- `sc_fire_edge` (bar `fire_edge`): station 64 x 64 at map cell (1, 1); weather WindScript_EdgeDay

Timeline: one clock for all members; each member plays, reads and acts at the same local ticks as alone (dense.py P1). The longest member plays 11260 ticks offline (a polling member ends sooner live).

### sc_fire_edge: bar `fire_edge`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_weather`: the script gave true calm, then ordinary wind, then a stronger gale
- `staged_lanes_lit`: every lane's starting fire stood (litTick >= 0 at each ignition cell)
- `staged_spent_burned`: the spent band burned out before its gaps were re-grassed
- `staged_strip_cut`: the crew cut the bare strip by ordinary work (the cut plant is gone)
- `staged_foam_popped`: the vanilla foam popper went off (it is gone)
- `staged_native_dry_lit`: the free-standing native source lit its dry neighbour (spread happened)
- `staged_turn_unlit`: the turn field stood unlit until its own ignition
- `staged_turn_fuel_left`: fuel was left east of the head at the turn (the east probes were not all lit)
- `foil_crosses`: the dry foil carries the front through x32-33 and beyond (not a dead source)
- `wet_holds`: the wet break does not burn and no direct spread passes it
- `bare_holds`: the bare break stops direct spread
- `spent_holds`: the spent (burned) band stops direct spread
- `foam_holds`: vanilla foam brakes the exposed grass: no direct spread past the foam
- `crew_water_job`: the crew's water order runs as the supported job (curJob RM_WetGround)
- `crew_wet_holds`: the crew-wetted strip does not burn and holds the front
- `crew_bare_holds`: the crew-cut strip holds the front
- `twin_crosses`: the same edge continues across the identical untreated strip
- `spread_ember_apart`: every lit cell beyond a break records exactly one of direct spread and ember lighting
- `gale_cuts_window`: the gale front covers 10 cells faster than the ordinary front
- `calm_moderates`: in calm the front covers 2 cells slower than the ordinary front downwind
- `calm_even`: in calm the front has no head: neither side reaches 2 cells twice as fast as the other
- `native_free_wet_holds`: the free-standing vanilla fire does not light its wet neighbour
- `burn_selects_upwind`: the Burn lights the eligible upwind block first
- `burn_waits_blocked`: with the upwind entry absent in wind the Burn waits (no block lit by +5900)
- `burn_calm_alternate`: in calm the Burn starts on the alternate (downwind-only) fuel
- `downwind_fastest`: the head runs downwind: 3 cells east is reached before 3 cells west, north and south
- `turn_head_before`: before the turn (unchanged wind) the north flank does not become head: east > north
- `flank_becomes_head`: after the turn the former north flank gains more than the old head

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `burn_fixed_edge`, `burn_unconstrained`, `calm_head`, `dead_source`, `decorative_turn`, `ember_as_spread`, `gale_no_effect`, `native_bypass`, `wet_burns`, `wetness_only_brake`. Dropped rows (no bar needs them; `polish.md` record): `crew_wet_while_active`.

Repaired after live pass 4 (2026-12-04; the pass-4 readings are in run dir `20261204T030213_dn_fire_edge_ArchSmall_51128`): SITE: `spread_ember_apart` read two true lightings of one cell. Foil cell (36, 2) was lit by direct spread at 4280. Crew pawn crew_w then put it out with vanilla `BeatFire` (from `JobGiver_Work`, at map (37, 5) to (40, 4), 3680 to 4760). Its grass was unburned, so an ember lit the cell again at 4660. The mod's records were true (an extinguished cell keeps its fuel and may be lit again); the staging let the crew fight fires that the scene did not order. Vanilla fights fires only in the home area, which grows round the player's staged buildings. Four `RM_IgnitionFixture_OutsideHome` now keep the 64 x 64 station out of the home area, so the crew act only on their orders.

Repaired after the fresh read of 169c559a2d7 (2026-12-04, offline): the cells beyond each two-wide break (foil, wet, bare, spent, foam) were read on the lane's first row only, so direct spread that crossed on the second row (the bare lane's z11) passed `bare_holds` and `spread_ember_apart`. The beyond cells now cover both rows (x34-37, or x43-46 for foam, on z and z+1); the readings and the PASS and FAIL rules of every row stay as written; a planted crossing on the second row alone reads FAIL (plant `bare_crosses_second_row`).

## 8. dn_embers

Command: `python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_embers` (its bay of the quiet range, staged by `src/RimMandrake/Ignition/scenes/range_scenes.py`)

What it stages: calm, then a wind that rises to a held gale (RM_IgnitionFixture_WindScript_Ramp): sparks in calm and arcs across a break in the gale. Alone: the gale would spot embers into any other station's fuel.

Map: the game's ordinary stage save `RM_Stage_<Game>_settlement` (100 x 100). Members stage in this order, first-fit from the low corner (the first is the most upwind under a +x wind), margin 4:

- `sc_embers` (bar `embers`): station 64 x 64 at map cell (1, 1); weather WindScript_Ramp

Timeline: one clock for all members; each member plays, reads and acts at the same local ticks as alone (dense.py P1). The longest member plays 8625 ticks offline (a polling member ends sooner live).

### sc_embers: bar `embers`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_calm`: the weather is true calm during the calm samples
- `staged_gale`: the ramp ends stronger than it begins (r6 > r1 > 0)
- `staged_front_broad`: the front is broad (frontCellCount >= half the 24-cell ignition line)
- `staged_wet_landings`: flights touched down on the wet bank
- `staged_inert_landings`: flights touched down on the bare inert band
- `calm_sparks`: the calm hearth launches flights (c0 -> c2)
- `calm_drifts_less`: calm flights over the hearth drift slower than the same hearth's gale flights
- `gale_longer_arcs`: the hearth's latest reach in the gale exceeds its mean calm reach
- `every_window_flies`: the hearth launches in every ramp window (none switched off)
- `drift_rises`: mean flight drift x over the hearth is higher at the gale than at the ramp's start
- `drift_smooth`: no ramp step carries more than half of the drift's rise (no switch)
- `drift_with_wind`: in the gale every hearth cell with a flight drifts within one quarter of its local wind
- `attached_sparks`: the burning muffalo's attached Fire launches flights in ordinary wind
- `bank_lit_across_break`: an ember touch-down lit the dry bank across the bare break
- `bank_ember_first`: no direct spread lit the dry bank before its first ember lighting
- `ember_lit_needs_landing`: every ember-lit bank cell had a touch-down no earlier than its lighting
- `wet_unlit`: no cell of the wet bank lit
- `inert_unlit`: no fire stood on the bare inert band
- `heat_more_activity`: in the held gale the big patch launches more flights than the small one
- `heat_changes_reach` (dropped 2026-12-04: a ~6% big-vs-small reach gap that one live max-vs-max read cannot separate; decided offline by `embers/broad_fire_throws_farther_in_held_gale`)

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `calm_far`, `divorced_ignition`, `drift_against_wind`, `heat_no_effect`, `switch_spotting`, `toggle_fails_ordinary`, `wet_lights`. Dropped rows (no bar needs them; `polish.md` record): `quench_flight_survives`, `quench_no_new_launch`, `staged_quench_aloft`, `staged_quench_out`.

## 9. dn_red_sun

Command: `python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_red_sun` (its bay of the quiet range, staged by `src/RimMandrake/Ignition/scenes/range_scenes.py`)

What it stages: the declared pall over sunlit water. Alone: the sky's redness is one map-wide read of the thickest pall, so any other member's smoke would change the reading the bar decides.

Map: the dense stage save `RM_Stage_<Game>_dense` (200 x 200). Members stage in this order, first-fit from the low corner (the first is the most upwind under a +x wind), margin 4:

- `sc_red_sun` (bar `red_sun`): station 30 x 20 at map cell (1, 1); weather none staged

Timeline: one clock for all members; each member plays, reads and acts at the same local ticks as alone (dense.py P1). The longest member plays 9060 ticks offline (a polling member ends sooner live).

### sc_red_sun: bar `red_sun`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_daylight`: Direct Sun reads on the lit water at every sample and none on the shaded water
- `staged_pall`: the actual smoke grows clear < mid < thick and falls after
- `density_follows`: the optical density on the light path orders as the actual smoke does
- `sky_warms`: the sky's redness grows clear < mid < thick
- `sky_tracks_density`: across the four samples the redness orders as the optical density does
- `sky_clears`: the dispersed sky is less red than the thick sky
- `trigger_alone_clear`: with the weather trigger held and no pall the redness is below one tenth of the thick
- `water_warms`: the lit water's tint above the shaded reference grows clear < mid < thick
- `water_tracks`: the lit water's tint orders as the optical density does
- `water_returns`: the lit water's tint above the reference is lower dispersed than thick
- `water_not_uniform`: at the thick sample the lit water is warmer than the shaded reference

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `no_recovery`, `no_water`, `redness_on_clock`, `uniform_recolour`, `weather_timer`.

## 10. sc_settings

Command: `python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene sc_settings` (its bay of the quiet range, staged by `src/RimMandrake/Ignition/scenes/range_scenes.py`)

Alone: its whole session runs under a settings overlay with every Ignition switch off, which would switch off every other member's effect. Map: the ordinary stage save. Weather Steady. Timeline 2700 ticks.

### sc_settings: bar `settings`

PASS of the bar: every row below reads PASS. FAIL: any row reads FAIL (its predicate is false on the readings). A `staged_` row that fails is INVALID (the opportunity did not happen: an apparatus fault, never the mod's); a reading the game could not give is UNMEASURED. Each row's text states its reading and its predicate, decided before the run.

- `staged_overlay`: the switches no live plant leaves on read off
- `staged_campfire`: the campfire has fuel
- `staged_stove`: the stove is powered by the cell beside it (at pre or at early: the net connects within a few ticks of staging)
- `vanilla_fire_burns`: the flame-lit wooden wall keeps losing hit points
- `campfire_burns`: the campfire's fuel falls
- `orders_work`: the colonist runs the player-ordered Wait job at every sample
- `equipment_usable`: the electric stove is still powered
- `embers_off`: no ember flight was launched during the scene (emberLaunched counts since load: the scene reads its own rise)
- `weather_off`: no fire-weather column stands over the fire
- `hot_wall_off`: the granite wall beside the fire has no far-face heat
- `smoke_off`: no head-height smoke around the fire
- `air_harmless`: the colonist beside the fire has no lung dose and an unchanged Sight factor
- `shimmer_off`: no shimmer over the campfire or the working stove
- `residue_off`: no ash on the burning logs' cells and no soot around the fire
- `sky_off`: the sky is not tinted
- `blast_off`: the hot blast adds no handled notice, lays no soot and does not light the hay

Planted offline (each must read FAIL, `selftest_ignition_scenes.py`): `all_off_breaks_vanilla_fire`, `blast_still_handled`, `embers_ride_on`, `equipment_dead`, `hot_wall_coupled`, `orders_broken`, `renderer_only_air`, `shimmer_display_only`.

## 11. dn_fire_rules (Ignition 0.2.0)

Command: `python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_fire_rules` (its bay of the quiet range, staged by `src/RimMandrake/Ignition/scenes/range_scenes.py`)

Three steady/ordinary-wind move-in & part-two stations side by side on one 200 x 200 map:
- `sc_foam_path_through_fire` (`foam_path_through_fire`): PASS when `staged_equipped`, `foamed_path`, `reached_and_returned`, `unburned` all PASS; FAIL if carrier does not foam, fails to cross/return, or takes burn injury.
- `sc_fire_sense` (`fire_sense`): PASS when `staged_hungry`, `stepped_off_fire`, `wall_shields`, `ate_before_fire_duty` all PASS; FAIL if exposed pawn stays in fire, walled pawn flees across wall, or hungry colonist starves on fire duty.
- `sc_fire_start_mark` (`fire_start_mark`): PASS when `marks_placed`, `mark_lightning`, `mark_blast`, `mark_device`, `three_distinct_texts` all PASS; FAIL if fewer than 3 marks appear or cause text is missing/indistinct.

## 12. dn_ash_storm (Ignition 0.2.0)

Command: `python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_ash_storm` (its bay of the quiet range, staged by `src/RimMandrake/Ignition/scenes/range_scenes.py`)

Alone because the ash fall is map-wide:
- `sc_ash_storm` (`ash_storm`): PASS when `storm_on`, `path_buried`, `roof_clear`, `mound_A`, `mound_B`, `roofed_R_loose`, `sweep_A`, `sweep_B` all PASS; FAIL on absent storm, roof leak, missed burial, or lost/duplicated sweep.

## 13. dn_each_effect_once (Ignition 0.2.0)

Command: `python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_each_effect_once` (its bay of the quiet range, staged by `src/RimMandrake/Ignition/scenes/range_scenes.py`)

Alone on the joint list (Ignition + Explosive Knockback + Baroque Biomes/Pyrelands):
- `sc_each_effect_once` (`each_effect_once`): PASS when `one_blast_smoke`, `one_wall_soot`, `one_floor_soot`, `one_pawn_soot` all PASS; FAIL when any effect is doubled or missing.

## Additional member in dn_turn_north (Ignition 0.2.0)

- `sc_incoming_fire_upwind` (`incoming_fire_from_upwind`): PASS when `upwind_east_wind`, `blocked_upwind_waits`, `turned_wind_north_upwind` all PASS; FAIL if blocked upwind lights downwind fuel, warning target mismatches lit cell, or wind turn is ignored.



## Ember look: bar `ember_look` (his look of 11:00 AM PST 2026-12-15; locked on OWNER:1797374280916451891)

His words, 11:00 AM PST 2026-12-15 (S20261215T190049Z-2816): "As far as the animated embers outside yourself. Those are
superb! I can't read any lighting or smoke in them in the surrounding area at all. Not clear if that's the gif or not. I
would have expected the campfire to have a ring of light around it to some degree." The bar: in the game, embers look and
move as the mock-ups he approved (`src/RimMandrake/Ignition/ember_mockup.py`), from the sources of his rulings of 9:54 AM
and 10:57 AM PST 2026-12-15, and the campfire's light and smoke show around them. Locked on his event
OWNER:1797374280916451891 (the 28th locked bar of 0.2.0); its words for the judge are the `ember_look` node of
`design/concepts/Ignition/record.json`, and its deciders in `version/test_table.json` are T_EMBER_LOOK_OFFLINE,
T_EMBER_MOVES_SMOOTHLY and the look sc_ember_look. The matrix names its two offline checks; its live part is that look,
decided by a fresh judge beside the game (`judge_beside.py look Ignition live_game --scene ember_look`), which no dense
scenario runs and which live_plan.py's matrix cannot name (a scenario runs only live_* checks of the test table).

What it stages: on Ignition's `small_list.json`, a lit campfire on the Jawa sand with dry grass downwind, at day and at
night, in calm and in a held wind (gust, then gale); a campfire in a closed roofed room under the same gale; a lit torch
lamp, a lit brazier, a burning pawn, and a lit fueled stove beside them. Readings by `scene.py` reads of the map component
(`emberShow.Arcs`, `emberShow.Duds`, `emberShow.Touchdowns`, `emberLitTick`, `emberLandTick`; `emberShow.Count` is a property that the reviewed read list refuses) and captures; a fresh judge beside the game
(`judge_beside.py`) gets the captures, his words and his reference picture.

| row | PASS reading | FAIL reading |
|---|---|---|
| `calm_none_land` | 1200 ticks of true calm: the campfire's embers rise and wink out; `emberShow.Touchdowns` rises by 0 and no cell is ember-lit | a touchdown or an ember-lit cell in calm |
| `wind_some_land` | 1800 ticks of held gust or gale with dry grass downwind: `emberShow.Touchdowns` rises by 1 or more, and fewer touchdowns than kernel flight ends (many wink out) | no touchdown while grass at risk lies downwind (UNDECIDED when no grass cell was at risk), or every flight touches down |
| `landing_truthful` | every ember-lit grass cell has an ember touchdown no later than its lighting (`emberLandTick` <= `emberLitTick`) | an ember-lit cell with no touchdown before it |
| `indoors_no_wind` | the closed room's campfire in the gale: every drawn ember stays within 1.6 cells of the fire across the wind and none touches down | an indoor ember drawn more than 1.6 cells downwind of its fire, or an indoor touchdown |
| `sources_by_his_rulings` | the torch lamp, the brazier and the burning pawn each show drawn embers within 2 cells of them; the fueled stove shows none | a ruled source with no embers, or embers from the stove |
| `judge_reads_the_look` | the fresh judge, given the captures, his words and his reference picture, finds glowing orange bits with a hot core and soft glow, a short streak, pale smoke on most, readable at day and at night against lit and unlit ground, and the campfire's ring of light and its smoke shown | the judge names a fault a player would notice and mind: green, dim red or white dots, a jump, embers lost at night or on the lit ground, or no light ring or smoke at the campfire |

Observed, not counted (the bar is not locked): `src/RimMandrake/Ignition/northstar/ember_look.py` on Steve1 at f8a0e9bad2,
2026-12-15 12:11 PM PST [measured], on the Ignition small list, the build of 343984495194 (the save
`IGNITION_EMBER_LOOK_20261215_B`). 600 ticks per phase, readings cumulative:

| phase | Arcs | Duds | Touchdowns | ember-lit tuft cells | ember-lit cells round the closed room | ember-lit START tuft cells |
|---|---|---|---|---|---|---|
| day calm | 0 | 0 | 0 | 0 | 0 | 0 |
| day gale | 3 | 8 | 3 | 0 | 0 | 0 |
| night calm | 3 | 8 | 3 | 0 | 0 | 0 |
| night gale | 7 | 17 | 7 | 0 | 0 | 0 |
| muffalo lit (+150) | 8 | 20 | 8 | 0 | 0 | 0 |

So `calm_none_land` reads PASS (no touchdown in either calm phase); `wind_some_land` reads PASS (8 touchdowns in the gale,
each arc with 2 or 3 duds that wink out); `landing_truthful` has no ember-lit cell to read (each of the 8 landing rolls
missed: the kernel's chance is 1 - exp(-0.95 heat^4 flammability), low for a campfire's ember), so it stays UNDECIDED.
The captures (day and night, calm and gale): the embers rise and wink out in calm, streak downwind in the gale, rise
straight up inside the closed room, come from the torch lamp, the brazier and the burning muffalo and not from the fueled
stove, and the campfire's warm ring of light shows at night. The fresh judge's reading is `judge_reads_the_look`.

Judged, counted: the fresh judge beside Steve3, 2026-12-15 4:08 PM PST [measured], look `LOOK-Ignition-live_game-1-3d5244`
(sealed; `version/judge_looks/verdicts.jsonl`) at 2ebc6bc0c9b0, the build of 343984495194, on the Ignition small list
(17 mods): **PASS** for `ember_look` (verdict POLISH: passed, four polish lines in `version/polish.md`, no refusal). The look
was staged from the save `IGNITION_EMBER_LOOK_20261215_C` (staged by `northstar/ember_look.py` on Steve3's stage save,
station corner (1,1)) by `northstar/ember_look_judged.py` in five phases, each earlier one sealed by `judge_beside.py
capture`: catch (the save at night in the gale, the AFTER muffalo lit, played in 4-tick steps until an ember lit a catch
tuft), day_calm, day_gale, night_calm, then the look at night in the gale; screen captures at 48 px per cell. Readings of
that run: the catch phase lit tuft cell (12,31) by an ember landing at tick 43300 (emberLitTick = emberLandTick, no direct
spread); the staging run lit (12,33) at tick 43240 the same way after 1024 ticks of a one-cell grass fire in the gale (a
campfire's ember lands too cool to light grass: its chance is about 0.002 at hearth heat 0.2, so the catch station is a
grass fire across a 3-cell bare break, as in sc_embers); the muffalo's attached fire launched 3 flights in the last 150
ticks (emberLaunchedAttached 19 to 22); the touchdown count did not rise in night calm (7 to 7). So `landing_truthful`
reads PASS on its two ember-lit cells, and `judge_reads_the_look` reads PASS. Three earlier looks decided nothing and their
causes were repaired: d69cb4 COULD NOT LOOK (the artboard capture drew no thing and no light, the map that ember_look.py
leaves paused listed no thing, one frame stood for every phase), f0bf32 REFUSED as a TEST FAULT (the muffalo was not lit
after the load: the save's spent AttachFire fixture lit nothing), and a SITE stop (the Greentide stage tile's conditions
and a frozen queued incident, now declared in the scene contract).


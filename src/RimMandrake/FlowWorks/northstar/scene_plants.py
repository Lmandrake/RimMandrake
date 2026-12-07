#!/usr/bin/env python3
"""Known-bad states that a live FlowWorks check stages through the bridge on purpose: every one is OFF on the build.

A live check cannot be proved red by a fault planted in the mod's C# or XML from this tree: the game loads only the deployed
build (judge_certificate.red_seen refuses such a plant). What a check CAN be shown is the bar's own red, staged in the game:
the gate that never lifts, the cover with no spikes under it, the slime canal that is only water. Each name below switches one
of those on. A red proof (`maturation.py red-seen FlowWorks <test> --patch <patch>`) plants a name in PLANTS with a one-line
patch to this file, which the check reads and which is not the check's own file; the check must then read FAIL.

    PLANTS          the names switched on (empty on the build: a non-empty set here is a planted fault, never a ship state)
    on(name)        True when the name is planted

Names (each check prints the plant it staged in its row detail):
    sluice_nolift       live_sluice_panel_seal.py step (c): the sluice stays lowered (bar sluice_drains_on_command's red:
                        "opening the gate changes its sprite but the moat stays full")
    pit_no_spikes       extensions.py pit_cover_fall: no spikes under the woven cover (bar covered_pit_springs' red: the
                        occupant falls and nothing stabs it)
    slime_is_water      extensions.py slime_slip slime_crossing_is_slow: the slime corridor holds water (bar
                        slime_holds_the_crossing's red: "a pawn walks straight through the slime canal at water speed")
    dig_finds_nothing   extensions.py dig_finds cut_turns_up_local_find: digFindsEnabled is held off through the forced cut
                        (bar inv_quarry's red: "digging uncovers nothing": the cut lands, no find)
    one_network_hose_laid
                        concept_scenes.py scene_one_network ONE_dropped_hose_moves_nothing: the hose stays laid where the
                        scene drops it (bar no_impossible_plumbing's red: liquid still moves through a hose that is not
                        connected)
    refill_rain_stops   concept_scenes.py scene_source_refills SRC_refill_visible: the rain stops (Clear, locked) once the
                        pond first reads water (bar source_pays_and_refills' red: the emptied pond never refills further)
    rain_moat_roofed    concept_scenes.py scene_rain_fills_moat RFM_open_rises_heavy_and_black: the moat squares are roofed
                        before the rain (bar rain_fills_open_moat_and_tank's red: the open moat does not rise in rain)
    intake_no_pump      concept_scenes.py scene_pool_intake_lift: rig A is built with no pump (bar pool_intake_feeds_pump's
                        red: the intake feeds nothing, the pool does not fall, the tank does not fill, no lift stop)
    psg_catch_drained   concept_scenes.py scene_pump_station_gain PSG_no_liquid_made: rig R's north catch is emptied by the
                        dev act halfway through the windows (the forbidden effect: liquid lost outside the claim)
    film_off            scene_canal_film_crops: the canal film switched off (bar canal_film_crops_drink's red: no damp bank)
    picker_off          scene_two_liquids_one_network: liquidPickerEnabled off (bar set_liquid_per_tank_and_outlet's red)
    panel_no_monitor    scene_network_panel: the central monitor is never built (bar monitor_opens_network_panel's red)
    gauge_off           scene_tank_gauges: tankGaugeEnabled off (bar tank_side_shows_fill_and_liquid's red: no gauge)
    pit_depth_flat      concept_scenes.py scene_pit_depth_look: the three pits dug to one depth (bar pit_depth_reads_beside_pawn's red:
                        a deeper pit does not read deeper from its walls, shade and floor)
    fountain_one_liquid concept_scenes.py scene_fountain_liquids: the tank stays water whatever liquid the scene asks for (bar
                        fountain_liquid_reads_by_motion's red: two liquids jet with the one motion)
    fountain_motion_stays_on
                        concept_scenes.py scene_fountain_liquids: the fountain's motion switch is left on where the scene turns it off
                        (the same bar's red: no painted picture with motion off)
    works_rebuilt_elsewhere
                        concept_scenes.py scene_works_rebuild_turn: the final rebuild lands one square from its ruin (bar
                        works_on_approved_footprints' red: the rebuild does not stand on its own cells)
    steel_span_no_railing
                        concept_scenes.py scene_steel_span_pawn: the span the pawn crosses is built with no railing (bar
                        steel_bridge_pawn_planted's red: no near railing covers the pawn's legs)
    switch_left_on      concept_scenes.py scene_every_switch_off: no switch is flipped off (the switches stay as shipped: on), so the staged rig keeps
                        its work (bar feature_switches_plain_by_conditions' red: FlowWorks work still runs with the switches off)
    bodies_on_dry       scene_hidden_body_sign: the human and animal corpses lie on dry ground, not under tar (bar
                        hidden_body_shows_still_sign's state known bad: no corpse under the opaque liquid)

concept_scenes.py also takes `--plant <name>` (repeatable) to switch a name on for one run without editing this file.
"""
PLANTS = frozenset()
KNOWN = ("sluice_nolift", "pit_no_spikes", "slime_is_water", "dig_finds_nothing", "one_network_hose_laid",
         "refill_rain_stops", "rain_moat_roofed", "intake_no_pump", "psg_catch_drained",
         "film_off", "picker_off", "panel_no_monitor", "gauge_off", "bodies_on_dry",
         "pit_depth_flat", "fountain_one_liquid", "fountain_motion_stays_on", "works_rebuilt_elsewhere",
         "steel_span_no_railing", "switch_left_on")


def on(name):
    if name not in KNOWN:
        raise KeyError("scene_plants: unknown plant %r (known: %s)" % (name, ", ".join(KNOWN)))
    return name in PLANTS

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
"""
PLANTS = frozenset()
KNOWN = ("sluice_nolift", "pit_no_spikes", "slime_is_water", "dig_finds_nothing", "one_network_hose_laid")


def on(name):
    if name not in KNOWN:
        raise KeyError("scene_plants: unknown plant %r (known: %s)" % (name, ", ".join(KNOWN)))
    return name in PLANTS

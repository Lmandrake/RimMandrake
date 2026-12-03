"""surface_ext_whole.py -- the names the `whole` scene group (sc_ash, sc_whole_fire, sc_air_and_escape) adds to the runtime
surface. surface.py folds these in; the page make_surface_page.py writes lists them with the core names.

Fixtures here are dev-only Ignition buildables like the core ones (surface.py FIXTURES): each drives the mod through a
public entry point on a stated schedule, counted from the tick it is placed. The roof fixtures are staging aids only:
the station clean removes roofs and the scene library has no roof verb.
"""

MAP_FIELDS = {
    "ashPathCost": "int[] map-sized: the path cost the cell's ash adds now, as added to the native path grid (0 none)",
    "ashHidesPlant": "bool[] map-sized: the plant in the cell is drawn hidden under ash now (the ash is deeper than that "
                     "plant shows through)",
}

DEFS = {
    "RM_SweepAsh": "JobDef: a pawn sweeps the ash off the target cell (ash only; sand and snow keep their depth)",
}

FIXTURES = {
    "RM_IgnitionFixture_AshPlumeWhole": "registers a declared ash fall (AshAndBurn) from a point column at its own cell, "
                                        "from placement to +6000: the lofted ash drifts with the local wind and settles "
                                        "downwind; nothing after +6000",
    "RM_IgnitionFixture_RainWhole": "forces the map weather to vanilla Rain from placement to +4000 through the native "
                                    "weather decider (Ignition reads it as ordinary rain), then releases it",
    "RM_IgnitionFixture_RoofLaneWhole": "on placement roofs (RoofConstructed) the 5 x 3 rect centred on its own cell; it "
                                        "registers nothing in Ignition and does not block movement",
    "RM_IgnitionFixture_RoofRoomWhole": "on placement roofs (RoofConstructed) the 7 x 7 rect centred on its own cell; it "
                                        "registers nothing in Ignition and does not block movement",
    "RM_IgnitionFixture_SandCacheWhole": "on placement lays vanilla sand of depth 1.0 on the 3 x 3 rect centred on its own "
                                         "cell, registers that rect as a Moving Dunes sand field, and buries the loose "
                                         "stack on the cell directly north of it through Moving Dunes' public burial (one "
                                         "RM_Dunes_BuriedCache then holds that same stack); nothing after placement",
    "RM_IgnitionFixture_WetFuelWhole": "soaks the fuel in the 5 x 3 rect centred on its own cell as a rain leaves it, "
                                       "through Ignition's public fuel-wetness entry point, from placement to the end of "
                                       "the scene; lays no water and changes no weather",
    "RM_IgnitionFixture_EmberLandWhole": "at +600 after placement lands ONE ember on its own cell through Ignition's "
                                         "public ember-landing entry point (a flight from the cell 6 to its west); it "
                                         "launches nothing else",
}

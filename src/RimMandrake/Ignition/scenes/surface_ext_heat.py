"""surface_ext_heat.py -- the heat group's additions to the runtime surface (scenes sc_hot_wall, sc_red_sun, sc_shimmer,
sc_blast, sc_settings). surface.py folds this file in; a name here is a promise the build keeps exactly as surface.py's.

Every fixture is a dev-only buildable in Ignition's Defs/Fixtures/ that registers through the PUBLIC entry point its
contract names (contracts.md), never through a live write. Ticks in a schedule count from the fixture's placement.
"""

MAP_FIELDS = {
    # hot wall (bar hot_wall)
    "wallHotCue": "float[] map-sized: the drawn local hot-face cue (glow) on the wall standing in the cell, 0 none",
    "wallLitTick": "int[] map-sized: the tick heat conducted through a wall lit the fuel in this cell, -1 never",
    # shimmer and red sun (bars shimmer, red_sun)
    "directSun": "float[] map-sized: the Direct Sun Ignition reads on the cell now (0 shaded or night .. 1 full sun)",
    "sourceHeat": "float[] map-sized: the heat Ignition reads at the cell from a hot surface or a hot source standing in it "
                  "(fire, powered stove or smelter, a declared HeatSource), 0 cold",
    "waterTint": "float[] map-sized: the warm tint (0 clear .. 1 full red) the water surface in the cell is drawn with now",
    # blast aftermath (bar blast)
    "flashEvents": "int: flammable liquid and combustible gas flash events handled since load (cumulative, one per event "
                   "identity)",
    # blast soot (bars blast_show_soot_on_things, blast_show_soot_on_pawns; Ignition 0.2.0)
    "sootLevel": "int[] map-sized: the blast soot the building or built floor in the cell wears now (0 none, 1 smudged, "
                 "2 charred; RM_SootKernel.Level)",
    "pawnSoot": "int[] map-sized: ticks of blast soot left on the living pawn standing in the cell, 0 none (refreshed at "
                "each soot weathering pass, every 250 ticks, and at each blast)",
    # ash storm (bar ash_storm; Ignition 0.2.0)
    "ashStormNow": "bool: a map-wide ash fall blows in a hard wind now (RM_AshStormKernel.IsStorm)",
}

COMPS = {
    "RM_CompHeatExposure": {   # on every pawn that can feel heat (race patch)
        "radiant": "float: the radiant wall heat on the pawn now (0 none)",
        "stress": "float: the wall-caused heat stress on the pawn now (0 none)",
    },
    "RM_CompPushConsumer": {   # on RM_IgnitionFixture_PushConsumer only
        "received": "int: hot-blast push notices this declared push consumer received (cumulative, after deduplication)",
    },
}

DEFS = {}

FIXTURES = {
    # blast (bar blast): every notice carries an event identity; "radius" is the notice's declared reach in cells
    "RM_IgnitionFixture_HotBlastRadiusSix": "on placement broadcasts ONE hot blast notice (AirWave, hot) of radius 6 at its cell "
                                     "with a fresh event identity, sent twice with that identity (deduplication)",
    "RM_IgnitionFixture_HarmlessBlast": "on placement broadcasts ONE harmless (not hot) blast notice (AirWave) of radius 6 "
                                        "at its cell with a fresh event identity",
    "RM_IgnitionFixture_VanillaBomb": "on placement sets off one vanilla Bomb explosion (GenExplosion.DoExplosion) of radius "
                                      "3.9 and damage 12 at its cell: every mod that hears Explosion.StartExplosion hears it",
    "RM_IgnitionFixture_CameraHere": "on placement jumps the camera to its cell (a look aid for a mod that draws only in view)",
    "RM_IgnitionFixture_BlastReplay": "on placement re-broadcasts the last hot blast notice the map handled, with that "
                                      "notice's own event identity (the load-replay stand-in)",
    "RM_IgnitionFixture_LiquidFlash": "on placement declares a flammable liquid pool on its cell and flashes it once "
                                      "(one flash notice with a fresh event identity)",
    "RM_IgnitionFixture_GasFlash": "on placement declares a combustible gas cloud of radius 2 at its cell and flashes it "
                                   "once (one flash notice with a fresh event identity)",
    "RM_IgnitionFixture_InertGasSpark": "on placement releases an UNDECLARED gas cloud of radius 2 at its cell and sends a "
                                        "spark (an ignition notice) into it at +60",
    "RM_IgnitionFixture_PushConsumer": "a declared push consumer (the Explosive Knockback stand-in, RM_CompPushConsumer) "
                                       "that counts the hot-blast push notices reaching its cell",
    # shimmer and red sun
    "RM_IgnitionFixture_ShadeCanopy": "a 5x5 canopy centred on its cell that registers its footprint as shaded through the "
                                      "light contract (Direct Sun 0 under it) while it stands; it lays no heat",
    "RM_IgnitionFixture_HotGround": "a declared HeatSource (IgnitionLaw) of kind surface that makes the 3x3 ground centred "
                                    "on its cell a hot surface while it stands; no flame, no light, no smoke",
    "RM_IgnitionFixture_HeatPulse": "a foreign declared HeatSource (IgnitionLaw) hot from placement to +2400, cold after",
    "RM_IgnitionFixture_PallScript": "a declared Overhead SmokeSource of material Tar over 61 x 61 cells (centred), a broad "
                                     "pall aloft: no output +0..+900, low output +900..+2400, high output +2400..+4800, no "
                                     "output from +4800 (the pall disperses)",
    "RM_IgnitionFixture_SmokyWeatherHeld": "registers the nominal smoky-weather trigger through the Fire Weather contract "
                                           "from placement and holds it while it stands; it lays no smoke",
}

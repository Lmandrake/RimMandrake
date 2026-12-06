"""surface_ext_fire.py -- the fire group's additions to surface.py (scenes sc_fire_edge, sc_embers, sc_fire_weather,
sc_fire_orders, sc_black). surface.py folds these in; a name defined twice with other text is refused.

Every per-cell field is map-sized and read at a cell ([x,z]), so a scene never converts the mod's absolute cell indices
except for emberLitSource (sc_embers converts it through a staged anchor's position).
"""

MAP_FIELDS = {
    # fire: what lit a cell and how (fire_edge records direct spread apart from ember touch-down)
    "litTick": "int[] map-sized: the tick a fire first stood on the cell, whatever lit it (spread, ember, order, rag, "
               "declared source, a placed vanilla Fire), -1 never",
    "spreadLitTick": "int[] map-sized: the tick the moving front's DIRECT spread from a neighbouring burning cell lit this "
                     "cell, -1 never (an ember landing is emberLitTick, never this)",
    "spreadSourceX": "int[] map-sized: the map x coordinate of the burning cell that supplied spreadLitTick, -1 unknown",
    "fireNow": "bool[] map-sized: a fire stands on the cell now (a vanilla Fire, or a declared fire Ignition runs at any "
               "height of the cell)",
    "wetness": "float[] map-sized: the fuel wetness the IgnitionLaw eligibility reads at the cell now, 0 dry .. 1 soaked",
    # fire weather: the column per cell (columnStrength/X/Z are the one strongest column)
    "loft": "float[] map-sized: the upward loft of fire-weather columns over the cell now, 0 none",
    # embers, per cell (no flight list: a scene reads where flights are, not their ids)
    "emberOver": "int[] map-sized: ember flights aloft over the cell now",
    "emberDriftX": "float[] map-sized: the mean ground-plane velocity x (cells per tick) of the flights aloft over the cell "
                   "now, 0 when none",
    "emberDriftZ": "float[] map-sized: the mean ground-plane velocity z (cells per tick) of the flights aloft over the cell "
                   "now, 0 when none",
    "emberLaunchedFrom": "int[] map-sized: ember flights launched from a fire on this cell since load (cumulative)",
    "emberReach": "float[] map-sized: the ground distance in cells from this cell to the touch-down of the LATEST resolved "
                  "flight launched from it, 0 none yet",
    "emberLandTick": "int[] map-sized: the tick of the latest ember touch-down on this cell, -1 never",
    "emberLandCount": "int[] map-sized: ember touch-downs on this cell since load (cumulative, each flight counted once)",
    "emberLaunchedAttached": "int: ember flights launched from fires attached to things (a burning pawn) since load",
    # deliberate ignition (fire_orders): a refusal is visible and is stored at the cell the order aimed at
    "refusedTick": "int[] map-sized: the tick Ignition last showed a visible refusal of a fire order (light, rag) aimed at "
                   "this cell, -1 never",
    "refusedReason": "int[] map-sized: that refusal's plain reason: 0 unreachable, 1 wet, 2 not fuel; -1 none",
    "litFromDX": "int[] map-sized: when a light-fire order lit this cell, x of the lighting pawn's cell minus this cell's x; "
                 "0 when no order lit it",
    "litFromDZ": "int[] map-sized: when a light-fire order lit this cell, z of the lighting pawn's cell minus this cell's z; "
                 "0 when no order lit it",
    "deckLitTick": "int[] map-sized: the tick a fire first stood on a declared deck's surface over the cell (deck height), "
                   "-1 never",
    "spillLitTick": "int[] map-sized: the tick a declared liquid fuel spill on this cell (at its real height or depth) was "
                    "lit through the IgnitionLaw, -1 never",
    # the black (bar black): Ignition's shared route read
    "blackSafe": "bool[] map-sized: the shared read now: the cell is spent ground (burned) that is cool, breathable and "
                 "connected to open ground, so a fleeing pawn may choose it",
    # Ignition 0.2.0: foam path, fire sense, incoming fire from upwind, fire-start mark
    "foamCastsStarted": "int: automatic firefoam sprayer casts started on this map since load (cumulative)",
    "fireSenseSteps": "int: step-away-from-fire jobs issued by Fire sense on this map since load (cumulative)",
    "incomingLitX": "int: map x of the latest incoming fire lit through the safe-ignition query, -1 none",
    "incomingLitZ": "int: map z of the latest incoming fire lit through the safe-ignition query, -1 none",
    "incomingWarnX": "int: map x the latest incoming fire warning points at, -1 none",
    "incomingWarnZ": "int: map z the latest incoming fire warning points at, -1 none",
    "incomingWaited": "int: incoming fire queries that waited for lack of a safe upwind edge since load (cumulative)",
    "fireStartMarksPlaced": "int: fire-start marks placed on this map after large fires since load (cumulative)",
}

DEFS = {
    "RM_WetGround": "JobDef: a pawn wets the target cell's ground fuel with water (the supported water action: firebreak "
                    "preparation, or suppression of an exposed native grass or wood fire)",
    "RM_IgnitionFirefoamSprayer": "ThingDef: handheld firefoam sprayer that foams fire along a carrier's path (bar foam_path_through_fire)",
    "RM_IgnitionStepAwayFromFire": "JobDef: a person steps clear of fire that reached or is about to reach them (bar fire_sense)",
    "RM_FireStartMark": "ThingDef: selectable scorched mark at the start cell of a large fire naming what lit it (bar fire_start_mark)",
}

FIXTURES = {
    "RM_IgnitionFixture_RoofEightByTwelve": "on placement lays a constructed thin roof over the 8 x 12 cells (x by z) whose "
                                       "south-west corner is 2 cells north of the fixture (dx 0..7, dz 2..13); a staging aid, "
                                       "the stage verb takes roofs off",
    "RM_IgnitionFixture_CoolSmoke": "a declared SmokeSource of material OrdinaryFire at heat 0 that emits over the 8 x 12 "
                                    "cells (x by z) centred on itself from placement while it stands: a broad smoke source "
                                    "that is not hot",
    "RM_IgnitionFixture_SoakCell": "on placement applies the public wetting action (IgnitionLaw wetness 1, what RM_WetGround "
                                   "gives) once to the one cell 2 south of the fixture (dz -2)",
    "RM_IgnitionFixture_SoakTwoSquare": "on placement applies the public wetting action (wetness 1) once to the 2 x 2 cells whose "
                                  "south-west corner is 1 north of the fixture (dx 0..1, dz 1..2)",
    "RM_IgnitionFixture_AttachFire": "on placement attaches one vanilla Fire, once, to the pawn standing 2 cells south of the "
                                     "fixture (dz -2): a native attached source",
    "RM_IgnitionFixture_BurnQuery": "from placement asks the public safe-ignition query (MovingFire, the Pyrelands Burn "
                                    "entry) for the 9 x 9 cells centred on itself every 250 ticks until a fire takes, then "
                                    "stops; the fire it announces is the one that took",
    "RM_IgnitionFixture_WindScript_EdgeDay": "registers weather forcing through the Wind contract, from placement: true "
                                             "calm until +1800; ordinary wind toward bearing 0 +1800..+6000; a hard dry "
                                             "gale toward bearing 0 +6000..+7800; ordinary toward bearing 0 +7800..+9600; "
                                             "ordinary toward bearing 90 from +9600",
    "RM_IgnitionFixture_WindScript_Ramp": "registers weather forcing through the Wind contract, from placement: true calm "
                                          "until +1800; toward bearing 0 the strength rises linearly from 0 at +1800 to the "
                                          "hard-gale strength at +5400; hard gale toward bearing 0 held after",
    "RM_IgnitionFixture_SpillFuel": "a declared liquid fuel spill (IgnitionLaw declared liquid, eligible when dry) on its "
                                    "own cell at ground height",
    "RM_IgnitionFixture_SpillFuelWet": "the declared spill of RM_IgnitionFixture_SpillFuel, wetted at placement by the "
                                       "public wetting action (wet, not submerged)",
    "RM_IgnitionFixture_SpillSubmerged": "the declared spill of RM_IgnitionFixture_SpillFuel under standing water that "
                                         "submerges it (the same-cell combustion veto)",
    "RM_IgnitionFixture_SpillFloating": "a declared liquid fuel spill whose declaration states that water does not "
                                        "suppress its fire (a floating fuel), on its own cell at ground height",
    "RM_IgnitionFixture_SpillInert": "a declared liquid spill that is not fuel (IgnitionLaw: inert, never eligible) on its "
                                     "own cell at ground height",
    "RM_IgnitionFixture_DeckSpill_Grated": "a declared grated deck (IgnitionLaw deck height) over the 3 x 3 cells centred on "
                                           "itself, with no fuel on the deck, and a declared dry liquid fuel spill "
                                           "(RM_IgnitionFixture_SpillFuel's declaration) on the ground directly below the deck's "
                                           "centre cell: fire and burning debris pass down through the grating",
    "RM_IgnitionFixture_DeckSpill_Solid": "RM_IgnitionFixture_DeckSpill_Grated with a solid deck at the same height: the "
                                          "vertical path is blocked",
    "RM_IgnitionFixture_DeclaredIgniter": "a declared device source (IgnitionLaw, hot) that submits one fire attempt at the "
                                          "cell 1 east of it at +300 after placement",
    "RM_IgnitionFixture_DeclaredIgniterInert": "the device of RM_IgnitionFixture_DeclaredIgniter declared inactive (heat "
                                               "0); submits the same attempt at +300",
    "RM_IgnitionFixture_UndeclaredIgniter": "submits the same attempt as RM_IgnitionFixture_DeclaredIgniter at +300 with no "
                                            "source declaration (an absent declaration)",
    "RM_IgnitionFixture_LightningFire": "on placement lights a fire on its cell with cause lightning (bar fire_start_mark)",
    "RM_IgnitionFixture_HungryColonist": "on placement marks its 7x7 rect in the home area and lowers the colonist on its "
                                         "cell to urgently hungry so meal-before-fire-duty can be tested (bar fire_sense)",
}

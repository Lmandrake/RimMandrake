"""surface_ext_air.py -- the air group's additions to the runtime surface (scenes sc_plumes, sc_shelter, sc_breathing,
sc_cover, sc_fan). surface.py folds these in; each name here is a promise the build keeps exactly as written, and
design/concepts/Ignition/version/runtime_surface.md carries it (make_surface_page.py). Only what a check row reads is here.
"""

MAP_FIELDS = {
    # layers and hazard (plumes, shelter, breathing)
    "smokeUnderDeck": "float[] map-sized: smoke density in the under-deck layer below a deck standing over the cell (0 where "
                      "no deck stands)",
    "smokeRoofLayer": "float[] map-sized: smoke density in the roof layer (the air just under the roof) of the room store the "
                      "cell belongs to; 0 for an unroofed cell",
    "hazardHead": "float[] map-sized: the harmful breathing-height exposure the cell charges a breathing pawn now (smoke and "
                  "harmful gas, after the one-sample union; native BlindSmoke adds nothing), 0 clean",
    "portShare": "float[] map-sized: the exchange share the room kernel gives the port standing in the cell now (door, wall "
                 "breach, chimney, smoke hole, roof vent); 0 a shut port; -1 the cell holds no port",
    "ignitionTick": "int: Find.TickManager.TicksGame at the map component's last tick (the tick a read sees)",
    # native gas identity (fan)
    "gasBlindSmoke": "float[] map-sized: the native GasGrid density of BlindSmoke at the cell, read through the native adapter "
                     "(vanilla's own store, never an Ignition copy), 0 none",
    "gasToxGas": "float[] map-sized: the native GasGrid density of ToxGas at the cell, read through the native adapter, 0 none",
    "gasRotStink": "float[] map-sized: the native GasGrid density of RotStink at the cell, read through the native adapter, "
                   "0 none",
    "gasDeadlifeDust": "float[] map-sized: the native GasGrid density of DeadlifeDust at the cell, read through the native "
                       "adapter, 0 none",
    # outcomes (breathing)
    "breathDeathsSmoke": "int: pawns that died on this map since load with an open breathing episode whose fatal exposure was "
                         "smoke (cumulative)",
    "breathDeathsGas": "int: pawns that died on this map since load with an open breathing episode whose fatal exposure was "
                       "harmful gas (cumulative)",
}

COMPS = {
    "RM_CompBreathingWatch": {   # the air group's fields; this comp rides every pawn, so a lungless pawn reads, never errors
        "lungless": "bool: the pawn has no lungs that take a dose (a mechanoid and the like); its dose stays 0",
        "breathProtection": "float: the fraction of the lung dose the pawn's worn gear stops now, 0 none",
        "eyeProtection": "float: the fraction of the eye irritant the pawn's worn gear stops now, 0 none",
        "collapseTick": "int: the tick the pawn first reached stage 4 (collapse) in its current or last episode, -1 never",
        "lastAvoidTick": "int: the tick the pawn's own AI last changed its job to avoid or leave smoke or gas, -1 never",
    },
    "RM_CompShotWatch": {   # on every pawn and turret that shoots; written by Ignition's postfixes on the vanilla paths
        "lastSmokeFactor": "float: the one smoke factor Verse.ShotReport.HitReportFor applied on this shooter's last report "
                           "(native BlindSmoke and Ignition smoke unioned, never multiplied); 1 a clear line",
        "lastSmokeSource": "int: what obscured the last report's line: 0 clear, 1 native BlindSmoke only, 2 Ignition smoke only, "
                           "3 both",
        "lastHitChance": "float: the last report's total hit chance after every factor (the number the preview shows)",
        "lastReportTick": "int: the tick of the last shot report for this shooter, -1 never",
        "acquiredTargetIdNumber": "int: the thingIDNumber of the target AttackTargetFinder.BestAttackTarget last returned for "
                                  "this searcher, -1 none found",
        "lastSearchTick": "int: the tick of this searcher's last BestAttackTarget call, -1 never",
        "lastSearchGasBlockable": "bool: the last search carried TargetScanFlags.LOSBlockableByGas",
        "lastFoundTargetIdNumber": "int: the thingIDNumber of the last target any BestAttackTarget call returned for this "
                                   "searcher (kept when later searches find none or the target dies), -1 never found",
        "lastFoundTick": "int: the tick of the last BestAttackTarget call that returned a target for this searcher, -1 never",
    },
    "RM_CompAirFixture": {   # on every air-group fixture below
        "applied": "bool: the fixture's placement effect took (its roof is laid, its source or bank registered, its gas "
                   "released)",
        "releasedTick": "int: the tick its finite release ended (the source adds nothing after it), -1 still emitting or "
                        "never finite",
    },
}

DEFS = {
    "RM_Chimney": "ThingDef: a chimney a player builds in a roofed room; while it stands the room vents through it (a room "
                  "port: portShare > 0 at its cell)",
    "RM_SmokeHole": "ThingDef: a smoke hole a player opens in a roofed room's roof; while it stands the room vents through it "
                    "(a room port: portShare > 0 at its cell)",
    "RM_SmokeGoggles": "ThingDef: eye-only smoke goggles (apparel on the eyes, no breath seal): eyeProtection > 0, "
                       "breathProtection 0",
}

_GAS_PUFF = ("on placement releases one finite native %s amount at its cell through the native gas adapter (vanilla "
             "GasUtility) over 60 ticks, then adds nothing (RM_CompAirFixture.releasedTick)")
_GAS_HOLD = "keeps native %s at its cell topped up through the native gas adapter from placement while it stands"

FIXTURES = {
    "RM_IgnitionFixture_RoofFiveSquare": "on placement lays a constructed thin roof over the 5x5 cells whose south-west corner is its "
                                  "own cell (the scene library has no roof verb); RM_CompAirFixture.applied",
    "RM_IgnitionFixture_SmokeBank": "a declared SmokeSource (material OrdinaryFire) holding a 3x3 head-height bank centred on "
                                    "its cell at one constant emission from placement while it stands",
    "RM_IgnitionFixture_SmokeBank_Shift": "as RM_IgnitionFixture_SmokeBank, and at +1500 its 3x3 footprint moves 4 cells toward "
                                          "its rotation's facing, held there while it stands",
    "RM_IgnitionFixture_SmokeBank_Overhead": "a declared SmokeSource (material OrdinaryFire) that lays its 3x3 bank centred on "
                                             "its cell in the overhead layer only (none at head height), from placement while "
                                             "it stands",
    "RM_IgnitionFixture_SmokeField": "a declared SmokeSource (material OrdinaryFire) holding a 7x5 head-height bank centred on "
                                     "its cell (long axis east-west) at one constant emission from placement while it stands",
    "RM_IgnitionFixture_UnderDeckSmoke": "a declared SmokeSource (material OrdinaryFire) emitting into the under-deck layer at "
                                         "its cell from placement while it stands",
    "RM_IgnitionFixture_WeatherBank": "registers a declared weather smoke bank (material Weather), 5 cells across centred on its "
                                      "cell, from placement; it has no motion of its own and goes where the weather wind carries "
                                      "it",
    "RM_IgnitionFixture_Deck_Grated": "a declared grated deck (AirWave) over the 3x3 cells centred on its cell: air and smoke "
                                      "pass vertically (the stand-in for the FlowWorks grate, which the Ignition test list does "
                                      "not load)",
    "RM_IgnitionFixture_Deck_Solid": "a declared solid deck (AirWave) over the 3x3 cells centred on its cell: the vertical path "
                                     "is blocked (the stand-in for the FlowWorks solid deck)",
    "RM_IgnitionFixture_GasPuff_BlindSmoke": _GAS_PUFF % "BlindSmoke",
    "RM_IgnitionFixture_GasPuff_ToxGas": _GAS_PUFF % "ToxGas",
    "RM_IgnitionFixture_GasPuff_RotStink": _GAS_PUFF % "RotStink",
    "RM_IgnitionFixture_GasPuff_DeadlifeDust": _GAS_PUFF % "DeadlifeDust",
    "RM_IgnitionFixture_GasHold_BlindSmoke": _GAS_HOLD % "BlindSmoke",
    "RM_IgnitionFixture_GasHold_ToxGas": _GAS_HOLD % "ToxGas",
    "RM_IgnitionFixture_OutsideHome": "keeps its 41 x 41 cells (centred) out of the player's home area, on spawn and every "
        "250 ticks: colonists fight no fire there (vanilla fights fires only in the home area)",
    "RM_IgnitionFixture_ForbidDoorWestTwo": "sets the player's forbid (vanilla CompForbiddable) on the door 2 cells west of "
        "it, every tick until a door stands there and every 250 ticks after: no player pawn paths through or opens it; "
        "RM_CompAirFixture.applied once a door was forbidden",
    "RM_IgnitionFixture_PackItemsHere": "puts each loose item on its own cell into the pack (vanilla inventory) of the "
        "player's humanlike pawn on that cell, every tick until one went in: a pawn staged holding its tool; "
        "RM_CompAirFixture.applied once an item went into a pack",
    "RM_IgnitionFixture_ShotPreview": "every 30 ticks makes vanilla's shot report (ShotReport.HitReportFor, the hit chance a "
                                      "player reads when aiming) for the turret within 3 cells of it, aimed at the hostile "
                                      "pawn nearest the cell 14 east and 2 south of it (else that cell); fires nothing and "
                                      "chooses nothing for the turret; RM_CompAirFixture.applied",
}

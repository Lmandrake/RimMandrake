"""surface.py -- the one list of what Ignition's runtime stores for a live scene to read, and the fixtures a scene places.

The 19 Stage-6 scenes (design/concepts/Ignition/scenes.json) read the mod through these names only. The names are the
promise the build keeps: the builder implements each stored field under exactly this name, and the scenes then run
unchanged. The page that says the same in prose is design/concepts/Ignition/version/runtime_surface.md;
selftest_ignition_scenes.py fails when a name here is missing from that page or a scene reads a name not listed here.

A read path follows the scene library's grammar (src/RimMandrake/Utils/scene_contracts/read.md): field steps, comp<Class>,
[n], and [x,z] for a map-sized array (z * width + x). A stored value is read; nothing calls a method.

Conventions (all of them a choice of this page, kept by the build):
- A bearing is in degrees, counter-clockwise from map east (+x), and names the way the air MOVES (RM_WindKernel's
  WindSample: Vx = s cos b, Vz = s sin b). 90 is toward map north (+z).
- Wind strength is the kernel's strength unit (WindSample.Strength); 0 is true calm.
- A tick field reads -1 when the event never happened.
- Density, depth and heat fields are >= 0; 0 is a measured zero.
"""

NS = "RimMandrake.Ignition"
MOD = "Ignition"                                  # the needs["mods"] name for scene.open
SETTINGS = NS + ".RM_IgnitionSettings"            # Source/RM_IgnitionSettings.cs: public static fields

# ---------------------------------------------------------------- the map component: comp<RM_IgnitionMapComponent> of "map"
MAPCOMP = "comp<RM_IgnitionMapComponent>"

MAP_FIELDS = {
    # wind (bar turning_wind; read by fire_edge, embers, plumes, fan, ash)
    "windStrength": "float: the map's current weather wind strength, before local sources",
    "windBearingDeg": "float: the map's current weather bearing",
    "windCalm": "bool: true calm (strength 0, no forced drift)",
    "cellWindX": "float[] map-sized: the local vector's x at each cell (weather plus fans, fire inflow and other local sources)",
    "cellWindZ": "float[] map-sized: the local vector's z at each cell",
    "prevailingBearingDeg": "float: the registered prevailing bearing in force, or -1 when none is registered",
    # fire (bars fire_edge, embers, fire_weather, black)
    "burnedTick": "int[] map-sized: the tick on which the cell's fuel was spent by fire, -1 never",
    "frontCellCount": "int: cells on the moving fuel front now",
    "emberLaunched": "int: ember flights launched on this map since load (cumulative)",
    "emberAloft": "int: ember flights in the air now",
    "emberLitTick": "int[] map-sized: the tick an ember's landing lit this cell, -1 never",
    "emberLitSource": "int[] map-sized: the source cell index (z * width + x) of the ember that lit this cell, -1 never",
    "columnStrength": "float: the local fire-weather column's strength now, 0 when there is none",
    "columnX": "float: the column's centre x (cells)",
    "columnZ": "float: the column's centre z (cells)",
    # heat (bars hot_wall, shimmer)
    "wallFarHeat": "float[] map-sized: the far-face heat of the wall that stands in the cell (HotWallState.FarFaceHeat, 0..100)",
    "shimmer": "float[] map-sized: the drawn shimmer strength over the cell, 0 none",
    # air (bars plumes, shelter, breathing, cover, fan, red_sun)
    "smokeHead": "float[] map-sized: smoke density at pawn head height, the ONE sample that draw, breath, eyes and sight read",
    "smokeOverhead": "float[] map-sized: smoke density above roof height (loose puffs passing overhead)",
    "smokeMaterial": "int[] map-sized: the dominant smoke material at head height (SmokeMaterialKind ordinal), -1 none",
    "gasHead": "float[] map-sized: transported vanilla gas (all kinds) at head height, read through the native adapter",
    "gasMassOnMap": "float: the total transported gas mass on the map (a sealed outlet cannot make it vanish)",
    "skyRedness": "float: 0 clear sky .. 1 full red, the tint the sky and lit water are drawn with now",
    "palDensity": "float: the pall's cover of the map's sky on the light path now, 0 clear .. 1 a sky-wide opaque pall",
    # the paint's cost (the flow item, 2026-12-05: the repaint cost before and after the flow sheets)
    "paintRebuilds": "int: painted-smoke section rebuilds since load (cumulative)",
    "paintBlobVerts": "int: cloud-quad vertices built in those rebuilds (cumulative)",
    "paintFlowVerts": "int: flow-sheet vertices built in those rebuilds (cumulative)",
    "paintBlobMs": "float: wall time of those rebuilds' cloud part, ms (cumulative)",
    "paintFlowMs": "float: wall time of those rebuilds' flow-sheet part, ms (cumulative)",
    # blasts and ash (bars blast, ash)
    "blastNotices": "int: deduplicated hot-blast notices handled since load (cumulative)",
    "blastLitTick": "int[] map-sized: the tick a blast's hot air lit this cell, -1 never",
    "sootDepth": "float[] map-sized: soot laid on the cell",
    "ashDepth": "float[] map-sized: ash depth on the cell",
}

# the SmokeMaterialKind ordinals (Source/Kernel/RM_IgnitionTypes.cs, enum SmokeMaterialKind)
SMOKE_MATERIAL = {"Grass": 0, "Tar": 1, "OrdinaryFire": 2, "Blast": 3, "Weather": 4}

# ---------------------------------------------------------------- comps on things: class -> {field: meaning}
COMPS = {
    "RM_CompWindReader": {   # on RM_Windsock, RM_WindVane, WindTurbine (patched) and the spray fixture
        "facingDeg": "float: the bearing the reader's moving part points along (sock tail, vane tail, turbine downwind face)",
        "lean": "float: 0 slack .. 1 full lean (sock lift, plume and spray lean)",
    },
    "RM_CompBreathingWatch": {   # on every breathing pawn (race patch)
        "dose": "float: the lung dose now (0 clean)",
        "eyeIrritant": "float: the eye irritant read now (0 clean)",
        "sightFactor": "float: the factor Ignition applies to native Sight now (1 none)",
        "warnedTick": "int: the tick the current episode's warning letter was sent, -1 none",
        "episodeOpen": "bool: a breathing episode is latched (saved; clears only after recovery)",
        "lastStage": "int: 0 clean, 1 cough, 2 eye sting, 3 choking or retreat, 4 collapse",
    },
    "RM_CompGasFan": {"pushing": "bool: powered and pushing air along its facing now"},   # on RM_GasFan
}
WIND_READER, BREATH, FAN = ("comp<%s>" % c for c in ("RM_CompWindReader", "RM_CompBreathingWatch", "RM_CompGasFan"))
# Ash burial is Moving Dunes' service (plan.md §Scope): an ash mound is a Moving Dunes cache (RM_Dunes_BuriedCache) whose
# saved depthProvider is Ignition's ash; its contentIds name the buried things. Those names are Moving Dunes', not this page's.
DUNES_CACHE, ASH_PROVIDER = "RM_Dunes_BuriedCache", "mandrake.rm.ignition/ash"

# ---------------------------------------------------------------- defs the build ships (ThingDefs unless named)
DEFS = {
    "RM_Windsock": "ThingDef: a buildable windsock with RM_CompWindReader",
    "RM_WindVane": "ThingDef: a buildable wind vane with RM_CompWindReader",
    "RM_GasFan": "ThingDef: a powered large fan that pushes air and gas along its facing (RM_CompGasFan)",
    "RM_IgnitionLightFire": "JobDef: a pawn lights the target cell's fuel (the direct light-fire order)",
    "RM_ThrowBurningRag": "JobDef: a pawn throws a burning rag at the target cell",
    "RM_SmokeInhalation": "HediffDef: the lung dose's visible health entry",
    "RM_EyeSting": "HediffDef: the eye irritation's visible health entry",
    "RM_LetterBreathingDanger": "LetterDef: the actionable warning before collapse",
}

# Test fixtures. Each one registers through the PUBLIC entry point its contract names (contracts.md: "a fixture exercising
# the same public entry point"), so a scene drives the mod with a placed thing, never with a live write (a tuned run counts
# for no bar). They are dev-only buildables in Defs/Fixtures/ of Ignition.
FIXTURES = {
    "RM_IgnitionFixture_SprayReader": "a declared fountain spray that reads the public Wind contract (RM_CompWindReader)",
    "RM_IgnitionFixture_WindScript_Turn": "registers weather forcing through the Wind contract, from placement: ordinary "
                                          "wind toward bearing 30; a gust +1200..+2000; a lull to true calm +2400..+3200; "
                                          "the settled turn, ordinary wind toward bearing 130, from +3600; then bearing 130 "
                                          "HELD while the strength alone changes (the strength-only foil): a gust "
                                          "+5400..+6600, calm +6600..+7800, ordinary after",
    "RM_IgnitionFixture_WindScript_Steady": "a steady ordinary wind at bearing 0 (toward +x) from placement",
    "RM_IgnitionFixture_WindScript_Gale": "a steady hard dry wind at bearing 0 from placement",
    "RM_IgnitionFixture_WindScript_Calm": "true calm from placement",
    "RM_IgnitionFixture_WindScript_TurnNorth": "ordinary wind at bearing 0, turning to bearing 90 at tick +1500",
    "RM_IgnitionFixture_PrevailingBearing": "registers a prevailing bearing of 60 through the Wind contract",
    "RM_IgnitionFixture_TarSmoke": "a declared SmokeSource of material Tar (the FlowWorks tar bank stand-in)",
    "RM_IgnitionFixture_HotBlast": "on placement broadcasts ONE hot blast notice (AirWave) at its cell, twice with one "
                                   "event identity, to prove deduplication",
    "RM_IgnitionFixture_AshFall": "registers a declared ash storm (AshAndBurn) over the map from placement",
    "RM_IgnitionFixture_HeatSource": "a foreign declared HeatSource (IgnitionLaw) that is hot while it stands",
}


def mp(field, cell=None):
    """-> the path of a map-component field, at a cell for a map-sized array."""
    if field not in MAP_FIELDS:
        raise KeyError("not an Ignition map field: %s" % field)
    return MAPCOMP + "." + field + ("" if cell is None else "[%d,%d]" % (int(cell[0]), int(cell[1])))


def comp(which, field):
    """-> the path of a field of an Ignition comp on a thing (which: "comp<RM_CompX>" or "RM_CompX")."""
    cls = which[5:-1] if which.startswith("comp<") else which
    if cls not in COMPS or field not in COMPS[cls]:
        raise KeyError("not a field of %s: %s" % (cls, field))
    return "comp<%s>.%s" % (cls, field)


def all_names():
    """-> every name this page promises (for the page check)."""
    out = set(MAP_FIELDS) | set(DEFS) | set(FIXTURES) | set(COMPS) | {"RM_IgnitionMapComponent"}
    for fields in COMPS.values():
        out |= set(fields)
    return out


def _extensions():
    """Fold in surface_ext_*.py (a scene group's additions while several builders write at once): each may define
    MAP_FIELDS, COMPS, DEFS and FIXTURES. A name defined twice with different text is refused."""
    import glob
    import importlib.util
    import os
    for path in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "surface_ext_*.py"))):
        spec = importlib.util.spec_from_file_location(os.path.splitext(os.path.basename(path))[0], path)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        for name, mine in (("MAP_FIELDS", MAP_FIELDS), ("DEFS", DEFS), ("FIXTURES", FIXTURES)):
            for k, v in getattr(m, name, {}).items():
                if k in mine and mine[k] != v:
                    raise ValueError("%s: %s.%s is already defined with other text" % (os.path.basename(path), name, k))
                mine[k] = v
        for cls, fields in getattr(m, "COMPS", {}).items():
            for k, v in fields.items():
                if k in COMPS.get(cls, {}) and COMPS[cls][k] != v:
                    raise ValueError("%s: COMPS.%s.%s is already defined with other text" % (os.path.basename(path), cls, k))
                COMPS.setdefault(cls, {})[k] = v


_extensions()

"""northstar/extensions.py -- FlowWorks EXTENSION suite: everything the core proof does not run by default.

Split out of validation.py on 2026-10-05 (owner: "separate the extension tests for flow works as we did for gimme
some slack"; lessons: design/RimMandrake/northstar_densification_lessons.md). The CORE proof is
northstar/validation_v2.py --live --fresh-map (one session, one fresh map, every mechanism row, one log budget);
validation.py wires its rows to the north-star bars and toggles. What lives HERE:

  * VISUAL TRIAL (plot_A..plot_H chains): staged plots on the golden trial site (prep_site.py + preflight_flowworks.py
    live), each ending on the screenshot / before|after diptych the single-frame judge reads. The state half of these
    plots is proven by the core rows; the look is judged on the human review sheet (human_review.py).
  * OPTIONAL FEATURES (toggle_* and feature chains): fire/ignition/corrosion, fill-in toggles,
    recession/refill, capture/ladder OFF sides, prison door, cover fall, spikes, sluice/grate doors, shooting rule,
    exposure, depth draw, pit fill effects, bottles/tanks/drilling, typed shores, trap trigger, fall damage, river
    steam, fluid identity census, swale.

Seven toggle chains were DELETED here because a core row fails whenever they would, on BOTH sides of the switch:
depthEngine (E4_engine_off/E4_engine_on_scheduled), digToDepth (S6), edgeSinks (E5_sink_drains/E5n/E5_sinks_back_on),
sourceBudget (E3_budget_exhaustion/E3n), stickyLimitless (S5), rainFills (E6_rain_fills_unroofed/E6n), own-faction
capture (P4b ON / P5n default OFF). git is provenance.

Run on request only (never by the core proof):
    python.exe src/RimMandrake/FlowWorks/northstar/extension_proof.py --live [--chains a,b]   # bridge held
    python3    src/RimMandrake/FlowWorks/northstar/selftest_extensions.py                    # offline, 0 ticks
validation.py still DECLARES every component here (toggle + shows) so the modcheck floor counts them, and a
situational `modcheck` re-run executes them exactly as before the split.

Conventions (unchanged from the suite they came from):
  dig   `jawa/flowworks_excavation_drive {x,z,deepenLevels:N,setBodyWaterM:-1}`   (engine Deepen())
  fill  `jawa/flowworks_excavation_drive {x,z,deepenLevels:0,setBodyWaterM:M}`    (the whole body's water, in metres)
  read  `jawa/flowworks_excavation_report {x,z}`; `jawa/canal_dig` is a stub that ALWAYS FAILS and is never called.
  * `PULSE` = 250 ticks; settle = step whole pulses. The judge reads only the LAST screenshot of a component;
    `(change)` bars end on a labelled before|after DIPTYCH (`_diptych`) or FAIL.
  * A setting that is not the subject of a component is restored in `finally` by `_setting`.
  * Each chain builds its own plot with `_plot()` at a fixed offset from the suite anchor.
"""
import os
import re
import sys
import time
from contextlib import contextmanager

from modcheck import Suite, ExpectationFailed

suite = Suite("FlowWorksExtensions")

S_FW = "RimMandrake.FlowWorks.RimMandrakeFlowWorksSettings"
S_RIVER = "RimMandrake.FlowWorks.ManyWaters.RiverSteamSettings"

# Boolean toggles: all in RimMandrakeFlowWorksSettings except 1 in RiverSteamSettings. Each is covered by a component
# here, by a core row (validation.ROW_TOGGLES), or named in validation.EXTENSION_TOGGLES_OWED
# (pitDepthDrawOffsetEnabled: toggle_pit_depth_draw, 2026-10-05). PIT_LEGACY_CODE_RETIRE_1
# (2026-10-02) retired PitsSettings: trapTriggerEnabled + fallDamageEnabled moved into the FlowWorks class;
# escapeEnabled and pitCellExposureEnabled died with the building pit (their chains are deleted).
FW_TOGGLES = [
    "depthEngineEnabled", "digToDepthEnabled", "machineDigEnabled",   # machineDig: DEEP_DIG_BUILD_DROIDS_TAKE_THE_SHOVEL (owed)
    "liquidCorrosionEnabled", "liquidIgnitionEnabled",
    "fillInEnabled", "fillInDisplacementEnabled", "sourceBudgetEnabled",
    "stickyLimitlessEnabled", "recessionEnabled", "refillEnabled",
    "rainFillsExcavationsEnabled", "edgeSinksEnabled",
    "superdeepCaptureEnabled", "superdeepCapturesOwnFaction",
    "ladderRequiredToExitEnabled", "ladderPrisonDoorEnabled", "spikesEnabled", "superdeepShootingRuleEnabled",
    "flowDoorsSealedFromPitEnabled",
    "bottleLoopEnabled", "bottleDirtyStageEnabled", "tankLoopEnabled",
    "liquidDrillingEnabled", "typedLiquidShoresEnabled",
    "swaleEnabled", "pitExposureEnabled",
    "pitDepthDrawOffsetEnabled",  # PIT_DEPTH_DRAW_OFFSET_1: toggle_pit_depth_draw existed, the name was missing here
    "canalFireEnabled",          # FLOWWORKS_BUILD_PROGRAM_1 Phase 6
    "tossFlameOrderEnabled",     # RM_TossFlame (30cc533cf3): owed until sc_toss_flame runs live
    "pitDrowningEnabled", "poisonFillEnabled",   # PIT_FILL_EFFECTS_1
    "viscosityEnabled",          # FLOWWORKS_BUILD_PROGRAM_1 Phase 3/7 viscosity (2026-10-05)
    # 2026-10-05 build pass (belt_fwbuild): chains fire_explosion/fire_foam/fire_rain, pit_prison_room, liquid_pump, bottle_revert,
    # wall_faces, dig_finds
    "explosionIgnitesLiquidEnabled", "foamSmothersLiquidFireEnabled", "rainDousesLiquidFireEnabled",
    "superdeepRoomsEnabled", "captureDownEnabled", "wardenFromLipEnabled",
    "liquidPumpEnabled", "bottleRevertEnabled", "excavationWallFacesEnabled",
    "pumpRateEnabled",           # bigger_pump_serves_more (FlowWorks 0.2.0): pump rate shared among ends + lift depth
    "digFindsEnabled", "digFindsLocalOnly", "digFindLetterEnabled",
    "liquidHeatPushEnabled",     # LIQUID_HEAT_PUSH_1 (2026-10-08): chain liquid_heat (DRAFT)
    "chemfuelInfernoEnabled", "astrofuelDetonationEnabled",   # CHEMFUEL_MOAT_WIRE_MISSING_CHANNEL: chain fuel_moat
    "slimeSlipEnabled",          # SLIME_CROSSING_BUILD_SLIPPERY_SLOPE: chain slime_slip
]
PITS_TOGGLES = ["trapTriggerEnabled", "fallDamageEnabled"]
RIVER_TOGGLES = ["riverSteamEnabled"]
S_MACH = "RimMandrake.FlowWorks.Machinery.RM_MachinerySettings"
MACH_TOGGLES = ["universalPipesEnabled", "liquidWorksRuinsEnabled", "liquidWorksRuinStockEnabled",
                "industrialWorksBuildAnywhere", "pipeAdaptersEnabled"]       # liquid machinery pass (3e473f37c)
suite.toggles = FW_TOGGLES + PITS_TOGGLES + RIVER_TOGGLES + MACH_TOGGLES

# hose port step 4 (G5.10): owning class and shipped default of every toggle come from the ONE typed registry
# (settings_registry.py, built from site_spec.SETTINGS + the C# Scribe keys), not from a hand table here
import settings_registry as REG  # noqa: E402
from water_reads import levels, U_DL  # noqa: E402  (whole levels from the one water number)
import shovel_stage  # noqa: E402
import gravel_stage  # noqa: E402
DEFAULTS = REG.defaults(suite.toggles)
SETTINGS_OF = REG.settings_of(suite.toggles)

PULSE = 250
TAR, SLIME = "RM_Fluid_Tar", "RM_Fluid_SlimeGreen"
LADDER = "RM_Ladder"
SPIKES = "RM_Spikes"
SLUICE, GRATE = "RM_Sluice", "RM_SecurityGrateDoor"

# Plot grid: each plot is a PW x PH rect, PITCH apart, offset from the anchor.
PW, PH, PITCH = 24, 14, 36
FILL_TIERS, FILL_TIER_DEPTH = 5, 5         # fill_tier_legible: F=0..4 (dry .. 2 m of water) in holes 2.5 m deep, deeper than any fill
JOINT_PADS = ((2, 2), (4, 2), (8, 2), (8, 1), (8, 4))   # depth_and_fill_jointly_legible: (hole notches, fill notches)
LADDER_NOTCHES = (0, 1, 2, 3, 4, 8, 16)    # pit_depth_ladder_legible / pawn_height_ladder_legible: 0.5 m a notch, to 8 m
PLOTS = {"A": (0, 0), "B": (1, 0), "C": (2, 0), "D": (0, 1), "E": (1, 1), "F": (2, 1),
         "G": (0, 2), "H": (1, 2), "T": (2, 2)}
PLOT_BUFFER = 8                            # _prep_plot clears and resets this many cells around every plot
EDGE_BAND = 10                             # GenGrid.NoBuildEdgeWidth: a dug square this close to an edge is a SINK
# The plot grid's reach from the anchor plus the band: under --situational, helpers.safe_anchor's default margin 20 can
# pick (50, 200) on a 250 map, which puts plots G/H/T (z0 = 236) in the north sink band (RM_MapComponent_Excavation.
# IsSinkCell). It does not cover a map too SMALL for the grid (a non-situational run anchors at the centre whatever the
# size): _prep_plot's map-fit refusal does (PROPANE_POUR_DIAGNOSE_DRAINS_TO_NOWHERE).
ANCHOR_MARGIN = EDGE_BAND + max(
    [PITCH + PLOT_BUFFER]                                                         # west / south: gx or gz = 0
    + [gx * PITCH - PITCH + PW + PLOT_BUFFER for gx, _ in PLOTS.values()]         # east
    + [gz * PITCH - PITCH + PH + PLOT_BUFFER for _, gz in PLOTS.values()])        # north
suite.anchor_margin = ANCHOR_MARGIN               # read by runner.run_suite -> helpers.safe_anchor


# ------------------------------------------------------------------ helpers

def _plot(t, key):
    """(x0, z0) origin of plot `key`, derived from the anchor. Never overlaps another plot."""
    ax, az = t.anchor
    gx, gz = PLOTS[key]
    return ax - PITCH + gx * PITCH, az - PITCH + gz * PITCH


def _rect(x0, z0, w=PW, h=PH):
    return "%d,%d,%d,%d" % (x0, z0, w, h)


def _map_size(t):
    """(sizeX, sizeZ) of the current map from jawa/map_info, read once per chain context; None when it does not say."""
    if not hasattr(t, "_fw_map_size"):
        mi = t.bridge_call("jawa/map_info") or {}
        try:
            t._fw_map_size = (int(mi["sizeX"]), int(mi["sizeZ"]))
        except (KeyError, TypeError, ValueError):
            t._fw_map_size = None
    return t._fw_map_size


def _refuse_plot_off_map(t, key, x0, z0):
    """UNMEASURED when plot `key`'s buffered rect leaves the map interior, i.e. reaches the EDGE_BAND strip where every
    dug square is a sink (or falls off the map). PROPANE_POUR_DIAGNOSE_DRAINS_TO_NOWHERE (run-2 on SteveDesktop,
    2026-11-05): a non-situational run anchors at the map centre, which was (50, 200) on a map 100 wide (measured from
    the sink pattern: dug x=89 read isSinkCell=false, x=90 and 91 true, so x >= sizeX - 10 starts at 90). Plot F
    (x0 = 86) put its channel's east squares in the east sink band; the pour drained there (sinkTransferredTotal 2.25,
    a map-wide total) and the row FAILed against the mod. The 250x250 runs before and after anchor at (125, 125) and
    PASS. A map whose size is not reported is not refused here (_refuse_sink_cells still guards the pour row)."""
    size = _map_size(t)
    if size is None or not t._guard():
        return
    n, m = size
    b, e = PLOT_BUFFER, EDGE_BAND
    lo_x, lo_z, hi_x, hi_z = x0 - b, z0 - b, x0 + PW + b - 1, z0 + PH + b - 1
    if lo_x < e or lo_z < e or hi_x >= n - e or hi_z >= m - e:
        raise ExpectationFailed("UNMEASURED: plot %s (cells %d..%d x %d..%d with its %d-cell buffer, anchor %r) does not fit "
                                "inside the %d-cell edge-sink band of this %dx%d map: liquid there leaves the map, so the "
                                "plot would measure the site, not the mod; rerun on a map at least %d x %d"
                                % (key, lo_x, hi_x, lo_z, hi_z, b, getattr(t, "anchor", None), e, n, m,
                                   ANCHOR_MARGIN * 2, ANCHOR_MARGIN * 2))


def _prep_plot(t, key, terrain="Soil"):
    """Clear the plot + its buffer, repaint Soil, pin Clear weather, clear the UI. Fixture writes only. Refuses
    UNMEASURED first when the plot does not fit inside the map's edge-sink band (_refuse_plot_off_map)."""
    x0, z0 = _plot(t, key)
    _refuse_plot_off_map(t, key, x0, z0)
    _sweep_earlier_chains(t)
    b = PLOT_BUFFER
    r = _rect(x0 - b, z0 - b, PW + 2 * b, PH + 2 * b)
    # Excavation is ENGINE state, not a Thing or terrain: destroy_batch + Soil leave an earlier chain's (or an earlier
    # run's, on the same map) cuts in place (MEASURED 2026-10-06: three chains FAILed on a re-used map). Fill them in.
    rs = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_NorthstarProofs", method="ProofResetRect",
                       args="%d;%d;%d;%d" % (x0 - b, z0 - b, PW + 2 * b, PH + 2 * b))
    res = str((rs or {}).get("result", ""))
    if t._guard() and not (res.startswith("RESET") and res.endswith("left=0")):
        raise ExpectationFailed("plot %s excavation reset failed: %s" % (key, res or rs))
    # FILL_IN_FIXTURE_FIX_CRUSHES_COLONIST (owner, live 2026-10-25: "All those brown block are collapsed mountain
    # overhead"): destroy_batch carves the plot out of mountain but leaves the overhead-mountain roof, which collapses
    # (Crush, collapsed rock) on the fixture pawns, and a thick roof stays over the rubble to fall again on the next
    # chain's fixtures. Unroof the whole cleared rect BEFORE removing the rock that holds it up.
    rr = _stage(t, "jawa/set_roof_batch", ops="None:" + r)
    if t._guard() and isinstance(rr, dict) and rr.get("cellsFailedVerify"):
        raise ExpectationFailed("UNMEASURED: plot %s unroof did not read back on %s cells: overhead mountain would "
                                "collapse on the fixtures" % (key, rr.get("cellsFailedVerify")))
    t.bridge_call("jawa/destroy_batch", rects=r, categories="All")
    # clearOverlays: an earlier chain's floodwater, ice (tempGrid) or Substructure (foundation) reads before the top
    # grid, so the repaint did not read back and _stage refused the chain at setup (testq J20261127T102417Z-b7c73d)
    _stage(t, "jawa/set_terrain_batch", ops="%s:%s" % (terrain, r), clearOverlays=True)
    t.bridge_call("jawa/weather_set", weather="Clear", lockWeather=True)
    t.bridge_call("jawa/clear_ui")
    return x0, z0


def _refuse_sink_cells(t, cells, what):
    """UNMEASURED when any of `cells` is a map-edge sink (jawa/flowworks_excavation_report isSinkCell, the engine's own
    answer, setter-drained edges included): liquid reaching a sink leaves the map by design, so a row measuring liquid
    there measures the site, not the mod. PROPANE_POUR_DIAGNOSE_DRAINS_TO_NOWHERE (run-2 on SteveDesktop, 2026-11-05):
    the pump poured 3 levels into plot F's channel, two of its three squares read isSinkCell=true and the engine's
    sinkTransferredTotal stood at 2.25 levels, so the row FAILed 'put no propane in the dry channel' against the mod.
    The cause was the map, 100 wide (see _refuse_plot_off_map); this row guard also covers a setter-drained edge."""
    if not t._guard():
        return
    sinks, total = [], None
    batch = _cells_batch(t, cells)
    if batch is not None:
        by, counters = batch
        sinks = [(x, z) for x, z in cells if by[(x, z)].get("isSink") is True]
        total = counters["sinkTransferredTotal"] if sinks else None
    for x, z in (cells if batch is None else ()):
        r = _rep(t, x, z)
        if r.get("isSinkCell") is True:
            sinks.append((x, z))
            total = r.get("sinkTransferredTotal")
    if sinks:
        raise ExpectationFailed("UNMEASURED: %s sits in the map-edge sink band (sink squares %s, %s levels sent off-map so "
                                "far): the anchor %r put the plot within %d of a sink edge; rerun on a map or anchor that "
                                "keeps it inside" % (what, sinks, total, getattr(t, "anchor", None), EDGE_BAND))


def _stage(t, tool, **kw):
    """A fixture-staging bridge call (spawn / build / designate / paint) whose refusal is UNMEASURED. An unchecked staging
    call made every 'cover gone', 'not held', 'D=1 held' and 'nothing wet' check below it pass vacuously on a plot that
    was never built. Only an explicit success=False (or no reply while the guard is up) counts as a refusal."""
    r = t.bridge_call(tool, **kw)
    if t._guard() and (not isinstance(r, dict) or r.get("success") is False):
        raise ExpectationFailed("UNMEASURED: staging %s was refused, so the plot under test does not exist: %r"
                                % (tool, str(r)[:200]))
    return r


CELLS_BATCH = "jawa/flowworks_excavation_rect"
CELLS_BATCH_MAX = 10000                     # FwMaxRectCells: the tool refuses a larger rect


def _cells_batch(t, cells):
    """BATCHREADS_BUILD_ROUND_TRIP_CUT: ONE jawa/flowworks_excavation_rect call over the cells' bounding rect answers every
    cell's D (dEff: the DepthAt getter flowworks_excavation_report reads), sink flag and exact water (dl:
    WaterDlAt, the number ProofPitWater sums over a 1x1 rect), where the per-cell path pays one round trip (~53 ms) per
    cell per read. Returns ({(x, z): row}, counters) or None, and None always means "read per cell" -- never a value: a
    companion without the tool (a reply with no row list: cached for this run, `t._cells_batch_absent`), a refused rect
    (off the map, no FlowWorks), a rect over the cap, or any requested cell missing from the rows all fall back, so the
    single-cell tools still raise their own named failure."""
    if not cells or not t._guard() or getattr(t, "_cells_batch_absent", False):
        return None
    xs, zs = [c[0] for c in cells], [c[1] for c in cells]
    x0, z0 = min(xs), min(zs)
    w, h = max(xs) - x0 + 1, max(zs) - z0 + 1
    if w * h > CELLS_BATCH_MAX:
        return None
    r = t.bridge_call(CELLS_BATCH, x=x0, z=z0, w=w, h=h, onlyNonZero=False, includeTerrain=False) or {}
    rows = r.get("rows")
    if not isinstance(rows, list):
        if "success" not in r or r.get("success") is True:      # an answer with no rows: the tool is not on this bridge
            t._cells_batch_absent = True
        return None
    if r.get("success") is not True:
        return None
    by = {}
    for row in rows:
        if isinstance(row, dict):
            by[(row.get("x"), row.get("z"))] = row
    for c in cells:
        row = by.get(tuple(c))
        if row is None or not isinstance(row.get("dl"), int) or isinstance(row.get("dl"), bool) \
                or row.get("dEff") is None:
            return None
    return by, {"sinkTransferredTotal": r.get("sinkTransferredTotal")}


def _rep(t, x, z):
    r = t.bridge_call("jawa/flowworks_excavation_report", x=x, z=z)
    if t._guard() and not (r or {}).get("success"):
        raise ExpectationFailed("flowworks_excavation_report(%d,%d) failed: %r" % (x, z, r))
    return r or {}


def _dig(t, x, z, levels):
    r = t.bridge_call("jawa/flowworks_excavation_drive", x=x, z=z, deepenLevels=levels, setBodyWaterM=-1)
    if t._guard() and not (r or {}).get("success"):
        raise ExpectationFailed("excavation_drive dig (%d,%d) failed: %r" % (x, z, r))
    return r or {}


def _fill(t, x, z, f):
    r = t.bridge_call("jawa/flowworks_excavation_drive", x=x, z=z, deepenLevels=0, setBodyWaterM=(f) * 0.5)
    if t._guard() and not (r or {}).get("success"):
        raise ExpectationFailed("excavation_drive fill (%d,%d,F=%d) failed: %r" % (x, z, f, r))
    return r or {}


def _expect_body_fluid(t, x, z, fluid):
    """The natural body at (x,z) is a FRESH body of `fluid`. Since LIQUID_BODY_FLUID_IDENTITY_1 a body takes its fluid
    from its own terrain (RM_LiquidStock.FormBody: RM_FluidIdentity.FluidOfTerrain), never from the map's ActiveFluid,
    so a tar/slime plot paints that liquid's terrain and needs no ActiveFluid switch.
    RULED OUT (2026-10-11 live, EXT_FLUID_SET_REPAIR_ASKED_TOO_LATE): setting ActiveFluid first --
    `jawa/flowworks_set_active_fluid` refuses once any body is classified, which on a shared map is always (the golden
    site classifies 4 at prep), so plot_C2 and plot_F FAILed at *_fluid_set on every full run.
    Classifies via flowworks_body_report (sticky, ruling 16): a body that did not form on this call is an earlier
    chain's or run's, so its fluid says nothing about this plot -> UNMEASURED."""
    if not t._guard():
        return
    r = t.bridge_call("jawa/flowworks_body_report", x=x, z=z, classify=True) or {}
    body = r.get("body") or {}
    if not r.get("success") or not r.get("classified") or body.get("id") is None:
        raise ExpectationFailed("UNMEASURED: no body classified at (%d,%d): %r" % (x, z, r))
    if not r.get("formedByThisCall"):
        raise ExpectationFailed("UNMEASURED: the body at (%d,%d) was classified before this plot (sticky): %r" % (x, z, body))
    c = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_FluidIdentityProof", method="ProofCensus")
    census = str((c or {}).get("result", ""))
    if "| bodies [" not in census:
        raise ExpectationFailed("UNMEASURED: fluid census did not answer: %r" % (c,))
    got = dict(e.split(":", 1) for e in census.rsplit("| bodies [", 1)[1].rstrip("]").split(",") if ":" in e)
    _expect(got.get(str(body["id"])) == fluid, "body %s at (%d,%d) is %r, expected %s" % (
        body["id"], x, z, got.get(str(body["id"])), fluid))


def _line(x0, z, n):
    return [(x0 + i, z) for i in range(n)]


def _dig_run(t, cells, levels):
    for x, z in cells:
        _dig(t, x, z, levels)


def _expect(cond, msg):
    """None = the offline declaration probe (`... if t._guard() else None`): nothing to check. Any other FALSY value
    fails: `cond is False` alone let an empty list (list_things found nothing) PASS four placement checks."""
    if cond is not None and not cond:
        raise ExpectationFailed(msg)


@contextmanager
def _owed(t, name, why):
    """A component with NO predicate yet: it records UNMEASURED ("owed: <why>"), never PASS, and declares no `toggle=`,
    so the toggle floor does not count it as coverage (an owed toggle is named in validation.py
    EXTENSION_TOGGLES_OWED). The chain carries on: the guard is restored after the block."""
    was, reason = t.upstream_failed, t.upstream_reason
    with t.component(name):
        if t._guard():
            t.upstream_failed = True
            t.upstream_reason = "UNMEASURED: owed, no predicate yet: %s" % why
        yield
    t.upstream_failed, t.upstream_reason = was, reason


@contextmanager
def _unmeasured_if(t, why, name, **kw):
    """A REAL component (it keeps its toggle=/beyond_toggle= declaration) that this map cannot measure: with `why` set
    it records UNMEASURED ("not on this map: <why>") and the chain carries on, guard restored, like `_owed`; with `why`
    None it is an ordinary component."""
    if why is None:
        with t.component(name, **kw):
            yield
        return
    was, reason = t.upstream_failed, t.upstream_reason
    with t.component(name, **kw):
        if t._guard():
            t.upstream_failed = True
            t.upstream_reason = "UNMEASURED: not on this map: %s" % why
        yield
    t.upstream_failed, t.upstream_reason = was, reason


def _def_field(r, field):
    """One field of the FIRST def in a jawa/get_defs reply, as the tool typed it; None when absent."""
    return (((r or {}).get("defs") or [{}])[0].get("fields") or {}).get(field)


def _state(t, cells):
    """[(depth, whole levels of water)] for each cell, via the engine's own getters (levels = floor(dL / U))."""
    batch = _cells_batch(t, cells)
    if batch is not None:
        return [(batch[0][(x, z)]["dEff"], levels(batch[0][(x, z)])) for x, z in cells]
    out = []
    for x, z in cells:
        r = _rep(t, x, z)
        out.append((r.get("depth"), levels(r, None)))
    return out


LPROOF = "RimMandrake.FlowWorks.Machinery.RM_LineProofs"   # ProofPitWater: exact dug water per rect, decilitres
UNITS_PER_LEVEL = 10000                                     # RM_Volume.UnitsPerLevel: decilitres in one notch of one square


def _water(t, cells):
    """Exact water per cell in LEVELS (float), via RM_LineProofs.ProofPitWater (RM_MapComponent_Excavation.WaterDlAt).
    The engine stores decilitres (WATER_LEVEL_BUILD_DECILITRES_NOT_NOTCHES); excavation_report's integer `fill` floors a
    cell holding 0.74 of a notch to 0, so every wet-front bar that read F>=1 called a filling channel dry (2026-10-24 live,
    plot C: the front crept 1 cell/pulse, terrain RM_WaterThin, the source paid 7.2 levels, F stayed 0000000000).
    Offline: zeros. A reply that is not a PITWATER reading is UNMEASURED, never dry."""
    if not t._guard():
        return [0.0] * len(cells)
    batch = _cells_batch(t, cells)
    if batch is not None:
        return [batch[0][(x, z)]["dl"] / float(UNITS_PER_LEVEL) for x, z in cells]
    out = []
    for x, z in cells:
        r = t.bridge_call("jawa/static_call", type=LPROOF, method="ProofPitWater", args="%d,%d,1,1" % (x, z))
        m = re.match(r"PITWATER dl=(-?\d+)", str((r or {}).get("result", "")))
        if not m:
            raise ExpectationFailed("UNMEASURED: ProofPitWater(%d,%d) gave no reading: %r" % (x, z, r))
        out.append(int(m.group(1)) / float(UNITS_PER_LEVEL))
    return out


def _fmt_levels(ws):
    return "[" + ",".join("%.2f" % w for w in ws) + "]"


def _expect_state(t, cells, depth=None, fill=None, what="run"):
    if not t._guard():
        return
    for (x, z), (d, f) in zip(cells, _state(t, cells)):
        if depth is not None and d != depth:
            raise ExpectationFailed("%s cell (%d,%d): D=%r expected %r" % (what, x, z, d, depth))
        if fill is not None and f != fill:
            raise ExpectationFailed("%s cell (%d,%d): F=%r expected %r" % (what, x, z, f, fill))


def _wait(t, ticks):
    """Whole pulses only: round up so a bar never ends mid-pulse."""
    pulses = max(1, -(-ticks // PULSE))
    t.wait_ticks(pulses * PULSE)


def _settle(t, cells, budget_pulses=20):
    """Step pulse by pulse until the exact-water vector (levels, to 0.01) is unchanged across 3 consecutive pulses
    (the integer F vector read all-zero for a sub-notch channel and "settled" while the front was still creeping).
    Budget exhausted is FAIL (NOT_SETTLED), never a pass."""
    if not t._guard():
        return
    prev, still = None, 0
    for _ in range(budget_pulses):
        _wait(t, PULSE)
        now = [round(w, 2) for w in _water(t, cells)]
        still = still + 1 if now == prev else 0
        prev = now
        if still >= 3:
            return
    raise ExpectationFailed("NOT_SETTLED: water vector still changing after %d pulses" % budget_pulses)


def _ring(cells):
    s = set(cells)
    ring = set()
    for x, z in cells:
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                c = (x + dx, z + dz)
                if c not in s:
                    ring.add(c)
    return sorted(ring)


def _expect_dry_ring(t, cells, skip=()):
    """Cannot-show scan: every un-dug cell in the 1-cell ring has D=0 and F=0. `skip`: the painted source the run
    is fed from (natural liquid reads D=4 F=4 by design, and the mouth's ring touches it)."""
    if not t._guard():
        return
    ring = [c for c in _ring(cells) if c not in set(skip)]
    bad = [(c, d, f) for c, (d, f) in zip(ring, _state(t, ring)) if d or f]
    if bad:
        raise ExpectationFailed("liquid/excavation on un-dug ground beside the run: %s" % bad[:5])


RESTORE_FAILED = []     # [(field, why)]: a setting a `finally` could not put back (it would leak into every later chain)


def _restore(t, typ, field, default):
    """Put a flipped setting back. Never raises (it runs in `finally`), but a refusal or an exception is PRINTED and kept in
    RESTORE_FAILED, not swallowed: a setting left flipped corrupts every later chain (MEASURED 2026-10-06)."""
    if getattr(t, "session", None) is None:      # the offline declaration probe: nothing was flipped
        return
    try:
        r = t.session.call("jawa/mod_settings_field", typeName=typ, action="set", field=field, value=str(default))
        bad = None if isinstance(r, dict) and r.get("success") is not False else "refused: %r" % (r,)
    except Exception as e:  # noqa: BLE001
        bad = "raised %r" % (e,)
    if bad:
        RESTORE_FAILED.append((field, bad))
        print("SETTING NOT RESTORED: %s %s -- later chains run with it flipped" % (field, bad))


@contextmanager
def _setting(t, field, value):
    """Flip one Mod Settings field for the duration of a block, restore the shipped default in finally."""
    typ = SETTINGS_OF[field]
    if field == "depthEngineEnabled":
        # the engine switch applies on RELOAD (owner 2026-10-22); the harness flips it live through its own never-saved switch
        t.set_setting(typ, {"depthEngineLiveForTests": True})
    t.set_setting(typ, {field: value})
    try:
        yield
    finally:
        # NOT t.set_setting: it is a no-op once the chain's guard is down, so a component that FAILED inside this block
        # left the setting flipped for every later chain (MEASURED 2026-10-06: superdeepCaptureEnabled stuck False ->
        # capture-down "NotHeld", sluice "held=False", pit occupants walking out: four FAILs in other chains).
        _restore(t, typ, field, DEFAULTS[field])
        if field == "depthEngineEnabled":
            _restore(t, typ, "depthEngineLiveForTests", False)


@contextmanager
def _setting_in(t, typ, field, value, default=None):
    """_setting for ANY registry switch (not only suite.toggles): flip it for the block, restore its shipped default.
    `default` names it for a switch the registry does not carry (RM_LadderParitySettings)."""
    t.set_setting(typ, {field: value})
    try:
        yield
    finally:
        _restore(t, typ, field, REG.BY_KEY[field]["default"] if default is None else default)


LADDER_PARITY_SETTINGS = "RimMandrake.FlowWorks.RM_LadderParitySettings"


@contextmanager
def _ladder_keys(t):
    """LADDER_PARITY_BUILD_NO_KEYS_REQUIRED (owner 2026-10-23: ladders have no keys, ladderNoKeys=True shipped): a lowered
    ladder lets EVERYONE out, so a row about the prison door being a door that holds hostiles reads the KEYS mode."""
    with _setting_in(t, LADDER_PARITY_SETTINGS, "ladderNoKeys", False, default=True):
        yield


def _frame(t, x0, z0, w, h, name=None):
    """One framed screenshot of a cell rect (3-cell margin). Returns the path."""
    return t.screenshot(name=name, rect=(x0 - 3, z0 - 3, w + 6, h + 6), padding=0)


def _diptych(t, before, after, name):
    """Compose before|after into ONE png and make it the component's LAST screenshot, so the
    single-frame judge sees both. Fails loudly if it cannot -- never hands the judge one frame."""
    if not t._guard():
        return None
    try:
        from PIL import Image, ImageDraw
    except ImportError as e:  # the HOST lacks an instrument (sweep J20261026T004751Z-6e5292): not a mod verdict
        raise ExpectationFailed("UNMEASURED: diptych needs Pillow in this host's python (%s; %s): %r / %r"
                                % (e, sys.executable, before, after))
    try:
        a, b = Image.open(before).convert("RGB"), Image.open(after).convert("RGB")
        h = max(a.height, b.height)
        out = Image.new("RGB", (a.width + b.width + 8, h + 20), (0, 0, 0))
        out.paste(a, (0, 20))
        out.paste(b, (a.width + 8, 20))
        d = ImageDraw.Draw(out)
        d.text((4, 4), "BEFORE", fill=(255, 255, 255))
        d.text((a.width + 12, 4), "AFTER", fill=(255, 255, 255))
        path = os.path.join(os.path.dirname(before) or ".", "%s_diptych_%d.png" % (name, int(time.time())))
        out.save(path)
    except Exception as e:  # unreadable frame (e.g. a .bmp fallback), ...
        raise ExpectationFailed("diptych could not be composed (%s): %r / %r" % (e, before, after))
    if t._current is not None:
        t._current.screenshots.append(path)
    return path


_SPAWNED = []      # (chain token, pawn id): what each chain spawned, vanished when the NEXT chain starts
_TOKENS = [0]


def _chain_token(t):
    """A per-TestContext token (not id(t): a collected context's id is reused by the next one)."""
    tok = getattr(t, "_ext_chain_token", None)
    if tok is None:
        _TOKENS[0] += 1
        tok = _TOKENS[0]
        try:
            t._ext_chain_token = tok
        except AttributeError:
            pass
    return tok


def _sweep_earlier_chains(t):
    """Vanish every pawn an EARLIER chain spawned (no death, no corpse). MEASURED 2026-10-06 (B batch, 29 chains): a
    chain's leftover colonists wandered into later chains' pits and read as colonist_damaged "Blunt by nobody" (the
    mod's own fall damage), frostbite at night and fist fights with leftover prisoners -- 35 components UNMEASURED,
    0 FAIL. The bland map's restore heals injuries; it does not remove the pawns that keep collecting them."""
    keep, doomed = [], []
    for owner, pid in _SPAWNED:
        if owner == _chain_token(t):
            keep.append((owner, pid))
        elif pid:
            doomed.append(pid)
    if doomed:
        _keep_colony(t, doomed)
    for pid in doomed:
        t.bridge_call("jawa/pawn_force_incapacitate", pawn=pid, action="vanish")
    _SPAWNED[:] = keep


KEEP_COLONISTS = 1     # living colonists that must remain after a sweep (vanilla ends the game at zero)


def _keep_colony(t, doomed):
    """TESTQ_SURPRISE_DIAGNOSE_SCRATCH_HALTS_CHAINS: before the sweep vanishes `doomed`, make sure the colony outlives it.
    The trial site holds no colonist of its own (prep_site despawns every pawn), so when the only colonists were an
    earlier chain's fixtures the sweep left ZERO, vanilla's GameEnder started its 400-tick countdown (unseen: the vitals
    latch only sees a countdown that STARTS during an advance), and the next wait stopped on 'colony_loss: GameEnded
    letter: Game Over' about 400 ticks in (bottle_revert/liquid_heat 2026-10-29: 420 of 2000/1250). Spawns the shortfall
    DRAFTED off the plot grid (quiet_site.ensure_colonists); a keeper is not in _SPAWNED, so later sweeps leave it. Upkeep:
    a failure is noted, never raised (the sweep is no worse than before)."""
    try:
        import quiet_site as QS  # noqa: E402 - the modcheck dir is on sys.path wherever clockgate imports
        r = QS.ensure_colonists(t.session, count=KEEP_COLONISTS, exclude=doomed)
    except Exception as ex:                                  # noqa: BLE001 - upkeep, never a verdict
        r = {"spawned": 0, "problems": ["ensure_colonists raised %s: %s" % (type(ex).__name__, ex)]}
    if r.get("spawned") or r.get("problems"):
        rec = getattr(t, "_record", None)
        if callable(rec):
            rec("keep_colony before sweeping %d earlier-chain pawn(s): %s" % (len(doomed), r), r)
    return r


def _vanish_fixture(t, pid):
    """Remove a pawn THIS chain spawned (no death, no corpse) once a later row no longer needs it."""
    if pid:
        t.bridge_call("jawa/pawn_force_incapacitate", pawn=pid, action="vanish")


@contextmanager
def _fight_expected(t, pawn_ids, hediff="Bruise"):
    """Inside the block a safe_advance stop whose triggers are all `hediff` hurts of exactly these fixtures is resumed
    (clockgate.expected_disturbance + testenv_guards.expected_hurt). Nothing else widens."""
    import clockgate  # noqa: E402 - the same module instance suite.wait_ticks advances through
    import testenv_guards as TG  # noqa: E402
    with clockgate.expected_disturbance("fixture fight (%s)" % (hediff,), TG.expected_hurt(pawn_ids, hediff)):
        yield


def _spawn_lone_filler(t, x, z):
    """FILLIN_PROOF_FIX_BYSTANDER_DOWNED_MIDWAIT (HARNESS, 2026-10-26, job J20261026T090334Z-0c5943): the fill-in wait ran 3,000+
    ticks beside the map's own colonists (Hansol 46068 went downed, health 1, at tick 6601, a pawn the chain never spawned and
    _prep_plot never touched; the wait's stop is a real-harm stop and stays). The fixture's colonist spawns FIRST (the colony
    never reads empty), then every OTHER living player pawn that no chain spawned is vanished (no death, no corpse), the same
    sweep deep_stone_live makes, so the only pawn left to wade a dug cell is the one the chain watches."""
    pid = _spawn_pawn_at(t, "Colonist", x, z)
    if not (t._guard() and pid):
        return pid
    mine = set(p for _, p in _SPAWNED)
    ps = t.bridge_call("jawa/list_pawns", limit=400) or {}
    for p in ps.get("pawns") or []:
        if p.get("isPlayer") and not p.get("dead") and p.get("id") and p.get("id") not in mine:
            t.bridge_call("jawa/pawn_force_incapacitate", pawn=p.get("id"), action="vanish")
    return pid


def _spawn_pawn_at(t, kind, x, z, faction="player"):
    _sweep_earlier_chains(t)
    r = t.bridge_call("jawa/spawn_pawn", kindDef=kind, x=x, z=z, faction=faction, count=1)
    row = ((r or {}).get("pawns") or [{}])[0]
    _SPAWNED.append((_chain_token(t), row.get("id")))
    if t._guard() and not row.get("id"):
        # a pawn that never spawned makes every `is not True` / "cover intact" check below pass vacuously
        raise ExpectationFailed("UNMEASURED: spawn_pawn %s at (%d,%d) returned no id: %r" % (kind, x, z, r))
    return row.get("id")


def _stage_shovel(t, pid):
    """SHOVELS_BUILD_NO_DIGGING_BARE_HANDED: a colonist with no shovel in its pack gets no dig or fill job, so a row that is
    about the dig or the fill (not the shovel) stages one first. Not staged = UNMEASURED, never a mod FAIL."""
    if not t._guard():
        return
    ok, why = shovel_stage.give_shovel(t.bridge_call, pid)
    if not ok:
        raise ExpectationFailed("UNMEASURED: shovel not staged for %s: %s" % (pid, why))


def _pit_held(t, pid, cells):
    """SUPERDEEP_HOLDER_RETIRE_1: a held pawn STAYS SPAWNED (no holder container), so capture is read
    from jawa/flowworks_pit_report's trap verdict on whichever pit cell the pawn stands on, never from
    its absence in list_pawns (the retired holder model). None = the pawn is on no pit cell."""
    for x, z in cells:
        r = t.bridge_call("jawa/flowworks_pit_report", x=x, z=z) or {}
        for p in r.get("pawns") or []:
            if p.get("id") == pid:
                return bool(p.get("held"))
    return None


def _pawn_xz(t, pid):
    r = t.bridge_call("jawa/list_pawns", limit=200)
    for p in ((r or {}).get("pawns") or []):
        if p.get("id") == pid:
            return p.get("x"), p.get("z")
    return None, None


def _march(t, pid, x, z, ticks=300):
    t.bridge_call("jawa/order_pawn", pawnId=pid, x=x, z=z)
    t.wait_ticks(ticks)


FLYER_LAND_TICKS = 180     # validation_v2.FLYER_LAND_TICKS: a short vanilla PawnFlyer hop lands well inside this


def _force_into(t, pid, x, z):
    """FLOWWORKS_PIT_FALL_ONLY_FORCED_1 (owner, 2026-10-06): "You can't fall in by careless colonist pathing. Only if
    they get blown/forced in do they fall. Enemies can fall if the pit is concealed or they are forced/blown in."
    RM_PitPathing refuses a walk into an OPEN ladderless D=4 cell, so a pawn is put INTO an open pit only by force:
    RM_PromotionProofs.ProofForcedFlyer throws it (vanilla PawnFlyer_Stun; an unstunned PawnFlyer is a jump and lands
    safely by pitJumpLandsSafe) onto (x,z), the landing running through
    PawnFlyer.RespawnPawn -> RM_Patch_PawnFlyer_LandInPit (validation_v2 P3f's route). A launch that did not happen
    is UNMEASURED, never a capture verdict.
    RULED OUT (2026-10-11 live, PIT_CHAINS_REPAIR_STALE_SINCE_RULING): `_march` into an uncovered pit -- the path veto
    (790fd4e8d) keeps every walker out, so pit_captures_hostile read 0/3 and two toggle chains FAILed on the ruling."""
    r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_PromotionProofs", method="ProofForcedFlyer",
                      args="%s,%d,%d" % (pid, x, z))
    res = str((r or {}).get("result", ""))
    if t._guard() and ("launched=True" not in res.split() or "def=PawnFlyer_Stun" not in res.split()):
        raise ExpectationFailed("UNMEASURED: ProofForcedFlyer did not throw %s onto (%d,%d) (stale DLL? want def=PawnFlyer_Stun): %s"
                                % (pid, x, z, res or r))
    t.wait_ticks(FLYER_LAND_TICKS)
    return res


def _limitless_source(t, key, w=10, h=6, terrain="WaterDeep"):
    """Paint a deep-liquid strip at the plot's west edge BEFORE any excavation touches it
    (classification happens once on first contact). `terrain` names the liquid (the body's fluid is its terrain's).
    Mid-map, so the body is LIMITED (~5 units/cell), never limitless: limitless needs map-edge contact (ruling 16)."""
    x0, z0 = _plot(t, key)
    _stage(t, "jawa/set_terrain_batch", ops="%s:%s" % (terrain, _rect(x0, z0 + 4, w, h)))
    return x0, z0


def _limited_pond(t, key, size=5, terrain="WaterShallow", dz=4):
    """A size x size pond at (x0+3, z0+dz). A pond's body stays classified for the life of the map (ruling 16), and
    classification joins any 8-adjacent cell of an earlier body, even one repainted Soil. `_prep_plot`'s reset
    (ProofResetRect) releases every body's claim on the plot + buffer (PLOT_D_BODY_PRUNE_STALE_SEA), but two ponds
    WITHIN one chain share a reset: give each its own rows (`dz`) WITH A DRY ROW BETWEEN PONDS, and gate on
    `_expect_fresh_pond`."""
    x0, z0 = _plot(t, key)
    px, pz = x0 + 3, z0 + dz
    _stage(t, "jawa/set_terrain_batch", ops="%s:%s" % (terrain, _rect(px, pz, size, size)))
    return px, pz


def _expect_fresh_pond(t, px, pz, size=5):
    """Classify the pond NOW and require a body formed by this call (not an earlier chain's sticky one); UNMEASURED
    otherwise -- an inherited, drained body made toggle_recession watch a draw that could not happen."""
    if not t._guard():
        return {}
    r = t.bridge_call("jawa/flowworks_body_report", x=px + size // 2, z=pz + size // 2, classify=True) or {}
    if not r.get("formedByThisCall"):
        raise ExpectationFailed("UNMEASURED: the pond at (%d,%d) is an earlier body (sticky), not this chain's: %r"
                                % (px, pz, r))
    return r


def _fill_fluid(t, x, z, f, fluid):
    """Fill an excavated cell with a NAMED fluid (LIQUID_BODY_FLUID_IDENTITY_1 step 3); refuses another fluid's cell."""
    r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_FluidIdentityProof",
                      method="ProofFillWithFluid", args="%d,%d,%g,%s" % (x, z, f * 0.5, fluid))
    res = str((r or {}).get("result", ""))
    if t._guard() and not res.startswith("FILLED"):
        raise ExpectationFailed("fill %s (%d,%d,F=%d) failed: %s" % (fluid, x, z, f, res or r))
    return res


def _light(t, x, z):
    """Phase 6: light a liquid cell through RM_LiquidFire directly. "LIT ..." when it took. (A vanilla Fire next to a
    flammable fill does the same via the Fire.SpawnSetup hook, but `jawa/map_fire` cannot start one on bare canal fill
    terrain: it has no Flammability -- see plot_E_fire's RULED OUT.)"""
    r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_LiquidFireProof",
                      method="ProofIgnite", args="%d,%d" % (x, z))
    return str((r or {}).get("result", ""))


FLAME = "RM_LiquidFlame"   # Phase 6: the burning-liquid flame; vanilla "Fire" dies on liquid terrain (no fuel)


def _channel_from(x0, z, n):
    """A 1xn run starting at x0 (the mouth)."""
    return _line(x0, z, n)


TAR_TICKS_PER_TILE = 360   # RM_Fluid_Tar's FluidDef.ticksPerTile (validation_v2 X7: stride 6 PROVISIONAL = 360/60)


def _pulses_for_one_move(ticks_per_tile, floor=3):
    """Pulses a window needs so a donor of this fluid gives at least once. Mirrors RM_StockMath.ViscosityStride: a
    viscous fluid gives only on pulses whose count is a multiple of its stride (tar 6), so a 3-pulse window holds a
    giving pulse only half the time -- the 2026-10-11 tar_front_lags_water 0/10 FAIL proved nothing about the mod."""
    stride = 1 if ticks_per_tile <= 60 else max(1, (ticks_per_tile + 30) // 60)
    return max(floor, stride)


def _engine(t):
    """jawa/flowworks_engine_state (read-only): depthEngineEnabled, nextPulseTick, pulseIntervalTicks. {} offline."""
    if not t._guard():
        return {}
    return t.bridge_call("jawa/flowworks_engine_state") or {}


def _body_stock(t, x, z):
    """The stock of the body behind source cell (x,z), never forming one (classify=False). None = no reading."""
    if not t._guard():
        return None
    r = t.bridge_call("jawa/flowworks_body_report", x=x, z=z, classify=False) or {}
    st = (r.get("body") or {}).get("stock")
    return float(st) if r.get("success") and st is not None else None


def _source_feed_verdict(e0, e1, stock0, stock1, wet):
    """CANAL_FILL_FRONT_TRACE_MOUTH_STAYS_DRY: decide a dry mouth beside a stocked source from readings, not a guess.
    e0/e1 = jawa/flowworks_engine_state before/after the window; stock0/1 = the source body's stock; wet = the mouth
    (or channel) took liquid. Returns (verdict, why): "PASS", "UNMEASURED" (no pulse ran: not the feed's fault -- an
    engine left off by an earlier chain, or a nextPulseTick stranded ahead of the clock), or "FAIL" (pulses ran and
    the source still did not feed: the mod's source-feed path, with the numbers)."""
    if wet:
        return "PASS", ""
    if not e0.get("success") or not e1.get("success"):
        return "UNMEASURED", "engine_state unreadable (%r / %r): cannot tell a stalled engine from a dead feed" % (e0, e1)
    if not e0.get("depthEngineEnabled") or not e1.get("depthEngineEnabled"):
        return "UNMEASURED", ("depth engine OFF across the window (before %s, after %s): a setting leaked from an earlier "
                              "chain, nothing could pour" % (e0.get("depthEngineEnabled"), e1.get("depthEngineEnabled")))
    n0, n1 = e0.get("nextPulseTick"), e1.get("nextPulseTick")
    step = e1.get("pulseIntervalTicks") or 0
    if n0 is None or n1 is None or n1 == n0:
        return "UNMEASURED", ("no pulse fired in the window: nextPulseTick %s -> %s (tick %s -> %s); the schedule, not "
                              "the feed" % (n0, n1, e0.get("ticksGame"), e1.get("ticksGame")))
    fired = (n1 - n0) // step if step and n0 >= 0 else "?"
    moved = "" if stock0 is None or stock1 is None else (
        "; source stock %s -> %s (%s)" % (stock0, stock1,
                                          "debited, yet the channel is dry: the liquid went elsewhere" if stock1 < stock0
                                          else "never debited: the source refused every pulse"))
    return "FAIL", "~%s pulse(s) fired (nextPulseTick %s -> %s, engine on) and the channel stayed dry%s" % (
        fired, n0, n1, moved)


def _expect_source_fed(t, e0, stock0, src_xz, wet, what):
    """Raise per _source_feed_verdict (UNMEASURED prefix for a stalled engine); no-op offline or when wet."""
    if not t._guard() or wet:
        return
    verdict, why = _source_feed_verdict(e0, _engine(t), stock0, _body_stock(t, *src_xz), wet)
    if verdict == "UNMEASURED":
        raise ExpectationFailed("UNMEASURED: %s: %s" % (what, why))
    if verdict == "FAIL":
        raise ExpectationFailed("%s: %s" % (what, why))


# =============================================================== CANAL BARS

@suite.chain("plot_A_dug_channel")
def plot_A_dug_channel(t):
    """Plot A: a 1x8 D=1 run on Soil, dry. One shot, several bars."""
    x0, z0 = _prep_plot(t, "A")
    z = z0 + 6
    cells = _line(x0 + 4, z, 8)
    _dig_run(t, cells, 1)
    with t.component("canal_dug_channel_look",
                     shows=["canal_reads_as_dug_channel", "never_gravel_path"]):
        _expect_state(t, cells, depth=1, fill=0, what="dry channel")
        # the engine reports excavated and the terrain swapped to the empty-channel def
        r = t.bridge_call("jawa/canal_cell_report", x=cells[0][0], z=cells[0][1])
        if t._guard():
            _expect((r or {}).get("terrain") == "RM_Channel_Empty", "terrain at the dug cell is not RM_Channel_Empty: %r" % r)
        _frame(t, cells[0][0], z, 8, 1)
    with t.component("canal_dry_obstacle_look", shows=["canal_dry_reads_as_obstacle"]):
        # ruled pathCost 30 for a dry D=1 cell (build program Phase 5, ruling 17)
        r = t.bridge_call("jawa/get_defs", defs="TerrainDef/RM_Channel_Empty")
        if t._guard():
            # the def's own pathCost field, as a number: a substring probe over the whole reply also matched 300-309
            # and any other 30 in the dump
            pc = _def_field(r, "pathCost")
            _expect(pc == 30, "RM_Channel_Empty pathCost is %r, not the ruled 30: %s" % (pc, str(r)[:300]))
        _frame(t, cells[0][0], z, 8, 1)
    with t.component("filled_excavation_obstacle_look", shows=["filled_excavation_reads_as_obstacle"]):
        _fill(t, cells[0][0], z, 1)
        _expect_state(t, cells[:1], depth=1, fill=1, what="filled cell")
        _frame(t, cells[0][0], z, 8, 1)


@suite.chain("plot_B_fill_tiers")
def plot_B_fill_tiers(t):
    """Plot B: five parallel 1x6 runs at D=5 filled to F=0..4 (dry, 0.5 .. 2 m of water) and a sixth holding 0.2 m (the
    bar's under-25 cm look, staged through ProofFillWithFluid in metres) with the engine frozen, so a pulse cannot
    equalise them. The engine is restored in `finally` by `_setting`. selftest_fill_scenes_dig_first pins it."""
    x0, z0 = _prep_plot(t, "B")
    runs = [_line(x0 + 3, z0 + 2 + 3 * i, 6) for i in range(FILL_TIERS)]
    for r in runs:
        _dig_run(t, r, FILL_TIER_DEPTH)
    with _setting(t, "depthEngineEnabled", False):
        for f, r in enumerate(runs):
            for x, z in r:
                _fill(t, x, z, f)
        with t.component("partial_fill_two_look", shows=["canal_partial_fill_distinct"]):
            _expect_state(t, runs[1], depth=FILL_TIER_DEPTH, fill=1, what="run F=1")
            _expect_state(t, runs[3], depth=FILL_TIER_DEPTH, fill=3, what="run F=3")
            _frame(t, x0 + 3, z0 + 2, 6, 3 * FILL_TIERS - 2)
        with t.component("fill_tier_four_look", shows=["fill_tier_legible"]):
            for f, r in enumerate(runs):
                _expect_state(t, r[:1], fill=f, what="tier F=%d" % f)
            _frame(t, x0 + 3, z0 + 2, 6, 3 * FILL_TIERS - 2)
        with t.component("fill_tier_under_quarter_metre_look", shows=["fill_tier_legible"]):
            # a sixth run holding 0.2 m: RM_FluidIdentityProof.ProofFillWithFluid takes METRES and stores decilitres, so a
            # sub-notch fill IS stageable (Stage 6 visit 1, 2026-11-15; it read UNMEASURED "no bridge tool" before)
            sub = _line(x0 + 3, z0 + 2 + 3 * FILL_TIERS, 6)
            _dig_run(t, sub, FILL_TIER_DEPTH)
            for x, z in sub:
                r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_FluidIdentityProof",
                                  method="ProofFillWithFluid", args="%d,%d,0.2,RM_Fluid_Water" % (x, z))
                if t._guard():
                    _expect(str((r or {}).get("result", "")).startswith("FILLED"), "sub-notch fill (%d,%d): %r" % (x, z, r))
            if t._guard():
                w = _water(t, sub)
                _expect(all(0 < v < 0.5 for v in w), "sub-notch run water %r levels, not in (0, 0.5) (under 25 cm)" % w)
            _frame(t, x0 + 3, z0 + 2, 6, 3 * FILL_TIERS + 1)
        with t.component("depth_and_fill_joint_look", shows=["depth_and_fill_jointly_legible"]):
            # the bar's grid, in metres: 1 m of water in 1, 2 and 4 m holes, and 4 m holes holding 0.5, 1 and 2 m (the 4 m
            # hole with 1 m is shared). A notch is 0.5 m: pads are (hole D, fill F) = (2,2) (4,2) (8,2) (8,1) (8,4).
            for k, (d, f) in enumerate(JOINT_PADS):
                cx, cz = x0 + 14 + 2 * k, z0 + 5
                _dig(t, cx, cz, d)
                _fill(t, cx, cz, f)
            _expect_state(t, [(x0 + 14 + 2 * (len(JOINT_PADS) - 1), z0 + 5)], depth=JOINT_PADS[-1][0], fill=JOINT_PADS[-1][1],
                          what="joint pad D=%d" % JOINT_PADS[-1][0])
            _frame(t, x0 + 14, z0 + 3, 2 * len(JOINT_PADS), 5)


@suite.chain("plot_C_limitless_canal")
def plot_C_limitless_canal(t):
    """Plot C: a 1x10 D=1 channel dug from a painted (limited, mid-map) deep-water body, engine running."""
    x0, z0 = _prep_plot(t, "C")
    _limitless_source(t, "C")
    z = z0 + 6
    cells = _channel_from(x0 + 10, z, 10)
    shot_rect = (x0, z0 + 2, 22, 10)
    with t.component("canal_digs_from_source"):
        _dig_run(t, cells, 1)
        _expect_state(t, cells, depth=1, what="channel")
    with t.component("canal_fill_front", shows=["canal_fill_front_watchable"]):
        # 2026-10-11 live (EXT_LIQUID_REDS_HUNT_FIVE_AT_ONCE): mouth F=0 after 3 pulses with NO reading of the source,
        # so MOD and SITE could not be told apart. The strip is mid-map, so its body is LIMITED (ruling 16 needs edge
        # contact), not limitless as this chain was named for -- but a 60-cell body still holds ~300. Read it first:
        # a source that is not a source, or holds nothing, is UNMEASURED/SITE; a stocked source the mouth never drew
        # from is the mod's source-feed path (FAIL, with the stock in the message).
        # The engine state and the stock are read either side of the window: _source_feed_verdict tells a stalled
        # schedule (UNMEASURED) from a source that never fed (FAIL).
        src, stock0, e0 = {}, None, {}
        if t._guard():
            src = t.bridge_call("jawa/flowworks_body_report", x=x0 + 9, z=z, classify=True) or {}
            stock0 = (src.get("body") or {}).get("stock")
            if not src.get("success") or not src.get("isSourceCell") or stock0 is None or stock0 <= 0:
                raise ExpectationFailed("UNMEASURED: the painted source at (%d,%d) is not a stocked source: %r"
                                        % (x0 + 9, z, src))
            e0 = _engine(t)
        _wait(t, PULSE)
        p1 = _frame(t, *shot_rect, name="C_pulse1")
        _wait(t, 2 * PULSE)
        p3 = _frame(t, *shot_rect, name="C_pulse3")
        _diptych(t, p1, p3, "C_fill_front")
        if t._guard():
            # CANAL_FRONT_FIX_WRONG_END_WETS_FIRST (owner 2026-10-12, by card): the wet front must advance outward from the
            # mouth like a flood front. Water used to race the whole run in one pulse and wet the far end first (the old
            # accept-far-end-first bar is reverted). Kernel: creepWaterEnabled, one cell per pulse. Bar: the mouth is wet,
            # the front has not run past ~one cell per pulse (3 pulses, +1 slack for window jitter), and every level the
            # body paid is in the channel.
            # wetness is exact water > 0 (_water), not F>=1: a D=1 cell levelled with the source holds < 1 notch
            ws = _water(t, cells)
            wet = (ws[0] if ws else 0) > 0
            _expect_source_fed(t, e0, stock0, (x0 + 9, z), wet, "mouth cell holds no water after 3 pulses from a stocked source")
            far = max([i for i, w in enumerate(ws) if w > 0], default=-1)
            _expect(far <= 3, "wet front ran %d cells from the mouth in 3 pulses (cap 3 + 1 slack): far end wetted first? %s"
                    % (far, _fmt_levels(ws)))
            stock1 = _body_stock(t, x0 + 9, z)
            if stock0 is not None and stock1 is not None:
                # the body pays 1 unit per level (water); refill after the first debit adds a fraction (< 1 in 3 pulses)
                _expect(abs((stock0 - stock1) - sum(ws)) < 1.0,
                        "source paid %.3f but the channel holds %.3f levels %s: a debit that landed nowhere"
                        % (stock0 - stock1, sum(ws), _fmt_levels(ws)))
    with t.component("canal_fill_spreads", shows=["canal_fill_spreads_along_itself"]):
        _settle(t, cells, budget_pulses=20)
        if t._guard():
            ws = _water(t, cells)
            _expect(all(w > 0 for w in ws), "channel has a dry gap or dry cell after settle: %s" % _fmt_levels(ws))
        _frame(t, *shot_rect)
    with t.component("canal_holds_only_channel",
                     shows=["canal_holds_only_the_channel", "never_liquid_on_open_ground"]):
        # the mouth's ring touches the painted source strip (x0..x0+9, z0+4..z0+9), which reads D=4 F=4 by design
        _expect_dry_ring(t, cells, skip=[(x0 + 9, z + dz) for dz in (-1, 0, 1)])
        _frame(t, *shot_rect)
    with t.component("canal_same_liquid_look", shows=["canal_reads_as_same_liquid_as_reservoir"]):
        _frame(t, x0, z0 + 2, 22, 10)


@suite.chain("plot_C2_tar_and_fluids")
def plot_C2_tar_and_fluids(t):
    """Tar vs water fill front (FluidDef.ticksPerTile: tar 360 vs water 60), and the two-fluids-side-by-side
    bar (fluid identity is per cell via ProofFillWithFluid, so one map holds both)."""
    x0, z0 = _prep_plot(t, "T")
    _plot_C2_body(t, x0, z0)


def _expect_tar_lag(t, cells):
    """State delta: tar's wet front at pulse 3 is strictly shorter than water's (water front = full run today) AND
    non-empty: a channel that took no liquid at all (wet 0) used to PASS as "viscosity lag"."""
    if not t._guard():
        return
    wet = sum(1 for w in _water(t, cells) if w > 0)
    _expect(wet >= 1, "tar channel took no liquid at all: no front to compare (%d/%d wet)" % (wet, len(cells)))
    _expect(wet < len(cells), "tar wet front reached all %d cells: no viscosity lag" % len(cells))


def _plot_C2_body(t, x0, z0):
    # The source is TAR terrain, so its body is tar (per-body fluid identity); read back before the channel is dug.
    _limitless_source(t, "T", terrain="RM_TarDeep")
    with t.component("tar_fluid_set"):
        _expect_body_fluid(t, x0 + 9, z0 + 6, TAR)
    cells = _channel_from(x0 + 10, z0 + 6, 10)
    _dig_run(t, cells, 1)
    with t.component("tar_front_lags_water", toggle="viscosityEnabled", shows=["tar_fill_front_lags_water"]):
        # One full viscosity stride (6 pulses for tar), not 3: tar gives only on every 6th pulse, so 3 pulses held a
        # giving pulse half the time and "0/10 wet" was a coin toss (validation_v2 X7 accepts tar 0 at pulse 3).
        e0 = _engine(t)
        stock0 = _body_stock(t, x0 + 9, z0 + 6)
        _wait(t, PULSE)
        p1 = _frame(t, x0, z0 + 2, 22, 10, "T_pulse1")
        _wait(t, (_pulses_for_one_move(TAR_TICKS_PER_TILE) - 1) * PULSE)
        p3 = _frame(t, x0, z0 + 2, 22, 10, "T_pulse3")
        _diptych(t, p1, p3, "T_tar_front")
        if t._guard():
            wet = any(w > 0 for w in _water(t, cells))
            _expect_source_fed(t, e0, stock0, (x0 + 9, z0 + 6), wet,
                               "tar channel took no liquid in one full viscosity stride")
        _expect_tar_lag(t, cells)
    with t.component("two_fluids_side_by_side", shows=["fill_fluid_distinct"]):
        # Per-body fluid identity is built (RM_FluidIdentity / ProofFillWithFluid names the fluid per
        # cell), so two fluids share one map: a tar run and a water run, dug side by side and filled
        # to the same tier, and the frame shows they read differently.
        tar_run = _line(x0 + 4, z0 + 0, 6)      # both runs SOUTH of the tar strip (z0+4..z0+9), never on it
        water_run = _line(x0 + 4, z0 + 2, 6)
        _dig_run(t, tar_run + water_run, 1)
        for x, z in tar_run:
            _fill_fluid(t, x, z, 1, "RM_Fluid_Tar")
        for x, z in water_run:
            _fill_fluid(t, x, z, 1, "RM_Fluid_Water")
        _frame(t, x0 + 4, z0, 6, 3)


@suite.chain("plot_D_limited_pond")
def plot_D_limited_pond(t):
    """Plot D: a limited 5x5 pond drawn down through a 1x12 D=3 channel; then recharge."""
    x0, z0 = _prep_plot(t, "D")
    _plot_D_body(t, x0, z0)


POND_FRACTION = 0.2   # the pond is staged at a fifth of its capacity (the deleted budget slider's old job)


def _pond_stock(t, px, pz, size=5):
    """The pond body's stock read at its centre (classify=False: never forms a body), or raise UNMEASURED."""
    cx, cz = px + size // 2, pz + size // 2
    r = t.bridge_call("jawa/flowworks_body_report", x=cx, z=cz, classify=False) or {}
    st = (r.get("body") or {}).get("stock")
    if not r.get("success") or st is None:
        raise ExpectationFailed("UNMEASURED: no pond body at (%d,%d) to read: %r" % (cx, cz, r))
    return float(st)


def _plot_D_body(t, x0, z0):
    px, pz = _limited_pond(t, "D", dz=10)    # rows 10-14: toggle_recession ponds rows 4-8 and 0-2; rows 3 and 9 stay dry
    z = pz + 2
    cells = _channel_from(px + 5, z, 12)
    shot = (px - 1, pz - 1, 18, 8)
    box = {}
    with t.component("pond_before_draw"):
        # a SMALL pond: 25 cells x at most 4 notches = 100 notches at capacity, staged at 0.2 of it = 20 or less < the 36 the
        # D=3 channel holds, so the draw really empties it. LIQUID_DEPTH_REWIRE_FIVE_IS_DEAD deleted the pond budget slider
        # that used to size it (D4): the pond is classified at the shipped settings, then its stock is SET to 0.2 of capacity
        # by RM_NorthstarProofs.ProofSetBodyFraction. A body that did not form on this call is sticky from an earlier run on
        # this map: UNMEASURED.
        if t._guard():
            r = t.bridge_call("jawa/flowworks_body_report", x=px + 2, z=pz + 2, classify=True) or {}
            if not r.get("formedByThisCall") or (r.get("body") or {}).get("limitless") is not False:
                raise ExpectationFailed("UNMEASURED: the pond did not form fresh and limited: %r" % (r,))
            rs = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_NorthstarProofs", method="ProofSetBodyFraction",
                               args="%d;%d;%s" % (px + 2, pz + 2, POND_FRACTION))
            res = str((rs or {}).get("result", ""))
            if not res.startswith("SET"):
                raise ExpectationFailed("UNMEASURED: could not stage the pond at %s of capacity: %s" % (POND_FRACTION, res or rs))
        box["before"] = _frame(t, *shot, name="D_before")
    with t.component("pond_drawn_down",
                     shows=["reservoir_fill_visibly_drops", "never_full_reservoir_after_heavy_draw"]):
        _dig_run(t, cells, 3)
        _settle(t, cells, budget_pulses=40)
        if t._guard():
            ws = _water(t, cells)
            _expect(any(w > 0 for w in ws), "channel never took liquid from the pond: %s" % _fmt_levels(ws))
        after = _frame(t, *shot, name="D_after")
        _diptych(t, box.get("before"), after, "D_pond_draw")
    # pond_shoreline_recedes is DELETED (2026-10-24, FLOWWORKS_MODCHECK_FIX_SIX_STANDING_FAILS): this pond is FLAT, and
    # under the owner's exactly-level surface (pond_depth_design_2026-10-16.md: dry squares are derived from one level
    # surface) a flat pond has no edge that dries first -- its drained sub-level residue lies over every square, so the
    # far corner stayed a source forever. reservoir_shoreline_recedes is now shown by toggle_recession's recession_on,
    # on a shelving pond whose shallow rim really dries round a wet deep core.
    with t.component("pond_empty_stops_flow", shows=["empty_reservoir_stops_flow"]):
        # RULED OUT (2026-10-11 live, EXT_LIQUID_REDS_HUNT_FIVE_AT_ONCE): a "no-op re-dig" with deepenLevels=3 -- the
        # drive ADDS levels, so it cut D=3 -> D=4 and the still-stocked 125-unit pond fed the new room: tail [4,4,4]
        # read as "fed with the pond empty". Now: read the pond's stock, require it EMPTY, then the channel's total
        # must not rise over 10 quiet pulses (no source, no refill).
        with _setting(t, "refillEnabled", False):
            if t._guard():
                st0 = _pond_stock(t, px, pz)
                # EMPTY = below one unit: a debit needs a whole unit (RM_StockMath.CanDebit), and trickle refill during
                # the draw leaves a drawn-down pond at a fraction, never exactly 0
                if st0 >= 1.0:
                    raise ExpectationFailed("UNMEASURED: the pond is not empty after the draw (stock %.2f)" % st0)
                f0 = sum(_water(t, cells))
            _wait(t, 10 * PULSE)
            if t._guard():
                f1 = sum(_water(t, cells))
                st1 = _pond_stock(t, px, pz)
                _expect(f1 <= f0 + 1e-3 and st1 < 1.0, "the channel still gained liquid from an empty pond: water total %.3f -> %.3f, "
                        "stock %.2f -> %.2f" % (f0, f1, st0, st1))
            _frame(t, *shot)
    with t.component("pond_recharge_visible", toggle="refillEnabled",
                     shows=["reservoir_recharge_progress_visible"]):
        # the STATE half (2026-10-11 review: this claimed refillEnabled with frames only): pond stock + channel fill
        # must rise. The SUM, not the stock alone: once refill lifts the stock past one unit the still-thirsty channel
        # may debit it (CanDebit), moving a unit from stock to fill, so stock alone can fall while refill works. The
        # frames stay for the look; under budget 0.2 a restored shore cell needs stock >= 2, so the picture may
        # legitimately show little -- the judge reads the frame, this reads the liquid.
        if t._guard():
            a = _pond_stock(t, px, pz) + sum(_water(t, cells))
        s0 = _frame(t, *shot, name="D_recharge0")
        _wait(t, 20 * PULSE)
        s1 = _frame(t, *shot, name="D_recharge1")
        _diptych(t, s0, s1, "D_recharge")
        if t._guard():
            b = _pond_stock(t, px, pz) + sum(_water(t, cells))
            _expect(b > a, "the drained pond did not recharge with refill ON (stock + channel water %.3f -> %.3f)" % (a, b))


@suite.chain("plot_E_fire")
def plot_E_fire(t):
    """Plot E (tar, Phase 6 fire ON): 1x8 D=1 tar channel from a limited RM_TarShallow pond, ignite the far end.
    Engine: RM_LiquidFire (FLOWWORKS_BUILD_PROGRAM_1 Phase 6) — one RM_LiquidFlame per burning cell, the front
    creeps 120 ticks/cell (tar, PROVISIONAL) back to the pond, burn = 1 level/day (ruling 7).
    RULED OUT (kept): counting vanilla "Fire" — it self-destroys on liquid terrain (Fire.DoComplexCalcs:
    flammabilityMax < 0.01), so the old LiquidIgnition spike could never have shown a lasting burn.
    Fire-safety: the 8-cell buffer is bare Soil (no plants); `_prep_plot` clears all things."""
    x0, z0 = _prep_plot(t, "E")
    px, pz = _limited_pond(t, "E", terrain="RM_TarShallow")
    cells = _channel_from(px + 5, pz + 2, 8)
    shot = (px - 1, pz - 1, 16, 8)
    _dig_run(t, cells, 1)
    with _setting(t, "canalFireEnabled", True):
        for x, z in cells:
            _fill_fluid(t, x, z, 1, "RM_Fluid_Tar")
        # RULED OUT (2026-10-11 live, fire_reaches_reservoir): _ignite (vanilla FireUtility.TryStartFireIn) on a tar
        # channel -- canal fill terrain has no Flammability and _prep_plot cleared every thing, so no vanilla Fire
        # spawned, the Fire.SpawnSetup hook never ran and the run was never lit (0 flames anywhere). _light goes
        # through RM_LiquidFire directly, as toggle_canal_fire does.
        lit = _light(t, *cells[-1])
        _wait(t, 5 * PULSE)
        # fire_burning_look / fire_persists_look / burned_channel_spent were CUT 2026-10-05: core row X10_canal_fire
        # fails whenever they would (flames on the run, still alight, spent F=0 + ash) at 1/20th the ticks.
        with t.component("fire_reaches_reservoir", shows=["canal_fire_reaches_reservoir"]):
            if t._guard() and not lit.startswith("LIT"):
                raise ExpectationFailed("UNMEASURED: the tar run was never lit, so no front to follow: %s" % lit)
            _wait(t, 24 * PULSE)
            if t._guard():
                fires = t.bridge_call("jawa/list_things", defName=FLAME, rect=_rect(px, pz, 5, 5), limit=200)
                _expect(len((fires or {}).get("things") or []) >= 1, "no flame at the pond cells within budget")
            _frame(t, *shot)


@suite.chain("plot_F_slime")
def plot_F_slime(t):
    """Plot F: a 1x6 D=3 slime run, each cell filled with a NAMED fluid (ProofFillWithFluid, per-cell identity; no
    ActiveFluid switch -- see _expect_body_fluid's RULED OUT) and a colonist walked into the middle cell."""
    x0, z0 = _prep_plot(t, "F")
    _plot_F_body(t, x0, z0)


def _plot_F_body(t, x0, z0):
    cells = _line(x0 + 6, z0 + 6, 6)
    _dig_run(t, cells, 3)
    with _setting(t, "depthEngineEnabled", False):
        with t.component("slime_fluid_set"):
            for x, z in cells:
                res = _fill_fluid(t, x, z, 3, SLIME)
                if t._guard():
                    _expect(res.endswith("fluid=" + SLIME), "cell (%d,%d) did not take %s: %s" % (x, z, SLIME, res))
        with t.component("slime_viscous_look", shows=["slime_reads_as_viscous_not_water"]):
            _expect_state(t, cells, fill=3, what="slime run")
            _frame(t, x0 + 6, z0 + 6, 6, 1)
        with t.component("slime_occupant_look", shows=["slime_occupant_below_surface"]):
            # SET DOWN in the middle cell, never walked in: a D=3 run off D=0 ground is a 1.5 m drop with no ladder, and the
            # pit path veto (RM_SuperdeepTrap.RelativeVeto; falls are forced only, FLOWWORKS_PIT_FALL_ONLY_FORCED_1) keeps a
            # walker out -- 2026-10-24 live the colonist ordered in from (x-2) stood at its spawn cell for 300 ticks. The bar
            # is the occupant's look in slime, not the walk (plot_H sets its deep-pad colonists down the same way).
            mid = cells[len(cells) // 2]
            pid = _spawn_pawn_at(t, "Colonist", mid[0], mid[1])
            t.wait_ticks(120)
            if t._guard():
                px, pz = _pawn_xz(t, pid)
                _expect((px, pz) in cells, "colonist is not inside the slime run: at %s,%s" % (px, pz))
            _frame(t, mid[0] - 3, mid[1] - 2, 7, 5)


# ============================================================== DEPTH / PIT BARS

@suite.chain("plot_H_depth_ladder")
def plot_H_depth_ladder(t):
    """Plot H: seven adjacent 2x3 pads at LADDER_NOTCHES = D 0,1,2,3,4,8,16 (undug, 0.5 .. 2 m, 4 m, 8 m: the bar's own ladder,
    0.5 m a notch) in one row; a colonist walked across the first five with superdeepCaptureEnabled OFF so it is not captured
    on D=4 before the frame, and a colonist set down on each of the 4 m and 8 m pads (no walk: a ladderless pit that deep is
    a fall, and the bar reads the draw height, not the descent)."""
    x0, z0 = _prep_plot(t, "H")
    # seven 2x3 pads, 2 wide each => x spans 14 cells
    pads = [[(x0 + 3 + k * 2 + i, z0 + 5 + j) for i in range(2) for j in range(3)] for k in range(len(LADDER_NOTCHES))]
    for d, pad in zip(LADDER_NOTCHES, pads):
        if d:
            _dig_run(t, pad, d)
    shot = (x0 + 3, z0 + 5, 2 * len(LADDER_NOTCHES), 3)
    with t.component("depth_ladder_look", shows=["pit_depth_ladder_legible"]):
        for d, pad in zip(LADDER_NOTCHES, pads):
            _expect_state(t, pad[:1], depth=d, what="pad D=%d" % d)
        _frame(t, *shot)
    with _setting(t, "superdeepCaptureEnabled", False):
        pid = _spawn_pawn_at(t, "Colonist", x0, z0 + 6)
        with t.component("pawn_height_ladder_look", shows=["pawn_height_ladder_legible"]):
            # pawn at the D=1 pad and at the D=4 pad -> diptych for "rises and lowers"
            _march(t, pid, pads[1][0][0], pads[1][0][1], 200)
            a = _frame(t, pads[1][0][0] - 3, pads[1][0][1] - 2, 7, 5, "H_d1")
            _march(t, pid, pads[4][0][0], pads[4][0][1], 300)
            b = _frame(t, pads[4][0][0] - 3, pads[4][0][1] - 2, 7, 5, "H_d4")
            _diptych(t, a, b, "H_height_ladder")
            # past 2 m: a colonist at 4 m (D=8) and at 8 m (D=16), "sits no lower in any hole deeper than 4 m"
            deep = {d: _spawn_pawn_at(t, "Colonist", pads[k][0][0], pads[k][0][1])
                    for k, d in enumerate(LADDER_NOTCHES) if d in (8, 16)}
            c = _frame(t, pads[5][0][0] - 3, pads[5][0][1] - 2, 7, 5, "H_d8")
            e = _frame(t, pads[6][0][0] - 3, pads[6][0][1] - 2, 7, 5, "H_d16")
            _diptych(t, c, e, "H_height_deep")
            if t._guard():
                _expect(all(deep.values()), "deep-pad colonists not spawned: %r" % deep)
        with t.component("pawn_lowers_deeper", shows=["pawn_lowers_on_deeper_cell"]):
            _march(t, pid, pads[2][0][0], pads[2][0][1], 200)
            a = _frame(t, pads[2][0][0] - 3, pads[2][0][1] - 2, 7, 5, "H_d2")
            _march(t, pid, pads[3][0][0], pads[3][0][1], 200)
            b = _frame(t, pads[3][0][0] - 3, pads[3][0][1] - 2, 7, 5, "H_d3")
            _diptych(t, a, b, "H_lowers")
        with t.component("pawn_rises_shallower", shows=["pawn_rises_on_shallower_cell"]):
            _march(t, pid, pads[3][0][0], pads[3][0][1], 200)
            a = _frame(t, pads[3][0][0] - 3, pads[3][0][1] - 2, 7, 5, "H_d3b")
            _march(t, pid, pads[1][0][0], pads[1][0][1], 300)
            b = _frame(t, pads[1][0][0] - 3, pads[1][0][1] - 2, 7, 5, "H_d1b")
            _diptych(t, a, b, "H_rises")


# A pit ROOM needs pitRoomMinDepthMetres = 3.0 m (owner card 2026-10-18, 84737505c5) = 6 notches of 0.5 m
# (RM_Volume.CentimetresPerNotch 50; RM_PitRooms.MinRoomNotches). A D=4 dig is 2.0 m: not a pit floor, so every
# chain that needs IsPitFloor (rooms, exposure) digs ROOM_DEPTH, never 4 (HARNESS, live FAIL 2026-10-24).
ROOM_DEPTH = 6


def _pit_cells(x0, z0):
    return [(x0 + 6 + i, z0 + 5 + j) for i in range(3) for j in range(3)]


@suite.chain("plot_G_pit", inputs=["Defs/**/*.xml"])   # the trap-art walk reads the Defs (modcheck/gate.py)
def plot_G_pit(t):
    """Plot G: a 3x3 D=4 superdeep area (the pit). Occupied/empty twin G' sits 8 cells east."""
    x0, z0 = _prep_plot(t, "G")
    pit = _pit_cells(x0, z0)
    twin = [(x + 9, z) for x, z in pit]
    _dig_run(t, pit, 4)
    _dig_run(t, twin, 4)
    shot = (x0 + 5, z0 + 4, 5, 5)
    twin_shot = (x0 + 5, z0 + 4, 14, 5)
    with t.component("pit_hole_look",
                     shows=["pit_reads_as_hole", "pit_reads_at_size", "pit_walls_have_visible_depth"]):
        _expect_state(t, pit, depth=4, what="pit")
        _frame(t, *shot)
    with t.component("pit_not_vanilla_trap", shows=["pit_not_vanilla_trap", "never_reads_as_building"]):
        # offline-checkable half: no FlowWorks def draws the vanilla spike-trap art as its texPath.
        # No exemption: RM_Ladder ships its own art since EXCAVATION_WALL_ART_1. A comment that merely
        # names the path is not a hit. Defs live beside northstar/, not inside it; the sanity probe
        # proves the walk saw the mod's defs, so an empty walk cannot pass.
        import xml.etree.ElementTree as ET
        ddir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Defs")
        hits, seen = [], set()
        for root, _, files in os.walk(ddir):
            for fn in files:
                if fn.endswith(".xml"):
                    for d in ET.parse(os.path.join(root, fn)).getroot():
                        seen.add(d.findtext("defName"))
                        tp = d.findtext("graphicData/texPath") or d.findtext("texturePath") or ""
                        if tp == "Things/Building/Security/TrapSpikeArmed":
                            hits.append(fn)
        _expect("RM_Channel_Superdeep" in seen and "RM_Spikes" in seen,
                "sanity probe: the def walk of %s did not see RM_Channel_Superdeep/RM_Spikes" % ddir)
        _expect(not hits, "defs still point at the vanilla TrapSpikeArmed art: %s" % sorted(set(hits)))
        _frame(t, *shot)
    with t.component("pit_captures_hostile", toggle="superdeepCaptureEnabled",
                     shows=["pit_occupant_below_floor", "pit_trapped_reads_as_trapped",
                            "pit_occupied_distinguishable", "never_snared_standing"]):
        caught = 0
        for i in range(3):       # traps ABSOLUTELY: 3/3 over distinct spawn points, forced onto distinct pit cells
            pid = _spawn_pawn_at(t, "Pirate", pit[0][0] - 3, pit[0][1] + i, faction="hostile")
            _force_into(t, pid, pit[3 + i][0], pit[3 + i][1])   # an open pit is entered only by force (ruling 10-06)
            if t._guard():
                caught += 1 if _pit_held(t, pid, pit) else 0
        _expect(caught == 3 if t._guard() else None, "superdeep captured %d/3 hostiles" % caught)
        _frame(t, *twin_shot)    # occupied pit beside the empty twin in one frame
    with t.component("pit_cover_invisible",
                     shows=["pit_covered_invisible", "pit_covered_seam_at_max_zoom"]):
        # PIT_COVER_FALL_REWIRE_1: a reinforced deck over the empty twin (nobody on it is heavy enough
        # to spring it), framed beside the open pit; the frame is the bar, the count is the guard.
        _stage(t, "jawa/spawn_batch", ops=";".join("RM_PitCover_ReinforcedFrame:%d,%d" % (x, z) for x, z in twin))
        if t._guard():
            r = t.bridge_call("jawa/list_things", defName="RM_PitCover_ReinforcedFrame",
                              rect=_rect(twin[0][0] - 1, twin[0][1] - 1, 5, 5))
            _expect((r or {}).get("countMatched") == 9, "reinforced cover deck did not stand on all 9 twin cells: %r" % r)
        _frame(t, *twin_shot)
    with t.component("ladder_state_look", toggle="ladderRequiredToExitEnabled",
                     shows=["ladder_state_legible"]):
        _stage(t, "jawa/spawn_batch", ops="%s:%d,%d" % (LADDER, pit[0][0] - 1, pit[0][1]))
        if t._guard():
            r = t.bridge_call("jawa/list_things", defName=LADDER, rect=_rect(pit[0][0] - 2, pit[0][1] - 1, 4, 3))
            _expect(bool((r or {}).get("things")), "RM_Ladder did not place beside the pit")
        _frame(t, *shot)
    with t.component("sluice_state_look", shows=["sluice_gate_state_legible"]):
        # FLOWWORKS_DOOR_FAMILY_1: a wooden sluice and a steel grate on the pit's west lip, framed.
        # Placeholder art (vanilla door mover) until the gate art lands; the frame is the bar.
        _stage(t, "jawa/spawn_batch", ops="%s:%d,%d" % (SLUICE, pit[0][0] - 1, pit[0][1] + 1), stuff="WoodLog")
        _stage(t, "jawa/spawn_batch", ops="%s:%d,%d" % (GRATE, pit[0][0] - 1, pit[0][1] + 2), stuff="Steel")
        if t._guard():
            for d in (SLUICE, GRATE):
                r = t.bridge_call("jawa/list_things", defName=d, rect=_rect(pit[0][0] - 2, pit[0][1] - 1, 3, 5))
                _expect(bool((r or {}).get("things")), "%s did not place on the pit lip" % d)
        _frame(t, *shot)
    with t.component("spikes_look", shows=["spikes_read_distinct"]):
        # CANAL_BOTTOM_SPIKES_1 built RM_Spikes (placeholder skullspike graphic until EXCAVATION_WALL_ART_1).
        _stage(t, "jawa/spawn_batch", ops="%s:%d,%d" % (SPIKES, pit[4][0], pit[4][1]))
        if t._guard():
            r = t.bridge_call("jawa/list_things", defName=SPIKES, rect=_rect(pit[4][0], pit[4][1], 1, 1))
            _expect(bool((r or {}).get("things")), "RM_Spikes did not place on the D=4 floor")
        _frame(t, *shot)


# =========================================================== TOGGLE COMPONENTS
# One component per Mod Settings toggle (plan section 2.5). ON = shipped default; OFF = flipped
# for that component and restored in `finally`. A component that only declares `toggle=` with no
# predicate is a floor cheat: a side with no predicate yet is an `_owed` component (UNMEASURED, no
# `toggle=`), and a toggle left with no predicate at all is named in validation.py EXTENSION_TOGGLES_OWED.
# Ticks are budgets.

def _order_fill_in(t, pid, cell):
    """Hand THIS colonist the fill-in at `cell` as a player order, after asking the mod's own WorkGiver whether it would.
    RULED OUT (2026-10-11 live, EXT_LIQUID_REDS_HUNT_FIVE_AT_ONCE fill_in_on): spawn a random colonist and wait for it to
    pick the designation up unprompted -- the job is Mining work (WorkGiver_FillInCanal), so a colonist incapable of or
    busy beyond Mining leaves D=1 and the row read as a mod FAIL with nothing read. A pawn that cannot do the work type
    is UNMEASURED; the WorkGiver refusing a designated cell with fill-in ON is the mod's own answer (FAIL)."""
    if not t._guard():
        return
    _stage_shovel(t, pid)
    # FILLIN_PROOF_FIX_ORDER_NEVER_FILLS: the pit is unpaid (the chain only digs it), so the WorkGiver's JobOnCell
    # (WorkGiver_FillInCanal.cs ~133-147) would attach a free gravel as targetB; a bare targetA order ends at once in
    # the RM_FillPaidCheck toil (JobDriver_FillInCanal.cs:67-77) and the cell stays dug. Stage gravel on the ground
    # (RM_DigSpoil.FindFillMaterial searches the map), let a tick pass (the WorkGiver caches "has material" per tick),
    # then order the job with that gravel as targetB, as the WorkGiver would.
    ok_, why_ = gravel_stage.spawn_fill_material(t.bridge_call, [(cell[0] - 1, cell[1])])
    if not ok_:
        raise ExpectationFailed("UNMEASURED: fill material not staged: %s" % why_)
    _wait(t, 2)
    # forced=True: the order below is a player order, and HasJobOnCell passes `forced` to its reservation check
    pr = t.bridge_call("jawa/flowworks_job_probe", x=cell[0], z=cell[1], kind="fillin", pawnId=pid, forced=True) or {}
    wg, pw = pr.get("workGiver") or {}, pr.get("pawn") or {}
    if not pr.get("success") or not pw:
        raise ExpectationFailed("UNMEASURED: flowworks_job_probe gave no pawn reading for %s: %r" % (pid, pr))
    if pw.get("workTypeDisabled") or pw.get("missingCapacity") or pw.get("canReach") is False:
        raise ExpectationFailed("UNMEASURED: the spawned colonist cannot do the fill-in (%r)" % pw)
    if not wg.get("hasJobOnCell") or not wg.get("jobDef"):
        raise ExpectationFailed("WorkGiver_FillInCanal hands no job on designated cell %s with fillInEnabled ON: %r" % (cell, wg))
    gv = (t.bridge_call("jawa/list_things", defName=gravel_stage.GRAVEL, rect=_rect(cell[0] - 1, cell[1], 1, 1)) or {}).get("things") or []
    if not gv or gv[0].get("id") is None:
        raise ExpectationFailed("UNMEASURED: the staged gravel is not on the ground at (%d,%d)" % (cell[0] - 1, cell[1]))
    o = t.bridge_call("jawa/ordered_job", pawnId=pid, jobDef=wg["jobDef"], targetAX=cell[0], targetAZ=cell[1],
                      targetBId=gv[0]["id"], count=1, waitTicks=60) or {}
    if not o.get("accepted"):
        raise ExpectationFailed("UNMEASURED: the fill-in order was not taken (reservation?): %r" % o)


FILL_IN_WORK = 1600 * 4    # JobDriver_FillInCanal.BaseWorkAmount at D=1: WorkToDeepen(0) / 2 = 3,200 x notch 1 / 2 = 1,600, x digLabourMultiplier 4.0 (site_spec RUN_SETTINGS and the shipped default)
FILL_IN_WORK_PER_TICK = 1.7   # RM_DigDepthMath.WorkPerTickAtSpeedOne: JobDriver_AffectFloor does 1.7 x MiningSpeed of work a tick
FILL_IN_TICKS_MAX = 50000   # FILLIN_PROOF_FIX_BUDGET_IGNORED_LABOUR_MULT: a MiningSpeed-floor (0.1) pawn needs 6,400 / 0.17 = 37,650 ticks; the old 16,000-tick sum (no x4, no 1.7) timed out at 20,000 with D=1 (J20261026T115804Z-46d3a2)


def _fill_in_budget(t, pid):
    """Ticks to wait for `pid` to finish a D=1 fill-in: FILL_IN_WORK / (FILL_IN_WORK_PER_TICK x its MiningSpeed)
    (JobDriver_AffectFloor does 1.7 x MiningSpeed of work a tick) x 1.25 + 600 for the walk, capped at FILL_IN_TICKS_MAX.
    RULED OUT (2026-10-24 modcheck, fill_in_on and fill_in_displacement_on both D=1): a flat 10-pulse (2,500-tick) wait --
    a fresh random colonist with Mining 0 works at the stat's 0.1 floor (vanilla MiningSpeed 0.04 + 0.12/level),
    37,650 ticks (6,400 / 0.17) for one notch; the earlier PASS had drawn a skilled one. An unread speed takes the cap."""
    sp = None
    r = t.bridge_call("jawa/pawn_stats", pawn=pid, stats="MiningSpeed") or {}
    for st in r.get("stats") or []:
        if isinstance(st, dict) and (st.get("stat") or st.get("defName")) == "MiningSpeed":
            try:
                sp = float(st.get("value"))
            except (TypeError, ValueError):
                sp = None
    if not sp or sp <= 0:
        return FILL_IN_TICKS_MAX
    return min(FILL_IN_TICKS_MAX, int(FILL_IN_WORK / (sp * FILL_IN_WORK_PER_TICK) * 1.25) + 600)


def _expect_dug_one(t, cell):
    """The fill-in budget is for ONE notch (FILL_IN_WORK is D=1's work, and one RM_FillInCanalJob raises the floor one
    notch: JobDriver_FillInCanal.BaseWorkAmount reads WorkToDeepen(current - 1)). Re-read the dug cell before ordering:
    FILLIN_PROOF_FIX_ORDER_NEVER_FILLS saw D=7 on a cell the chain dug with deepenLevels=1, and 20,000 ticks of waiting
    could never reach D=0 from there. A cell not at D=1 is the fixture's fault, so UNMEASURED with the depth named."""
    if not t._guard():
        return
    d = _rep(t, cell[0], cell[1]).get("depth")
    if d != 1:
        raise ExpectationFailed("UNMEASURED: fill-in fixture cell %s reads D=%r before the order, not the D=1 the chain dug; "
                                "one fill-in moves one notch, so its budget cannot reach D=0" % (cell, d))


def _wait_filled_in(t, pid, cell):
    """Advance in 2-pulse steps until `cell` reads D=0 or `_fill_in_budget` runs out (the caller's _expect_state
    decides). -> ticks waited."""
    budget, spent = _fill_in_budget(t, pid), 0
    while spent < budget and t._guard():
        step = min(2 * PULSE, budget - spent)
        _wait(t, step)
        spent += step
        if t._guard() and _rep(t, cell[0], cell[1]).get("depth") == 0:
            break
    return spent


@suite.chain("toggle_fill_in")
def toggle_fill_in(t):
    x0, z0 = _prep_plot(t, "E")
    a, b = (x0 + 4, z0 + 6), (x0 + 6, z0 + 6)
    for c in (a, b):
        _dig(t, c[0], c[1], 1)
        _fill(t, c[0], c[1], 1)
    pid = None
    with t.component("fill_in_on", toggle="fillInEnabled"):
        _expect_dug_one(t, a)
        _stage(t, "jawa/designate_batch", action="add", designation="RM_FillInCanal", rect="%d,%d,1,1" % a)
        pid = _spawn_lone_filler(t, a[0] - 2, a[1])     # registered in _SPAWNED: the next chain vanishes it
        _order_fill_in(t, pid, a)
        _wait_filled_in(t, pid, a)
        _expect_state(t, [a], depth=0, what="filled-in cell")
    with t.component("fill_in_off", toggle="fillInEnabled"):
        with _setting(t, "fillInEnabled", False):
            _stage(t, "jawa/designate_batch", action="add", designation="RM_FillInCanal", rect="%d,%d,1,1" % b)
            if t._guard():
                # ask the mod with a pawn that CAN fill in (the ON side proved it): D=1 alone held with nobody trying
                if pid is None:
                    raise ExpectationFailed("UNMEASURED: the ON side spawned no colonist, so no pawn asked the WorkGiver with fill-in OFF")
                pr = t.bridge_call("jawa/flowworks_job_probe", x=b[0], z=b[1], kind="fillin", pawnId=pid, forced=True) or {}
                wg, pw = pr.get("workGiver") or {}, pr.get("pawn") or {}
                if not pr.get("success") or not pw or not wg:
                    raise ExpectationFailed("UNMEASURED: flowworks_job_probe gave no reading with fill-in OFF: %r" % pr)
                _expect(wg.get("shouldSkip") or not wg.get("hasJobOnCell"),
                        "WorkGiver_FillInCanal still hands a fill-in job with fillInEnabled OFF: %r" % wg)
            _wait(t, 10 * PULSE)
            _expect_state(t, [b], depth=1, what="designation refused")


@suite.chain("toggle_fill_in_displacement")
def toggle_fill_in_displacement(t):
    x0, z0 = _prep_plot(t, "F")
    cells = _line(x0 + 4, z0 + 6, 3)
    _dig_run(t, cells, 1)
    for c in cells:
        _fill(t, c[0], c[1], 1)
    with t.component("fill_in_displacement_on", toggle="fillInDisplacementEnabled"):
        # a colonist must do the fill-in (_prep_plot vanished every earlier chain's pawn); the filled cell must reach
        # D=0 before the sums mean anything, and the sanctioned overflow (RM_MapComponent_Excavation.cs ~643-662,
        # counted in overflowDestroyedTotal) is added back, so a correct engine that overflows is not a FAIL
        pid = _spawn_lone_filler(t, cells[1][0], cells[1][1] - 2)
        _expect_dug_one(t, cells[1])
        r0 = [_rep(t, x, z) for x, z in cells] if t._guard() else []
        _stage(t, "jawa/designate_batch", action="add", designation="RM_FillInCanal", rect="%d,%d,1,1" % cells[1])
        _order_fill_in(t, pid, cells[1])
        _wait_filled_in(t, pid, cells[1])
        if t._guard():
            r1 = [_rep(t, x, z) for x, z in cells]
            if any(r.get("waterDl") is None or r.get("overflowDestroyedTotal") is None for r in r0 + r1):
                raise ExpectationFailed("UNMEASURED: excavation_report gave no waterDl/overflowDestroyedTotal: %r" % (r0 + r1,))
            if r1[1].get("depth") != 0:
                raise ExpectationFailed("UNMEASURED: the fill-in never happened (D=%r at %s), so nothing was displaced"
                                        % (r1[1].get("depth"), cells[1]))
            before = sum(r["waterDl"] for r in r0) / float(U_DL) + r0[0]["overflowDestroyedTotal"]
            after = sum(r["waterDl"] for r in r1) / float(U_DL) + r1[0]["overflowDestroyedTotal"]
            _expect(after >= before, "liquid was deleted, not displaced (F+overflow %s -> %s)" % (before, after))
    with _owed(t, "fill_in_displacement_off", "fillInDisplacementEnabled OFF: nothing reads where the displaced liquid went"):
        pass


SHELF_FRACTION = 0.3    # recession_on stages its shelving pond at 0.3 of capacity (21 of 70 levels): see toggle_recession


def _shelving_beds(px, pz, size=5):
    """{(x, z): bed notches} of the shelving pond `_shelving_pond` paints: a WaterShallow rim (bed 2) round a 3x3
    WaterDeep core (bed 4, RM_MapComponent_Excavation.BedLevelsAt: impassable or path cost >= 40), plus one deep
    square in the east rim's middle so the channel's mouth (px+size, pz+size//2) meets deep water."""
    beds = {}
    for dx in range(size):
        for dz in range(size):
            core = 1 <= dx <= size - 2 and 1 <= dz <= size - 2
            beds[(px + dx, pz + dz)] = 4 if core or (dx == size - 1 and dz == size // 2) else 2
    return beds


def _shelving_pond(t, key, dz=4, size=5):
    """A size x size pond whose bed SHELVES: WaterShallow everywhere, then WaterDeep over the deep squares of
    `_shelving_beds`, all before the body is classified. Under the owner's exactly-level surface (pond_depth_design
    _2026-10-16.md, "one exactly level water surface per body"; the dry squares are DERIVED from that surface, w = 0)
    a FLAT pond cannot recede at an edge: every square stands at the same height, and a drained flat pond's last
    sub-level residue (a debit takes whole levels) lies as a film over all of it. Only a shelf dries first."""
    px, pz = _limited_pond(t, key, size=size, dz=dz)
    deep = sorted(c for c, b in _shelving_beds(px, pz, size).items() if b == 4)
    _stage(t, "jawa/set_terrain_batch", ops=";".join("WaterDeep:%s" % _rect(x, z, 1, 1) for x, z in deep))
    return px, pz


def _level_water_by_square(beds, channel, depth, stock_levels):
    """Each square's water (dL) once the pond's `stock_levels` share ONE level surface with an empty channel of
    `depth` notches dug from it (the exactly-level ruling): the Python twin level_water.pond_square_water over the
    pond+channel histogram. -> {cell: dL}."""
    import level_water as LW
    allb = dict(beds)
    allb.update({c: depth for c in channel})
    h = LW.histogram(list(allb.values()))
    dl = int(round(stock_levels * LW.U))
    return {c: LW.pond_square_water(b, h, dl) for c, b in allb.items()}


@suite.chain("toggle_recession")
def toggle_recession(t):
    """recession_on: a small SHELVING pond (deep core, shallow rim) staged at SHELF_FRACTION and drawn by a 12-cell D=3
    channel: the level surface falls below the rim's bed, so the far rim corner dries while the deep core stays wet --
    the shoreline recedes (walk bar reservoir_shoreline_recedes; plot D's flat pond held it before and could not
    show it under the exactly-level ruling, see _shelving_pond). The twin (_level_water_by_square) puts that surface
    0.5 notch under the rim's bed (core 1.5 notches, channel 0.5), a margin of 11 levels against the refill trickle
    over 40 pulses; at 0.4 the margin is only ~4."""
    x0, z0 = _prep_plot(t, "D")
    px, pz = _shelving_pond(t, "D")
    cells = _channel_from(px + 5, pz + 2, 12)
    with t.component("recession_on", toggle="recessionEnabled", shows=["reservoir_shoreline_recedes"]):
        r = _expect_fresh_pond(t, px, pz)
        if t._guard():
            if (r.get("body") or {}).get("limitless") is not False:
                raise ExpectationFailed("UNMEASURED: the shelving pond is not a limited body: %r" % (r,))
            rs = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_NorthstarProofs",
                               method="ProofSetBodyFraction", args="%d;%d;%s" % (px + 2, pz + 2, SHELF_FRACTION))
            res = str((rs or {}).get("result", ""))
            if not res.startswith("SET"):
                raise ExpectationFailed("UNMEASURED: could not stage the pond at %s of capacity: %s" % (SHELF_FRACTION, res or rs))
        _dig_run(t, cells, 3)
        _wait(t, 40 * PULSE)
        far = _rep(t, px, pz) if t._guard() else {}
        core = _rep(t, px + 2, pz + 2) if t._guard() else {}
        if t._guard() and core and not core.get("isSourceCell"):
            # the whole pond gone is not a receding SHORE: the deep core must still stand in water
            raise ExpectationFailed("UNMEASURED: the shelving pond's deep core dried too (drained, not receded): %r" % (core,))
        _expect(not far.get("isSourceCell", True) if far else None,
                "the far rim corner is still a source cell with recession ON: the shoreline did not recede")
    x0, z0 = _prep_plot(t, "D")
    # its OWN rows (0-2, a 3x3 pond): re-ponding recession_on's rect inherited that body, drawn down already, so the
    # OFF side's "still a source" read a freshly painted cell and could not fail
    px, pz = _limited_pond(t, "D", size=3, dz=0)
    cells = _channel_from(px + 3, pz + 1, 12)
    with t.component("recession_off", toggle="recessionEnabled"):
        cap = float(((_expect_fresh_pond(t, px, pz, size=3).get("body") or {}).get("capacity")) or 0)
        _dig_run(t, cells, 3)
        with _setting(t, "recessionEnabled", False):
            _wait(t, 40 * PULSE)
            if t._guard():
                # the OFF side means something only if the pond was really drawn down (9 cells ~45 into a 36-unit
                # channel): a feed that never ran would keep every cell a source and pass vacuously
                st = _pond_stock(t, px, pz, size=3)
                if not cap or st > cap / 2:
                    raise ExpectationFailed("UNMEASURED: the pond was not drawn down (stock %.2f of %.2f)" % (st, cap))
            far = _rep(t, px, pz) if t._guard() else {}
            _expect(far.get("isSourceCell", False) if far else None, "a pond cell dried with recession OFF")


@suite.chain("toggle_refill")
def toggle_refill(t):
    """Pond STOCK after a draw (jawa/flowworks_body_report): refill ON must raise it over 20 quiet pulses; OFF must not.
    RULED OUT (2026-10-11 review): counting source cells -- `b >= a` ON and `b == a` OFF both held on a pond that
    never changed, so neither side could tell refill from nothing. And the pond now has its own rows (dz=10): at
    dz=4 it re-used plot_E's tar pond cells and inherited that sticky body."""
    x0, z0 = _prep_plot(t, "E")
    px, pz = _limited_pond(t, "E", dz=10)      # plot_E's tar pond is rows 4-8; row 9 stays dry between them
    cells = _channel_from(px + 5, pz + 2, 6)
    with t.component("refill_on", toggle="refillEnabled"):
        body = (_expect_fresh_pond(t, px, pz).get("body") or {})
        _dig_run(t, cells, 1)
        _wait(t, 10 * PULSE)
        if t._guard():
            a = _pond_stock(t, px, pz)
            cap = float(body.get("capacity") or 0)
            if not cap or a >= cap:
                raise ExpectationFailed("UNMEASURED: the channel drew nothing from the pond (stock %.2f of %.2f)" % (a, cap))
        _wait(t, 20 * PULSE)
        if t._guard():
            b = _pond_stock(t, px, pz)
            _expect(b > a, "pond stock did not rise over 20 quiet pulses with refill ON (%.3f -> %.3f)" % (a, b))
    with t.component("refill_off", toggle="refillEnabled"):
        with _setting(t, "refillEnabled", False):
            if t._guard():
                a = _pond_stock(t, px, pz)
            _wait(t, 20 * PULSE)
            if t._guard():
                b = _pond_stock(t, px, pz)
                _expect(b <= a + 1e-6, "pond stock rose with refill OFF (%.3f -> %.3f)" % (a, b))


SAP = "RM_FuelSapShallow"          # RM_LiquidProperties flammable=true, extinguishesFire=false (Defs/LiquidTypes/TerrainDefs/RM_FuelSap.xml)
IGNITE_SAMPLES, IGNITE_STEP = 10, 50   # 10 reads 50 ticks apart = 2 LiquidIgnition scans (TickInterval 250)


def _ignition_strip(t, x0, z):
    """A 3-cell sap strip at (x0+6..8, z) and a burning WoodLog on the dry Soil cell west of it (x0+5, z): the vanilla
    Fire LiquidIgnitionMapComponent looks for beside flammable liquid terrain. -> (sap cells, wood cell). A log that does
    not catch is UNMEASURED: no Fire beside the sap means the scan was never offered anything."""
    sap, wood = _line(x0 + 6, z, 3), (x0 + 5, z)
    _stage(t, "jawa/set_terrain_batch", ops="%s:%s" % (SAP, _rect(sap[0][0], z, 3, 1)))
    _stage(t, "jawa/spawn_batch", ops="WoodLog:%d,%d" % wood)
    r = t.bridge_call("jawa/map_fire", action="start", rect=_rect(wood[0], wood[1], 1, 1))
    if t._guard() and not (isinstance(r, dict) and (r.get("firesStarted") or 0) >= 1):
        raise ExpectationFailed("UNMEASURED: the WoodLog source at %s never caught: %r" % (wood, str(r)[:200]))
    return sap, wood


def _sap_fire_watch(t, sap, wood):
    """Sample every IGNITE_STEP ticks for IGNITE_SAMPLES reads -> (sap cells ever seen holding a vanilla Fire, the
    source still burning at the first read). A vanilla Fire on 0-Flammability terrain can burn out between scans, so
    one end-of-wait read could miss a real ignition."""
    seen, source = set(), None
    for i in range(IGNITE_SAMPLES):
        t.wait_ticks(IGNITE_STEP)
        seen |= _things_at(t, "Fire", sap)
        if i == 0:
            source = bool(_things_at(t, "Fire", [wood]))
    return seen, source


def _sap_prior(t, x0, z0):
    """Diagnosis only, never a verdict: can vanilla FireUtility start a Fire straight on sap terrain at all? (jawa/map_fire
    is gated by the same ChanceToStartFireIn that LiquidIgnition's TryStartFireIn is.) A far cell, put out at once."""
    c = (x0 + 18, z0 + 12)
    _stage(t, "jawa/set_terrain_batch", ops="%s:%s" % (SAP, _rect(c[0], c[1], 1, 1)))
    r = t.bridge_call("jawa/map_fire", action="start", rect=_rect(c[0], c[1], 1, 1)) or {}
    t.bridge_call("jawa/map_fire", action="extinguish", rect=_rect(c[0], c[1], 1, 1))
    return "map_fire straight onto sap: firesStarted=%s cellsFailed=%s" % (r.get("firesStarted"), r.get("cellsFailed"))


@suite.chain("toggle_liquid_ignition")
def toggle_liquid_ignition(t):
    """LiquidIgnition.cs: every 250 ticks a vanilla Fire lights the flammable liquid TERRAIN 8-adjacent to it
    (FireUtility.TryStartFireIn). ON strip z0+4, OFF strip z0+9 (four dry rows apart), each a 3-cell RM_FuelSapShallow
    run beside a burning WoodLog. canalFireEnabled is held OFF on both: RM_LiquidFire (fills, RM_LiquidFlame) cannot
    confound a terrain read. Each row fails alone: ON when no Fire ever stands on the sap (the scan never lights it, or
    vanilla refuses the terrain), OFF when one does with the setting off. OFF runs FIRST: a non-PASS row ends a modcheck
    chain, and ON is the row in doubt (vanilla may refuse a Fire on 0-Flammability terrain), so OFF keeps its verdict."""
    x0, z0 = _prep_plot(t, "E")
    t.expect("fire", {"def": "Fire"})          # the burning log and the lit sap are vanilla Fire on purpose
    with _setting_in(t, S_FW, "canalFireEnabled", False):
        prior = _sap_prior(t, x0, z0)
        with t.component("liquid_ignition_off", toggle="liquidIgnitionEnabled"):
            with _setting_in(t, S_FW, "liquidIgnitionEnabled", False):
                sap, wood = _ignition_strip(t, x0, z0 + 9)
                seen, source = _sap_fire_watch(t, sap, wood)
                t.bridge_call("jawa/map_fire", action="extinguish", rect=_rect(wood[0], wood[1], 4, 1))
                if t._guard():
                    if not source:
                        raise ExpectationFailed("UNMEASURED: OFF: the source log was not burning at the first read")
                    _expect(not seen, "OFF: sap cells %s burned with liquidIgnitionEnabled OFF (%s)" % (sorted(seen), prior))
        with t.component("liquid_ignition_on", toggle="liquidIgnitionEnabled"):
            sap, wood = _ignition_strip(t, x0, z0 + 4)
            seen, source = _sap_fire_watch(t, sap, wood)
            t.bridge_call("jawa/map_fire", action="extinguish", rect=_rect(wood[0], wood[1], 4, 1))
            if t._guard():
                if not seen and not source:
                    raise ExpectationFailed("UNMEASURED: the source log was not burning at the first read, so no scan "
                                            "had a Fire beside the sap (%s)" % prior)
                _expect(seen, "ON: a burning log beside %s for %d ticks lit no sap cell (%s)"
                        % (SAP, IGNITE_SAMPLES * IGNITE_STEP, prior))


ALL_OFF_DRY_DZ = 1   # plot T row clear of plot_C2's tar strip (z0+4..z0+9) and of every pond this file stages on T


@suite.chain("all_off_still_digs")
def all_off_still_digs(t):
    """FLOWWORKS_NORTHSTAR_SHIP_1 / MOD_OPTIONS ruling 2026-09-12 (flowworks_mod_definition.md section 8: "all-off
    leaving a mod that still digs dry channels"): with EVERY FlowWorks toggle off the mod still DIGS -- a D=1 run dug in
    dry ground stays D=1 and dry across pulses (no rain fill, no refill, no fire).
    EVERY toggle is the registry's all-off fixture (settings_registry.all_off(): every section's bool switch), not the
    50-name FW_TOGGLES + PITS_TOGGLES floor this chain used until the 2026-10-18 F2 settings audit.
    The run is NOT dug beside a pond any more (FLOWWORKS_MODCHECK_FIX_SIX_STANDING_FAILS): all-off is defined as the
    pre-Phase-4 engine -- "dry digging, the sort-and-overflow pulse, limitless sources" (RimMandrakeFlowWorksMod.cs,
    the Phase 4 switch block) -- so a channel opened onto a pond is SUPPOSED to fill from that limitless source. The
    2026-10-24 F=1 at the pond mouth (ALL_OFF_DIG_DIAGNOSE_POND_STILL_FLOWS) was that contract, read as a defect."""
    import contextlib
    x0, z0 = _prep_plot(t, "T")
    cells = _line(x0 + 4, z0 + ALL_OFF_DRY_DZ, 4)
    with contextlib.ExitStack() as stack:
        for cls, f, off in REG.all_off():
            stack.enter_context(_setting_in(t, cls, f, off))
        with t.component("all_off_digs_dry_channel"):
            _dig_run(t, cells, 1)
            _wait(t, 4 * PULSE)
            _expect_state(t, cells, depth=1, fill=0, what="all-off dug")


@suite.chain("toggle_canal_fire")
def toggle_canal_fire(t):
    """Phase 6 toggle: OFF, a lit tar channel takes no flame; ON, the same light takes."""
    x0, z0 = _prep_plot(t, "E")
    cells = _line(x0 + 4, z0 + 6, 4)
    _dig_run(t, cells, 1)
    for c in cells:
        _fill_fluid(t, c[0], c[1], 1, "RM_Fluid_Tar")
    with t.component("canal_fire_off_is_inert", toggle="canalFireEnabled"):
        with _setting(t, "canalFireEnabled", False):
            r = _light(t, *cells[0])
            _wait(t, 2 * PULSE)
            lit = _flames(t, cells)
            _expect(not lit if t._guard() else None, "flame with canalFireEnabled OFF: %s (%s)" % (sorted(lit), r))
    with t.component("canal_fire_on_lights", toggle="canalFireEnabled"):
        r = _light(t, *cells[0])
        if t._guard():
            _expect(r.startswith("LIT"), "ON: light refused: %s" % r)
            # the instrument the OFF side trusted must SEE a flame when there is one
            _expect(_flames(t, [cells[0]]) == {cells[0]}, "ON: lit %s but list_things shows no %s there" % (cells[0], FLAME))


CORRODE = "RM_ReactionLiquorShallow"    # damageOnContact AcidBurn 2 (Defs/LiquidTypes/TerrainDefs/RM_ReactionLiquor.xml)
CORRODE_HURTS = ("AcidBurn", "Burn", "ChemicalBurn")


def _pawn_short_name(t, pid):
    """jawa/pawn_get -> the pawn's short name (its corpse's label starts with it), or None when unread."""
    r = t.bridge_call("jawa/pawn_get", pawn=pid)
    pw = ((r or {}).get("pawns") or [None])[0] if isinstance(r, dict) else None
    return pw.get("nameShort") if isinstance(pw, dict) else None


def _corpse_on(t, name, cells):
    """True when a human corpse lies on one of `cells` (its label starting with `name` when the name was read): a fixture
    that died there. A corpse is no pawn, so _pit_held reads None for it."""
    xs, zs = [c[0] for c in cells], [c[1] for c in cells]
    r = t.bridge_call("jawa/list_things", defName="Corpse_Human",
                      rect=_rect(min(xs), min(zs), max(xs) - min(xs) + 1, max(zs) - min(zs) + 1)) or {}
    on = set(map(tuple, cells))
    return any((th.get("x"), th.get("z")) in on and (not name or str(th.get("label") or "").startswith(name))
               for th in r.get("things") or [])


def _hediff_defs(t, pid):
    """jawa/pawn_get -> the pawn's hediff defNames (a list, repeats kept), or None when the reply is unreadable."""
    r = t.bridge_call("jawa/pawn_get", pawn=pid)
    pw = ((r or {}).get("pawns") or [None])[0] if isinstance(r, dict) else None
    if not isinstance(pw, dict) or not isinstance(pw.get("hediffs"), list):
        return None
    return [h.get("def") for h in pw["hediffs"]]


def _corrode_stand(t, x, z, on):
    """A drafted, stripped colonist on one CORRODE square for 2 pulses -> the hediffs it gained (a list), or raises
    UNMEASURED when it was not read or did not stay on the square (a pawn that walked off was never exposed)."""
    _stage(t, "jawa/set_terrain_batch", ops="%s:%s" % (CORRODE, _rect(x, z, 1, 1)))
    pid = _spawn_pawn_at(t, "Colonist", x, z)
    t.bridge_call("jawa/pawn_gear", pawn=pid, action="clear")       # bare skin: no apparel soaks the contact damage
    t.bridge_call("jawa/set_draft", pawnId=pid, drafted=True)
    before = _hediff_defs(t, pid)
    if on:
        with _fight_expected(t, [pid], CORRODE_HURTS):
            _wait(t, 2 * PULSE)
    else:
        _wait(t, 2 * PULSE)
    after = _hediff_defs(t, pid)
    where = _pawn_xz(t, pid)
    _vanish_fixture(t, pid)
    if not t._guard():
        return []
    if before is None or after is None:
        raise ExpectationFailed("UNMEASURED: jawa/pawn_get gave no hediff list for %s" % pid)
    if where != (x, z):
        raise ExpectationFailed("UNMEASURED: the colonist left the %s square (%d,%d) for %s" % (CORRODE, x, z, where))
    left = list(before)
    gained = []
    for d in after:
        if d in left:
            left.remove(d)
        else:
            gained.append(d)
    return gained


@suite.chain("toggle_liquid_corrosion")
def toggle_liquid_corrosion(t):
    """LiquidCorrosion.cs: every 250 ticks a spawned PAWN standing on terrain with damageOnContact takes that damage
    (walls and things are not its targets). ON: a bare colonist on RM_ReactionLiquorShallow gains a hediff within 2
    pulses. OFF: the same stand with liquidCorrosionEnabled OFF gains none. OFF is UNMEASURED unless ON saw a hurt in
    this run (the shared control: the stand can hurt)."""
    x0, z0 = _prep_plot(t, "E")
    hurt = {"on": None}
    with t.component("liquid_corrosion_on", toggle="liquidCorrosionEnabled"):
        gained = _corrode_stand(t, x0 + 6, z0 + 4, True)
        hurt["on"] = bool(gained)
        if t._guard():
            _expect(gained, "ON: a bare colonist on %s for %d ticks gained no hediff" % (CORRODE, 2 * PULSE))
    with t.component("liquid_corrosion_off", toggle="liquidCorrosionEnabled"):
        with _setting_in(t, S_FW, "liquidCorrosionEnabled", False):
            gained = _corrode_stand(t, x0 + 6, z0 + 9, False)
            if t._guard():
                if not hurt["on"]:
                    raise ExpectationFailed("UNMEASURED: OFF: the ON stand hurt nobody in this run, so a clean OFF proves nothing")
                _expect(not gained, "OFF: the colonist gained %s with liquidCorrosionEnabled OFF" % gained)


@suite.chain("toggle_superdeep_capture")
def toggle_superdeep_capture(t):
    x0, z0 = _prep_plot(t, "G")
    pit = _pit_cells(x0, z0)
    _dig_run(t, pit, 4)
    with t.component("superdeep_capture_on", toggle="superdeepCaptureEnabled"):
        pid = _spawn_pawn_at(t, "Pirate", pit[0][0] - 3, pit[0][1], faction="hostile")
        _force_into(t, pid, pit[4][0], pit[4][1])     # FLOWWORKS_PIT_FALL_ONLY_FORCED_1: walking in is refused
        if t._guard():
            _expect(_pit_held(t, pid, pit) is True, "hostile not held in the pit")
    with t.component("superdeep_capture_off", toggle="superdeepCaptureEnabled"):
        with _setting(t, "superdeepCaptureEnabled", False):
            # forced onto the SAME kind of cell as the ON side, so OFF differs only by the setting; a pawn on no pit
            # cell (None) is UNMEASURED, not "not held" (that used to pass vacuously)
            pid = _spawn_pawn_at(t, "Pirate", pit[0][0] - 3, pit[2][1], faction="hostile")
            _force_into(t, pid, pit[5][0], pit[5][1])
            if t._guard():
                held = _pit_held(t, pid, pit)
                if held is None:
                    raise ExpectationFailed("UNMEASURED: the forced pirate is on no pit cell, so capture OFF was not asked")
                _expect(held is False, "hostile held with capture OFF")


@suite.chain("toggle_ladder_required")
def toggle_ladder_required(t):
    """ladder_required_on: a colonist forced into a ladderless D=4 pit is held. ladder_required_off: the SAME held pawn,
    with ladderRequiredToExitEnabled flipped OFF, is no longer held (RM_SuperdeepTrap.RuleOn is read live by IsHeld), read
    by ProofTrap and the pit report alike. OFF is UNMEASURED unless ON read held in this run. (The ladder letting a held
    colonist out is ladder_prison_door.lowered_lets_colonist_out; the duplicate row here was removed.)"""
    x0, z0 = _prep_plot(t, "G")
    pit = _pit_cells(x0, z0)
    _dig_run(t, pit, 4)
    held_on = {"v": None, "pid": None}
    # TOGGLE_LADDER_FIX_REQUIRED_PAWN_ESCAPES_PIT (HARNESS): pitRescueLadderEnabled (RM_PitAccess.cs, RM_MapComponent_PitRescueLadder,
    # every 250 ticks) queues a ladder for a colonist stuck in a pit; the stuck fixture colonist (or a spawned neighbour) builds it
    # and climbs out inside the 10-pulse wait (flaky: the job-J20261026T081140Z-d4950f evidence has hasLadder=True on a pit cell
    # and no pawn on any). That is the designed rescue, not a hole in ladderRequiredToExitEnabled, so this chain holds it off.
    with _setting(t, "superdeepCapturesOwnFaction", True), _setting_in(t, S_FW, "pitRescueLadderEnabled", False):
        with t.component("ladder_required_on", toggle="ladderRequiredToExitEnabled"):
            pid = _spawn_pawn_at(t, "Colonist", pit[0][0] - 3, pit[0][1])
            _force_into(t, pid, pit[4][0], pit[4][1])     # a colonist never paths in (ruling 10-06); forced = a jumper
            _wait(t, 10 * PULSE)
            if t._guard():
                held = _pit_held(t, pid, pit)
                held_on.update(v=held, pid=pid)
                _expect(held is True, "pawn not held in the pit without a ladder")
        with t.component("ladder_required_off", toggle="ladderRequiredToExitEnabled"):
            with _setting_in(t, S_FW, "ladderRequiredToExitEnabled", False):
                if t._guard():
                    if held_on["v"] is not True:
                        raise ExpectationFailed("UNMEASURED: OFF: the pawn was not held with the rule ON (%s), so a "
                                                "release proves nothing" % held_on["v"])
                    pid = held_on["pid"]
                    tr, rep = _trap(t, pid), _pit_held(t, pid, pit)
                    if tr.get("held") is None:
                        raise ExpectationFailed("UNMEASURED: OFF: ProofTrap gave no held= for %s: %r" % (pid, tr))
                    _expect(tr["held"] is False and rep is not True,
                            "OFF: still held with ladderRequiredToExitEnabled OFF (ProofTrap held=%s, pit report held=%s)"
                            % (tr["held"], rep))


@suite.chain("ladder_prison_door")
def ladder_prison_door(t):
    """LADDER_PRISON_DOOR_1 (owner Q1 2026-10-02): a lowered ladder is a prison door. Ladders on every
    pit cell, pawns spawned straight onto the pit floor: your own (captured) colonist is NOT held, a
    hostile IS held in KEYS mode (ladderNoKeys=False; shipped no-keys lets it out by ruling 2026-10-23); with the
    prison-door setting off, a ladder lets the hostile out too.
    Not proven here: the RAISED state (no bridge verb writes RM_CompLadder.raised yet; first poke is the
    gizmo by hand, then flowworks_pit_report) and the prisoner-during-a-prison-break case."""
    x0, z0 = _prep_plot(t, "G")
    pit = _pit_cells(x0, z0)
    _dig_run(t, pit, 4)
    _stage(t, "jawa/spawn_batch", ops=";".join("%s:%d,%d" % (LADDER, x, z) for x, z in pit))
    with t.component("lowered_lets_colonist_out", toggle="ladderPrisonDoorEnabled"):
        with _setting(t, "superdeepCapturesOwnFaction", True):
            pid = _spawn_pawn_at(t, "Colonist", pit[4][0], pit[4][1])
            _wait(t, PULSE)
            if t._guard():
                _expect(_pit_held(t, pid, pit) is False, "own colonist held in a pit with a lowered ladder")
    # the two hostile rows are the KEYS mode (ladderNoKeys=False): shipped no-keys lets the hostile out by design
    with t.component("lowered_holds_hostile", toggle="ladderPrisonDoorEnabled"):
        with _ladder_keys(t):
            # PIT_CAPTURE_FIX_HOSTILE_NOT_PRISONER (HARNESS, 2026-10-26, job J20261026T074314Z-b0e9f5): the row-1 colonist was still
            # in the pit and the armed Pirate beat it (Bruise/Arm from Gun_BoltActionRifle), a declared-fixture fight that stops
            # safe_advance and ended the chain. Vanish the colonist and disarm the hostile: nothing here is about a fight.
            _vanish_fixture(t, pid)
            hid = _spawn_pawn_at(t, "Pirate", pit[4][0], pit[4][1], faction="hostile")
            t.bridge_call("jawa/pawn_gear", pawn=hid, action="clear")
            _wait(t, PULSE)
            if t._guard():
                _expect(_pit_held(t, hid, pit) is True, "keys mode: hostile NOT held despite the prison-door ladder")
    with t.component("prison_door_off_lets_hostile_out", toggle="ladderPrisonDoorEnabled"):
        with _ladder_keys(t), _setting(t, "ladderPrisonDoorEnabled", False):
            _wait(t, PULSE)
            if t._guard():
                _expect(_pit_held(t, hid, pit) is False, "keys mode, prison-door OFF, but a ladder still holds the hostile")


@suite.chain("pit_cover_fall")
def pit_cover_fall(t):
    """PIT_COVER_FALL_REWIRE_1 verify: a hostile heavier than the tier on a covered pit ends on the D=4
    cell, held, with the deck gone, and the spikes under the deck stab it on the real fall (bar covered_pit_springs' oracle:
    "occupant ends on the D4 cell with spike damage"); one lighter than the tier, and a light colonist beside it, do not
    spring it and are not held.
    The spike wound is read as NEW Stab hediffs (after minus before, so a generated pawn's old Stab scars do not count): the
    hostile's gear is cleared first, so vanilla armor cannot turn a Stab hit Blunt, and the fall itself is Blunt
    (RM_SuperdeepTrap.OnDescent), so a new Stab can come only from the spikes (RM_SpikesHook -> RM_SpikeUtility.ApplyDescent).
    Red (scene_plants pit_no_spikes): no spikes staged under the deck; the hostile still falls, no new Stab, the row FAILs."""
    import scene_plants as SP  # noqa: E402
    x0, z0 = _prep_plot(t, "G")
    pit = _pit_cells(x0, z0)
    twin = [(x + 9, z) for x, z in pit]
    _dig_run(t, pit, 4)
    _dig_run(t, twin, 4)
    # the hostile and the spikes stand on the pit's west EDGE square pit[1]: spikes need a sheer 2 m drop to a neighbour
    # (canal_spikes: the edge reads "ACCEPT depth 4 drop 4", the ringed centre "REFUSE depth 4 drop 0"), so the edge is where a
    # player can build them; the woven deck gives way whole (Building_PitCover.Spring), wherever on it the hostile stands
    fall = pit[1]
    made = []    # every pawn this chain spawns, vanished at its end whatever its rows read (live 2026-11-28: a light
    # component stopped by the governor left its hostile and colonist on the plot, and the next run's fixtures fought them).
    # t.session.call, not t.bridge_call: after a row that did not PASS the suite's guard turns every bridge_call into a no-op
    # (suite._guard), and that is exactly when the pawns are left behind
    try:
        _pit_cover_rows(t, SP, pit, twin, fall, made)
    finally:
        for pid in made:
            if not pid or getattr(t, "session", None) is None:    # a dry run spawns nothing and has no session
                continue
            try:
                t.session.call("jawa/pawn_force_incapacitate", pawn=pid, action="vanish")
            except Exception as ex:    # a clean-up that could not run is printed, never a verdict
                print("pit_cover_fall: could not vanish %s: %s" % (pid, ex))


def _pit_cover_rows(t, SP, pit, twin, fall, made):
    with t.component("heavy_springs_woven_cover", toggle="trapTriggerEnabled"):
        planted = SP.on("pit_no_spikes")
        legal = _spike_proof(t, "ProofPlacement", fall[0], fall[1])
        if t._guard() and not legal.startswith("ACCEPT"):
            raise ExpectationFailed("UNMEASURED: a player could not build spikes on the fall square %s: %s" % (fall, legal))
        if not planted:
            _stage(t, "jawa/spawn_batch", ops="%s:%d,%d" % (SPIKES, fall[0], fall[1]))
        _stage(t, "jawa/spawn_batch", ops=";".join("RM_PitCover_WovenScrap:%d,%d" % (x, z) for x, z in pit))
        if t._guard():
            sp = t.bridge_call("jawa/list_things", defName=SPIKES, rect=_rect(fall[0], fall[1], 1, 1)) or {}
            print("pit_cover_fall: spikes under the deck %s (want %d; plant pit_no_spikes %s; placement %s)"
                  % (sp.get("countMatched"), 0 if planted else 1, planted, legal))
            if not planted and sp.get("countMatched") != 1:
                raise ExpectationFailed("UNMEASURED: the spikes under the woven deck did not stage: %r" % sp)
        hid = _spawn_pawn_at(t, "Pirate", fall[0], fall[1], faction="hostile")
        made.append(hid)
        t.bridge_call("jawa/pawn_gear", pawn=hid, action="clear")    # bare skin: armor cannot turn a Stab hit Blunt
        before = _hediff_defs(t, hid)
        name = _pawn_short_name(t, hid)
        _wait(t, 2 * PULSE)
        if t._guard():
            r = t.bridge_call("jawa/list_things", defName="RM_PitCover_WovenScrap", rect=_rect(pit[0][0] - 1, pit[0][1] - 1, 5, 5))
            _expect((r or {}).get("countMatched") == 0, "woven cover still standing under a ~70 kg hostile: %r" % r)
            held = _pit_held(t, hid, pit)
            if held is None and _corpse_on(t, name, pit):
                # In-game visit 14 (ArchBig, 2026-11-28): the fall or the spikes can kill (RM_Spikes deals Stab with no aimed
                # part, so a hit can reach the heart: 2 deaths in 44 staged falls, the governor's 'died: Stab' at the fall).
                # A corpse is no pawn on the square, so this row read None and FAILed a trap that had worked. The corpse on a
                # pit square is the raider caught; its wounds cannot be read (jawa/pawn_get refuses a dead pawn).
                raise ExpectationFailed("UNMEASURED: the hostile died in the pit (its corpse lies on a pit square); a corpse's "
                                        "Stab wounds cannot be read")
            _expect(held is True, "hostile not held after the cover gave way")
            after = _hediff_defs(t, hid)
            if before is None or after is None:
                raise ExpectationFailed("UNMEASURED: the hostile's hediffs did not read (before %r, after %r)" % (before, after))
            new_stab = after.count("Stab") - before.count("Stab")
            print("pit_cover_fall: new Stab hediffs %d (want >= 1; hediffs before %d, after %d: %s)"
                  % (new_stab, len(before), len(after), ",".join(sorted(set(after)))))
            _expect(new_stab >= 1, "the hostile fell through the deck onto spikes and took no Stab wound (%d new; "
                    "after: %s)" % (new_stab, after))
    with t.component("light_does_not_spring_reinforced", toggle="trapTriggerEnabled"):
        _stage(t, "jawa/spawn_batch", ops=";".join("RM_PitCover_ReinforcedFrame:%d,%d" % (x, z) for x, z in twin))
        rect = _rect(twin[0][0] - 1, twin[0][1] - 1, 5, 5)
        # one pawn at a time: a hostile beside a drafted colonist fights it (live 2026-11-28, sc_covered_pit_PASS_20261128T145928:
        # the pirate took colonist Cali's toe and safe_advance stopped on the hurt) and nothing here is about a fight
        lid = _spawn_pawn_at(t, "Pirate", twin[4][0], twin[4][1], faction="hostile")
        made.append(lid)
        # a hostile walks off the frame (live 2026-11-28, sc_covered_pit_PASS_20261128T151039: it stood at 93,169 when read,
        # nine squares off the twin), so a pass would not show the deck carried it: it is held on its square by a Wait job
        # (jawa/pen_pin, the artboard's pin) that outlasts the wait by one pulse
        pin = t.bridge_call("jawa/pen_pin", pawns=lid, includeHumanlike=True, restore=False, ticks=3 * PULSE) or {}
        if t._guard() and not pin.get("success"):
            raise ExpectationFailed("UNMEASURED: the light hostile could not be held on the frame: %r" % (pin,))
        _wait(t, 2 * PULSE)
        if t._guard():
            r = t.bridge_call("jawa/list_things", defName="RM_PitCover_ReinforcedFrame", rect=rect)
            _expect((r or {}).get("countMatched") == 9, "reinforced cover sprang under a ~70 kg hostile (220 kg tier): %r" % r)
            # `is not True`: jawa/flowworks_pit_report lists no pawn on a COVERED cell (an intact cover is ground), so
            # _pit_held answers None there, never False (MEASURED 2026-10-06: the pirate stood on the intact frame, free)
            _expect(_pit_held(t, lid, twin) is not True, "pawn on an intact cover reads as held")
            px, pz = _pawn_xz(t, lid)
            print("pit_cover_fall: light hostile at %s,%s (want on the frame %s)" % (px, pz, twin[4]))
            _expect((px, pz) == twin[4], "the light hostile is not standing on the frame (%s,%s): it never loaded the deck"
                    % (px, pz))
        _vanish_fixture(t, lid)
        made.remove(lid)
        # the bar's scenario: "a light colonist walks a twin": a colonist drafted on the frame's edge square
        cid = _spawn_pawn_at(t, "Colonist", twin[1][0], twin[1][1])
        made.append(cid)
        t.bridge_call("jawa/set_draft", pawnId=cid, drafted=True)
        _wait(t, 2 * PULSE)
        if t._guard():
            r = t.bridge_call("jawa/list_things", defName="RM_PitCover_ReinforcedFrame", rect=rect)
            _expect((r or {}).get("countMatched") == 9, "reinforced cover sprang under a ~70 kg colonist (220 kg tier): %r" % r)
            _expect(_pit_held(t, cid, twin) is not True, "the light colonist on an intact cover reads as held")
            cx, cz = _pawn_xz(t, cid)
            print("pit_cover_fall: light colonist at %s,%s (want on the frame %s)" % (cx, cz, twin[1]))
            _expect((cx, cz) == twin[1], "the light colonist is not standing on the frame (%s,%s): it never loaded the deck"
                    % (cx, cz))


def _spike_proof(t, method, x, z):
    r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_SpikeUtility", method=method,
                      args="current|%d,%d" % (x, z))
    return str((r or {}).get("result", "")) or "no result: %r" % (r,)


@suite.chain("canal_spikes")
def canal_spikes(t):
    """CANAL_BOTTOM_SPIKES_1 (owner Q2 2026-10-02: spikes only in the deepest pits). Placement census by
    depth through the placeworker's own rule, then the descent hook on a hostile standing on a spiked D=4 cell.
    Not proven here: the live descent detector firing the hook on a real fall (first poke: push a hostile in
    and read its Stab injuries), the body-size comparison in game (the selftest proves the math), the art."""
    x0, z0 = _prep_plot(t, "G")
    pit = _pit_cells(x0, z0)
    _dig_run(t, pit, 4)
    shallow = [(x0 + 1, z0 + 1), (x0 + 3, z0 + 1), (x0 + 1, z0 + 3)]
    for i, (x, z) in enumerate(shallow):
        _dig(t, x, z, i + 1)
    with t.component("spikes_only_on_superdeep", toggle="spikesEnabled"):
        # PIT_RULES_REWIRE_RELATIVE_NOT_ABSOLUTE (owner R7, V4): spikes need a SHEER DROP of spikeMinDropMetres (2 m =
        # 4 notches) to a neighbour, at any depth. The pit's west EDGE cell drops 4 to open ground: accepted. The CENTRE
        # is ringed by D=4 pit cells (drop 0): refused. (The old bar read the centre as "D=4 accepts": HARNESS, 2026-10-24.)
        deep = _spike_proof(t, "ProofPlacement", pit[1][0], pit[1][1])
        centre = _spike_proof(t, "ProofPlacement", pit[4][0], pit[4][1])
        shal = [_spike_proof(t, "ProofPlacement", x, z) for x, z in shallow]
        if t._guard():
            _expect(deep.startswith("ACCEPT depth 4 drop 4"), "spikes refused on a 2 m sheer edge: %s" % deep)
            _expect(centre.startswith("REFUSE depth 4 drop 0"), "spikes accepted with no sheer drop: %s" % centre)
            for i, txt in enumerate(shal):
                _expect(txt.startswith("REFUSE depth %d" % (i + 1)), "spikes not refused on depth %d: %s" % (i + 1, txt))
    _stage(t, "jawa/spawn_batch", ops="%s:%d,%d" % (SPIKES, pit[4][0], pit[4][1]))
    hid = _spawn_pawn_at(t, "Pirate", pit[4][0], pit[4][1], faction="hostile")
    with t.component("descent_onto_spikes_stabs", toggle="spikesEnabled"):
        txt = _spike_proof(t, "ProofDescent", pit[4][0], pit[4][1])
        if t._guard():
            if spike_descent_all_armored(txt):
                raise ExpectationFailed("UNMEASURED: every spike hit was deflected by the pawn's armor (vanilla "
                                        "ArmorUtility, AP 0), so this pawn cannot show a wound: %s" % txt)
            _expect(spike_descent_stabbed(txt), "no spike wounds on descent: %s" % txt)
    with t.component("spikes_off_harmless", toggle="spikesEnabled"):
        with _setting(t, "spikesEnabled", False):
            txt = _spike_proof(t, "ProofDescent", pit[4][0], pit[4][1])
            if t._guard():
                _expect(txt.startswith("HITS 0"), "spikesEnabled OFF but spikes still hit: %s" % txt)


def _spike_descent_parse(txt):
    """A ProofDescent line -> (hits, stabs, wounds, deflected) or None. wounds = every injury the hits made, by def
    (None on the pre-2026-10-25 line, which had no WOUNDS field); deflected = hits armor stopped outright."""
    import re
    m = re.match(r"HITS (\d+) \| INJURIES Stab (\d+)(?: \| WOUNDS ([^|]*?) \| DEFLECTED (\d+))?", txt or "")
    if not m:
        return None
    wounds = None
    if m.group(3) is not None:
        wounds = 0 if m.group(3).strip() == "none" else sum(int(e.rsplit(" ", 1)[1]) for e in m.group(3).split(","))
    return int(m.group(1)), int(m.group(2)), wounds, int(m.group(4) or 0)


def spike_descent_stabbed(txt):
    """SPIKE_DESCENT_FIX_STABS_NOT_COUNTED: did a ProofDescent line ("HITS n | INJURIES Stab k | WOUNDS Def c,.. |
    DEFLECTED d | bodySize b") wound the pawn? ApplyDescent stops the moment the pawn dies (a big pawn dies on hit 2), so
    1..3 hits. The wound is ANY injury the hits made: vanilla armor turns a Sharp hit Blunt (Crush / Bruise) or a solid
    part takes Crack, so run7's flak-vested 0.8-body pirate showed "Stab 0" after three real hits. (Tried and wrong,
    4ad5d8b947/21b236986f: loosening the hit count to 1..3; the defect was counting only Stab hediffs.)"""
    got = _spike_descent_parse(txt)
    if not got or not 1 <= got[0] <= 3:
        return False
    hits, stabs, wounds, _ = got
    return (wounds if wounds is not None else stabs) > 0


def spike_descent_all_armored(txt):
    """Every hit landed and armor deflected each one: no wound is possible on this pawn (UNMEASURED, not a spike defect)."""
    got = _spike_descent_parse(txt)
    return bool(got) and got[0] >= 1 and got[2] == 0 and got[3] >= got[0]


def _door_proof(t, method, x, z):
    r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_FlowDoorRules", method=method,
                      args="current|%d,%d" % (x, z))
    return str((r or {}).get("result", "")) or "no result: %r" % (r,)


def _door_proof_set(t, x, z, lifted):
    """RM_FlowDoorRules.ProofSetGate: lift (True) or lower the flow door at (x, z); "DOOR RM_Sluice lifted=.. open=.."."""
    r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_FlowDoorRules", method="ProofSetGate",
                      args="current|%d,%d|%s" % (x, z, "true" if lifted else "false"))
    return str((r or {}).get("result", "")) or "no result: %r" % (r,)


def _verdict(txt, pid):
    """OPEN / SHUT for pawn ThingID `pid` in a ProofOpen line, else None."""
    for part in txt.split(" | ")[1:]:
        bits = part.split(" ")
        if pid and bits[0] == str(pid):
            return bits[1] if len(bits) > 1 else None
    return None


@suite.chain("flow_doors")
def flow_doors(t):
    """FLOWWORKS_DOOR_FAMILY_1 (owner 2026-09-17: two stuffable doors, Sluice + SecurityGrateDoor).
    Plot H (FLOWWORKS_SLUICE_TWO_DOORS_1, owner 2026-10-06: a sluice is sealed shut, a grate always passes):
    a D=2 channel off a painted (limited, mid-map) deep-water strip runs through a closed steel grate and then a closed wooden sluice;
    the level must pass the grate and stop at the sluice (the open sluice is JawaBench playtest ScnSluice). Plot G: who each door opens for -- a hostile human and a
    wild muffalo (W=2 at the default multiplier) force the sluice, a hare does not; the grate holds the
    human; a hostile held in the superdeep pit cannot open a sluice beside it.
    Not proven here: a wooden one burning (stuff flammability is vanilla), real pathing through a
    forced sluice (first poke: march a hostile at a closed sluice and watch it pass), the art."""
    x0, z0 = _prep_plot(t, "H")
    _limitless_source(t, "H")
    run = _channel_from(x0 + 10, z0 + 6, 8)
    _dig_run(t, run, 2)
    gr, sl = run[2], run[5]
    _stage(t, "jawa/spawn_batch", ops="%s:%d,%d" % (GRATE, gr[0], gr[1]), stuff="Steel")
    _stage(t, "jawa/spawn_batch", ops="%s:%d,%d" % (SLUICE, sl[0], sl[1]), stuff="WoodLog")
    with t.component("grate_passes_sluice_seals"):
        _wait(t, 10 * PULSE)
        before = _rep(t, *run[4])
        past = [_rep(t, *c) for c in run[6:]]
        far = past[-1]
        if t._guard():
            txt = _door_proof(t, "ProofLiquid", gr[0], gr[1])
            _expect("open=False" in txt and "seals=False" in txt and " water 0dL" not in txt,
                    "closed grate did not pass liquid: %s" % txt)
            # RIMMANDRAKE_SEAL_SLUICE_AT_ITS_PANEL_NOT_ITS_SQUARE (his look 2026-11-14: a dry gate square in a full pit was
            # "nonsensical"): a shut sluice seals the edge its panel stands on; its own square may hold the upstream body's
            # water. What it holds back is read on the squares past it, which stay dry.
            txt = _door_proof(t, "ProofLiquid", sl[0], sl[1])
            _expect("open=False" in txt and "seals=True" in txt, "closed sluice not sealed: %s" % txt)
            _expect(levels(before, 0) >= 1, "liquid never reached the shut sluice: waterDl %r" % before.get("waterDl"))
            _expect(all((q.get("waterDl") or 0) == 0 for q in past),
                    "liquid passed the shut sluice: waterDl past it %r" % [q.get("waterDl") for q in past])
    x0, z0 = _prep_plot(t, "G")
    pit = _pit_cells(x0, z0)
    _dig_run(t, pit, 4)
    sl, gr, lip = (x0 + 2, z0 + 3), (x0 + 4, z0 + 3), (pit[1][0] - 1, pit[1][1])
    # PLAYER-owned, as a built door is: spawn_batch leaves a door factionless, and vanilla Building_Door lets anyone
    # open a factionless door -- the hare walked through (MEASURED 2026-10-06: "Hare OPEN"), which says nothing
    # about the sluice rule.
    _stage(t, "jawa/build_batch", ops="%s:%d,%d" % (SLUICE, sl[0], sl[1]), stuff="WoodLog", faction="player")
    # The pit rule is the GRATE's since SLUICE_GATE_REBUILD_LIFTS_UP_NOT_SIDEWAYS (a sluice opens for nobody walking at
    # it, held or not). This lip grate is spawned FACTIONLESS on purpose: vanilla opens a factionless door for anyone, so
    # the held pirate is SHUT only by the pit rule, and OPEN with the rule off.
    _stage(t, "jawa/spawn_batch", ops="%s:%d,%d" % (GRATE, lip[0], lip[1]), stuff="Steel")
    _stage(t, "jawa/build_batch", ops="%s:%d,%d" % (GRATE, gr[0], gr[1]), stuff="Steel", faction="player")
    hum = _spawn_pawn_at(t, "Pirate", x0 + 3, z0 + 2, faction="hostile")
    muf = _spawn_pawn_at(t, "Muffalo", x0 + 1, z0 + 4, faction="none")
    hare = _spawn_pawn_at(t, "Hare", x0 + 1, z0 + 2, faction="none")
    # SLUICE_GATE_REBUILD_LIFTS_UP_NOT_SIDEWAYS (owner 2026-10-24: "When closed, it is not traversible"): a shut sluice
    # opens for nobody walking at it, human, beast or hare.
    with t.component("sluice_shut_holds_everyone"):
        txt = _door_proof(t, "ProofOpen", sl[0], sl[1])
        if t._guard():
            _expect(_verdict(txt, hum) == "SHUT", "shut sluice opened for a hostile human: %s" % txt)
            _expect(_verdict(txt, muf) == "SHUT", "shut sluice opened for a muffalo: %s" % txt)
            _expect(_verdict(txt, hare) == "SHUT", "shut sluice opened for a hare: %s" % txt)
    # A colonist lifts it (the god-mode buttons and ProofSetGate share Building_RM_FlowDoor.SetGateOpen): lifted is held
    # open, so every pawn passes; lowered again, it is shut.
    with t.component("sluice_lifts_and_lowers"):
        up = _door_proof_set(t, sl[0], sl[1], True)
        down = _door_proof_set(t, sl[0], sl[1], False)
        if t._guard():
            _expect("lifted=True open=True" in up, "sluice did not lift: %s" % up)
            _expect("lifted=False" in down, "sluice did not lower: %s" % down)
    with t.component("grate_holds_prisoner"):
        txt = _door_proof(t, "ProofOpen", gr[0], gr[1])
        if t._guard():
            _expect(_verdict(txt, hum) == "SHUT", "grate opened for a hostile human: %s" % txt)
    held = _spawn_pawn_at(t, "Pirate", pit[1][0], pit[1][1], faction="hostile")
    with t.component("sealed_from_pit", toggle="flowDoorsSealedFromPitEnabled"):
        txt = _door_proof(t, "ProofOpen", lip[0], lip[1])
        if t._guard():
            _expect(_pit_held(t, held, pit) is True, "pirate in the pit is not held")
            _expect(_verdict(txt, held) == "SHUT", "a held pawn can open the grate: %s" % txt)
    with t.component("sealed_rule_off", toggle="flowDoorsSealedFromPitEnabled"):
        with _setting(t, "flowDoorsSealedFromPitEnabled", False):
            txt = _door_proof(t, "ProofOpen", lip[0], lip[1])
            if t._guard():
                _expect(_verdict(txt, held) == "OPEN", "sealed rule off but the held human still cannot open the factionless grate: %s" % txt)


def _pick(r):
    """jawa/attack_target_probe's picked target as bare ThingID digits, or None for no pick."""
    return _num((r.get("picked") or {}).get("id")) if isinstance(r, dict) else None


@suite.chain("toggle_superdeep_shooting")
def toggle_superdeep_shooting(t):
    """SUPERDEEP_TARGET_VALIDATOR_1, ported from live_probes/fw_superdeep_target.py: a ranged hostile (x0+13) with one
    enemy on the D=4 pit floor (6 cells, nearer) and one on open ground (x0+22, 9 cells). jawa/attack_target_probe asks
    the game's own AttackTargetFinder.BestAttackTarget with JobGiver_AIFightEnemy's flags, so FlowWorks' validator runs.
    shooting_rule_on: picks the open-ground enemy. Then the open enemy goes, so each later probe has ONE possible target:
    shooting_rule_on_pit_only: rule ON picks nobody (the rule forbids, not merely re-ranks); shooting_rule_off: rule OFF
    picks the pit enemy (the switch gives vanilla back; also the control that tells the two apart). With both enemies
    alive rule OFF is no test: vanilla picks at weighted random among targets within 30 score points of the best
    (AttackTargetFinder.GetAvailableShootingTargetsByScore), and 6 and 9 squares are near a coin flip (live FAIL testq
    J20261113T071830Z-7b0808, RIMMANDRAKE_CHECK_SHOOTING_RULE_OFF_PICKS_FARTHER_PIT_FOE). No ticks pass between the
    probes; the hostile and both enemies vanish at the end."""
    x0, z0 = _prep_plot(t, "G")
    pit = _pit_cells(x0, z0)
    _dig_run(t, pit, 4)
    pc = pit[4]
    a = _spawn_pawn_at(t, "Colonist", pc[0], pc[1])
    b = _spawn_pawn_at(t, "Colonist", x0 + 22, pc[1])
    h = _spawn_pawn_at(t, "Mercenary_Gunner", x0 + 13, pc[1], faction="hostile")
    try:
        t.bridge_call("jawa/pawn_gear", pawn=h, action="equip", **{"def": "Gun_AssaultRifle"})
        for p in (a, b):
            t.bridge_call("jawa/set_draft", pawnId=p, drafted=True, fireAtWill=False)

        def probe(what):
            r = t.bridge_call("jawa/attack_target_probe", pawn=h, maxDist=40)
            if t._guard():
                if not isinstance(r, dict) or r.get("success") is not True:
                    raise ExpectationFailed("UNMEASURED: attack_target_probe (%s) did not answer: %r" % (what, str(r)[:200]))
                if not r.get("primaryVerbRanged"):
                    raise ExpectationFailed("UNMEASURED: the hostile has no ranged verb (%s)" % r.get("primary"))
            return r

        with t.component("shooting_rule_on", toggle="superdeepShootingRuleEnabled"):
            r = probe("rule ON")
            if t._guard():
                _expect(_pick(r) == _num(b), "ON: picked %s, want the open-ground enemy %s (pit enemy %s)"
                        % (_pick(r), b, a))
        _vanish_fixture(t, b)
        b = None
        with t.component("shooting_rule_on_pit_only", toggle="superdeepShootingRuleEnabled"):
            r = probe("rule ON, pit enemy only")
            if t._guard():
                _expect(_pick(r) is None, "ON with only the pit enemy left: picked %s, want nobody" % _pick(r))
        with t.component("shooting_rule_off", toggle="superdeepShootingRuleEnabled"):
            with _setting_in(t, S_FW, "superdeepShootingRuleEnabled", False):
                r = probe("rule OFF, pit enemy only")
                if t._guard():
                    _expect(_pick(r) == _num(a), "OFF with only the pit enemy left: picked %s, want the pit enemy %s"
                            % (_pick(r), a))
    finally:
        for p in (a, b, h):
            _vanish_fixture(t, p)


@suite.chain("toggle_pit_exposure")
def toggle_pit_exposure(t):
    # PIT_TEMPERATURE_SOFTENING_1: a pawn left on an unroofed uncovered D=4 cell gains the RM_PitExposure
    # hediff every 250 ticks; the toggle off must stop it. The hediff is read through jawa/pawn_get
    # (jawa/pawn_get hediffs[].def); UNMEASURED-tolerant via t._guard().
    x0, z0 = _prep_plot(t, "G")
    pit = _pit_cells(x0, z0)
    _dig_run(t, pit, ROOM_DEPTH)

    def _has_exposure(pid):
        r = t.bridge_call("jawa/pawn_get", pawn=pid)     # MEASURED 2026-10-05: pawn_health ADDS a hediff ("Give a HediffDef"); pawn_get lists them
        pw = ((r or {}).get("pawns") or [{}])[0]
        if not pw:
            raise ExpectationFailed("UNMEASURED: pawn_get found no pawn %s: %r" % (pid, r))
        return any(h.get("def") == "RM_PitExposure" for h in pw.get("hediffs") or [])

    with t.component("pit_exposure_on", toggle="pitExposureEnabled"):
        pid = _spawn_pawn_at(t, "Colonist", pit[4][0], pit[4][1])
        _wait(t, 4 * 250)
        if t._guard():
            _expect(_has_exposure(pid), "pawn left on an open 3 m pit floor gained no RM_PitExposure after 4 intervals")
    with t.component("pit_exposure_off", toggle="pitExposureEnabled"):
        with _setting(t, "pitExposureEnabled", False):
            pid2 = _spawn_pawn_at(t, "Colonist", pit[3][0], pit[3][1])
            _wait(t, 4 * 250)
            if t._guard():
                _expect(not _has_exposure(pid2), "RM_PitExposure applied while pitExposureEnabled is off")


def _pawn_sink(t, pid):
    """PIT_DEPTH_DRAW_OFFSET_1: RM_PromotionProofs.ProofPawnSink reads the pawn's REAL DrawPos through the Harmony
    postfix: 'SINK id=.. depth=D .. sink=S drawDz=dz .. enabled=b'. Returns the key=value dict ({} if refused)."""
    r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_PromotionProofs", method="ProofPawnSink",
                      args=str(pid))
    txt = str((r or {}).get("result", ""))
    if not txt.startswith("SINK"):
        return {}
    return dict(kv.split("=", 1) for kv in txt.split()[1:] if "=" in kv)


@suite.chain("toggle_pit_depth_draw")
def toggle_pit_depth_draw(t):
    # PIT_DEPTH_DRAW_OFFSET_1: a pawn standing on a D=4 cell is drawn sunk (drawDz < 0); with the toggle off the
    # postfix must leave DrawPos at the cell centre (drawDz ~ 0). UNMEASURED-tolerant via t._guard().
    x0, z0 = _prep_plot(t, "G")
    pit = _pit_cells(x0, z0)
    _dig_run(t, pit, 4)
    with _setting(t, "superdeepCaptureEnabled", False):
        with t.component("pit_depth_draw_on", toggle="pitDepthDrawOffsetEnabled"):
            pid = _spawn_pawn_at(t, "Colonist", pit[4][0], pit[4][1])
            # drafted: capture is OFF here, so an undrafted colonist walks out of the pit and the read lands on a
            # D=0 cell mid-step (MEASURED 2026-10-06: depth 0, moving True, drawDz -2 = the step tween, not the mod)
            t.bridge_call("jawa/set_draft", pawnId=pid, drafted=True)
            _wait(t, 30)
            if t._guard():
                kv = _pawn_sink(t, pid)
                _expect(kv.get("depth") == "4" and float(kv.get("drawDz", "0")) < -0.05,
                        "pawn on a D=4 cell not drawn sunk: %s" % kv)
        with t.component("pit_depth_draw_off", toggle="pitDepthDrawOffsetEnabled"):
            with _setting(t, "pitDepthDrawOffsetEnabled", False):
                pid2 = _spawn_pawn_at(t, "Colonist", pit[3][0], pit[3][1])
                t.bridge_call("jawa/set_draft", pawnId=pid2, drafted=True)
                _wait(t, 30)
                if t._guard():
                    kv = _pawn_sink(t, pid2)
                    _expect(kv.get("depth") == "4" and abs(float(kv.get("drawDz", "9"))) < 0.05,
                            "pawn drawn sunk while pitDepthDrawOffsetEnabled is off: %s" % kv)


def _fill_fx(t):
    """PIT_FILL_EFFECTS_1 census: every pawn standing in liquid, with cell fluid, swimmer flag, drown/tox severity."""
    # args=" " (not ""): static_call reads "" as ZERO arguments and ProofReport takes one -- with "" this census
    # was "No public static ProofReport with 0 params" on every call (harness bug, fixed 2026-10-05)
    r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_PitFillEffects", method="ProofReport", args=" ")
    return str((r or {}).get("result", ""))


def _down_in_pit(t, pid):
    """POOL_PIT_FIX_DROWNING_CENSUS_EMPTY: a brim-full D=4 (2 m) pit is SWUM and its surface is level ground to a swimmer
    (SWIM_DUG_RESERVOIR_FIX_PAWNS_CANT_ENTER), so a conscious occupant swims out before the census and its row is gone.
    Anesthetic downs it where it lies; a downed non-aquatic pawn does not keep its head up (RM_Swim.KeepsHeadUp), so the
    fluid's own effect is what the census reads. Not staged = UNMEASURED, never a mod FAIL."""
    r = t.bridge_call("jawa/pawn_health", pawn=pid, action="add", hediff="Anesthetic")
    if t._guard() and isinstance(r, dict) and r.get("success") is False:
        raise ExpectationFailed("UNMEASURED: could not down %s in its pit (Anesthetic): %r" % (pid, r))


def _fx_row(report, pid):
    for row in report.split(" | "):
        if row.startswith(str(pid) + "@"):
            return dict(kv.split("=", 1) for kv in row.split(" ")[1:] if "=" in kv)
    return {}


@suite.chain("pit_fill_effects")
def pit_fill_effects(t):
    """PIT_FILL_EFFECTS_1 first script (owner Q3): two occupied D=4 cells side by side, water and poison, each
    applies only its own fluid's effect, read per cell by fluid id; a third (oil) is lit and burns its occupant."""
    # three ISOLATED 1x1 pits, 4 apart: in one 3x3 pit the held occupants wander onto its dry cells and drop out of
    # the per-fluid census (live 19:58: the poison pirate stood on a dry pit cell -> "got {}")
    x0, z0 = _prep_plot(t, "G")
    a, b, c = (x0 + 4, z0 + 6), (x0 + 8, z0 + 6), (x0 + 12, z0 + 6)
    _dig_run(t, [a, b, c], 4)
    _fill_fluid(t, a[0], a[1], 4, "RM_Fluid_Water")
    _fill_fluid(t, b[0], b[1], 4, "RM_Fluid_Poison")
    _fill_fluid(t, c[0], c[1], 4, "RM_Fluid_Oil")
    # held hostiles, not colonists: an undrafted colonist is not held (own-faction carve-out) and walked OUT of the
    # pit before the census (live 19:38: "FILLFX 0" -- nobody standing in liquid)
    pa = _spawn_pawn_at(t, "Pirate", a[0], a[1], faction="hostile")
    pb = _spawn_pawn_at(t, "Pirate", b[0], b[1], faction="hostile")
    pc = _spawn_pawn_at(t, "Pirate", c[0], c[1], faction="hostile")
    for p in (pa, pb, pc):
        t.bridge_call("jawa/pawn_gear", pawn=p, action="clear")
    with t.component("pit_fluid_effects_per_cell", toggle="pitDrowningEnabled"):
        for p in (pa, pb, pc):
            _down_in_pit(t, p)          # conscious, they swam out of the brim-full 2 m pits (census empty, sweep 10-26)
        _wait(t, 4 * 250)
        rep = _fill_fx(t)
        ra, rb = _fx_row(rep, pa), _fx_row(rep, pb)
        if t._guard():
            _expect(ra.get("fluid") == "RM_Fluid_Water" and float(ra.get("drown", 0)) > 0 and float(ra.get("tox", 0)) == 0,
                    "water pit: drowning only, got %r" % ra)
            _expect(rb.get("fluid") == "RM_Fluid_Poison" and float(rb.get("tox", 0)) > 0,
                    "poison pit: toxic buildup, got %r" % rb)
    with t.component("oil_pit_burns_occupant", toggle="canalFireEnabled"):
        t.expect("fire", {"def": "Fire"})          # the burning occupant sets vanilla Fire: that is the point
        _light(t, c[0], c[1])
        _wait(t, 2 * 250)
        rc = _fx_row(_fill_fx(t), pc)
        if t._guard():
            _expect(rc.get("burning") == "True", "lit oil pit not burning: %r" % rc)
            r = t.bridge_call("jawa/pawn_get", pawn=pc)      # jawa/pawn_health ADDS a hediff; pawn_get lists them
            hs = [h.get("def") for h in (((r or {}).get("pawns") or [{}])[0].get("hediffs") or [])]
            _expect(any("Burn" in str(h) for h in hs), "occupant of a burning oil pit has no burn: hediffs %s" % hs)
    _extinguish_all(t)
    t.bridge_call("jawa/destroy_batch", rects=_rect(x0, z0, PW, PH), categories="All")


@suite.chain("toggle_pit_fill_effects")
def toggle_pit_fill_effects(t):
    """OFF: water at D=4 drowns no one and poison poisons no one."""
    x0, z0 = _prep_plot(t, "G")
    pit = {3: (x0 + 4, z0 + 6), 5: (x0 + 8, z0 + 6)}      # isolated 1x1 pits (see pit_fill_effects)
    _dig_run(t, list(pit.values()), 4)
    _fill_fluid(t, pit[3][0], pit[3][1], 4, "RM_Fluid_Water")
    _fill_fluid(t, pit[5][0], pit[5][1], 4, "RM_Fluid_Poison")
    with t.component("pit_drowning_off", toggle="pitDrowningEnabled"):
        with _setting(t, "pitDrowningEnabled", False):
            pid = _spawn_pawn_at(t, "Pirate", pit[3][0], pit[3][1], faction="hostile")
            _down_in_pit(t, pid)
            _wait(t, 4 * 250)
            row = _fx_row(_fill_fx(t), pid)
            if t._guard():
                # a pawn missing from the census reads drown 0 too: require its row in the water cell first
                _expect(row.get("fluid") == "RM_Fluid_Water", "pirate not in the water pit's census row: %r" % row)
                _expect(float(row.get("drown", 0)) == 0, "drowning with pitDrowningEnabled OFF: %r" % row)
    with t.component("poison_fill_off", toggle="poisonFillEnabled"):
        with _setting(t, "poisonFillEnabled", False):
            pid = _spawn_pawn_at(t, "Pirate", pit[5][0], pit[5][1], faction="hostile")
            _down_in_pit(t, pid)
            _wait(t, 4 * 250)
            row = _fx_row(_fill_fx(t), pid)
            if t._guard():
                _expect(row.get("fluid") == "RM_Fluid_Poison", "pirate not in the poison pit's census row: %r" % row)
                _expect(float(row.get("tox", 0)) == 0, "toxin with poisonFillEnabled OFF: %r" % row)



def _slime_report(t, arg=" "):
    """SLIME_CROSSING_BUILD_SLIPPERY_SLOPE census: RM_SlimeSlip.ProofReport; "reset" zeroes the slip counts first."""
    r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_SlimeSlip", method="ProofReport", args=arg)
    return str((r or {}).get("result", ""))


def _slime_canal(t, x0, z0):
    """An 8-cell D2 canal brim-full of green slime, and a colonist standing in its west end. -> (cells, pawn id)."""
    cells = [(x0 + 4 + i, z0 + 6) for i in range(8)]
    _dig_run(t, cells, 2)
    for x, z in cells:
        _fill_fluid(t, x, z, 2, "RM_Fluid_SlimeGreen")
    pid = _spawn_pawn_at(t, "Colonist", cells[0][0], cells[0][1])
    t.bridge_call("jawa/pawn_gear", pawn=pid, action="clear")
    return cells, pid


def _report_cell(report, pid):
    """(x, z) of `pid` in a ProofReport row "id@x,z ...", or None."""
    for row in report.split(" | "):
        if row.startswith(str(pid) + "@"):
            m = re.match(r"\S+@(-?\d+),(-?\d+)", row)
            if m:
                return int(m.group(1)), int(m.group(2))
    return None


SLIME_STEP_TICKS = 60      # one wading step's wait = RM_SlimeMath.IntervalTicks, one slip roll a second


def _wade(t, pid, cells, ticks, until_slip=False):
    """Walk `pid` back and forth along the canal `cells` ONE CELL PER ORDER until `ticks` game ticks have run (or, with
    until_slip, the census counts a slip). RULED OUT (2026-10-24 modcheck, slime_slips_the_wader 0 slips): one
    `_march` to the far end -- the pather routed round the slow slime on the dry bank (the walk ended at (99,166), off
    the canal row) and arrived after ~300 of the 1200 ticks, so the census rolled on a standing pawn; RM_SlimeSlip
    rolls only for a pawn that is MOVING in a slimed cell. A one-cell step along the canal has no cheaper detour.
    -> ticks spent."""
    idx = {c: i for i, c in enumerate(cells)}
    i = idx.get(_report_cell(_slime_report(t), pid))
    if i is None:             # not on the canal: walk onto its west end first (positioning, not counted)
        i = 0
        t.bridge_call("jawa/order_pawn", pawnId=pid, x=cells[0][0], z=cells[0][1], waitTicks=600, draft=True)
    spent, step, d = 0, 0, 1
    while spent < ticks and step < 4 * (ticks // SLIME_STEP_TICKS + 1) and t._guard():
        if not 0 <= i + d < len(cells):
            d = -d
        i += d
        o = t.bridge_call("jawa/order_pawn", pawnId=pid, x=cells[i][0], z=cells[i][1], waitTicks=SLIME_STEP_TICKS,
                          draft=True) or {}
        spent += max(int(o.get("ticksElapsed") or 0), SLIME_STEP_TICKS // 2)
        step += 1
        if until_slip and step % 4 == 0 and int(_fx_row(_slime_report(t), pid).get("slips", 0) or 0) > 0:
            break
    return spent


@suite.chain("slime_slip")
def slime_slip(t):
    """SLIME_CROSSING_BUILD_SLIPPERY_SLOPE first script. Owner: "Slime has the particular property of being so slippery
    that it is nearly impossible to cross, and escape from the pit takes a great deal of time." A colonist ordered along a
    slime-filled canal slips (counted by RM_SlimeSlip's census; every slip also throws a "Slipped in the ..." text mote);
    natural (undug) slime ground slips too (owner 2026-10-16: "Natural slime should also be slippery."), never with a
    climb-out slide. OFF: no slip."""
    x0, z0 = _prep_plot(t, "G")
    cells, pid = _slime_canal(t, x0, z0)
    with t.component("slime_slips_the_wader", toggle="slimeSlipEnabled"):
        _slime_report(t, "reset")
        spent = _wade(t, pid, cells, 30 * 60, until_slip=True)
        row = _fx_row(_slime_report(t), pid)
        if t._guard():
            _expect(row.get("fluid") == "RM_Fluid_SlimeGreen" or int(row.get("slips", 0)) > 0,
                    "colonist not in the slime census: %r" % row)
            _expect(int(row.get("slips", 0)) > 0, "%d ticks of wading the slime canal and no slip: %r" % (spent, row))
    with t.component("slime_slip_off", toggle="slimeSlipEnabled"):
        with _setting(t, "slimeSlipEnabled", False):
            _slime_report(t, "reset")
            _wade(t, pid, cells, 20 * 60)
            rep = _slime_report(t)
            row = _fx_row(rep, pid)
            if not row and t._guard():
                # sweep J20261026T004751Z: a 60-tick step leaves the wader mid-route on the BANK (slime is slow), so the
                # census had no row. Walk it back into the canal (moving in slime: a roll the gate must refuse) and re-read;
                # the slip count kept since "reset" covers the whole wade.
                t.bridge_call("jawa/order_pawn", pawnId=pid, x=cells[0][0], z=cells[0][1], waitTicks=600, draft=True)
                rep = _slime_report(t)
                row = _fx_row(rep, pid)
            if t._guard():
                _expect("enabled=False" in rep, "setting not off in the census: %r" % rep[:120])
                if not row:      # a pawn absent from the census reads slips 0 too: the OFF side needs its row
                    raise ExpectationFailed("UNMEASURED: the colonist is in no census row (not in the slime), so slip OFF was not asked: %r" % rep[:160])
                _expect(int(row.get("slips", 0)) == 0, "slipped with slimeSlipEnabled OFF: %r" % row)
    with t.component("natural_slime_slips", toggle="slimeSlipEnabled"):
        # owner 2026-10-16: "Natural slime should also be slippery." A natural (undug) green slime pool strip, painted.
        strip = [(x0 + 4 + i, z0 + 10) for i in range(8)]
        _stage(t, "jawa/set_terrain_batch", ops="RM_SlimeGreenShallow:%d,%d,8,1" % (strip[0][0], strip[0][1]))
        pn = _spawn_pawn_at(t, "Colonist", strip[0][0], strip[0][1])
        t.bridge_call("jawa/pawn_gear", pawn=pn, action="clear")
        _slime_report(t, "reset")
        # one undrafted _march to the far end routed round the slow strip (the _wade finding): wade it cell by cell
        _wade(t, pn, strip, 20 * 60, until_slip=True)
        row = _fx_row(_slime_report(t), pn)
        if t._guard():
            _expect(row.get("ground") == "RM_SlimeGreenShallow" or int(row.get("slips", 0)) > 0,
                    "colonist not on the natural slime in the census: %r" % row)
            _expect(int(row.get("slips", 0)) > 0, "20 s of walking on natural slime and no slip: %r" % row)
            _expect(int(row.get("climbSlips", 0)) == 0, "a climb-out slip on natural ground (no climb there): %r" % row)
    with t.component("slime_crossing_is_slow", toggle="slimeSlipEnabled"):
        _slime_crossing(t, x0, z0)
    t.bridge_call("jawa/destroy_batch", rects=_rect(x0, z0, PW, PH), categories="All")


SLIME_CROSSINGS = 3        # crossings per lane: three, so a healthy build reads no slip at all with p ~ 0.13^3 (below)
SLIME_CROSS_WAIT = 3000    # ticks one crossing may take before it counts as not crossed (a lower bound on its time)
SLIME_STUN_TICKS = 120     # RM_SlimeMath.DefaultStunSeconds (2 s) x 60: the least time one slip adds to a crossing
SLIME_WALKER_SPEED = 4.6   # Human MoveSpeed (Races_Humanlike.xml): the lanes' ticks are scaled to this walker
SLIME_CROSS_CHUNK = 500    # ticks per jawa/order_pawn wait: measured live 2026-11-28 (bridge_calls.jsonl, run 153139) the test
                           # game steps 60 ticks/s (604 ticks took 10.1 s), so one 3000-tick wait (50 s) broke the client's 30 s
                           # call deadline; 500 ticks is ~8.4 s. SLIME_CROSS_WAIT is a whole number of chunks.


def _slime_crossing(t, x0, z0):
    """Bar slime_holds_the_crossing (scenario: "A D2 slime canal across a corridor and a D2 water canal beside it; order a
    colonist across each; time both"; red: "a pawn walks straight through the slime canal at water speed"). Two walled,
    capped 1-wide lanes of 12 squares (the pather has no way round), a 4-square D2 canal brim-full across the middle of
    each: slime in one, water in the other. A stripped, drafted colonist in each crosses end to end SLIME_CROSSINGS times
    (jawa/order_pawn waits for arrival and returns the game ticks it took, in SLIME_CROSS_CHUNK waits). PASS: the slime
    lane's total time exceeds the water lane's by at least SLIME_STUN_TICKS (one slip's stun) -- the ratio and the
    census' slips are printed.
    Kind B (the slips are dice, RM_SlimeMath): in-canal rolls at BaseSlipChance 0.35 and the climb out at 0.7 (x the
    climb-out factor 2), so one crossing with two canal rolls and one climb roll slips not at all with p = 0.65^2 x 0.3
    ~ 0.13 and three crossings with p ~ 0.002: one run is its budget. A water lane that does not arrive is UNMEASURED.
    Red (scene_plants slime_is_water): the slime lane holds water; the two lanes time alike and the row FAILs."""
    import scene_plants as SP  # noqa: E402
    planted = SP.on("slime_is_water")
    lanes = {"slime": x0 + 16, "water": x0 + 20}
    z_lo, z_hi = z0 + 1, z0 + 12
    walls = []
    for x in lanes.values():
        walls += [(x - 1, z) for z in range(z0, z0 + 14)] + [(x + 1, z) for z in range(z0, z0 + 14)]
        walls += [(x, z0), (x, z0 + 13)]
    _stage(t, "jawa/spawn_batch", ops=";".join("Wall:%d,%d" % c for c in walls), stuff="Steel")
    pids = {}
    # the two lane colonists are this component's own: vanished in finally through t.session.call (suite._guard
    # no-ops bridge_call after a non-PASS), or each run leaves two more drafted colonists on the plot (live 2026-11-28)
    try:
        for name, x in lanes.items():
            canal = [(x, z) for z in range(z0 + 5, z0 + 9)]
            _dig_run(t, canal, 2)
            for cx, cz in canal:
                if name == "slime" and not planted:
                    _fill_fluid(t, cx, cz, 2, "RM_Fluid_SlimeGreen")
                else:
                    _fill(t, cx, cz, 2)
            pids[name] = _spawn_pawn_at(t, "Colonist", x, z_lo)
            t.bridge_call("jawa/pawn_gear", pawn=pids[name], action="clear")
            t.bridge_call("jawa/set_draft", pawnId=pids[name], drafted=True)
        # In-game visit 14 (ArchBig, 2026-11-28): each lane has its own generated colonist, so the lanes timed two walking
        # speeds as well as two fluids: with the plant (water in both lanes) the slime lane's colonist took 1458 ticks against
        # the water lane's 1195 and the row PASSED a crossing with no slime in it. Each lane's ticks are scaled by its own
        # colonist's live MoveSpeed (jawa/pawn_stats, the info card's value) to a 4.6 c/s walker's ticks.
        speed = {}
        for name, pid in pids.items():
            st = t.bridge_call("jawa/pawn_stats", pawn=pid, stats="MoveSpeed") or {}
            v = [x.get("value") for x in st.get("stats") or [] if x.get("defName") == "MoveSpeed"]
            speed[name] = v[0] if v and isinstance(v[0], (int, float)) and v[0] > 0 else None
        if t._guard() and None in speed.values():
            raise ExpectationFailed("UNMEASURED: a lane colonist's MoveSpeed did not read, so the lanes cannot be compared: %r"
                                    % (speed,))
        _slime_report(t, "reset")
        took = {}
        for name, x in lanes.items():
            total, ends = 0, []
            for i in range(SLIME_CROSSINGS):
                z = z_hi if i % 2 == 0 else z_lo
                # one crossing = order_pawn waits of SLIME_CROSS_CHUNK ticks to the same end square until it
                # arrives (a slip only stuns: the goto job resumes, RM_SlimeSlip StunFor), at most SLIME_CROSS_WAIT
                spent, end, o = 0, None, {}
                while spent < SLIME_CROSS_WAIT:
                    # stopOnArrival: the tool's default is false, and then every wait runs its full ticks and never
                    # reads "arrived" (live 2026-11-28 run 160949: 24 chunks of 500 ticks, no crossing timed)
                    o = t.bridge_call("jawa/order_pawn", pawnId=pids[name], x=x, z=z, waitTicks=SLIME_CROSS_CHUNK,
                                      draft=True, stopOnArrival=True) or {}
                    if not t._guard():
                        return
                    end, step = o.get("waitEnded"), int(o.get("ticksElapsed") or 0)
                    if end not in ("arrived", "ticks") or step <= 0 and end == "ticks":
                        raise ExpectationFailed("UNMEASURED: the %s crossing %d ended %r after %d ticks (not arrived, not out of "
                                                "ticks, or no tick advanced): %r" % (name, i + 1, end, spent + step, o))
                    spent += step
                    if end == "arrived":
                        break
                ends.append(end)
                if end != "arrived" and name == "water":
                    raise ExpectationFailed("UNMEASURED: the water lane was not crossed in %d ticks, so it times nothing: %r"
                                            % (SLIME_CROSS_WAIT, o))
                total += spent if end == "arrived" else max(spent, SLIME_CROSS_WAIT)
            took[name] = (total, ends)
        if not t._guard():
            return
        row = _fx_row(_slime_report(t), pids["slime"])
        raw = {k: v[0] for k, v in took.items()}
        slime, water = (int(round(raw[k] * speed[k] / SLIME_WALKER_SPEED)) for k in ("slime", "water"))
        print("slime_crossing_is_slow: slime %d ticks, water %d ticks over %d crossings each, scaled to a %.1f c/s walker (raw "
              "%s, MoveSpeed %s); difference %d (want >= %d, one slip's stun); ratio %.2f; slime census slips %s climbSlips %s; "
              "ends %s; plant slime_is_water %s"
              % (slime, water, SLIME_CROSSINGS, SLIME_WALKER_SPEED, raw, speed, slime - water, SLIME_STUN_TICKS,
                 slime / float(max(water, 1)), row.get("slips"), row.get("climbSlips"), {k: v[1] for k, v in took.items()},
                 planted))
        _expect(water > 0, "the water lane timed 0 ticks: %r" % (took,))
        _expect(slime - water >= SLIME_STUN_TICKS, "the slime lane took %d ticks against the water lane's %d over %d crossings: "
                "a colonist walks the slime at water speed" % (slime, water, SLIME_CROSSINGS))
    finally:
        for pid in pids.values():
            if not pid or getattr(t, "session", None) is None:
                continue
            try:
                t.session.call("jawa/pawn_force_incapacitate", pawn=pid, action="vanish")
            except Exception as ex:  # noqa: BLE001 - clean-up is best effort; the verdict stands
                print("slime_crossing_is_slow: could not vanish %s: %s" % (pid, ex))


def _count(t, def_name, x, z, w, h):
    """Spawned things of `def_name` in a rect (jawa/list_things); None offline / unanswered."""
    r = t.bridge_call("jawa/list_things", defName=def_name, rect=_rect(x, z, w, h), limit=50)
    if r is None:
        return None
    if not isinstance(r, dict) or r.get("success") is False or not isinstance(r.get("things"), list):
        raise ExpectationFailed("UNMEASURED: list_things %s did not answer (a refused read is not a count of 0): %r" % (def_name, r))
    return len(r["things"])


def _bottle_loop_plot(t):
    """Plot F with a 4x4 WaterShallow pond at its west side, one RM_BottleEmpty (stuffed) 6 cells east of it, two fed
    colonists. No tank, so only the terrain fill giver (WorkGiver_FillBottle, gate bottleLoopEnabled) has work."""
    x0, z0 = _prep_plot(t, "F")
    _stage(t, "jawa/set_terrain_batch", ops="WaterShallow:%s" % _rect(x0 + 1, z0 + 5, 4, 4))
    bottle = (x0 + 10, z0 + 6)
    _stage(t, "jawa/spawn_batch", ops="RM_BottleEmpty:%d,%d" % bottle, stuff="Leather_Plain")
    for i in range(2):
        pid = _spawn_pawn_at(t, "Colonist", x0 + 12 + i, z0 + 8)
        t.bridge_call("jawa/pawn_need", pawn=pid, action="need", need="Food", level=1.0)
    return x0, z0


@suite.chain("toggle_bottle_loop")
def toggle_bottle_loop(t):
    """bottleLoopEnabled gates WorkGiver_FillBottle: an empty bottle is carried to water terrain and filled. ON: within
    3000 ticks the map holds one empty bottle fewer and one filled bottle more (fresh, or dirty if a thirsty colonist
    drank it at once) than before: a fill COUNTED, not a spawned thing re-read. OFF, same scene: after 2000 ticks no
    empty bottle was filled. Counted MAP-WIDE, held bottles included (_bottles_everywhere), as the wash row is:
    RIMMANDRAKE_TRACE_FLOWWORKS_BOTTLE_LOOP_EMPTY_GONE_NONE_FILLED (Steve2 2026-11-24) read (empty, filled) = (0, 0) on
    the plot alone, which cannot tell a bottle in a colonist's hands or a stockpile off the plot from a fill that failed."""
    x0, z0 = _bottle_loop_plot(t)
    with t.component("bottle_loop_on", toggle="bottleLoopEnabled"):
        w0, _ = _bottles_everywhere(t, x0, z0)
        w, holders = w0, "-"

        def filled(w):
            return (_bottle_total(w, "RM_Bottle_FreshWater") + _bottle_total(w, "RM_BottleDirty")
                    > _bottle_total(w0, "RM_Bottle_FreshWater") + _bottle_total(w0, "RM_BottleDirty"))

        def emptied(w):
            return _bottle_total(w, "RM_BottleEmpty") < _bottle_total(w0, "RM_BottleEmpty")

        for _ in range(24):                       # 3000 ticks
            t.wait_ticks(125)
            w, holders = _bottles_everywhere(t, x0, z0)
            if t._guard() and filled(w) and emptied(w):
                break
        if t._guard():
            _expect(filled(w) and emptied(w),
                    "no fill in 3000 ticks (WorkGiver_FillBottle): (plot, map, held) %s -> %s holders %s; fixture jobs %s"
                    % (w0, w, holders, _fixture_jobs(t)))
    x0, z0 = _bottle_loop_plot(t)
    with t.component("bottle_loop_off", toggle="bottleLoopEnabled"):
        with _setting(t, "bottleLoopEnabled", False):
            w0, _ = _bottles_everywhere(t, x0, z0)
            for _ in range(16):                   # 2000 ticks
                t.wait_ticks(125)
            w, holders = _bottles_everywhere(t, x0, z0)
            if t._guard():
                _expect(_bottle_total(w, "RM_BottleEmpty") >= _bottle_total(w0, "RM_BottleEmpty")
                        and _bottle_total(w, "RM_Bottle_FreshWater") <= _bottle_total(w0, "RM_Bottle_FreshWater"),
                        "bottle filled with bottleLoopEnabled OFF: (plot, map, held) %s -> %s holders %s" % (w0, w, holders))


def _drink(t, pid, cell, plot=None):
    """RM_NorthstarProofs.ProofBottle: the pawn drinks the filled bottle at `cell` through vanilla Thing.Ingested (the
    route every drink job ends in), so IngestionOutcomeDoer_BottleResidue runs as shipped. Anything but "DRANK" is
    UNMEASURED: no drink, no residue to read. The residue lands beside the DRINKER, wherever he stands, not beside the
    bottle; with `plot` (x0, z0) a drinker off the plot is UNMEASURED, never a lost bottle (L1 2026-10-15: the drinker had
    walked to (148,130) during the wash row, his clean empty landed off the plot and bottle_dirty_off read FAIL)."""
    res = _sc(t, NS_PROOF, "ProofBottle", "%s;%d,%d" % (pid, cell[0], cell[1]))
    if t._guard() and not res.startswith("DRANK"):
        raise ExpectationFailed("UNMEASURED: no drink at %s: %s" % (cell, res))
    if plot is not None and t._guard():
        import re
        m = re.search(r"residueAt=(-?\d+),(-?\d+)", res)
        if not m or not (plot[0] + 1 <= int(m.group(1)) < plot[0] + PW - 1 and plot[1] + 1 <= int(m.group(2)) < plot[1] + PH - 1):
            raise ExpectationFailed("UNMEASURED: the drinker is not inside plot %s, so his residue is not on it: %s" % (plot, res))
    return res


def _bottle_census(t, x0, z0):
    """{defName: count} of the bottle-sized containers on the plot (empty, dirty, fresh water)."""
    return {d: _count(t, d, x0, z0, PW, PH) for d in ("RM_BottleEmpty", "RM_BottleDirty", "RM_Bottle_FreshWater")}


BOTTLE_DEFS = ("RM_BottleEmpty", "RM_BottleDirty", "RM_Bottle_FreshWater")


def _bottles_everywhere(t, x0, z0, defs=BOTTLE_DEFS):
    """RM_NorthstarProofs.ProofBottleCount: {def: (on the plot, spawned on the map, held by a pawn)} plus the holders
    ("pawnId:job:def"). BOTTLE_WASH_FIX_LOSES_BOTTLE (run7): the plot census read Empty 0, Dirty 0, FreshWater 1 and
    called a bottle destroyed, while all three plot bottles had left the plot within 125 ticks and the pond side had
    refilled two -- in a hauler's hands, a colonist's pack or a stockpile, none of which a plot list_things sees.
    Anything but a BOTTLES reading is UNMEASURED; offline (None, None)."""
    if not t._guard():
        return None, None
    res = _sc(t, NS_PROOF, "ProofBottleCount", "%s;%s" % (",".join(defs), _rect(x0, z0, PW, PH)))
    if not res.startswith("BOTTLES"):
        raise ExpectationFailed("UNMEASURED: ProofBottleCount gave no reading: %r" % res)
    kv = _kv(res)
    try:
        got = {d: tuple(int(v) for v in kv[d].split("/")) for d in defs}
    except (KeyError, ValueError):
        raise ExpectationFailed("UNMEASURED: ProofBottleCount reading unparsed: %r" % res)
    return got, kv.get("holders", "-")


def _bottle_total(got, d=None):
    """Bottles anywhere on the map (spawned + held) of one def, or of every def."""
    return sum(v[1] + v[2] for k, v in got.items() if d is None or k == d)


def _fixture_jobs(t):
    """'pawnId:curJob' for this chain's own spawned colonists (jawa/list_pawns), for a FAIL that has to say what the
    fixture pawns were doing instead of the job under test."""
    mine = set(pid for owner, pid in _SPAWNED if owner == _chain_token(t) and pid)
    rows = ((t.bridge_call("jawa/list_pawns", limit=200) or {}).get("pawns") or [])
    return ",".join("%s:%s" % (r.get("id"), r.get("curJob")) for r in rows if r.get("id") in mine) or "-"


@suite.chain("toggle_bottle_dirty")
def toggle_bottle_dirty(t):
    """LIQUID_BOTTLE_LOOP_1 A1 (drink -> dirty -> wash -> clean) and A3 (dirty stage OFF: a drink leaves a clean empty,
    no dirty bottle anywhere). Plot F: _bottle_loop_plot's pond, empty bottle and two colonists, plus a drinker and two
    filled RM_Bottle_FreshWater. bottleLoopEnabled is OFF while a drink is read, so no fill/wash job moves a bottle
    between the drink and the census; the wash row turns it back on (its shipped default) and waits."""
    x0, z0 = _bottle_loop_plot(t)
    full_a, full_b = (x0 + 15, z0 + 4), (x0 + 17, z0 + 4)
    ops = "RM_Bottle_FreshWater:%d,%d;RM_Bottle_FreshWater:%d,%d" % (full_a + full_b)
    _stage(t, "jawa/spawn_batch", ops=ops, stuff="Leather_Plain")
    pid = _spawn_pawn_at(t, "Colonist", x0 + 16, z0 + 3)
    with t.component("bottle_dirty_on", toggle="bottleDirtyStageEnabled"):
        with _setting(t, "bottleLoopEnabled", False):
            c0 = _bottle_census(t, x0, z0)
            _drink(t, pid, full_a, plot=(x0, z0))
            c1 = _bottle_census(t, x0, z0)
            if t._guard():
                _expect((c1["RM_BottleDirty"] or 0) == (c0["RM_BottleDirty"] or 0) + 1,
                        "a drink with the dirty stage ON left no dirty bottle: %s -> %s" % (c0, c1))
                _expect(c1["RM_BottleEmpty"] == c0["RM_BottleEmpty"],
                        "a drink with the dirty stage ON left a clean empty: %s -> %s" % (c0, c1))
    with t.component("bottle_wash_returns_clean", toggle="bottleLoopEnabled"):
        # Counted MAP-WIDE, held bottles included (_bottles_everywhere): with the loop ON a hauler, a packing colonist or
        # a stockpile can take any plot bottle off the plot, so the old plot-only census read a carried bottle as lost.
        # A wash turns one dirty bottle clean: the map's dirty count falls and its bottle total never does (a wash that
        # destroyed the bottle drops the total). A drink meanwhile (fresh -> dirty) keeps the total and only delays it.
        w0, _ = _bottles_everywhere(t, x0, z0)
        w, holders = w0, "-"
        for _ in range(32):                       # 4000 ticks: carry to the pond, wash, (refill)
            t.wait_ticks(125)
            w, holders = _bottles_everywhere(t, x0, z0)
            if t._guard() and _bottle_total(w, "RM_BottleDirty") < _bottle_total(w0, "RM_BottleDirty") \
                    and _bottle_total(w) >= _bottle_total(w0):
                break
        if t._guard():
            _expect(_bottle_total(w, "RM_BottleDirty") < _bottle_total(w0, "RM_BottleDirty"),
                    "the dirty bottle was never washed in 4000 ticks: (plot, map, held) %s -> %s holders %s"
                    % (w0, w, holders))
            _expect(_bottle_total(w) >= _bottle_total(w0),
                    "washing lost a bottle: map-wide bottles %d -> %d, (plot, map, held) %s -> %s holders %s"
                    % (_bottle_total(w0), _bottle_total(w), w0, w, holders))
    with t.component("bottle_dirty_off", toggle="bottleDirtyStageEnabled"):
        with _setting(t, "bottleDirtyStageEnabled", False), _setting(t, "bottleLoopEnabled", False):
            # the first drinker worked through the wash row and stands wherever his last job left him: a fresh one at
            # the bottle, so the residue lands on the plot the census reads
            pid = _spawn_pawn_at(t, "Colonist", full_b[0], full_b[1] - 1)
            c0 = _bottle_census(t, x0, z0)
            _drink(t, pid, full_b, plot=(x0, z0))
            c1 = _bottle_census(t, x0, z0)
            if t._guard():
                _expect(c1["RM_BottleDirty"] == 0, "a dirty bottle with the dirty stage OFF: %s -> %s" % (c0, c1))
                _expect((c1["RM_BottleEmpty"] or 0) == (c0["RM_BottleEmpty"] or 0) + 1,
                        "a drink with the dirty stage OFF left no clean empty: %s -> %s" % (c0, c1))


UNITS_PER_LITRE = 10                      # RM_Volume.UnitsPerLitre: the tank unit is a decilitre
UNITS_PER_LEVEL = 1000 * UNITS_PER_LITRE  # RM_Volume.LitresPerLevel x UnitsPerLitre (a channel level = 1 kL = 10,000 units)


def _tank_units(t, x, z, mode=None):
    """Tank units (decilitres) held by the RM_LiquidTank at (x,z); None when no tank answers.

    With `mode` (the mode the tank was staged to) the read is EXACT: RM_NorthstarProofs.ProofTank "x,z;mode" re-sets the
    same mode (idempotent) and answers "TANK ... units=<storedUnits>". Use it whenever the change being watched is
    smaller than the display step: RM_Volume.FormatLitres prints 0.1 kL from 1 kL up, so a 1.5 L bottle drawn from a
    12 kL tank still reads "12 kL" (tank_loop_on FAILed on that 2026-10-24 while the bottle had filled).

    Without `mode`, the inspect line ("Holding: <liquid> (a / b)", a and b via FormatLitres: "15 L", "12.5 kL";
    Languages/English/Keyed/LiquidTank_Keys.xml); 0 for "Empty". LIQUID_LITRES_MIGRATE_DRUMS_ARE_DRUMS: the word
    "units" is gone from the line."""
    import re
    if mode is not None:
        r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_NorthstarProofs", method="ProofTank",
                          args="%d,%d;%s" % (x, z, mode))
        m = re.match(r"TANK mode=\S+ effective=\S+ liquid=\S+ units=(\d+)", str((r or {}).get("result", "")))
        return int(m.group(1)) if m else None
    txt = _tank_text(t, x, z)
    m = re.search(r"\((\d+(?:\.\d+)?) (kL|L) / \d+(?:\.\d+)? (?:kL|L)\)", txt)
    if m:
        return int(round(float(m.group(1)) * (1000 if m.group(2) == "kL" else 1) * UNITS_PER_LITRE))
    return 0 if "Empty" in txt else None


def _tank_set(t, tank, mode, liquid=None, units=None):
    """RM_NorthstarProofs.ProofTank: the harness has no HoseProbe channel and a new tank is Store, which takes no unasked
    pour. Anything but a "TANK mode=..." answer is UNMEASURED, never a pass."""
    arg = "%d,%d;%s" % (tank[0], tank[1], mode)
    if liquid is not None:
        arg += ";%s;%d" % (liquid, units)
    r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_NorthstarProofs", method="ProofTank", args=arg)
    res = str(r.get("result", "")) if isinstance(r, dict) else ""
    match = re.fullmatch(r"TANK mode=(\S+) effective=(\S+) liquid=(\S+) units=(\d+)", res)
    if t._guard() and (not isinstance(r, dict) or r.get("success") is False or r.get("error")
                       or not match or match.group(1) != mode or match.group(2) != mode):
        raise ExpectationFailed("UNMEASURED: ProofTank %s did not set the mode: %r" % (arg, r))
    return res


def _tank_loop_plot(t, mode, bottle_def, liquid=None, units=None):
    """A colonist-owned tank (TryFindTank walks listerBuildings.AllBuildingsColonist, so an unowned spawn_batch tank is
    invisible to both WorkGivers) staged to `mode` (+ contents), one stuffed `bottle_def` beside it, two fed colonists
    (two: a spawned colonist may be incapable of Hauling, the WorkGivers' work type). No water terrain on the plot and the
    caller turns bottleLoopEnabled OFF, so the terrain fill giver (prio 50, 60-cell search, beats RM_FillFromTankWorkGiver
    at 47) cannot take the empty bottle first."""
    x0, z0 = _prep_plot(t, "F")
    tank, bottle = (x0 + 6, z0 + 6), (x0 + 10, z0 + 6)
    _stage(t, "jawa/build_batch", ops="RM_LiquidTank:%d,%d" % tank, faction="player")
    _stage(t, "jawa/spawn_batch", ops="%s:%d,%d" % ((bottle_def,) + bottle), stuff="Leather_Plain")
    _tank_set(t, tank, mode, liquid, units)
    for i in range(2):
        pid = _spawn_pawn_at(t, "Colonist", x0 + 12 + i, z0 + 8)
        t.bridge_call("jawa/pawn_need", pawn=pid, action="need", need="Food", level=1.0)
    return x0, z0, tank


def _watch_tank(t, tank, ticks, done=None, mode=None):
    """Tank units every 125 ticks (changes only) up to `ticks`; stops early once done(seq) holds. Pass the staged
    `mode` for an exact read (see _tank_units)."""
    seq = []
    for _ in range(ticks // 125):
        t.wait_ticks(125)
        u = _tank_units(t, tank[0], tank[1], mode)
        if u is not None and (not seq or seq[-1] != u):
            seq.append(u)
        if done is not None and done(seq):
            break
    return seq


WATER_LIQUID = "RM_Liquid_FreshWater"
# RM_LiquidTank (2x2) holds 160,000 units = 16 kL (RM_Volume.TankCapacity); staging more makes ProofTank REFUSE.
# LIQUID_LITRES_MIGRATE_DRUMS_ARE_DRUMS: was 60 (old 200 L drums) = 12 kL = 120,000 decilitres.
TANK_STAGE_UNITS = 120000


@suite.chain("toggle_tank_loop")
def toggle_tank_loop(t):
    """tankLoopEnabled gates exactly two WorkGivers (ShouldSkip): WorkGiver_EmptyBottleIntoTank (a filled container is
    carried to a colonist tank and poured in) and WorkGiver_FillBottleFromTank (an empty container is carried to a tank
    holding a bottled liquid and filled). It does NOT make a tank draw from an adjacent channel cell -- that is the
    pump's job (liquid_pump chain); the old row asserted that and FAILed every live run (FLOWWORKS_TANK_LOOP_ROW_WRONG_1).
    Since the 2026-10-11 bottle-loop fix no tank both takes bottles unasked and gives them back (RM_TankBottleRules), so
    the two halves are staged apart, bottleLoopEnabled OFF throughout so the terrain fill giver cannot win:
      draw-out: a Store tank pre-filled with 12 kL (TANK_STAGE_UNITS = 120,000 units) fresh water + one RM_BottleEmpty -> units FALL (ON); stay 12 kL (OFF).
      pour-in : an Empty Fill-mode tank + one RM_Bottle_FreshWater -> units RISE (ON); stay empty (OFF).
    Sampled every 125 ticks, 3000 ticks a window: a pour or a fill is a walk plus a toil."""
    with _setting(t, "bottleLoopEnabled", False):
        _, _, tank = _tank_loop_plot(t, "Store", "RM_BottleEmpty", WATER_LIQUID, TANK_STAGE_UNITS)
        with t.component("tank_loop_on", toggle="tankLoopEnabled"):
            seq = _watch_tank(t, tank, 3000, lambda s: bool(s) and s[-1] < TANK_STAGE_UNITS, mode="Store")
            if t._guard():
                _expect(bool(seq), "no RM_LiquidTank answered ProofTank at %s" % (tank,))
                _expect(seq[-1] < TANK_STAGE_UNITS, "draw-out never ran: tank units %s never fell below the staged %d "
                                       "(WorkGiver_FillBottleFromTank)" % (seq, TANK_STAGE_UNITS))
        x0, z0, tank = _tank_loop_plot(t, "Fill", "RM_Bottle_FreshWater")
        with t.component("tank_loop_pour_in"):
            seq = _watch_tank(t, tank, 3000, lambda s: bool(s) and max(s) > 0, mode="Fill")
            if t._guard():
                _expect(bool(seq), "no RM_LiquidTank answered ProofTank at %s" % (tank,))
                if not max(seq) > 0:
                    # TANK_POUR_FIX_FILL_MODE_NEVER_RUNS (run7 read only "[0]"): say where the bottle went and what the
                    # fixture colonists were doing, so the next live FAIL classifies itself
                    w, holders = _bottles_everywhere(t, x0, z0, ("RM_Bottle_FreshWater", "RM_BottleDirty"))
                    _expect(False, "pour-in never ran: Fill-mode tank units %s (WorkGiver_EmptyBottleIntoTank); bottles "
                                   "(plot, map, held) %s holders %s; fixture jobs %s" % (seq, w, holders, _fixture_jobs(t)))
        with _setting(t, "tankLoopEnabled", False):
            _, _, tank = _tank_loop_plot(t, "Store", "RM_BottleEmpty", WATER_LIQUID, TANK_STAGE_UNITS)
            with t.component("tank_loop_off", toggle="tankLoopEnabled"):
                seen = _watch_tank(t, tank, 3000, mode="Store")
                _, _, tank2 = _tank_loop_plot(t, "Fill", "RM_Bottle_FreshWater")
                seen2 = _watch_tank(t, tank2, 3000, mode="Fill")
                if t._guard():
                    # an unanswered tank (seen == []) is UNMEASURED, never a pass: the OFF side must READ the staged 12 kL / the empty tank
                    _expect(bool(seen) and bool(seen2), "no RM_LiquidTank answered ProofTank (Store %s, Fill %s)" % (seen, seen2))
                    _expect(seen == [TANK_STAGE_UNITS], "Store tank drawn down with tankLoopEnabled OFF: units %s" % seen)
                    _expect(not any(seen2), "Fill tank took a bottle with tankLoopEnabled OFF: units %s" % seen2)


@suite.chain("toggle_liquid_drilling")
def toggle_liquid_drilling(t):
    # stochastic: the predicate wants >=1 yield in 3 runs at the shipped chance (def read first)
    with _owed(t, "liquid_drilling_on", "liquidDrillingEnabled: no yield counted"):
        pass
    with _owed(t, "liquid_drilling_off", "liquidDrillingEnabled OFF: no yield counted"):
        pass


@suite.chain("toggle_typed_shores")
def toggle_typed_shores(t):
    # Worldgen-affecting: needs two fresh quicktest maps (toggle on vs off) -- shared driver, plan 2.5/4 step 10. The old
    # block read the setting back (a missing `success` passed), which says nothing about shores.
    with _owed(t, "typed_shores_mapgen", "typedLiquidShoresEnabled: worldgen, needs two fresh maps"):
        pass


@suite.chain("toggle_trap_trigger")
def toggle_trap_trigger(t):
    """trapTriggerEnabled OFF (CompPitCoverTrigger returns early): the same ~70 kg hostile that springs a woven cover in
    pit_cover_fall (the ON side, heavy_springs_woven_cover) leaves it standing on all 9 cells."""
    x0, z0 = _prep_plot(t, "G")
    pit = _pit_cells(x0, z0)
    _dig_run(t, pit, 4)
    with t.component("trap_trigger_off", toggle="trapTriggerEnabled"):
        with _setting(t, "trapTriggerEnabled", False):
            _stage(t, "jawa/spawn_batch", ops=";".join("RM_PitCover_WovenScrap:%d,%d" % (x, z) for x, z in pit))
            _spawn_pawn_at(t, "Pirate", pit[4][0], pit[4][1], faction="hostile")
            _wait(t, 2 * PULSE)
            if t._guard():
                r = t.bridge_call("jawa/list_things", defName="RM_PitCover_WovenScrap",
                                  rect=_rect(pit[0][0] - 1, pit[0][1] - 1, 5, 5))
                _expect((r or {}).get("countMatched") == 9,
                        "woven cover gave way with trapTriggerEnabled OFF: %r" % (r,))


FALL_HURTS = ("Bruise", "Crush", "Crack")


def _num(s):
    """Trailing digits of a ThingID ('Human460415', 'Thing_Human460415', '460415') -> '460415', or None."""
    m = re.search(r"(\d+)$", str(s or ""))
    return m.group(1) if m else None


def _trap(t, pid):
    """RM_NorthstarProofs.ProofTrap -> {descents:int, held:bool|None, lastPawn, fall:float|None}; UNMEASURED when unread.
    `last` is the newest descent on the map ('<ThingID>@x,z_t=N_fall=F'), so lastPawn/fall belong to it, not to pid."""
    txt = _sc(t, NS_PROOF, "ProofTrap", pid)
    if not t._guard():
        return {}
    if not txt.startswith("TRAP"):
        raise ExpectationFailed("UNMEASURED: ProofTrap %s gave no answer: %r" % (pid, txt[:160]))
    kv = _kv(txt)
    last = kv.get("last", "-")
    m = re.search(r"fall=([-0-9.]+)", last)
    try:
        n = int(kv.get("descents"))
    except (TypeError, ValueError):
        n = None
    return {"descents": n, "held": {"True": True, "False": False}.get(kv.get("held")),
            "lastPawn": _num(last.split("@", 1)[0]), "fall": float(m.group(1)) if m else None}


def _thrown_fall(t, pid, x, z):
    """Throw `pid` onto (x,z) and read ITS descent -> the fall damage the descent recorded. UNMEASURED when no new
    descent of this pawn was recorded (the throw landed nowhere, or another pawn's descent is the newest)."""
    n0 = _trap(t, pid).get("descents")
    with _fight_expected(t, [pid], FALL_HURTS):
        _force_into(t, pid, x, z)
    tr = _trap(t, pid)
    if not t._guard():
        return None
    if n0 is None or tr.get("descents") is None or tr["descents"] <= n0 or tr.get("lastPawn") != _num(pid) \
            or tr.get("fall") is None:
        raise ExpectationFailed("UNMEASURED: no new descent of %s recorded (before=%s after=%r)" % (pid, n0, tr))
    return tr["fall"]


@suite.chain("toggle_fall_damage")
def toggle_fall_damage(t):
    """RM_SuperdeepTrap.OnDescent: a pawn forced onto a D=4 floor takes Blunt fall damage by metres fallen, gated on
    fallDamageEnabled (RM_PitAccessMath.FallHurts); RecordDescent keeps the damage it dealt ('fall=F'), read through
    ProofTrap. ON: a thrown colonist's descent dealt fall>0. OFF: a second colonist thrown onto the same pit with the
    setting off has fall=0.0. fallDeathEnabled is held OFF so a deep fall cannot end a row through another rule."""
    x0, z0 = _prep_plot(t, "G")
    pit = _pit_cells(x0, z0)
    _dig_run(t, pit, 4)
    with _setting_in(t, S_FW, "fallDeathEnabled", False):
        with t.component("fall_damage_on", toggle="fallDamageEnabled"):
            pid = _spawn_pawn_at(t, "Colonist", pit[0][0] - 3, pit[0][1])
            fall = _thrown_fall(t, pid, pit[4][0], pit[4][1])
            if t._guard():
                _expect(fall > 0, "ON: the forced fall onto D=4 recorded fall=%s, want > 0" % fall)
        with t.component("fall_damage_off", toggle="fallDamageEnabled"):
            with _setting_in(t, S_FW, "fallDamageEnabled", False):
                pid = _spawn_pawn_at(t, "Colonist", pit[0][0] - 3, pit[2][1])
                fall = _thrown_fall(t, pid, pit[5][0], pit[5][1])
                if t._guard():
                    _expect(fall == 0, "OFF: the forced fall recorded fall=%s with fallDamageEnabled OFF" % fall)


STEAM_PROOF = "RimMandrake.FlowWorks.ManyWaters.RM_RiverSteamProof"


def _steam(t, arg=" ", strict=True):
    """RM_RiverSteamProof.ProofSteam -> {biome, ext, on, river, vents, due, thrown, tick}; UNMEASURED when unread
    (`strict`; the chain's setup read is not strict, so an unread map reaches the components as UNMEASURED, not FAIL)."""
    txt = _sc(t, STEAM_PROOF, "ProofSteam", arg)
    if strict and t._guard() and not txt.startswith("STEAM"):
        raise ExpectationFailed("UNMEASURED: ProofSteam gave no answer: %r" % txt[:160])
    kv = _kv(txt)
    for k in ("river", "vents", "due", "thrown"):
        try:
            kv[k] = int(kv.get(k))
        except (TypeError, ValueError):
            kv[k] = None
    return kv


@suite.chain("toggle_river_steam")
def toggle_river_steam(t):
    """RIVER_STEAM_ANIMATION_1 state half (A1/A2; A3 is the owner's look). Plot C gets a 1x8 WaterMovingShallow strip
    (TerrainDef.IsRiver, the vent test MapComponent_RiverSteam uses) and ProofSteam "rescan" re-runs the vent scan, as
    FinalizeInit would on a map born with that river. The counters are the component's own: `due` = a vent's puff time
    came, `thrown` = a ribbon was made (unfogged vent). A biome WITH RiverSteamBiomeExtension (the Pyrelands) proves the
    toggle: ON throws ribbons within 300 ticks, OFF none. A biome WITHOUT it proves the gate: river cells, no vent, no
    ribbon. Each map can show only one half; the other reads UNMEASURED with the map it needs."""
    x0, z0 = _prep_plot(t, "C")
    _stage(t, "jawa/set_terrain_batch", ops="WaterMovingShallow:%s" % _rect(x0 + 4, z0 + 6, 8, 1))
    s0 = _steam(t, "rescan", strict=False)
    if "ext" not in s0:
        why = "ProofSteam unread on this map: %r" % s0
        on_why = off_why = gate_why = why
    elif s0["ext"] == "True":
        on_why = off_why = None
        gate_why = "biome %s steams; the gate half needs a map without RiverSteamBiomeExtension" % s0.get("biome")
    else:
        on_why = off_why = ("biome %s carries no RiverSteamBiomeExtension; the toggle half needs a Pyrelands river map "
                            "(RM_Pyrelands: the chain toggle_river_steam_pyrelands)" % s0.get("biome"))
        gate_why = None
    with _unmeasured_if(t, on_why, "river_steam_on", toggle="riverSteamEnabled"):
        t.wait_ticks(300)
        s1 = _steam(t)
        if t._guard():
            _expect((s1["vents"] or 0) > 0, "a steam biome with %s river cells has no vent: %s" % (s1["river"], s1))
            if (s1["due"] or 0) > 0 and not s1["thrown"]:
                raise ExpectationFailed("UNMEASURED: every vent is fogged (due %s, thrown 0)" % s1["due"])
            _expect((s1["thrown"] or 0) > 0, "no steam ribbon in 300 ticks with riverSteamEnabled ON: %s" % s1)
    with _unmeasured_if(t, off_why, "river_steam_off", toggle="riverSteamEnabled"):
        with _setting(t, "riverSteamEnabled", False):
            _steam(t, "rescan")
            t.wait_ticks(300)
            s2 = _steam(t)
            if t._guard():
                _expect(s2["due"] == 0 and s2["thrown"] == 0, "steam with riverSteamEnabled OFF: %s" % s2)
    with _unmeasured_if(t, gate_why, "river_steam_biome_gate", beyond_toggle=True):
        t.wait_ticks(300)
        s3 = _steam(t)
        if t._guard():
            _expect((s3["river"] or 0) >= 8, "the painted river strip did not read as river: %s" % s3)
            _expect(s3["vents"] == 0 and s3["thrown"] == 0, "a biome without the extension steams: %s" % s3)


@suite.chain("fluid_identity_recorded")
def fluid_identity_recorded(t):
    """LIQUID_BODY_FLUID_IDENTITY_1 step 1 (storage only, behaviour-neutral): after a pulse every wet excavated
    cell carries a recorded fluid and every natural body has one. Runs on whatever the CURRENT map holds (the
    earlier chains' channels); UNMEASURED when the map holds no wet excavated cell."""
    with t.component("wet_cells_and_bodies_carry_a_fluid", beyond_toggle=True):
        _wait(t, PULSE + 10)
        r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_FluidIdentityProof", method="ProofCensus")
        text = str((r or {}).get("result", "")) if isinstance(r, dict) else ""
        if not t._guard():
            return
        if not text.startswith("FLUIDID"):
            t.upstream_reason = "UNMEASURED: ProofCensus gave no answer: %r" % text[:160]
            t.upstream_failed = True
            return
        if " wet 0 |" in text:
            t.upstream_reason = "UNMEASURED: no wet excavated cell on the current map to census: %s" % text
            t.upstream_failed = True
            return
        _expect("unrecorded 0 |" in text and ":null" not in text, "a wet cell or a body has no recorded fluid: %s" % text)


def _swale_proof(t, x, z):
    r = t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_SwaleRules", method="ProofStep",
                      args="current|%d,%d" % (x, z))
    return str((r or {}).get("result", "")) or "no result: %r" % (r,)


@suite.chain("swale_enrichment")
def swale_enrichment(t):
    """CRACKEDLANDS_MECHANICS_BUILD_1 §1, the swale: in a dug cell on sand it does nothing dry, one step fed
    turns the nearest sand to soil, a ring already at rich soil is CAPPED, and the switch off makes it inert.
    ProofStep fires one step through the tick's own gates (switch, then fed) so no fed day has to pass.
    Not proven here: the real CompTickRare pace (one rung per fed day, PROVISIONAL), a seasonal flood feeding
    it (water terrain on the cell reads as fed by the same rule), the Utinni campaign lock (unbuilt)."""
    x0, z0 = _prep_plot(t, "H", terrain="Sand")
    x, z = x0 + 8, z0 + 6
    _dig(t, x, z, 1)
    _stage(t, "jawa/spawn_batch", ops="RM_Swale:%d,%d" % (x, z))
    with t.component("dry_swale_does_nothing", toggle="swaleEnabled"):
        txt = _swale_proof(t, x, z)
        if t._guard():
            _expect(txt == "DRY", "an unfilled swale did not read DRY: %s" % txt)
    _fill(t, x, z, 1)
    with t.component("fed_swale_turns_sand_to_soil", toggle="swaleEnabled"):
        txt = _swale_proof(t, x, z)
        if t._guard():
            _expect(txt.startswith("STEP") and "Sand->Soil" in txt, "a fed swale on sand did not step sand->soil: %s" % txt)
    with t.component("swale_capped_at_rich_soil", toggle="swaleEnabled"):
        ring = [_rect(x - 3, z + 1, 7, 3), _rect(x - 3, z - 3, 7, 3), _rect(x - 3, z, 3, 1), _rect(x + 1, z, 3, 1)]
        _stage(t, "jawa/set_terrain_batch", ops=";".join("SoilRich:%s" % r for r in ring))  # the swale's own cell untouched
        txt = _swale_proof(t, x, z)
        if t._guard():
            _expect(txt.startswith("CAPPED"), "a swale ringed by rich soil still stepped: %s" % txt)
    with t.component("swale_off_is_inert", toggle="swaleEnabled"):
        with _setting(t, "swaleEnabled", False):
            txt = _swale_proof(t, x, z)
            if t._guard():
                _expect(txt == "OFF", "swaleEnabled OFF but the swale still answered: %s" % txt)


# =============================================================== 2026-10-05 BUILD PASS
# Rows owed by Transient/belt_fwbuild_20261005.md "NEW ROWS NEEDED", written dense: one chain per mechanism, each
# toggle's two sides in adjacent components, every read through the shipping code's own predicates
# (RM_NorthstarProofs / RM_LiquidFireProof / RM_DigDiscoveryProof via jawa/static_call). NOT wired, and why:
#   * Exposed Prisoner gated on a Charity precept (PIT_TEMPERATURE_SOFTENING_1): driven by northstar/pit_exposure_live.py
#     (two ideoligions, a psychopath), read by validation.py's pit_exposure chain.
#   * DBH thirst patch (LIQUID_THIRST_CHAIN_1): cut with all Dubs thirst interop (THIRST_DUBS_EXCISE_WARN_NOT_BRIDGE).
#   * Bottle fill-job fix (cf1e75d26): toggle_bottle_loop is the route; no new row.
#   * Too-wide pawn not offered capture-down: RM_PitRoomMath.CaptureDown is proven offline by the C# selftest.

NS_PROOF = "RimMandrake.FlowWorks.RM_NorthstarProofs"
FIRE_PROOF = "RimMandrake.FlowWorks.RM_LiquidFireProof"
DIG_PROOF = "RimMandrake.FlowWorks.RM_DigDiscoveryProof"


def _sc(t, typ, method, arg):
    """One static_call, text result. arg "" would be read as ZERO arguments: every method here takes one string,
    so an empty argument is sent as " "."""
    r = t.bridge_call("jawa/static_call", type=typ, method=method, args=arg if arg else " ")
    return str((r or {}).get("result") or (r or {}).get("message") or (r or {}).get("error") or "")


def _kv(txt):
    return dict(p.split("=", 1) for p in txt.split() if "=" in p)


def _fire_count(t):
    """FIRE burning N, or None when the report is unreadable."""
    txt = _sc(t, FIRE_PROOF, "ProofReport", " ")
    try:
        return int(txt.split("burning", 1)[1].split("|", 1)[0])
    except (IndexError, ValueError):
        return None


def _flames(t, cells):
    """The subset of `cells` holding an RM_LiquidFlame."""
    out = set()
    for x, z in cells:
        r = t.bridge_call("jawa/list_things", defName=FLAME, rect=_rect(x, z, 1, 1), limit=5)
        if not t._guard():
            continue
        if not isinstance(r, dict) or r.get("success") is not True or not isinstance(r.get("things"), list):
            # a failed or empty reply is not "no flame": every OFF side would pass on a blind instrument
            raise ExpectationFailed("UNMEASURED: jawa/list_things %s at (%d,%d) did not answer: %r" % (FLAME, x, z, r))
        if r["things"]:
            out.add((x, z))
    return out


def _foam(t, c):
    """Firefoam on one burning cell the way a firefoam popper delivers it: an Extinguish blast of radius 0.5.
    (Foam LYING on a liquid cell is not testable: fill terrains are water-tagged and take no filth -- live 19:47, a
    blast scattering Filth_FireFoam at chance 1 left none, and jawa/spawn_batch makes no filth at all.)"""
    t.bridge_call("jawa/map_explosion", center="%d,%d" % c, damType="Extinguish", radius=0.5, screenShake=0)


def _extinguish_all(t):
    """Put every fire on the map out with the SHARED helper (modcheck.helpers.extinguish: map_fire extinguish + a
    complete-list re-read), so a chain that sets fire on purpose cannot hand the next chain a fire_on_map surprise
    (live 20:04: the oil pit's burning pirate left one Fire that aborted pit_prison_room and bottle_revert)."""
    if getattr(t, "session", None) is None or not t._guard():
        return
    # the liquid fire first (a burning cell re-sets its occupant alight every 60 ticks): canalFireEnabled off runs
    # RM_LiquidFire.ExtinguishAll on the next check
    with _setting(t, "canalFireEnabled", False):
        t.wait_ticks(60)
    from modcheck import helpers as H
    try:
        H.extinguish(t.session)
    except Exception:              # noqa: BLE001 -- a residue fire is the detector's to report, not a crash here
        pass


def _tar_cells(t, cells):
    for x, z in cells:
        _dig(t, x, z, 1)
        _fill_fluid(t, x, z, 1, "RM_Fluid_Tar")


def _boom(t, c, dam):
    t.bridge_call("jawa/map_explosion", center="%d,%d" % c, damType=dam, radius=0.9, screenShake=0)


# Phase 6 owed (330a510d8 + the 2026-10-05 fix that gave foam and rain their first caller). Three chains so one red
# mechanism does not blank the other two. Every burnable cell is an ISOLATED 1x1 tar cut (3 apart): no neighbour can
# relight it, so each read is one cell's own fate.

@suite.chain("fire_explosion")
def fire_explosion(t):
    """A Bomb lights tar with no Fire anywhere, an EMP does not, and with the setting off a Bomb does not."""
    x0, z0 = _prep_plot(t, "E")
    bomb_off, emp_on, bomb_on = (x0 + 2, z0 + 1), (x0 + 9, z0 + 1), (x0 + 16, z0 + 1)
    _tar_cells(t, [bomb_off, emp_on, bomb_on])
    with _setting(t, "canalFireEnabled", True):
        with t.component("explosion_off_does_not_light", toggle="explosionIgnitesLiquidEnabled"):
            with _setting(t, "explosionIgnitesLiquidEnabled", False):
                _boom(t, bomb_off, "Bomb")
                _wait(t, PULSE)
                _expect(not _flames(t, [bomb_off]) if t._guard() else None, "Bomb lit tar with the setting OFF")
        with t.component("explosion_lights_liquid", toggle="explosionIgnitesLiquidEnabled"):
            _boom(t, emp_on, "EMP")
            _boom(t, bomb_on, "Bomb")
            _wait(t, PULSE)
            if t._guard():
                _expect(not _flames(t, [emp_on]), "an EMP blast lit tar")
                _expect(_flames(t, [bomb_on]) == {bomb_on}, "a Bomb blast did not light tar (no Fire involved)")


@suite.chain("fire_foam")
def fire_foam(t):
    """A firefoam blast on two burning cells puts them out while the two it missed burn on; with the setting off the
    same blast leaves the liquid burning."""
    x0, z0 = _prep_plot(t, "E")
    foam = [(x0 + 2 + 3 * i, z0 + 4) for i in range(4)]
    _tar_cells(t, foam)
    with _setting(t, "canalFireEnabled", True):
        for c in foam:
            _light(t, *c)
        with t.component("foam_smothers_burning_liquid", toggle="foamSmothersLiquidFireEnabled"):
            lit0 = _flames(t, foam)
            for c in foam[:2]:
                _foam(t, c)
            t.wait_ticks(90)
            lit1 = _flames(t, foam)
            if t._guard():
                _expect(lit0 == set(foam), "not every foam-test cell lit: %s" % sorted(lit0))
                _expect(not (lit1 & set(foam[:2])), "foamed cells still burning: %s" % sorted(lit1 & set(foam[:2])))
                _expect(lit1 >= set(foam[2:]), "unfoamed cells went out too: %s" % sorted(lit1))
        with t.component("foam_off_is_inert", toggle="foamSmothersLiquidFireEnabled"):
            with _setting(t, "foamSmothersLiquidFireEnabled", False):
                _foam(t, foam[2])
                t.wait_ticks(90)
                _expect(foam[2] in _flames(t, [foam[2]]) if t._guard() else None,
                        "foam put a cell out with foamSmothersLiquidFireEnabled OFF")
        t.bridge_call("jawa/map_fire", action="extinguish", rect=_rect(x0, z0, PW, PH))


@suite.chain("fire_rain")
def fire_rain(t):
    """Steady rain (filling off) douses open cells over 50 checks (0.03/check: P(an open cell survives) ~0.22) while a
    roofed twin row stays alight; with the setting off a relit open row stays lit."""
    x0, z0 = _prep_plot(t, "E")
    open_row = [(x0 + 2 + 3 * i, z0 + 8) for i in range(6)]
    roof_row = [(x0 + 2 + 3 * i, z0 + 11) for i in range(6)]
    _tar_cells(t, open_row + roof_row)
    _stage(t, "jawa/set_roof_batch", ops=";".join("RoofConstructed:%d,%d,1,1" % c for c in roof_row))
    with _setting(t, "canalFireEnabled", True), _setting(t, "rainFillsExcavationsEnabled", False):
        t.bridge_call("jawa/weather_set", weather="Rain", lockWeather=True)
        try:
            with t.component("rain_douses_open_fire", toggle="rainDousesLiquidFireEnabled"):
                for c in open_row + roof_row:
                    _light(t, *c)
                if t._guard():
                    lit0 = _flames(t, open_row + roof_row)
                    _expect(lit0 == set(open_row + roof_row), "not every rain-test cell lit before the rain: %d/12 (%s)"
                            % (len(lit0), sorted(set(open_row + roof_row) - lit0)))
                t.wait_ticks(3000)
                lo, lr = _flames(t, open_row), _flames(t, roof_row)
                if t._guard():
                    _expect(lr == set(roof_row), "a ROOFED cell went out in the rain: %d/6 lit" % len(lr))
                    _expect(len(lo) < 6, "no open cell doused after 3000 ticks of rain: %d/6 lit" % len(lo))
            with t.component("rain_off_leaves_fire", toggle="rainDousesLiquidFireEnabled"):
                with _setting(t, "rainDousesLiquidFireEnabled", False):
                    for c in open_row:
                        _light(t, *c)
                    t.wait_ticks(1500)
                    lo = _flames(t, open_row)
                    _expect(len(lo) == 6 if t._guard() else None,
                            "open cells went out in rain with the setting OFF: %d/6 lit" % len(lo))
        finally:
            t.bridge_call("jawa/weather_set", weather="Clear", lockWeather=True)
            t.bridge_call("jawa/map_fire", action="extinguish", rect=_rect(x0, z0, PW, PH))


@contextmanager
def _num_setting(t, field, value):
    """A NUMERIC FlowWorks Mod Settings field for the duration of a block; the shipped default (site_spec.SETTINGS) is
    restored in finally, even when the block failed (the reason `_setting` restores through the session)."""
    default = REG.S.SETTINGS[S_FW][field]
    t.set_setting(S_FW, {field: value})
    try:
        yield
    finally:
        _restore(t, S_FW, field, default)


def _fire_cell(t, c):
    """RM_LiquidFireProof.ProofCell -> {burning, pending, due, hops, now}; UNMEASURED when unread."""
    txt = _sc(t, FIRE_PROOF, "ProofCell", "%d,%d" % c)
    if t._guard() and not txt.startswith("FIRECELL"):
        raise ExpectationFailed("UNMEASURED: ProofCell %s gave no answer: %r" % (c, txt[:160]))
    kv = _kv(txt)
    for k in ("due", "hops", "now"):
        try:
            kv[k] = int(kv.get(k))
        except (TypeError, ValueError):
            kv[k] = None
    return kv


FUSE_SLOW = 0.05   # fireFrontSpeedMultiplier for the fuse rows: tar 120 ticks/cell -> 2400, so only an earlier offer lights soon


@suite.chain("fire_queue_origin")
def fire_queue_origin(t):
    """LIQUID_FIRE_QUEUE_ORIGIN_1 (98d3f332dc), plot B. A2: two slow 1x2 tar fuses lit at their west cell; a vanilla Fire
    (the dropped torch, RM_LiquidFireProof.ProofTorch -> the shipping Fire.SpawnSetup hook) beside one fuse's pending
    east cell lights it within 3 checks while the twin fuse's cell still waits for the slow front. A3: the twin's
    pending front survives its RM_LiquidFire's own ExposeData written and read back through Scribe (the save half of a
    reload; a full game reload is not driven here). A1: a 6-cell oil run burns into a 5x5 tar pond with
    sourceFireReach 1; no pond cell farther than 1 (Chebyshev) from the run's mouth burns or waits to. (Oil since
    CHEMFUEL_MOAT_WIRE_MISSING_CHANNEL: chemfuel is now an inferno whose halo sets vanilla fires on the shore, and every
    such fire lights the pond beside it at hops 0, which is right and not what this row measures.)"""
    x0, z0 = _prep_plot(t, "B")
    torch_fuse = [(x0 + 3, z0 + 11), (x0 + 4, z0 + 11)]
    twin_fuse = [(x0 + 14, z0 + 11), (x0 + 15, z0 + 11)]
    torch = (x0 + 5, z0 + 12)          # 8-adjacent to torch_fuse[1], two cells from its lit end
    _tar_cells(t, torch_fuse + twin_fuse)
    # L1 2026-10-15 (HARNESS): the dropped torch IS a vanilla Fire (ProofTorch); undeclared, the watch read it as
    # fire_on_map at tick 92 and ended all three rows UNMEASURED on the first live run.
    t.expect("fire", {"def": "Fire"})
    with _setting(t, "canalFireEnabled", True):
        with _num_setting(t, "fireFrontSpeedMultiplier", FUSE_SLOW):
            lit = [_light(t, *torch_fuse[0]), _light(t, *twin_fuse[0])]
            with t.component("fire_torch_advances_pending", beyond_toggle=True):
                if t._guard() and not all(x.startswith("LIT") for x in lit):
                    raise ExpectationFailed("UNMEASURED: a fuse was never lit: %s" % lit)
                a0, b0 = _fire_cell(t, torch_fuse[1]), _fire_cell(t, twin_fuse[1])
                if t._guard():
                    for k in (a0, b0):
                        if k.get("pending") != "True" or (k["due"] or 0) - (k["now"] or 0) < 600:
                            raise ExpectationFailed("UNMEASURED: the fuse's next cell is not a slow pending front: %s" % k)
                _sc(t, FIRE_PROOF, "ProofTorch", "%d,%d" % torch)
                t.wait_ticks(90)
                a1, b1 = _fire_cell(t, torch_fuse[1]), _fire_cell(t, twin_fuse[1])
                if t._guard():
                    _expect(a1.get("burning") == "True",
                            "a torch beside the pending tar cell did not light it within 3 checks: %s -> %s" % (a0, a1))
                    _expect(b1.get("burning") == "False" and b1.get("pending") == "True",
                            "the untorched twin's pending cell did not keep waiting: %s -> %s" % (b0, b1))
            with t.component("fire_front_survives_save", beyond_toggle=True):
                rt = _sc(t, FIRE_PROOF, "ProofFrontRoundTrip", " ")
                if t._guard():
                    if not rt.startswith("ROUNDTRIP"):
                        raise ExpectationFailed("UNMEASURED: ProofFrontRoundTrip gave no answer: %r" % rt[:200])
                    kv = _kv(rt)
                    if kv.get("pending") in (None, "0"):
                        raise ExpectationFailed("UNMEASURED: no pending front to save: %s" % rt)
                    _expect(kv.get("same") == "True", "the pending front did not survive a save round trip: %s" % rt)
        _extinguish_all(t)
    px, pz = _limited_pond(t, "B", terrain="RM_TarShallow")
    run = _channel_from(px + 5, pz + 2, 6)
    mouth = run[0]
    with t.component("fire_reach_capped_at_source", beyond_toggle=True):
        _expect_fresh_pond(t, px, pz)
        _dig_run(t, run, 1)
        for x, z in run:
            _fill_fluid(t, x, z, 1, "RM_Fluid_Oil")
        with _setting(t, "canalFireEnabled", True), _setting(t, "explosionIgnitesLiquidEnabled", True), \
                _num_setting(t, "sourceFireReach", 1.0):
            lit = _light(t, *run[-1])
            if t._guard() and not lit.startswith("LIT"):
                raise ExpectationFailed("UNMEASURED: the oil run was never lit: %s" % lit)
            t.wait_ticks(1500)             # oil 90 ticks a cell reaches the mouth in ~450; tar crosses the pond in ~600 more
            sp = _sc(t, FIRE_PROOF, "ProofSourceSpread", "%d,%d;1" % mouth)
            if t._guard():
                if not sp.startswith("SPREAD"):
                    raise ExpectationFailed("UNMEASURED: ProofSourceSpread gave no answer: %r" % sp[:200])
                kv = _kv(sp)
                if int(kv.get("burningSource", 0)) + int(kv.get("pendingSource", 0)) == 0:
                    raise ExpectationFailed("UNMEASURED: the front never reached the pond: %s" % sp)
                _expect(kv.get("far") == "0", "pond cells lit beyond sourceFireReach 1 from the mouth: %s" % sp)
        _extinguish_all(t)


INFERNO_FLAME = "RM_LiquidFlame_Inferno"
RUT_BLAST = "RuthlessPursuingMechanoids.FuelBlastInvestigation"


def _things_at(t, def_name, cells):
    """The subset of `cells` holding a thing of `def_name` (a blind reply is UNMEASURED, never "none")."""
    out = set()
    for x, z in cells:
        r = t.bridge_call("jawa/list_things", defName=def_name, rect=_rect(x, z, 1, 1), limit=5)
        if not t._guard():
            continue
        if not isinstance(r, dict) or r.get("success") is not True or not isinstance(r.get("things"), list):
            raise ExpectationFailed("UNMEASURED: jawa/list_things %s at (%d,%d) did not answer: %r" % (def_name, x, z, r))
        if r["things"]:
            out.add((x, z))
    return out


def _fuel_run(t, cells, fluid):
    _dig_run(t, cells, 2)
    for x, z in cells:
        _fill_fluid(t, x, z, 2, fluid)


@suite.chain("fuel_moat_chemfuel")
def fuel_moat_chemfuel(t):
    """CHEMFUEL_MOAT_WIRE_MISSING_CHANNEL (owner by card, 2026-10-15: "a moat of gasoline"), plot F. A 12-cell D2 chemfuel
    moat lit at its west end is alight end to end within 90 ticks under the big flame, sets the wood lying two cells off
    its bank alight, and is burnt dry (F=0) within 1500 ticks. OFF side: the same moat with chemfuelInfernoEnabled off
    still burns under the small flame and still holds chemfuel after 1500 ticks (a level a day)."""
    x0, z0 = _prep_plot(t, "F")
    t.expect("fire", {"def": "Fire"})          # the inferno's halo sets vanilla Fire on purpose
    moat = _line(x0 + 3, z0 + 3, 12)
    slow = _line(x0 + 3, z0 + 10, 12)
    wood = (x0 + 9, z0 + 5)
    _fuel_run(t, moat, "RM_Fluid_Chemfuel")
    _stage(t, "jawa/spawn_batch", ops="WoodLog:%d,%d" % wood)
    with _setting(t, "canalFireEnabled", True):
        with t.component("chemfuel_moat_goes_up", toggle="chemfuelInfernoEnabled"):
            lit = _light(t, *moat[0])
            if t._guard() and not lit.startswith("LIT"):
                raise ExpectationFailed("UNMEASURED: the chemfuel moat was never lit: %s" % lit)
            t.wait_ticks(90)
            big = _things_at(t, INFERNO_FLAME, moat)
            if t._guard():
                _expect(len(big) == len(moat), "inferno flame on %d/%d moat cells 90 ticks after the light" % (len(big), len(moat)))
            t.wait_ticks(300)
            near = t.bridge_call("jawa/list_things", defName="Fire", rect=_rect(wood[0] - 1, wood[1] - 1, 3, 3), limit=5) or {}
            gone = not _things_at(t, "WoodLog", [wood])      # a blind reply raises UNMEASURED, never "the log is gone"
            if t._guard():
                _expect(bool(near.get("things")) or gone, "the wood two cells off the bank never caught: %r" % near)
            _wait(t, 1500)
            _expect_state(t, moat, fill=0, what="burnt-out chemfuel moat")
        _extinguish_all(t)
        _fuel_run(t, slow, "RM_Fluid_Chemfuel")
        with t.component("chemfuel_inferno_off_smoulders", toggle="chemfuelInfernoEnabled"):
            with _setting(t, "chemfuelInfernoEnabled", False):
                lit = _light(t, *slow[0])
                if t._guard() and not lit.startswith("LIT"):
                    raise ExpectationFailed("UNMEASURED: the slow moat was never lit: %s" % lit)
                _wait(t, 1500)
                small = _things_at(t, FLAME, slow[:1])
                st = _state(t, slow[:1])
                if t._guard():
                    _expect(small == {slow[0]}, "inferno OFF: the lit cell carries no small flame")
                    _expect(st[0][1] and st[0][1] > 0, "inferno OFF: the lit cell burnt dry in 1500 ticks: F=%r" % (st[0][1],))
        _extinguish_all(t)


@suite.chain("fuel_moat_astrofuel")
def fuel_moat_astrofuel(t):
    """CHEMFUEL_MOAT_WIRE_MISSING_CHANNEL (owner by card, 2026-10-15: "an ultimate spatially continuous bomb"), plot F. A
    12-cell D2 astrofuel channel lit at its west end is EMPTY (every cell F=0) 60 ticks later, the fire report counts one
    more detonation and nothing left queued, and a muffalo standing beside it was thrown (it moved). With RimUtinni's
    Empire Pursuit loaded the blast queued an investigating raid (fired at once here, then removed). OFF side: with
    astrofuelDetonationEnabled off the same channel burns as an inferno and the detonation count does not move."""
    x0, z0 = _prep_plot(t, "F")
    t.expect("fire", {"def": "Fire"})          # the blasts start vanilla Fire on purpose
    run = _line(x0 + 3, z0 + 4, 12)
    _fuel_run(t, run, "RM_Fluid_Astrofuel")
    # 3 cells off the run, inside the 3.9-cell blast/shove radius but past most of the Bomb damage (it falls off with
    # distance): at 2 cells the muffalo was shredded dead by the chain of blasts (L2 2026-10-15), so the throw could not
    # be read. A "fixture" expectation: the test's own subject, so its death is not an expected_contract_broken surprise.
    muf = _spawn_pawn_at(t, "Muffalo", x0 + 9, z0 + 7, faction="none")
    t.expect("fixture", {"id": muf})
    # With Empire Pursuit loaded the blast queues its investigating raid at once (the chain's own act, read by
    # utinni_blast_summons_raid): declared before the light, or the queue sweep ends the chain as a surprise (L2 2026-10-15).
    t.expect("incident", {"defName": "RaidEnemy"})

    def detonations():
        kv = _sc(t, FIRE_PROOF, "ProofReport", " ")
        try:
            return int(kv.split("detonations", 1)[1].split()[0]), kv
        except (IndexError, ValueError):
            return None, kv

    with _setting(t, "canalFireEnabled", True), _setting(t, "explosionIgnitesLiquidEnabled", True):
        with t.component("astrofuel_channel_detonates", toggle="astrofuelDetonationEnabled"):
            before, rep0 = detonations()
            if t._guard() and before is None:
                raise ExpectationFailed("UNMEASURED: the fire report carries no detonation count: %r" % rep0)
            pos0 = _pawn_xz(t, muf)
            if t._guard() and pos0 == (None, None):
                raise ExpectationFailed("UNMEASURED: the muffalo's start cell could not be read, so a throw cannot be told apart")
            lit = _light(t, *run[0])
            if t._guard() and not lit.startswith("LIT"):
                raise ExpectationFailed("UNMEASURED: the astrofuel channel was never lit: %s" % lit)
            t.wait_ticks(60)
            _expect_state(t, run, fill=0, what="detonated astrofuel channel")
            after, rep1 = detonations()
            pos1 = _pawn_xz(t, muf)
            if t._guard():
                _expect(after == before + 1, "detonations %r -> %r (%s)" % (before, after, rep1))
                _expect("queued 0" in rep1, "detonation schedule not drained 60 ticks on: %s" % rep1)
                if pos1 == (None, None):
                    raise ExpectationFailed("UNMEASURED: the muffalo died in the blast, so the throw cannot be read (%s)" % rep1)
                _expect(pos1 != pos0, "the muffalo beside the blast was not thrown: %r -> %r" % (pos0, pos1))
        with t.component("utinni_blast_summons_raid", beyond_toggle=True):
            st = _sc(t, RUT_BLAST, "ProofState", " ")
            if t._guard() and not st.startswith("STATE"):
                raise ExpectationFailed("UNMEASURED: RimUtinni Empire Pursuit is not loaded (ProofState: %r)" % st[:160])
            kv = _kv(st)
            now = int(_engine(t).get("ticksGame") or 0)   # flowworks_engine_state carries the clock
            if t._guard():
                _expect(kv.get("bound") == "True", "Empire Pursuit is not bound to the FlowWorks events: %s" % st)
                try:
                    last = int(kv.get("last", "-1"))
                except ValueError:
                    last = -1
                # one raid per map per day: a blast from an earlier run on this map leaves `last` long before this light
                if kv.get("queued") != "True" and now and 0 <= last < now - 300:
                    raise ExpectationFailed("UNMEASURED: the investigating raid is cooling down from an earlier blast on this "
                                            "map (last=%d, now=%d); rerun on a fresh map: %s" % (last, now, st))
                _expect(kv.get("queued") == "True", "the detonation queued no investigating raid: %s" % st)
            t.expect("raid", {}, until_tick=now + 600 if now else None)
            # the raiders are killed below, inside the window: a "fixture" (the test's own act), so their deaths are not an
            # expected_contract_broken surprise as a "hostile" expectation's are (L2 2026-10-15)
            t.expect("fixture", lambda p: bool(p.get("hostile")), until_tick=now + 600 if now else None)
            fired = _sc(t, RUT_BLAST, "ProofFireNow", " ")
            if t._guard():
                _expect(fired.startswith("FIRED True"), "the investigating raid did not fire: %s" % fired)
            t.wait_ticks(60)
            if t._guard():     # the offline declaration probe has no session (row catalogue must stay complete)
                from modcheck import helpers as H
                H.kill_hostiles(t.session)
        _extinguish_all(t)
        _sc(t, RUT_BLAST, "ProofCancel", " ")
        slow = _line(x0 + 3, z0 + 11, 12)
        _fuel_run(t, slow, "RM_Fluid_Astrofuel")
        with t.component("astrofuel_detonation_off_burns", toggle="astrofuelDetonationEnabled"):
            with _setting(t, "astrofuelDetonationEnabled", False):
                before, _r = detonations()
                lit = _light(t, *slow[0])
                if t._guard() and not lit.startswith("LIT"):
                    raise ExpectationFailed("UNMEASURED: the OFF channel was never lit: %s" % lit)
                t.wait_ticks(90)
                after, rep2 = detonations()
                big = _things_at(t, INFERNO_FLAME, slow[:3])
                if t._guard():
                    _expect(after == before, "detonation OFF still detonated: %r -> %r" % (before, after))
                    _expect(len(big) >= 1, "detonation OFF: the channel is not burning as an inferno (%s)" % rep2)
        _extinguish_all(t)
        _sc(t, RUT_BLAST, "ProofCancel", " ")


PROPANE_FLUID, PROPANE_LIQUID, PROPANE_LAKE = "RM_Fluid_Propane", "RM_Liquid_Propane", "RM_PropaneShallow"
PROPANE_FILL = "RM_Fill_Propane_"      # RM_Fill_Propane_Trace / _Half / _Brim / _Superdeep (FlowWorks_PitFluidTerrain.xml)
SPILL_FILTH = "RM_Filth_LiquidSpill"   # RM_LiquidSpill's fallback filth: propane has no spillFilth of its own


def _fill_terrains(t, cells):
    """[(fill, terrain)] per cell: fill from the engine's report, terrain from rimworld/get_cell_info. L1 2026-10-21
    (HARNESS): jawa/flowworks_excavation_report carries NO terrain key (depth, fill, isExcavated, ...), so reading
    "terrain" there gave None on three RM_Fill_Propane_Trace cells and FAILed a fill that had worked."""
    out = []
    for x, z in cells:
        r = _rep(t, x, z)
        ci = t.bridge_call("rimworld/get_cell_info", x=x, z=z) or {}
        out.append((levels(r, None), (ci.get("cell") or {}).get("terrainDefName")))
    return out


@suite.chain("fuel_moat_propane")
def fuel_moat_propane(t):
    """PROPANE_CANAL_WIRE_STILL_NO_FLUID (ea9a592d4), plot F. Propane got a canal FluidDef (RM_Fluid_Propane, Inferno):
    A2 a powered pump in pour mode empties a propane-holding tank into a dry D2 3-cell channel, and every wet cell takes
    RM_Fill_Propane_* terrain with no RM_Filth_LiquidSpill near the pump (before the FluidDef, it spilled);
    A3 a cut dug off a painted RM_PropaneShallow pond (natural lake terrain, classified by RM_FluidIdentity) forms a
    propane body and fills with RM_Fill_Propane_*, not water;
    A4 a D2 propane run never lights itself (2500 ticks, canal fire ON) nor under an EMP blast beside it, and an
    ordinary vanilla Fire (ProofTorch = GenSpawn ThingDefOf.Fire, the shipping Fire.SpawnSetup hook) on the soil beside
    its east end lights it as an inferno. live8 (2026-10-21) proved the lit half only with the ProofIgnite igniter."""
    x0, z0 = _prep_plot(t, "F")
    t.expect("fire", {"def": "Fire"})          # the torch, and the inferno's halo, are vanilla Fire on purpose
    ch = _line(x0 + 3, z0 + 1, 3)
    pump, tank, batt = (x0 + 4, z0 + 2), (x0 + 4, z0 + 3), (x0 + 8, z0 + 3)
    pond = (x0 + 12, z0 + 1, 4, 4)
    cut = _channel_from(x0 + 16, z0 + 2, 5)
    run = _line(x0 + 3, z0 + 9, 8)
    torch = (x0 + 11, z0 + 9)                  # soil, directly east of run[-1]
    emp = (x0 + 6, z0 + 11)                    # soil, two cells off the run's south bank
    _dig_run(t, ch, 2)
    _stage(t, "jawa/build_batch", ops="RM_LiquidPump:%d,%d;RM_LiquidTank:%d,%d" % (pump + tank), faction="player")
    with t.component("propane_tank_pours_into_channel", beyond_toggle=True):
        # Dump, not Store: the pump's POUR drains only a tank marked Dump (Building_LiquidPump summary). L1 2026-10-21
        # (HARNESS): a Store tank gave "running=True moved=0 tank=RM_Liquid_Propane:30000" for 1000 ticks.
        _refuse_sink_cells(t, ch, "the dry propane channel")
        staged = _tank_set(t, tank, "Dump", PROPANE_LIQUID, 3 * UNITS_PER_LEVEL)
        _stage(t, "jawa/build_batch", ops="Battery:%d,%d" % batt, faction="player")
        bat = ((t.bridge_call("jawa/list_things", defName="Battery", rect=_rect(batt[0], batt[1], 1, 2), limit=2) or {})
               .get("things") or [{}])[0].get("id")
        t.bridge_call("jawa/battery_set", thing=bat, mode="setPct", value=1.0)
        k0 = _kv(_sc(t, NS_PROOF, "ProofPump", "%d,%d;pour" % pump))
        t.wait_ticks(1000)
        k1 = _kv(_sc(t, NS_PROOF, "ProofPump", "%d,%d" % pump))
        ft = _fill_terrains(t, ch)
        spill = t.bridge_call("jawa/list_things", defName=SPILL_FILTH, rect=_rect(x0, z0, 12, 7), limit=20) or {}
        _frame(t, x0 + 2, z0, 8, 6, "F_propane_pumped")
        if t._guard():
            wet = [(f, tr) for f, tr in ft if (f or 0) >= 1]
            if not wet and k1.get("running") != "True":
                raise ExpectationFailed("UNMEASURED: the pump never ran (%s -> %s; tank %s)" % (k0, k1, staged))
            _expect(len(wet) >= 1, "pour mode put no propane in the dry channel: %s pump %s" % (ft, k1))
            _expect(all(str(tr).startswith(PROPANE_FILL) for _, tr in wet), "pumped propane is not RM_Fill_Propane_*: %s" % ft)
            _expect(spill.get("success") is True and not spill.get("things"),
                    "propane spilled beside the pump: %r" % (spill.get("things") or spill))
    with t.component("propane_lake_cut_holds_propane", beyond_toggle=True):
        _stage(t, "jawa/set_terrain_batch", ops="%s:%s" % (PROPANE_LAKE, _rect(*pond)))
        _expect_body_fluid(t, pond[0] + 2, pond[1] + 2, PROPANE_FLUID)
        _dig_run(t, cut, 1)
        _wait(t, 6 * PULSE)
        ft = _fill_terrains(t, cut)
        _frame(t, pond[0], pond[1], 10, 4, "F_propane_lake_cut")
        if t._guard():
            # wet = any fill terrain, not F>=1: L1 2026-10-21 the D1 cut read F=0 on all 5 cells yet every one was
            # RM_Fill_Propane_Trace (a sub-level film; a dry cut is RM_Channel_Empty), so F>=1 called real liquid "nothing"
            wet = [(f, tr) for f, tr in ft if (f or 0) >= 1 or str(tr).startswith("RM_Fill_")]
            _expect(len(wet) >= 1, "the cut off the propane pond took nothing in 6 pulses: %s" % ft)
            _expect(all(str(tr).startswith(PROPANE_FILL) for _, tr in wet), "the lake cut holds another fluid: %s" % ft)
    _fuel_run(t, run, PROPANE_FLUID)
    with _setting(t, "canalFireEnabled", True), _setting(t, "explosionIgnitesLiquidEnabled", True):
        with t.component("propane_never_self_ignites", beyond_toggle=True):
            t.wait_ticks(2500)
            a = _things_at(t, INFERNO_FLAME, run) | _things_at(t, FLAME, run)
            _boom(t, emp, "EMP")
            t.wait_ticks(250)
            b = _things_at(t, INFERNO_FLAME, run) | _things_at(t, FLAME, run)
            st = _state(t, run)
            if t._guard():
                _expect(not a, "propane lit itself with no fire or blast: %s" % sorted(a))
                _expect(not b, "an EMP blast beside the run lit propane: %s" % sorted(b))
                _expect(all((f or 0) == 2 for _, f in st), "the unlit run lost propane: %s" % st)
        with t.component("propane_vanilla_fire_lights_inferno", beyond_toggle=True):
            tr = _sc(t, FIRE_PROOF, "ProofTorch", "%d,%d" % torch)
            if t._guard() and "fire=True" not in tr:
                raise ExpectationFailed("UNMEASURED: no vanilla Fire spawned beside the run: %r" % tr)
            t.wait_ticks(150)
            big = _things_at(t, INFERNO_FLAME, run)
            _frame(t, x0 + 2, z0 + 7, 11, 5, "F_propane_fire")
            if t._guard():
                _expect(run[-1] in big, "a vanilla Fire beside the run's east end did not light it as an inferno: %s" % sorted(big))
                _expect(len(big) == len(run), "inferno on %d/%d cells 150 ticks after the fire" % (len(big), len(run)))
        _extinguish_all(t)


@suite.chain("pit_prison_room")
def pit_prison_room(t):
    """SUPERDEEP_PRISON_ROOM_1 (73408b80e). A 3x3 D=4 pit ringed by open ground is its OWN room (split from the lip),
    the hole itself is a prison cell (beds are optional), and a held hostile can be captured DOWN by a colonist who never
    stands in the pit, and a warden job on a pit cell is served from a lip cell (the PathFollower patch's own gate).
    Each setting's OFF side is read through the same predicate. Not proven here: a full recruit/convert session
    from the lip, food dropped down (live walk owed), the width rule (C# selftest)."""
    x0, z0 = _prep_plot(t, "G")
    _clear_prison_strays(t, x0, z0)
    try:
        _pit_prison_room_body(t, x0, z0)
    finally:
        # PITPRISON_CHAIN_FIX_LEFTOVERS_PICK_FIGHTS: the fixtures are vanished on EVERY exit, not only a clean end
        # (a surprise abort in capture_down_off, 2026-11-05, left colonist + unarmed hostile brawling on plot G and the
        # next two runs stopped UNMEASURED on the colonist's hurt/downed).
        _vanish_own_fixtures(t)


def _clear_prison_strays(t, x0, z0):
    """PITPRISON_CHAIN_FIX_LEFTOVERS_PICK_FIGHTS: at chain start, vanish (no death, no corpse) every living HOSTILE pawn
    on the map and every living pawn on plot G (+ buffer) that this chain did not spawn: an earlier run's leftovers that
    _sweep_earlier_chains cannot see (another process's _SPAWNED). Player pawns are vanished only after _keep_colony
    has made sure the colony outlives them. Declared in the chain record. Upkeep: an unreadable listing is recorded and
    nothing is removed."""
    if not t._guard():
        return []
    b = PLOT_BUFFER
    rx, rz, rw, rh = x0 - b, z0 - b, PW + 2 * b, PH + 2 * b
    mine = set(p for o, p in _SPAWNED if o == _chain_token(t))
    lp = t.bridge_call("jawa/list_pawns", limit=500)
    rec = getattr(t, "_record", None)
    if not isinstance(lp, dict) or not isinstance(lp.get("pawns"), list):
        if callable(rec):
            rec("pit_prison_room strays: pawn listing unreadable: %s" % str(lp)[:160], lp)
        return []
    doomed, players = [], []
    for p in lp["pawns"]:
        if not isinstance(p, dict):
            continue
        pid = p.get("id")
        if not pid or pid in mine or p.get("dead") or p.get("spawned") is False:
            continue
        px, pz = p.get("x"), p.get("z")
        on_plot = (isinstance(px, (int, float)) and isinstance(pz, (int, float))
                   and rx <= px < rx + rw and rz <= pz < rz + rh)
        if p.get("hostile") is True or on_plot:
            doomed.append(pid)
            if p.get("isPlayer"):
                players.append(pid)
    if players:
        _keep_colony(t, players)
    for pid in doomed:
        t.bridge_call("jawa/pawn_force_incapacitate", pawn=pid, action="vanish")
    if doomed and callable(rec):
        rec("pit_prison_room strays cleared at chain start (hostile anywhere or on plot G): %s" % doomed, doomed)
    return doomed


def _vanish_own_fixtures(t):
    """Vanish every pawn THIS chain spawned (its _SPAWNED rows), whatever the guard says; the colony is kept first.
    Never raises: it runs in a finally and must not mask the exception that ended the chain."""
    tok = _chain_token(t)
    own = [p for o, p in _SPAWNED if o == tok and p]
    if not own:
        return []
    try:
        _keep_colony(t, own)
    except Exception:                                        # noqa: BLE001 - upkeep inside a finally
        pass
    gone = []
    for pid in own:
        try:
            v = t.bridge_call("jawa/pawn_force_incapacitate", pawn=pid, action="vanish")
            if not (isinstance(v, dict) and v.get("success") is False):
                gone.append(pid)                             # a refused vanish stays in _SPAWNED: the next sweep retries
        except Exception:                                    # noqa: BLE001 - one failed vanish never stops the rest
            pass
    _SPAWNED[:] = [(o, p) for o, p in _SPAWNED if not (o == tok and p in gone)]
    return gone


def _pit_prison_room_body(t, x0, z0):
    pit = _pit_cells(x0, z0)
    _dig_run(t, pit, ROOM_DEPTH)
    centre, west_edge, east_edge = pit[4], pit[1], pit[7]
    lip = (west_edge[0] - 1, west_edge[1])            # open ground touching the west edge cell
    far = (x0 + 1, centre[1])

    def room():
        return _kv(_sc(t, NS_PROOF, "ProofRoom", "%d,%d;%d,%d" % (centre + far)))

    with t.component("pit_is_its_own_room", toggle="superdeepRoomsEnabled"):
        k = room()
        if t._guard():
            _expect(k.get("split") == "True" and k.get("pitRoom") == "True" and k.get("edge") == "False",
                    "the pit is not its own enclosed room: %s" % k)
    with t.component("rooms_off_pit_joins_lip", toggle="superdeepRoomsEnabled"):
        with _setting(t, "superdeepRoomsEnabled", False):
            t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_PitRooms", method="RebuildAllMaps", args="")
            k = room()
            _expect(k.get("split") == "False" if t._guard() else None, "rooms OFF but the pit is still split: %s" % k)
        t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_PitRooms", method="RebuildAllMaps", args="")
    with t.component("prisoner_bed_makes_prison_cell"):
        _stage(t, "jawa/build_batch", ops="Bed:%d,%d,0" % pit[3], stuff="WoodLog", faction="player")
        beds = (t.bridge_call("jawa/list_things", defName="Bed", rect=_rect(pit[0][0], pit[0][1], 3, 3), limit=5) or {})
        bid = ((beds.get("things") or [{}])[0]).get("id")
        t.bridge_call("jawa/set_bed_owner_type", thing=bid, ownerType="Prisoner")
        # the raw ForOwnerType write does not re-derive the room's role the way the gizmo does (the tool says so):
        # rebuild rooms once so Room.IsPrisonCell is recomputed (live 19:47: prison=False with the bed in place)
        t.bridge_call("jawa/static_call", type="RimMandrake.FlowWorks.RM_PitRooms", method="RebuildAllMaps", args="")
        k = room()
        if t._guard():
            _expect(bid is not None and k.get("prison") == "True", "pit with a prisoner bed is not a prison cell: %s" % k)
    hid = _spawn_pawn_at(t, "Pirate", west_edge[0], west_edge[1], faction="hostile")
    t.bridge_call("jawa/pawn_gear", pawn=hid, action="clear")       # unarmed: nothing shoots the warden
    col = _spawn_pawn_at(t, "Colonist", far[0], far[1])
    with t.component("capture_down_from_the_lip", toggle="captureDownEnabled"):
        t.wait_ticks(60)
        v0 = _sc(t, NS_PROOF, "ProofCaptureDown", str(hid))
        # drafted: undrafted, the colonist fled the (unarmed) hostile and dropped the job (live 19:58: FleeAndCower)
        t.bridge_call("jawa/set_draft", pawnId=col, drafted=True)
        t.bridge_call("jawa/ordered_job", pawnId=col, jobDef="RM_CaptureDown", targetAId=hid,
                      targetBX=lip[0], targetBZ=lip[1])
        # PIT_CAPTURE_FIX_HOSTILE_NOT_PRISONER (HARNESS, 2026-10-26): capturing DOWN is a beating by design, so the two
        # fixtures bruise each other (Bruise/Leg from Human stopped safe_advance twice). Declared for THIS wait only, for
        # these two ids and Bruise only: any other hurt, a death or a downed colonist still stops the clock.
        with _fight_expected(t, [hid, col]):
            t.wait_ticks(900)
        v1 = _kv(_sc(t, NS_PROOF, "ProofCaptureDown", str(hid)))
        wx, wz = _pawn_xz(t, col)
        if t._guard():
            _expect(v0.startswith("VERDICT Allowed"), "capture-down not allowed on a held hostile in a prison pit: %s" % v0)
            _expect(v1.get("prisoner") == "True", "hostile not a prisoner after the capture-down job: %s" % v1)
            _expect((wx, wz) not in set(pit), "the warden ended IN the pit at %s" % ((wx, wz),))
    with t.component("capture_down_off", toggle="captureDownEnabled"):
        h2 = _spawn_pawn_at(t, "Pirate", east_edge[0], east_edge[1], faction="hostile")
        t.bridge_call("jawa/pawn_gear", pawn=h2, action="clear")
        t.wait_ticks(60)
        with _setting(t, "captureDownEnabled", False):
            v = _sc(t, NS_PROOF, "ProofCaptureDown", str(h2))
            _expect(v.startswith("VERDICT SettingOff") if t._guard() else None, "capture-down offered with the setting OFF: %s" % v)
    with t.component("warden_served_from_lip", toggle="wardenFromLipEnabled"):
        k = _kv(_sc(t, NS_PROOF, "ProofLip", "%s;%d,%d;PrisonerConvert" % ((col,) + centre)))
        if t._guard():
            _expect(k.get("serve") == "True" and k.get("kind") == "Interact" and k.get("lipInPit") == "False"
                    and float(k.get("dist", 99)) <= 6.0, "convert on a pit prisoner not served from a lip cell: %s" % k)
    with t.component("warden_lip_off", toggle="wardenFromLipEnabled"):
        with _setting(t, "wardenFromLipEnabled", False):
            k = _kv(_sc(t, NS_PROOF, "ProofLip", "%s;%d,%d;PrisonerConvert" % ((col,) + centre)))
            _expect(k.get("serve") == "False" if t._guard() else None, "lip service with the setting OFF: %s" % k)
    # Leave nothing behind: the drafted warden stayed on the lip beside the captured prisoner and, MEASURED 2026-10-06,
    # took fist bruises/cracks through the next THREE chains (liquid_pump, dig_finds, machinery_hoses (now machinery_pipes) read UNMEASURED on
    # colonist_injured_unexpectedly at (82,160)). pit_prison_room's finally vanishes them (_vanish_own_fixtures).


PUMP_DX = 12   # liquid_pump's channel starts at x0+PUMP_DX on plot D
PUMP_LEVEL_TOL = 0.02   # levels: 200 dL of slack on the exact channel sum (a pump move is 10,000 dL)


@suite.chain("liquid_pump")
def liquid_pump(t):
    """FLOWWORKS_BUILD_PROGRAM_1 Phase 8 slice 1 (f3ab74a1b): a powered pump between a 3-cell D=2 water channel
    (F=2 each) and a 2x2 tank draws one level per 250-tick cycle into the tank as 10,000 units (1 kL, was 5 drums), and in pour mode returns
    them. Unpowered it does nothing; with liquidPumpEnabled off it does nothing even powered."""
    x0, z0 = _prep_plot(t, "D")
    # x0+12.. (2026-10-24, FLOWWORKS_MODCHECK_FIX_SIX_STANDING_FAILS): at x0+4..6 the channel sat INSIDE
    # toggle_recession's 5x5 pond (x0+3..7, rows 4-8), a body that stays classified for the life of the map: its
    # StagePond repainted the plot's prep Soil and the pond fed the channel, so the unpowered pump read level != 6.
    # PUMP_DX keeps the whole fixture east of every plot-D pond and its 8-adjacent ring (x0+8).
    ch = _line(x0 + PUMP_DX, z0 + 6, 3)
    pump, tank, batt = (x0 + PUMP_DX + 1, z0 + 7), (x0 + PUMP_DX + 1, z0 + 8), (x0 + PUMP_DX + 5, z0 + 8)
    _dig_run(t, ch, 2)
    for x, z in ch:
        _fill(t, x, z, 2)
    _stage(t, "jawa/build_batch", ops="RM_LiquidPump:%d,%d;RM_LiquidTank:%d,%d" % (pump + tank), faction="player")

    def rd(mode=""):
        return _kv(_sc(t, NS_PROOF, "ProofPump", "%d,%d" % pump + ((";" + mode) if mode else "")))

    def level():
        # EXACT water in levels (_water: ProofPitWater decilitres), never excavation_report's integer `fill`: the channel
        # levels its water out, so after two draws its 40,000 dL sit 13,333 dL a cell and the floored fills read 1+1+1 = 3
        # (PUMP_TANK_FIX_DRAWS_TOO_LITTLE, run7: "channel levels 3, expected 6 - moved 2" with the tank holding 20,000)
        return sum(_water(t, ch))

    with t.component("pump_unpowered_idle"):
        t.wait_ticks(600)
        k = rd()
        if t._guard():
            lv = level()
            _expect(k.get("running") == "False" and k.get("moved") == "0" and abs(lv - 6) < PUMP_LEVEL_TOL,
                    "an unpowered pump moved liquid: %s level %.2f" % (k, lv))
    _stage(t, "jawa/build_batch", ops="Battery:%d,%d" % batt, faction="player")
    bat = ((t.bridge_call("jawa/list_things", defName="Battery", rect=_rect(batt[0], batt[1], 1, 2), limit=2) or {})
           .get("things") or [{}])[0].get("id")
    t.bridge_call("jawa/battery_set", thing=bat, mode="setPct", value=1.0)
    with t.component("pump_draws_into_tank", toggle="liquidPumpEnabled"):
        t.wait_ticks(800)
        k, lv = rd(), level()
        if t._guard():
            moved = int(k.get("moved", 0))
            tk = k.get("tank", "none")
            _expect(k.get("running") == "True" and moved >= 2, "powered pump not drawing: %s" % k)
            _expect(abs(lv - (6 - moved)) < PUMP_LEVEL_TOL, "channel levels %.2f, expected 6 - moved %d" % (lv, moved))
            _expect(":" in tk and not tk.startswith("empty") and int(tk.split(":")[1]) == UNITS_PER_LEVEL * moved,
                    "tank %s after %d draws (10000 units/level)" % (tk, moved))
    with t.component("pump_off_idles", toggle="liquidPumpEnabled"):
        with _setting(t, "liquidPumpEnabled", False):
            m0 = rd().get("moved")
            t.wait_ticks(600)
            k = rd()
            _expect(k.get("moved") == m0 and k.get("running") == "False" if t._guard() else None,
                    "pump moved liquid with liquidPumpEnabled OFF: %s -> %s" % (m0, k))
    with t.component("pump_pours_back"):
        # The new tank is Store, and POUR drains only a Dump tank (PUMP_POUR_PROOF_FIX_TANK_NOT_DUMP): mark it first.
        _tank_set(t, tank, "Dump")
        lv0 = level()
        rd("pour")
        t.wait_ticks(600)
        lv1 = level()
        _expect(lv1 > lv0 + PUMP_LEVEL_TOL if t._guard() else None, "pour mode did not raise the channel: %.2f -> %.2f" % (lv0, lv1))


@suite.chain("bottle_revert")
def bottle_revert(t):
    """LIQUID_BOTTLE_LOOP_1 revert timer (73408b80e): three bottles of boiling water left for revertTicks (2500,
    PROVISIONAL) become fresh water; with bottleRevertEnabled off the clock does not run at all."""
    x0, z0 = _prep_plot(t, "F")
    cells = [(x0 + 4 + 2 * i, z0 + 6) for i in range(3)]
    area = _rect(x0 + 3, z0 + 5, 8, 3)
    _stage(t, "jawa/spawn_batch", ops=";".join("RM_Bottle_BoilingWater:%d,%d" % c for c in cells), stuff="Leather_Plain")

    def count(d):
        return len(((t.bridge_call("jawa/list_things", defName=d, rect=area, limit=20) or {}).get("things")) or [])

    # every colonist drafted for the waits: undrafted, one hauled a bottle out of the area (live 19:58: 2 of 3)
    cols = [p.get("id") for p in ((t.bridge_call("jawa/list_pawns", limit=200) or {}).get("pawns") or [])
            if p.get("isPlayer") and p.get("kindDef") == "Colonist"]
    for pid in cols:
        t.bridge_call("jawa/set_draft", pawnId=pid, drafted=True)

    with t.component("revert_off_holds", toggle="bottleRevertEnabled"):
        with _setting(t, "bottleRevertEnabled", False):
            t.wait_ticks(2750)
            if t._guard():
                _expect(count("RM_Bottle_BoilingWater") == 3, "boiling bottles changed with the revert OFF")
    with t.component("boiling_bottle_reverts_to_fresh", toggle="bottleRevertEnabled"):
        t.wait_ticks(2750)
        if t._guard():
            b, f = count("RM_Bottle_BoilingWater"), count("RM_Bottle_FreshWater")
            _expect(b == 0 and f == 3, "after 2750 ticks: %d boiling, %d fresh (want 0 / 3)" % (b, f))
    for pid in cols:
        t.bridge_call("jawa/set_draft", pawnId=pid, drafted=False)
    # a fresh bottle left lying is emptied into the nearest tank by a colonist (1 unit): it once read as a hose leak
    t.bridge_call("jawa/destroy_batch", rects=_rect(x0 + 3, z0 + 5, 8, 3), categories="All")


@suite.chain("wall_faces")
def wall_faces(t):
    """EXCAVATION_WALL_ART_1 carrier (a26e3d875): cutting D1..D4 cells adds wall-face geometry to their map section,
    and excavationWallFacesEnabled off hides the layer. The LOOK (four distinct bands) is the human sheet's."""
    x0, z0 = _prep_plot(t, "H")
    cells = [(x0 + 4 + 2 * i, z0 + 6) for i in range(4)]
    v0 = _kv(_sc(t, NS_PROOF, "ProofWallFaces", "%d,%d" % cells[0]))
    for i, (x, z) in enumerate(cells):
        _dig(t, x, z, i + 1)
    with t.component("cuts_draw_wall_faces", toggle="excavationWallFacesEnabled"):
        v1 = _kv(_sc(t, NS_PROOF, "ProofWallFaces", "%d,%d" % cells[0]))
        if t._guard():
            _expect(v1.get("visible") == "True" and int(v1.get("verts", 0)) > int(v0.get("verts", 0)),
                    "no wall-face geometry added by four cuts: before %s after %s" % (v0, v1))
    with t.component("wall_faces_off_hidden", toggle="excavationWallFacesEnabled"):
        with _setting(t, "excavationWallFacesEnabled", False):
            v2 = _kv(_sc(t, NS_PROOF, "ProofWallFaces", "%d,%d" % cells[0]))
            _expect(v2.get("visible") == "False" if t._guard() else None, "wall faces still visible OFF: %s" % v2)


# The wait for one hand cut, and the labour the dig_finds rows run under (selftest_dig_finds_budget proves the price fits).
DIG_WAIT_TICKS = 16000       # polled every 500: a cut that lands returns at once; rock ground (x4 work) still fits
DIG_FINDS_LABOUR = 0.25      # RM_DigDepthMath.MinLabourMultiplier: the cheapest cut the mod allows
SHIPPED_LABOUR = 4.0         # RM_DigDepthMath.DefaultLabourMultiplier


def _dig_by_hand(t, pid, c):
    """One real canal cut by a colonist's RM_DigCanalJob (the only caller of RM_DigDiscoveryState.OnCut). Done means
    the cell's DEPTH rose (live 19:38: a designation query reading 'gone' proved nothing -- no cut had happened)."""
    _stage_shovel(t, pid)
    d0 = _rep(t, *c).get("depth") or 0
    _stage(t, "jawa/designate_batch", action="add", designation="RM_DigCanal", rect=_rect(c[0], c[1], 1, 1))
    t.bridge_call("jawa/ordered_job", pawnId=pid, jobDef="RM_DigCanalJob", targetAX=c[0], targetAZ=c[1])
    for _ in range(DIG_WAIT_TICKS // 500):
        t.wait_ticks(500)
        if (_rep(t, *c).get("depth") or 0) > d0:
            return True
    return False


def _finds(t):
    k = _kv(_sc(t, DIG_PROOF, "ProofReport", " ").replace(" | ", " ").replace("finds ", "finds=").replace("last ", "last="))
    return k


def _expect_cut_found(done, n0, n1, rep):
    """A forced cut must make a find, and a finished cut with none is a FAIL. (It read UNMEASURED until 2026-10-15:
    RM_DigDiscoveryState's rolledDepth is saved per cell and only grows, so a re-run on the same map cut an
    already-rolled depth; ProofResetRect now forgets the plot's rolled depths, DIG_RESET_REPAIR_ROLLED_DEPTH_REMEMBERS.)"""
    _expect(done, "the dig job never finished")
    if n0 is None or n1 is None:
        raise ExpectationFailed("UNMEASURED: ProofReport gave no finds count: %s -> %s (%s)" % (n0, n1, rep))
    _expect(int(n1) == int(n0) + 1, "a forced cut made no find (%s -> %s): %s" % (n0, n1, rep))


@suite.chain("dig_finds")
def dig_finds(t):
    """FLOWWORKS_QUARRY_DIGGING_1, FlowWorks half (c858125a8). One cell cut three times by a colonist, each cut armed
    with ProofReport("force") so the roll is certain: OFF finds nothing; ON a find lands that is never a made thing
    (components/plasteel); the letter follows digFindLetterEnabled. digFindsLocalOnly: ON side only (the find is a
    local mineable or a chunk); OFF draws from every ore, which no single draw can tell apart.
    Red (scene_plants dig_finds_nothing): the find system is held off through the cut that row cut_turns_up_local_find
    forces, so the cut lands and digging finds nothing; that row FAILs ("a forced cut made no find")."""
    import scene_plants as SP  # noqa: E402
    x0, z0 = _prep_plot(t, "A")
    c = (x0 + 10, z0 + 7)
    pid = _spawn_pawn_at(t, "Colonist", c[0] - 2, c[1])
    t.bridge_call("jawa/set_pawn_skill", pawn=pid, skill="Mining", level=10)
    t.bridge_call("jawa/set_work_priority", pawnId=pid, workType="Mining", priority=1)
    t.bridge_call("jawa/set_draft", pawnId=pid, drafted=False)

    def letters():
        """Dig-find letters only ("Found while digging: X"): live 19:47 an unrelated 'Area revealed' letter arrived
        mid-row and read as a find letter with the setting OFF."""
        ls = (t.bridge_call("jawa/letter_list") or {}).get("letters") or []
        return sum(1 for x in ls if "Found while digging" in str((x.get("label") or {}).get("RawText", x.get("label"))))

    # QUARRY_DIG_FIX_VALIDATED_BUT_NEVER_FINISHES: these rows are about FINDS, not labour. At the shipped x4 labour
    # (DIG_FILL_TUNE_HOURS_OF_SHOVEL_WORK, card 2026-10-25) the three cuts cost 12,800 / 25,600 / 38,400 work, ~6,300 /
    # 12,500 / 18,800 ticks for a Mining-10 colonist, against _dig_by_hand's 8,000-tick wait: 'the dig job never finished'
    # on every run since. Same trap droid_dig_live.py fixed (J20261029T221052Z-6cdd1a).
    with _setting_in(t, S_FW, "digLabourMultiplier", DIG_FINDS_LABOUR, default=SHIPPED_LABOUR):
        with t.component("finds_off_none", toggle="digFindsEnabled"):
            with _setting(t, "digFindsEnabled", False):
                n0 = _finds(t).get("finds")
                _sc(t, DIG_PROOF, "ProofReport", "force")
                done = _dig_by_hand(t, pid, c)
                n1 = _finds(t).get("finds")
                if t._guard():
                    _expect(done, "the dig job never finished")
                    _expect(n0 is not None and n0 == n1, "a find with digFindsEnabled OFF (None = no finds count): %s -> %s" % (n0, n1))
        with t.component("cut_turns_up_local_find", toggle="digFindsLocalOnly"):
            with _setting(t, "digFindLetterEnabled", False):
                l0, n0 = letters(), _finds(t).get("finds")
                _sc(t, DIG_PROOF, "ProofReport", "force")
                if SP.on("dig_finds_nothing"):
                    print("dig_finds: PLANTED dig_finds_nothing: digFindsEnabled held off through the forced cut")
                    with _setting(t, "digFindsEnabled", False):
                        done = _dig_by_hand(t, pid, c)
                else:
                    done = _dig_by_hand(t, pid, c)
                rep = _sc(t, DIG_PROOF, "ProofReport", " ")
                n1, l1 = _finds(t).get("finds"), letters()
                if t._guard():
                    _expect_cut_found(done, n0, n1, rep)
                    _expect(not any(m in rep for m in ("ComponentIndustrial", "ComponentSpacer", "Plasteel")),
                            "a made thing came out of the ground: %s" % rep)
                    _expect(l1 == l0, "a letter with digFindLetterEnabled OFF (%d -> %d)" % (l0, l1))
        with t.component("first_find_sends_letter", toggle="digFindLetterEnabled"):
            l0, n0 = letters(), _finds(t).get("finds")
            armed = _sc(t, DIG_PROOF, "ProofReport", "force")
            done = _dig_by_hand(t, pid, c)
            rep = _sc(t, DIG_PROOF, "ProofReport", " ")
            l1, n1 = letters(), _finds(t).get("finds")
            if t._guard():
                _expect_cut_found(done, n0, n1, rep)
                if "Chunk" in rep.split("last", 1)[-1]:
                    t.upstream_reason = "UNMEASURED: the find was a rock chunk (no letter by design): %s" % rep
                    t.upstream_failed = True
                    return
                if l1 == l0 + 1:
                    return
                # No letter. It is owed only for a FIRST find of a material (RM_DigDiscovery: the Scribed found-list),
                # and the found-list is recorded in the SAME condition that sends the letter, so its growth cannot judge
                # the letter (review 2026-10-11). The one first-ness read that does not depend on the letter: a MAP with
                # NOTHING found yet (first-found 0 when armed; the list is per map) makes every non-chunk find a first
                # find -> FAIL. With earlier finds on this map the material may be a repeat (no letter is right) -> UNMEASURED.
                part = armed.split("first-found", 1)
                try:
                    f0 = int(part[1].split("|", 1)[0]) if len(part) == 2 else None
                except ValueError:
                    f0 = None
                if f0 is None:
                    raise ExpectationFailed("UNMEASURED: no letter, and ProofReport gave no first-found count: %r" % armed)
                if f0 > 0:
                    raise ExpectationFailed("UNMEASURED: no letter, but this map already holds %d first finds, so the "
                                            "material may be a repeat: %s" % (f0, rep))
                _expect(False, "no letter for a first find on a map with nothing found yet (%d -> %d): %s" % (l0, l1, rep))


# =============================================================== LIQUID MACHINERY (3e473f37c)
# Rows owed by Transient/belt_fwmachinery_20261005.md. Wired here: the hose net (the one mechanism every other
# machine rides) and the build-anywhere placement law. Declared, not proven, with the reason in the row:
# found-works ruins (worldgen: two fresh maps), pipe adapters (VE PipeSystem is on no test list). NOT wired yet
# (owed, each needs its own powered tank pair + a day of ticks): the converter rates of each still / found work,
# the cargo tank's minify round trip, the ship distiller.

def _tank_text(t, x, z):
    r = t.bridge_call("jawa/inspect_string", defName="RM_LiquidTank", rect=_rect(x, z, 2, 2), limit=2) or {}
    return " ".join(str(th.get("inspect") or "") for th in (r.get("things") or []))


@suite.chain("machinery_pipes")
def machinery_pipes(t):
    """Phase 8 slice 2: a powered pump on a 3-cell water channel feeds a tank 5 universal-pipe cells away (not touching
    the pump); with universalPipesEnabled off the far tank gains nothing more. (Was machinery_hoses, with the pipe called
    RM_LiquidHose, until the hose port renamed it, 2026-10-11.)"""
    x0, z0 = _prep_plot(t, "B")
    ch = _line(x0 + 2, z0 + 6, 3)
    pump, batt = (x0 + 3, z0 + 7), (x0 + 1, z0 + 8)
    pipe = [(x0 + 4 + i, z0 + 7) for i in range(5)]
    tank = (x0 + 9, z0 + 7)
    _dig_run(t, ch, 2)
    for x, z in ch:
        _fill(t, x, z, 2)
    ops = ["RM_LiquidPump:%d,%d" % pump, "RM_LiquidTank:%d,%d" % tank, "Battery:%d,%d" % batt] + \
          ["RM_UniversalPipe:%d,%d" % c for c in pipe]
    _stage(t, "jawa/build_batch", ops=";".join(ops), faction="player")
    bat = ((t.bridge_call("jawa/list_things", defName="Battery", rect=_rect(batt[0], batt[1], 1, 2), limit=2) or {})
           .get("things") or [{}])[0].get("id")
    t.bridge_call("jawa/battery_set", thing=bat, mode="setPct", value=1.0)
    with t.component("pipe_feeds_far_tank", toggle="universalPipesEnabled"):
        before = _tank_text(t, *tank)
        t.wait_ticks(800)
        after = _tank_text(t, *tank)
        if t._guard():
            _expect(after != before and "water" in after.lower(), "far tank unchanged through the pipe: %r -> %r" % (before, after))
    with t.component("pipes_off_far_tank_idle", toggle="universalPipesEnabled"):
        with _setting(t, "universalPipesEnabled", False):
            a0 = _tank_text(t, *tank)
            t.wait_ticks(600)
            a1 = _tank_text(t, *tank)
            if t._guard():
                _expect(bool(a0), "no RM_LiquidTank answered inspect_string at %s" % (tank,))
                _expect(a0 == a1, "far tank kept gaining with pipes OFF: %r -> %r" % (a0, a1))


@suite.chain("machinery_found_works")
def machinery_found_works(t):
    """Campaign law: industrial works are FOUND. A kludged desal plant is refused on open ground by default and
    placeable there with industrialWorksBuildAnywhere on. Ruins/ruin stock are worldgen and pipe adapters need VE
    PipeSystem: owed components (UNMEASURED, no toggle claim)."""
    x0, z0 = _prep_plot(t, "C")
    rect = _rect(x0 + 8, z0 + 5, 1, 1)

    def can():
        r = t.bridge_call("jawa/build_check", **{"def": "RM_DesalPlant_Kludged", "rect": rect})
        return ((r or {}).get("cells") or [{}])[0]
    with t.component("works_only_over_ruin", toggle="industrialWorksBuildAnywhere"):
        c = can()
        _expect(c.get("canPlace") is False if t._guard() else None, "kludged desal placeable on open ground: %s" % c)
    with t.component("build_anywhere_on", toggle="industrialWorksBuildAnywhere"):
        with _setting(t, "industrialWorksBuildAnywhere", True):
            c = can()
            _expect(c.get("canPlace") is True if t._guard() else None, "build-anywhere ON but still refused: %s" % c)
    # owed, no toggle= (a declared toggle on an UNMEASURED-by-construction row read as floor coverage); the three
    # toggles are named in validation.EXTENSION_TOGGLES_OWED
    for name, why in (("ruins_mapgen", "liquidWorksRuinsEnabled: worldgen, needs two fresh shore maps"),
                      ("ruin_stock_mapgen", "liquidWorksRuinStockEnabled: worldgen, needs a fresh shore map"),
                      ("pipe_adapters", "pipeAdaptersEnabled: VE PipeSystem is on no test list")):
        with _owed(t, name, why):
            pass


HEAT_PROOF = "RimMandrake.FlowWorks.RM_LiquidHeatProof"


def _heat(t, c):
    """ProofHeat at one cell: kind (+1 hot / -1 cold / 0), room temp, outdoor flag, last interval's counters."""
    return _kv(_sc(t, HEAT_PROOF, "ProofHeat", "%d,%d" % c))


def _hut(t, x0, z0, terrain):
    """A 7x7 steel-walled, fully roofed hut whose 5x5 floor holds a 3x3 patch of `terrain`. Returns a floor cell."""
    ring = [(x0 + i, z0) for i in range(7)] + [(x0 + i, z0 + 6) for i in range(7)] + \
           [(x0, z0 + j) for j in range(1, 6)] + [(x0 + 6, z0 + j) for j in range(1, 6)]
    _stage(t, "jawa/set_terrain_batch", ops="%s:%s" % (terrain, _rect(x0 + 2, z0 + 2, 3, 3)))
    _stage(t, "jawa/spawn_batch", ops=";".join("Wall:%d,%d" % c for c in ring), stuff="Steel")
    _stage(t, "jawa/set_roof_batch", ops="RoofConstructed:%s" % _rect(x0, z0, 7, 7))
    return (x0 + 1, z0 + 1)


@suite.chain("liquid_heat")
def liquid_heat(t):
    """LIQUID_HEAT_PUSH_1 (FL-1 / X-8), DRAFT criteria, never run live yet. Three identical roofed huts, each over a
    3x3 pool: boiling water (RM_WaterBoilingShallow, LiquidDef hot), icy water (RM_WaterFrigidShallow, LiquidDef
    cold) and plain WaterShallow (the control). After ~5 intervals the boiling hut reads warmer than the control and
    the icy hut colder; with liquidHeatPushEnabled off the boiling hut's lead over the control does not grow. An OPEN
    boiling patch identifies as hot but reads outdoor (vanilla Room.PushHeat ignores outdoor rooms, MEASURED).
    Not staged: a pit FLOODED with a hot liquid -- no hot canal FluidDef ships yet (follow-up item), so
    PIT_TEMPERATURE_SOFTENING_1's coupling to a hot pit is proven only by the C# identity path, not live."""
    x0, z0 = _prep_plot(t, "C")
    boil = _hut(t, x0 + 1, z0 + 3, "RM_WaterBoilingShallow")
    icy = _hut(t, x0 + 9, z0 + 3, "RM_WaterFrigidShallow")
    ctrl = _hut(t, x0 + 17, z0 + 3, "WaterShallow")
    open_boil = (x0 + 12, z0 + 12)
    _stage(t, "jawa/set_terrain_batch", ops="RM_WaterBoilingShallow:%s" % _rect(open_boil[0], open_boil[1], 1, 1))
    _sc(t, HEAT_PROOF, "ProofRescan", " ")
    with t.component("liquid_heat_kinds", toggle="liquidHeatPushEnabled"):
        kb, ki, kc, ko = (_heat(t, (x0 + 4, z0 + 6)), _heat(t, (x0 + 12, z0 + 6)), _heat(t, (x0 + 20, z0 + 6)),
                          _heat(t, open_boil))
        if t._guard():
            _expect(kb.get("kind") == "1" and ki.get("kind") == "-1" and kc.get("kind") == "0",
                    "pool kinds boiling/icy/plain: %s / %s / %s" % (kb, ki, kc))
            _expect(ko.get("kind") == "1" and ko.get("outdoor") == "True", "open boiling patch: %s" % ko)
            _expect(kb.get("outdoor") == "False", "the boiling hut is not an enclosed room: %s" % kb)
    with t.component("liquid_heat_warms_and_chills", toggle="liquidHeatPushEnabled"):
        t.wait_ticks(1250)
        b, i, c = _heat(t, boil), _heat(t, icy), _heat(t, ctrl)
        if t._guard():
            if any(h.get("temp") is None for h in (b, i, c)):
                raise ExpectationFailed("UNMEASURED: ProofHeat gave no temperature: %s / %s / %s" % (b, i, c))
            tb, ti, tc = float(b["temp"]), float(i["temp"]), float(c["temp"])
            _expect(tb > tc + 3.0, "boiling hut %.1f C not warmer than the control %.1f C" % (tb, tc))
            _expect(ti < tc - 3.0, "icy hut %.1f C not colder than the control %.1f C" % (ti, tc))
            _expect(tb <= 50.5, "boiling hut %.1f C passed the 50 C target" % tb)
    with t.component("liquid_heat_off_is_inert", toggle="liquidHeatPushEnabled"):
        with _setting(t, "liquidHeatPushEnabled", False):
            b0, c0 = _heat(t, boil), _heat(t, ctrl)
            t.wait_ticks(1250)
            b1, c1 = _heat(t, boil), _heat(t, ctrl)
            if t._guard():
                if any(h.get("temp") is None for h in (b0, c0, b1, c1)):
                    raise ExpectationFailed("UNMEASURED: ProofHeat gave no temperature: %s %s %s %s" % (b0, c0, b1, c1))
                lead0 = float(b0.get("temp", "nan")) - float(c0.get("temp", "nan"))
                lead1 = float(b1.get("temp", "nan")) - float(c1.get("temp", "nan"))
                _expect(lead1 <= lead0 + 0.5, "boiling hut kept gaining with the setting OFF: lead %.1f -> %.1f"
                        % (lead0, lead1))
                _expect(b1.get("warmed") == "0", "rooms still warmed with the setting OFF: %s" % b1)
    t.bridge_call("jawa/destroy_batch", rects=_rect(x0, z0, PW, PH), categories="All")
    _stage(t, "jawa/set_roof_batch", ops=_rect(x0, z0, PW, PH), roofDef="None")

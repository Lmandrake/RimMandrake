"""Ignition scene sc_shimmer, bar shimmer: "A player sees heat shimmer over a sunny hot surface and over a hot fire, stove or
smelter indoors."

Staged (by daylight: the staged rows read Direct Sun, so a night start is INVALID, never a pass): three matched ground
patches -- hot and sunlit (RM_IgnitionFixture_HotGround), hot and shaded (HotGround under RM_IgnitionFixture_ShadeCanopy),
cool and sunlit (bare ground); a campfire inside a roofed granite wall ring; a roofed electric stove and electric smelter each powered by its own vanometric power cell
three cells off (the active ones); an unpowered stove and smelter more than six cells from any power transmitter (the
idle ones: vanilla's power connection reach is six cells; each cell is staged before its appliance); the foreign declared source RM_IgnitionFixture_HeatPulse (hot to
+2400, cold after); a tar smoke hazard (RM_IgnitionFixture_TarSmoke) and a colonist held in the cool sunlit area. Two
samples: hot (+1200) and late (+6000, 3600 ticks after the pulse went cold).
Rows (each a clause of the scene's expect or control):
  staged_*            the scene asserts its own reads: Direct Sun on the sunlit patches and none under the canopy, source
                      heat on the hot patches and the active sources and none on the cool patch and the idle appliances,
                      the active appliances powered and the idle ones not, the campfire fuelled, the smoke hazard present,
                      the pulse cold at the late sample, the colonist at his cell (within one cell)
  sunny_hot_ripples   shimmer over the hot sunlit patch
  shaded_hot_sharp    none over the hot shaded patch;  cool_sunny_sharp  none over the cool sunlit patch
  <source>_wavers     shimmer over the walled fire, the active stove, the active smelter and the declared foreign source
  idle_<app>_sharp    none over the idle stove and the idle smelter (no decorative loop on a cold source)
  narrow_<source>     none three cells past each shimmering source's edge (a scene choice: wider than any staged
                      footprint, so a broad blur reads there)
  pulse_fades         the foreign source's shimmer at the late sample is below one tenth of the hot sample's (a scene
                      choice: "fades" read as an order of magnitude)
  smoke_not_shimmer   none over the smoke hazard while the smoke stands (the smoke is not the shimmer)
  pawn_sharp          none over the colonist's cell (his silhouette stays readable)
The control "with the shimmer switch off the same heat and smoke remain, shimmer alone disappears" is the planted run:
`--plant shimmerEnabled_off` keeps every staged row (heat, sun, smoke) and fails the shimmer rows. Left to the fresh
judge's look (shots): that labels, smoke and the colonist stay readable and the wavering is narrow.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_shimmer.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_shimmer.py --plant shimmerEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "shimmer", "sc_shimmer", "shimmerEnabled"
STATION = dict(size=(34, 24), margin=4)
# vanilla defs this scene stages, each read in the game's own Data/*/Defs XML on 2026-12-02 (RimSage was not available):
# ElectricStove (3x1, CompHeatPusherPowered), VanometricPowerCell (1x2, CompPowerPlant, transmitsPower), Wall,
# BlocksGranite (stuff), Colonist (PawnKindDef), Wait (JobDef). Campfire and ElectricSmelter are on the selftest's list.
VANILLA_VERIFIED = {"ElectricStove", "VanometricPowerCell", "Wall", "BlocksGranite", "Colonist", "Wait"}
SUN_HOT, SHADE_HOT, SUN_COOL = (5, 5), (5, 14), (12, 5)
CAMPFIRE = (18, 5)
RING = [(x, z) for x in range(16, 21) for z in range(3, 8) if x in (16, 20) or z in (3, 7)]
# the idle appliances stand more than six cells (vanilla's power connection reach) from both power cells: at (26, 17) the
# idle stove reached the smelter's cell at (29, 10..11) and drew its power (live pass 1, 2026-12-03: staged_power read
# [false, true, true, false]; repair 2026-12-03)
STOVE, SMELTER, IDLE_STOVE, IDLE_SMELTER = (26, 4), (26, 10), (26, 18), (26, 21)
PULSE, TAR, WATCHER = (12, 14), (12, 20), (8, 20)
SOURCES = {"sunny": SUN_HOT, "fire": CAMPFIRE, "stove": STOVE, "smelter": SMELTER, "foreign": PULSE}
BEYOND = {"sunny": (9, 5), "fire": (18, 10), "stove": (22, 4), "smelter": (22, 10), "foreign": (12, 11)}
CELLS = dict(SOURCES, shaded=SHADE_HOT, cool=SUN_COOL, idle_stove=IDLE_STOVE, idle_smelter=IDLE_SMELTER, tar=TAR,
             pawn=WATCHER)
APPLIANCES = ("stove", "smelter", "idle_stove", "idle_smelter")
INDOOR = ("fire",) + APPLIANCES


def contract():
    return K.standard_contract("heat shimmer shows over hot sunny ground and hot sources, never over cold ones",
                               ["stove", "smelter", "idle_stove", "idle_smelter", "ring[0]"])


def stage_trial(s, rd):
    K.stage(s, rd, station=STATION, things={
        "hot_ground": dict(thing="RM_IgnitionFixture_HotGround", at=SUN_HOT),
        "canopy": dict(thing="RM_IgnitionFixture_ShadeCanopy", at=SHADE_HOT),
        "shaded_ground": dict(thing="RM_IgnitionFixture_HotGround", at=SHADE_HOT),
        "ring": dict(thing="Wall", stuff="BlocksGranite", at=RING),
        **{"roof_" + name: dict(thing="RM_IgnitionFixture_RoofFiveSquare", at=(CELLS[name][0] - 1, CELLS[name][1] - 1))
           for name in INDOOR},
        "campfire": dict(thing="Campfire", at=CAMPFIRE),
        # each power cell is staged before its appliance: an appliance connects to the nearest transmitter that stands
        # when it spawns, and a stove staged before its cell joined the smelter's cell (live pass 1: the 1000 W cell fed the
        # smelter, the stove stood unpowered; repair 2026-12-03)
        "stove_cell": dict(thing="VanometricPowerCell", at=(29, 4)),
        "smelter_cell": dict(thing="VanometricPowerCell", at=(29, 10)),
        "stove": dict(thing="ElectricStove", at=STOVE, rot=0),
        "smelter": dict(thing="ElectricSmelter", at=SMELTER, rot=0),
        "idle_stove": dict(thing="ElectricStove", at=IDLE_STOVE, rot=0),
        "idle_smelter": dict(thing="ElectricSmelter", at=IDLE_SMELTER, rot=0),
        "pulse": dict(thing="RM_IgnitionFixture_HeatPulse", at=PULSE),
        "tar": dict(thing="RM_IgnitionFixture_TarSmoke", at=TAR),
    }, cast={"watcher": dict(kind="Colonist", at=WATCHER)})


def read_trial(s, rd):
    s.act.job("watcher", "Wait", cell=rd.at(WATCHER))
    rd.read("staged.campfire_fuel", "campfire", "comp<CompRefuelable>.fuel")
    done = 0
    for phase, at in (("hot", 1200), ("late", 6000)):
        K.play(s, at - done)
        done = at
        s.act.job("watcher", "Wait", cell=rd.at(WATCHER))
        if phase == "hot":
            for name in INDOOR:
                rd.read("hot.%s.roof" % name, "map", "roofGrid.roofGrid[%d,%d].defName" % rd.at(CELLS[name]))
        for name, cell in CELLS.items():
            rd.map_field("%s.%s.shimmer" % (phase, name), "shimmer", cell)
            rd.map_field("%s.%s.heat" % (phase, name), "sourceHeat", cell)
        for name, cell in BEYOND.items():
            rd.map_field("%s.%s.beyond" % (phase, name), "shimmer", cell)
        for name in ("sunny", "shaded", "cool"):
            rd.map_field("%s.%s.sun" % (phase, name), "directSun", CELLS[name])
        rd.map_field(phase + ".tar.smoke", "smokeHead", TAR)
        rd.pos(phase + ".watcher.pos", "watcher")
        rd.shot("shot." + phase, (0, 0, 34, 24), "shimmer_" + phase)
    for app in APPLIANCES:
        rd.read("hot.%s.powered" % app, app, "comp<CompPowerTrader>.powerOnInt")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_sun", "Direct Sun reads on both sunlit patches and none under the canopy",
             lambda a, b, c: a > 0 and b > 0 and c == 0, "hot.sunny.sun", "hot.cool.sun", "hot.shaded.sun")
    R.staged("staged_patch_heat", "source heat reads on both hot patches and none on the cool patch",
             lambda a, b, c: a > 0 and b > 0 and c == 0, "hot.sunny.heat", "hot.shaded.heat", "hot.cool.heat")
    R.staged("staged_roofs", "the fire and all four appliances stand under constructed roofs",
             lambda *roofs: all(roof == "RoofConstructed" for roof in roofs), *["hot.%s.roof" % name for name in INDOOR])
    R.staged("staged_sources_hot", "the walled fire, the active stove and smelter and the foreign source read hot",
             lambda *h: all(x > 0 for x in h), "hot.fire.heat", "hot.stove.heat", "hot.smelter.heat", "hot.foreign.heat")
    R.staged("staged_idle_cold", "the idle stove and smelter read no heat", lambda a, b: a == 0 and b == 0,
             "hot.idle_stove.heat", "hot.idle_smelter.heat")
    R.staged("staged_power", "the active appliances are powered and the idle ones are not",
             lambda a, b, c, d: a is True and b is True and c is False and d is False,
             *["hot.%s.powered" % a for a in APPLIANCES])
    R.staged("staged_campfire", "the walled campfire has fuel", lambda f: f > 0, "staged.campfire_fuel")
    R.staged("staged_smoke", "the smoke hazard stands at both samples", lambda a, b: a > 0 and b > 0,
             "hot.tar.smoke", "late.tar.smoke")
    R.staged("staged_pulse_cold", "the foreign source is cold at the late sample", lambda h: h == 0, "late.foreign.heat")
    R.staged("staged_watcher", "the colonist stands at his cell (within one cell)",
             lambda p: max(abs(a - b) for a, b in zip(p, WATCHER)) <= 1, "hot.watcher.pos")
    R.check("sunny_hot_ripples", "shimmer shows over the hot sunlit patch", lambda v: v > 0, "hot.sunny.shimmer")
    R.check("shaded_hot_sharp", "no shimmer over the hot shaded patch", lambda v: v == 0, "hot.shaded.shimmer")
    R.check("cool_sunny_sharp", "no shimmer over the cool sunlit patch", lambda v: v == 0, "hot.cool.shimmer")
    for src in ("fire", "stove", "smelter", "foreign"):
        R.check(src + "_wavers", "shimmer shows over the hot %s" % src, lambda v: v > 0, "hot.%s.shimmer" % src)
    for app in ("idle_stove", "idle_smelter"):
        R.check(app + "_sharp", "no shimmer over the %s" % app.replace("_", " "), lambda v: v == 0, "hot.%s.shimmer" % app)
    for src in SOURCES:
        R.check("narrow_" + src, "no shimmer three cells past the %s source's edge (narrow, local)" % src,
                lambda v: v == 0, "hot.%s.beyond" % src)
    R.check("pulse_fades", "the foreign source's shimmer falls below one tenth once it is cold",
            lambda h, l: l < h / 10.0, "hot.foreign.shimmer", "late.foreign.shimmer")
    R.check("smoke_not_shimmer", "no shimmer over the smoke hazard at either sample", lambda a, b: a == 0 and b == 0,
            "hot.tar.shimmer", "late.tar.shimmer")
    R.check("pawn_sharp", "no shimmer over the colonist's cell", lambda v: v == 0, "hot.pawn.shimmer")
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    g = {"staged.campfire_fuel": 20.0}
    hot = {"sunny": 0.5, "fire": 0.6, "stove": 0.3, "smelter": 0.5, "foreign": 0.4}
    heat = {"sunny": 40.0, "shaded": 40.0, "fire": 80.0, "stove": 30.0, "smelter": 60.0, "foreign": 50.0}
    g.update({"hot.%s.roof" % name: "RoofConstructed" for name in INDOOR})
    for ph in ("hot", "late"):
        for name in CELLS:
            g["%s.%s.shimmer" % (ph, name)] = hot.get(name, 0.0) if ph == "hot" or name != "foreign" else 0.0
            g["%s.%s.heat" % (ph, name)] = heat.get(name, 0.0) if ph == "hot" or name != "foreign" else 0.0
        for name in BEYOND:
            g["%s.%s.beyond" % (ph, name)] = 0.0
        g.update({ph + ".sunny.sun": 0.9, ph + ".cool.sun": 0.9, ph + ".shaded.sun": 0.0, ph + ".tar.smoke": 0.5,
                  ph + ".watcher.pos": (8, 20)})
    g.update({"hot.stove.powered": True, "hot.smelter.powered": True, "hot.idle_stove.powered": False,
              "hot.idle_smelter.powered": False})
    return g


GOOD = _good()
PLANTS = {
    "no_shimmer_under_roofs": {"hot.%s.shimmer" % name: 0.0 for name in ("fire", "stove", "smelter")},
    # shimmer tied to sunlight: only the sunny patch ripples, the fire, stove, smelter and foreign source stay sharp
    "sun_only": {"hot.%s.shimmer" % s: 0.0 for s in ("fire", "stove", "smelter", "foreign")},
    # shimmer tied to one appliance: the stove alone wavers
    "stove_only": {"hot.%s.shimmer" % s: 0.0 for s in ("sunny", "fire", "smelter", "foreign")},
    # a decorative loop on cold sources: the idle stove and smelter waver too
    "cold_loops": {"hot.idle_stove.shimmer": 0.3, "hot.idle_smelter.shimmer": 0.3},
    # heat alone draws shimmer: the hot shaded patch ripples
    "shade_ignored": {"hot.shaded.shimmer": 0.4},
    # a broad blur: shimmer spreads well past every source
    "broad_blur": {"hot.%s.beyond" % s: 0.3 for s in SOURCES},
    # an unrelated smoke effect: the smoke hazard itself wavers
    "smoke_shimmers": {"hot.tar.shimmer": 0.4, "late.tar.shimmer": 0.4},
    # no fade: the foreign source keeps its shimmer after going cold
    "no_fade": {"late.foreign.shimmer": 0.4},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])

"""Ignition scene sc_fire_edge, bar fire_edge: the moving grass front -- downwind head, breaks, crew window, native
sources, the Burn edge and a wind turn.

Staged on one 64 x 64 station under RM_IgnitionFixture_WindScript_EdgeDay (true calm until +1800, ordinary wind toward +x
until +6000, a hard dry gale +6000..+7800, ordinary toward +x until +9600, ordinary toward +z after). Upwind (x < 19) stand
the Burn arms, the native sources and the turn field, so no lane's embers blow onto them. Lanes run x 20..49, lit at x 20:
  foil z2-3 (dry all through) | wet z6-7 (x32-33 soaked, RM_IgnitionFixture_SoakTwoSquare) | bare z10-11 (no grass x32-33) |
  spent z14-15 (band x32-33 burned out at the start in calm, the gaps beside it re-grassed at +2700) |
  crew-wet z19 (1 wide; a colonist ordered RM_WetGround on x32 right after ignition) | twin z22 (untreated) |
  crew-bare z25 (a colonist cuts the grass at x32 by ordinary work, CutPlant) | gale z29-30 (lit at +6000) |
  calm z34-35 (lit in the middle, x34, at +300) | foam z60-61 (vanilla FirefoamPopper at x32, alone up there)
Burn arms (RM_IgnitionFixture_BurnQuery, 9 x 9): A with fuel upwind and downwind of its centre, placed in wind; B with
the upwind block absent, placed in wind; C with downwind fuel only, placed in calm. Native source: a free-standing vanilla
Fire with a dry and a wet neighbour (the attached source, a fire on a penned muffalo, was removed 2026-12-03: a vanilla
attached fire spreads only above size 1, ~1550 ticks of growth on a muffalo, which beats its own fire out within a few
hundred ticks, so it never reached its neighbour in ordinary play; its pass-1 pass came from the burning granite pen). The turn
field (x0-18, z40-63) is lit at (3,44) at +8000; the wind turns north at +9600.
Four RM_IgnitionFixture_OutsideHome (41 x 41 each, HOME_CLEAR) keep the whole station out of the home area, so no
colonist fights the fire on its own: the crew act only on their orders (repair 2026-12-04, live pass 4 dn_fire_edge
20261204T030213: crew_w ran vanilla BeatFire from JobGiver_Work at map (37,5)-(40,4) beside the foil lane's far cells
from 3680 to 4760; foil cell (36, 2), lit by direct spread at 4280, was beaten out with its grass unburned and an ember lit
it again at 4660, so spread_ember_apart read two true lightings of one cell; vanilla fights fires only in the home area,
which grows round the player's staged buildings).
Rows: the breaks hold (no DIRECT spread beyond them unless an ember seeded the far side first), the foil and the twin
cross, the crew's water order runs and wets the strip while the front is still burning upstream, ember lighting stays
apart from direct spread, the gale cuts the ordinary 10-cell time, calm is slower than ordinary and has no head, native
source skips wet fuel, the Burn picks upwind fuel / waits / starts on alternate fuel in calm, the head runs downwind and
the former flank becomes the head after the turn (and not before it). Every time is a difference of two ticks the mod
stored; the one ratio (calm_even: neither side twice as fast) is this scene's reading choice, never a mod number.
Not rows: "visibly cuts the window" and the look of the front are for the fresh judge's pictures (shot.*); "restore" is
harness housekeeping.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_fire_edge.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_fire_edge.py --plant movingFireEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "fire_edge", "sc_fire_edge", "movingFireEnabled"
STATION = dict(size=(64, 64), margin=4)
# vanilla defs read in the game's own XML (Data/Core/Defs) on 2026-12-02: RimSage was not available in this session
VANILLA_VERIFIED = {"Fire", "Wall", "BlocksGranite", "Soil", "FirefoamPopper", "Colonist"}

X0, X1, BRK = 20, 49, 32
LANES2 = {"foil": 2, "wet": 6, "bare": 10, "spent": 14, "foam": 60}      # 2-wide lanes: z, z+1
LANES1 = {"crewwet": 19, "twin": 22, "crewbare": 25}                     # 1-wide lanes
GALE_Z, CALM_Z, CALM_X = 29, 34, 34
TURN = (0, 40, 19, 24)                                                   # x, z, w, h
TURN_IGN = (3, 44)
EAST_P = [(TURN_IGN[0] + k, TURN_IGN[1]) for k in range(1, 15)]
NORTH_P = [(8, TURN_IGN[1] + k) for k in range(1, 15)]
D3 = [(6, 44), (0, 44), (3, 47), (3, 41)]                                # east, west, north, south of the ignition
BURN = {"A": (7, 6), "B": (7, 16), "C": (7, 26)}
STUBS = {"stub_a": (16, 0), "stub_b": (63, 0)}
# OutsideHome centres: x -7..33 / 34..74 by z -8..32 / 32..72 covers the 64 x 64 station; each centre stands off every
# lane, Burn block, native source and the turn field
HOME_CLEAR = [(13, 12), (54, 12), (20, 52), (54, 52)]


def _block(c, dx0):
    return [(c[0] + dx0 + i, c[1] + j) for j in (-1, 0, 1) for i in range(3)]


A_WEST, A_EAST = _block(BURN["A"], -4), _block(BURN["A"], 2)
B_EAST, C_EAST = _block(BURN["B"], 2), _block(BURN["C"], 2)


def _beyond(lane):
    """The cells beyond a lane's break: both rows of a two-wide lane, so a crossing confined to its second row is read
    (fresh read of 169c559a2d7, 2026-12-04: the bare lane's z11 was never probed)."""
    if lane in LANES1:
        return [(x, LANES1[lane]) for x in range(33, 37)]
    xs = range(43, 47) if lane == "foam" else range(34, 38)
    return [(x, z) for z in (LANES2[lane], LANES2[lane] + 1) for x in xs]


BEYOND = ("foil", "wet", "bare", "spent", "foam", "crewwet", "crewbare", "twin")
BREAK_LANES = ("wet", "bare", "spent", "foam", "crewwet", "crewbare")
WET_BREAK = [(32, 6), (33, 6), (32, 7), (33, 7)]
SPENT_GAPS = [(x, z) for x in (30, 31, 34, 35) for z in (14, 15)]
IGN_MAIN = [(X0, z) for z in list(LANES2.values()) + list(LANES1.values())]


def _grass():
    g = []
    for lane, z in LANES2.items():
        for zz in (z, z + 1):
            for x in range(X0, X1 + 1):
                if lane == "bare" and x in (32, 33):
                    continue
                if lane == "spent" and x in (30, 31, 34, 35):
                    continue
                g.append((x, zz))
    for lane, z in LANES1.items():
        g += [(x, z) for x in range(X0, X1 + 1) if not (lane == "crewbare" and x == BRK)]
    g += [(x, z) for z in (GALE_Z, GALE_Z + 1) for x in range(20, 40)]
    g += [(x, z) for z in (CALM_Z, CALM_Z + 1) for x in range(26, 43)]
    g += A_WEST + A_EAST + B_EAST + C_EAST
    g += [(3, 36), (4, 36), (5, 36)]
    g += [(TURN[0] + i, TURN[1] + j) for j in range(TURN[3]) for i in range(TURN[2])]
    return g


def contract():
    return K.standard_contract("grass fire spreads downwind and stops at wet, bare and spent breaks", list(STUBS))


def stage_trial(s, rd):
    K.stage(s, rd, station=STATION, terrain={"ground": dict(rect=(0, 0, 64, 64), terrain="Soil")}, things={
        "stub_a": dict(thing="Wall", at=STUBS["stub_a"], stuff="BlocksGranite"),
        "stub_b": dict(thing="Wall", at=STUBS["stub_b"], stuff="BlocksGranite"),
        "grass": dict(thing="Plant_Grass", at=_grass()),
        "cutme": dict(thing="Plant_Grass", at=(BRK, LANES1["crewbare"])),
        "soak_wet": dict(thing="RM_IgnitionFixture_SoakTwoSquare", at=(32, 5)),
        "popper": dict(thing="FirefoamPopper", at=(32, 59)),
        "spentfire": dict(thing="Fire", at=[(32, 14), (32, 15)]),
        "freefire": dict(thing="Fire", at=(4, 36)),
        "soak_free": dict(thing="RM_IgnitionFixture_SoakCell", at=(5, 38)),
        "script": dict(thing="RM_IgnitionFixture_WindScript_EdgeDay", at=(18, 1)),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=HOME_CLEAR),
    }, cast={
        "crew_w": dict(kind="Colonist", at=(30, 20)),
        "crew_b": dict(kind="Colonist", at=(30, 24)),
    })


def read_trial(s, rd):
    s.act.job("crew_b", "CutPlant", target="cutme")
    K.play(s, 300)
    with s.act.batch() as b:
        b.place("Fire", rd.at((CALM_X, CALM_Z)))
        b.place("RM_IgnitionFixture_BurnQuery", rd.at(BURN["C"]))
    K.play(s, 300)                                                      # +600
    rd.map_field("weather.calm", "windCalm")
    K.play(s, 1200)                                                     # +1800
    rd.map_field("calm.t0", "litTick", (CALM_X, CALM_Z))
    rd.map_field("calm.w", "spreadLitTick", (CALM_X - 2, CALM_Z))
    rd.map_field("calm.e", "spreadLitTick", (CALM_X + 2, CALM_Z))
    rd.cells("burnC.east", "litTick", C_EAST)
    rd.shot("shot.calm", (24, 30, 22, 8), "fire_edge_calm")
    K.play(s, 300)                                                      # +2100: the ordinary ignition
    with s.act.batch() as b:
        for c in IGN_MAIN + [(X0, z + 1) for z in LANES2.values()]:
            b.place("Fire", rd.at(c))
        b.place("RM_IgnitionFixture_BurnQuery", rd.at(BURN["A"]))
        b.place("RM_IgnitionFixture_BurnQuery", rd.at(BURN["B"]))
    s.act.job("crew_w", "RM_WetGround", cell=rd.at((BRK, LANES1["crewwet"])))
    K.play(s, 60)                                                       # +2160
    rd.read("crew.job", "crew_w", "jobs.curJob.def.defName")
    K.play(s, 540)                                                      # +2700
    # the spent band (lit at the start in calm) is read and its gaps re-grassed here, before the ordinary front reaches
    # x30 (about +3400): a dry grass cell burns for over 2000 ticks, so +1500 read a band still burning (SITE)
    rd.cells("spent.burned", "burnedTick", [(32, 14), (33, 14), (32, 15), (33, 15)])
    with s.act.batch() as b:
        for c in SPENT_GAPS:
            b.place("Plant_Grass", rd.at(c))
    rd.map_field("weather.ord", "windStrength")
    rd.map_field("crew.wet", "wetness", (BRK, LANES1["crewwet"]))
    rd.cells("crew.fire", "fireNow", [(x, LANES1["crewwet"]) for x in range(X0, BRK)])
    K.play(s, 3200)                                                     # +5900: the breaks, before the gale
    rd.cells("ign.main", "litTick", IGN_MAIN)
    rd.put("station.origin_x", K.ok(rd.at((0, 0))[0]))
    for lane in BEYOND:
        for f, key in (("spreadLitTick", "spread"), ("emberLitTick", "ember"), ("litTick", "lit")):
            rd.cells("beyond.%s.%s" % (lane, key), f, _beyond(lane))
        if lane in BREAK_LANES:
            rd.cells("beyond.%s.source_x" % lane, "spreadSourceX", _beyond(lane))
    rd.cells("break.wet.lit", "litTick", WET_BREAK)
    rd.cells("break.foil.spread", "spreadLitTick", [(32, 2), (33, 2)])
    rd.map_field("break.twin.spread", "spreadLitTick", (BRK, LANES1["twin"]))
    rd.map_field("break.crewwet.lit", "litTick", (BRK, LANES1["crewwet"]))
    rd.map_field("foil.t0", "litTick", (X0, 2))
    rd.map_field("foil.t2", "spreadLitTick", (X0 + 2, 2))
    rd.map_field("foil.t10", "spreadLitTick", (X0 + 10, 2))
    rd.cells("native", "litTick", [(3, 36), (5, 36)])
    rd.cells("burnA.west", "litTick", A_WEST)
    rd.cells("burnA.east", "litTick", A_EAST)
    rd.cells("burnB.east", "litTick", B_EAST)
    for alias in ("cutme", "popper"):
        got = rd.pos("gone." + alias, alias)
        if got["state"] == "ok":
            rd.put("gone." + alias, K.ok(False))
        elif K.thing_gone(got):
            rd.put("gone." + alias, K.ok(True))
    rd.shot("shot.breaks", (18, 0, 34, 28), "fire_edge_breaks")
    K.play(s, 100)                                                      # +6000: the gale lane
    with s.act.batch() as b:
        b.place("Fire", rd.at((X0, GALE_Z)))
        b.place("Fire", rd.at((X0, GALE_Z + 1)))
    K.play(s, 300)                                                      # +6300
    rd.map_field("weather.gale", "windStrength")
    rd.shot("shot.gale", (18, 26, 24, 8), "fire_edge_gale")
    K.play(s, 1500)                                                     # +7800
    rd.map_field("gale.t0", "litTick", (X0, GALE_Z))
    rd.map_field("gale.t10", "spreadLitTick", (X0 + 10, GALE_Z))
    K.play(s, 190)                                                      # +7990
    rd.cells("turn.pre", "litTick", EAST_P + NORTH_P + D3)
    K.play(s, 10)
    s.act.place("Fire", rd.at(TURN_IGN))                                       # +8000
    K.play(s, 1600)                                                     # +9600: the turn
    rd.cells("turn.d3", "spreadLitTick", D3)
    rd.cells("turn.e1", "litTick", EAST_P)
    rd.cells("turn.n1", "litTick", NORTH_P)
    rd.shot("shot.turn_before", (0, 38, 20, 26), "fire_edge_turn_before")
    K.play(s, 1600)                                                     # +11200
    rd.cells("turn.e2", "litTick", EAST_P)
    rd.cells("turn.n2", "litTick", NORTH_P)
    rd.shot("shot.turn_after", (0, 38, 20, 26), "fire_edge_turn_after")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


# ---------------------------------------------------------------- the pure half
def _holds(spread, ember, source_x, far_x):
    """Far-side direct spread must originate on that side, after an ember seeded it."""
    if len(spread) != len(source_x):
        return False
    if any(t >= 0 and x < far_x for t, x in zip(spread, source_x)):
        return False
    sp = [t for t in spread if t >= 0]
    if not sp:
        return True
    em = [t for t in ember if t >= 0]
    return bool(em) and min(em) <= min(sp)


def _lit(xs):
    return sum(1 for t in xs if t >= 0)


def _inf(t):
    return float("inf") if t < 0 else t


def _apart(*a):
    for i in range(0, len(a), 3):
        for sp, em, lit in zip(a[i], a[i + 1], a[i + 2]):
            if lit >= 0 and (sp >= 0) == (em >= 0):
                return False
            if lit < 0 and (sp >= 0 or em >= 0):
                return False
    return True


def _bk(lane):
    return (*("beyond.%s.%s" % (lane, key) for key in ("spread", "ember", "source_x")), "station.origin_x")


def _break_holds(lane, spread, ember, source_x, origin_x):
    return _holds(spread, ember, source_x, origin_x + _beyond(lane)[0][0])


# Rows no locked bar needs (live_plan.md, 2026-12-03; recorded on version/polish.md, "record:"): decided but not reported.
DROPPED = frozenset(['crew_wet_while_active'])


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_weather", "the script gave true calm, then ordinary wind, then a stronger gale",
             lambda c, o, g: c is True and 0 < o < g, "weather.calm", "weather.ord", "weather.gale")
    R.staged("staged_lanes_lit", "every lane's starting fire stood (litTick >= 0 at each ignition cell)",
             lambda m, c, g: all(t >= 0 for t in m) and c >= 0 and g >= 0, "ign.main", "calm.t0", "gale.t0")
    R.staged("staged_spent_burned", "the spent band burned out before its gaps were re-grassed",
             lambda b: all(t >= 0 for t in b), "spent.burned")
    R.staged("staged_strip_cut", "the crew cut the bare strip by ordinary work (the cut plant is gone)",
             lambda g: g is True, "gone.cutme")
    R.staged("staged_foam_popped", "the vanilla foam popper went off (it is gone)", lambda g: g is True, "gone.popper")
    R.staged("staged_native_dry_lit", "the free-standing native source lit its dry neighbour (spread happened)",
             lambda n: n[0] >= 0, "native")
    R.staged("staged_turn_unlit", "the turn field stood unlit until its own ignition", lambda p: all(t < 0 for t in p),
             "turn.pre")
    R.staged("staged_turn_fuel_left", "fuel was left east of the head at the turn (the east probes were not all lit)",
             lambda e: _lit(e) < len(EAST_P), "turn.e1")
    R.check("foil_crosses", "the dry foil carries the front through x32-33 and beyond (not a dead source)",
            lambda b, lit: all(t >= 0 for t in b) and all(t >= 0 for t in lit), "break.foil.spread", "beyond.foil.lit")
    R.check("wet_holds", "the wet break does not burn and no direct spread passes it",
            lambda bl, *reads: all(t < 0 for t in bl) and _break_holds("wet", *reads), "break.wet.lit", *_bk("wet"))
    R.check("bare_holds", "the bare break stops direct spread", lambda *reads: _break_holds("bare", *reads), *_bk("bare"))
    R.check("spent_holds", "the spent (burned) band stops direct spread", lambda *reads: _break_holds("spent", *reads), *_bk("spent"))
    R.check("foam_holds", "vanilla foam brakes the exposed grass: no direct spread past the foam", lambda *reads: _break_holds("foam", *reads), *_bk("foam"))
    R.check("crew_water_job", "the crew's water order runs as the supported job (curJob RM_WetGround)",
            lambda j: j == "RM_WetGround", "crew.job")
    R.check("crew_wet_while_active", "the water took effect (wetness > 0) while the lane still burned upstream of it",
            lambda w, f: w > 0 and any(bool(x) for x in f), "crew.wet", "crew.fire")
    R.check("crew_wet_holds", "the crew-wetted strip does not burn and holds the front",
            lambda bl, *reads: bl < 0 and _break_holds("crewwet", *reads), "break.crewwet.lit", *_bk("crewwet"))
    R.check("crew_bare_holds", "the crew-cut strip holds the front", lambda *reads: _break_holds("crewbare", *reads), *_bk("crewbare"))
    R.check("twin_crosses", "the same edge continues across the identical untreated strip",
            lambda b, lit: b >= 0 and all(t >= 0 for t in lit), "break.twin.spread", "beyond.twin.lit")
    R.check("spread_ember_apart", "every lit cell beyond a break records exactly one of direct spread and ember lighting",
            _apart, *[k for lane in BEYOND for k in ("beyond.%s.spread" % lane, "beyond.%s.ember" % lane,
                                                     "beyond.%s.lit" % lane)])
    R.check("gale_cuts_window", "the gale front covers 10 cells faster than the ordinary front",
            lambda g0, g10, f0, f10: g10 >= 0 and f10 >= 0 and g10 - g0 < f10 - f0,
            "gale.t0", "gale.t10", "foil.t0", "foil.t10")
    R.check("calm_moderates", "in calm the front covers 2 cells slower than the ordinary front downwind",
            lambda c0, w, e, f0, f2: w >= 0 and e >= 0 and f2 >= 0 and min(w, e) - c0 > f2 - f0,
            "calm.t0", "calm.w", "calm.e", "foil.t0", "foil.t2")
    R.check("calm_even", "in calm the front has no head: neither side reaches 2 cells twice as fast as the other",
            lambda c0, w, e: w >= 0 and e >= 0 and min(w - c0, e - c0) * 2 >= max(w - c0, e - c0),
            "calm.t0", "calm.w", "calm.e")
    R.check("native_free_wet_holds", "the free-standing vanilla fire does not light its wet neighbour",
            lambda n: n[1] < 0, "native")
    R.check("burn_selects_upwind", "the Burn lights the eligible upwind block first",
            lambda w, e: _lit(w) > 0 and min(_inf(t) for t in w) < min(_inf(t) for t in e), "burnA.west", "burnA.east")
    R.check("burn_waits_blocked", "with the upwind entry absent in wind the Burn waits (no block lit by +5900)",
            lambda e: _lit(e) == 0, "burnB.east")
    R.check("burn_calm_alternate", "in calm the Burn starts on the alternate (downwind-only) fuel",
            lambda e: _lit(e) > 0, "burnC.east")
    R.check("downwind_fastest", "the head runs downwind: 3 cells east is reached before 3 cells west, north and south",
            lambda d: d[0] >= 0 and all(d[0] < _inf(t) for t in d[1:]), "turn.d3")
    R.check("turn_head_before", "before the turn (unchanged wind) the north flank does not become head: east > north",
            lambda e, n: _lit(e) > _lit(n), "turn.e1", "turn.n1")
    R.check("flank_becomes_head", "after the turn the former north flank gains more than the old head",
            lambda e1, n1, e2, n2: _lit(n2) - _lit(n1) > _lit(e2) - _lit(e1), "turn.e1", "turn.n1", "turn.e2", "turn.n2")
    return [r for r in R.rows if r["id"] not in DROPPED]


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
T = 60000


def _good():
    g = {"weather.calm": True, "weather.ord": 1.0, "weather.gale": 3.0, "ign.main": [T + 2100] * len(IGN_MAIN),
         "calm.t0": T + 300, "calm.w": T + 700, "calm.e": T + 760, "gale.t0": T + 6000, "gale.t10": T + 6500,
         "foil.t0": T + 2100, "foil.t2": T + 2300, "foil.t10": T + 3100, "spent.burned": [T + 600] * 4,
         "gone.cutme": True, "gone.popper": True, "native": [T + 40, -1],
         "turn.pre": [-1] * (len(EAST_P) + len(NORTH_P) + len(D3)),
         "turn.d3": [T + 8300, T + 8900, T + 8700, -1],
         "turn.e1": [T + 8100 + 100 * k if k < 9 else -1 for k in range(14)],
         "turn.n1": [T + 9000 + 200 * k if k < 2 else -1 for k in range(14)],
         "turn.e2": [T + 8100 + 100 * k if k < 11 else -1 for k in range(14)],
         "turn.n2": [T + 9000 + 200 * k if k < 9 else -1 for k in range(14)],
         "burnA.west": [T + 2350 + 10 * k for k in range(9)], "burnA.east": [-1] * 9, "burnB.east": [-1] * 9,
         "burnC.east": [T + 550 + 10 * k for k in range(9)],
         "crew.job": "RM_WetGround", "crew.wet": 1.0, "crew.fire": [False] * 6 + [True] * 6,
         "break.wet.lit": [-1] * 4, "break.foil.spread": [T + 3300, T + 3320], "break.twin.spread": T + 3700,
         "break.crewwet.lit": -1}
    for lane in BEYOND:
        n = len(_beyond(lane))
        if lane in ("foil", "twin"):
            g.update({"beyond.%s.spread" % lane: [T + 3500 + 50 * k for k in range(n)],
                      "beyond.%s.ember" % lane: [-1] * n, "beyond.%s.lit" % lane: [T + 3500 + 50 * k for k in range(n)]})
        else:
            g.update({"beyond.%s.spread" % lane: [-1] * n, "beyond.%s.ember" % lane: [-1] * n,
                      "beyond.%s.lit" % lane: [-1] * n})
    for lane in BREAK_LANES:
        g["beyond.%s.source_x" % lane] = [-1] * len(_beyond(lane))
    g["station.origin_x"] = 100
    return g


GOOD = _good()
_N2 = len(_beyond("bare"))                            # the cells beyond a two-wide break: both rows
_RUN = [T + 3500 + 50 * k for k in range(_N2)]
_ROW2 = [-1] * (_N2 // 2) + [T + 4000] + [-1] * (_N2 // 2 - 1)   # one cell of the second row only
PLANTS = {
    # a dead source makes every break look effective: the foil never crosses
    "dead_source": {"break.foil.spread": [-1, -1], "beyond.foil.spread": [-1] * _N2, "beyond.foil.lit": [-1] * _N2},
    # direct spread crosses the bare break on its second row only (the row the scene once left unread)
    "bare_crosses_second_row": {"beyond.bare.spread": _ROW2, "beyond.bare.lit": _ROW2},
    # wetness as the only brake: the bare and the spent lanes carry the front straight on
    "wetness_only_brake": {"beyond.bare.spread": _RUN, "beyond.bare.lit": _RUN,
                           "beyond.spent.spread": _RUN, "beyond.spent.lit": _RUN},
    # a decorative wind turn: the old head keeps running after the turn, the flank never leads
    "decorative_turn": {"turn.e2": [T + 8100 + 100 * k for k in range(14)], "turn.n2": GOOD["turn.n1"]},
    # an unconstrained Burn edge: with the upwind entry absent it lights the downwind block anyway
    "burn_unconstrained": {"burnB.east": [T + 2400] * 9},
    # a fixed Burn edge: it always enters on the east side, upwind fuel or not
    "burn_fixed_edge": {"burnA.east": [T + 2300] * 9},
    # the wet break burns through (spread below the wetness veto)
    "wet_burns": {"break.wet.lit": [T + 3300] * 4, "beyond.wet.spread": _RUN, "beyond.wet.lit": _RUN},
    # the gale changes nothing: the gale front is no faster than the ordinary one
    "gale_no_effect": {"gale.t10": T + 7200},
    # native sources ignore the eligibility law: the free fire lights the wet cell
    "native_bypass": {"native": [T + 40, T + 90]},
    # ember lighting booked as direct spread: a beyond cell carries both records
    "ember_as_spread": {"beyond.bare.spread": [T + 4000] + [-1] * (_N2 - 1), "beyond.bare.ember": [T + 4000] + [-1] * (_N2 - 1),
                        "beyond.bare.lit": [T + 4000] + [-1] * (_N2 - 1)},
    # a calm fire with a head: one side runs four times as fast
    "calm_head": {"calm.e": T + 400, "calm.w": T + 1500},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])

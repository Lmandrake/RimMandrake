"""Ignition scene sc_fire_weather, bar fire_weather: "A player sees a broad hot fire raise a smoke column and draw nearby
ground air toward it."

Staged in one steady ordinary wind (RM_IgnitionFixture_WindScript_Steady, toward bearing 0): four matched arms, each with
four near readers 3 cells beyond its edge (west, east, south, north) --
  broad   an 8 x 12 grass patch lit along its west column (the broad hot front)
  roof    the same 8 x 12 patch under a constructed roof (RM_IgnitionFixture_RoofEightByTwelve, granite pillars hold it)
  small   a 2 x 2 grass patch (the smaller fire)
  cool    RM_IgnitionFixture_CoolSmoke: a broad smoke source of the front's size at heat 0 (the cool source)
plus a Tar smoke tracer (RM_IgnitionFixture_TarSmoke) upwind of the broad patch and a far reader 50+ cells from it.
Samples: before ignition (background), three hot samples (+400, +800, +1200; the rows read the one with the strongest
column, "peak"), and a cool sample at +6000 when the arms have burned out. The background is the map's own weather vector
(windStrength, windBearingDeg) at the same tick; the draw at a reader is (local - background) . (unit toward the arm's
centre). Rows:
  staged_*               the background blows, the front is broad (frontCellCount >= the 12-cell ignition line), the arms
                         burned, the roof stands, the cool source smokes, an ember was aloft near the broad front
  before_no_draw         before ignition every broad reader reads the background (deviation <= one tenth of it)
  column_lofts           the column and the broad patch's loft are > 0 at peak
  column_coherent        the column's centre lies over the broad patch (its rectangle grown by the 3-cell reader distance)
  inflow_broad_<dir>     at each of the four near readers the draw is toward the fire (> 0)
  far_background_*       the far reader keeps the background bearing (within one eighth, 22.5) and strength (within one
                         tenth) at peak and when cool (no global override)
  draw_weakens / near_returns   cool loft < peak loft; every near reader's deviation is smaller cool than at peak
  small_smaller_* / roof_damps_*  the small and the roofed arm loft less and draw less (mean over 4 readers) than broad
  cool_no_loft / cool_no_inflow   the cool source has no loft and its readers deviate <= one tenth of the background
  smoke_follows_flow     the tracer plume's heading is within one quarter (45) of the measured local flow at the tracer
  smoke_bends_toward_heat the plume heads closer to the fire at peak than before ignition; flow_bends_at_tracer: the
                         tracer's local flow has a draw toward the fire
  ember_follows_flow     every near cell with a flight aloft: the flights' drift is within one quarter of the local flow
Ratios (one tenth, one eighth, one quarter) are this scene's reading choices (as sc_turning_wind), never a mod number.
Left to the fresh judge's pictures (shot.*): that the column reads as one coherent tall smoke column, not a sprite, and
that it thins as the front cools.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_fire_weather.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_fire_weather.py --plant fireWeatherEnabled_off
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "fire_weather", "sc_fire_weather", "fireWeatherEnabled"
STATION = dict(size=(56, 56), margin=4)
# vanilla defs read in the game's own XML (Data/Core/Defs) on 2026-12-02: RimSage was not available in this session
VANILLA_VERIFIED = {"Fire", "Wall", "BlocksGranite", "Soil"}

BROAD = (8, 38, 8, 12)                               # x, z, w, h
ROOF = (8, 8, 8, 12)
SMALL = (44, 44, 2, 2)
COOL = (44, 14)                                      # the cool source's cell (its 8 x 12 area is centred on it)
ROOF_FIXTURE = (ROOF[0], ROOF[1] - 2)                # 2 south of the roof's south-west corner (the fixture's text)
PILLARS = [(7, 8), (7, 14), (7, 19), (16, 8), (16, 14), (16, 19)]   # every roofed cell within 6 of one (vanilla support)
TRACER = (3, 50)
FAR = (53, 2)
DIRS = ("W", "E", "S", "N")
HOT = ("hot0", "hot1", "hot2")
HOT_AT, COOL_AT = (400, 800, 1200), 6000
EIGHTH, QUARTER, TENTH = 22.5, 45.0, 0.1
EMBER_INSTANTS, EMBER_STEP = 12, 15                  # the pooled ember read of one hot sample
STUB_A, STUB_B = (1, 1), (54, 54)


def _rect_cells(r):
    return [(r[0] + i, r[1] + j) for j in range(r[3]) for i in range(r[2])]


def _centre(r):
    return (r[0] + (r[2] - 1) / 2.0, r[1] + (r[3] - 1) / 2.0)


def _readers(r):
    """The four near readers, 3 cells beyond the rectangle's edge, on its middle lines."""
    cx, cz = int(_centre(r)[0]), int(_centre(r)[1])
    return [(r[0] - 3, cz), (r[0] + r[2] + 2, cz), (cx, r[1] - 3), (cx, r[1] + r[3] + 2)]


COOL_RECT = (COOL[0] - 4, COOL[1] - 6, 8, 12)
ARMS = {"broad": BROAD, "roof": ROOF, "small": SMALL, "cool": COOL_RECT}
CENTRE = {a: _centre(r) for a, r in ARMS.items()}
CENTRE["cool"] = (float(COOL[0]), float(COOL[1]))
READERS = {a: _readers(r) for a, r in ARMS.items()}
LOFT_CELLS = [(int(CENTRE[a][0]), int(CENTRE[a][1])) for a in ("broad", "roof", "small", "cool")]
RING = [(TRACER[0] + dx, TRACER[1] + dz) for dx, dz in ((2, 0), (2, 2), (0, 2), (-2, 2), (-2, 0), (-2, -2), (0, -2), (2, -2))]
NEAR = ([(BROAD[0] + BROAD[2] + 1, BROAD[1] + k) for k in range(0, 12, 2)] +
        [(BROAD[0] + k, BROAD[1] + BROAD[3] + 1) for k in range(0, 8, 2)] +
        [(BROAD[0] + k, BROAD[1] - 2) for k in range(0, 8, 2)] +
        [(BROAD[0] - 2, BROAD[1] + k) for k in range(0, 12, 2)])


def contract():
    return K.standard_contract("a broad hot fire raises a smoke column and draws nearby ground air toward it",
                               ["stub_a", "stub_b"])


def _sample(s, rd, p, embers):
    """Read one sample; the ember reads are pooled over EMBER_INSTANTS reads EMBER_STEP ticks apart (a flight crosses a
    near cell in a few dozen ticks, so one instant held none in any hot sample: repair 2026-12-03). -> ticks played."""
    rd.map_field(p + ".strength", "windStrength")
    rd.map_field(p + ".bearing", "windBearingDeg")
    rd.map_field(p + ".column", "columnStrength")
    for axis, field, origin in zip(("x", "z"), ("columnX", "columnZ"), rd.origin):
        key = p + ".col" + axis
        coordinate = rd.map_field(key, field)
        if coordinate["state"] == K.OK:
            rd.put(key, K.ok(coordinate["v"] - origin))
    for arm, cells in READERS.items():
        rd.cells("%s.%s.wx" % (p, arm), "cellWindX", cells)
        rd.cells("%s.%s.wz" % (p, arm), "cellWindZ", cells)
    rd.map_field(p + ".far.x", "cellWindX", FAR)
    rd.map_field(p + ".far.z", "cellWindZ", FAR)
    rd.cells(p + ".loft", "loft", LOFT_CELLS)
    rd.map_field(p + ".tracer.x", "cellWindX", TRACER)
    rd.map_field(p + ".tracer.z", "cellWindZ", TRACER)
    rd.cells(p + ".plume", "smokeHead", RING)
    if embers:
        rd.map_field(p + ".front", "frontCellCount")
        rd.cells(p + ".ember.wx", "cellWindX", NEAR)
        rd.cells(p + ".ember.wz", "cellWindZ", NEAR)
        return _pooled_embers(s, rd, p)
    return 0


def _pooled_embers(s, rd, p):
    n = len(NEAR)
    over, dx, dz = [0.0] * n, [0.0] * n, [0.0] * n
    played = 0
    for k in range(EMBER_INSTANTS):
        if k:
            K.play(s, EMBER_STEP)
            played += EMBER_STEP
        o = rd.cells(p + ".ember.over", "emberOver", NEAR)
        x = rd.cells(p + ".ember.dx", "emberDriftX", NEAR)
        z = rd.cells(p + ".ember.dz", "emberDriftZ", NEAR)
        if not all(r.get("state") == K.OK for r in (o, x, z)):
            return played
        for c in range(n):
            oc = o["v"][c]
            if oc > 0:
                tot = over[c] + oc
                dx[c] = (dx[c] * over[c] + x["v"][c] * oc) / tot
                dz[c] = (dz[c] * over[c] + z["v"][c] * oc) / tot
                over[c] = tot
    rd.put(p + ".ember.over", K.ok(over))
    rd.put(p + ".ember.dx", K.ok(dx))
    rd.put(p + ".ember.dz", K.ok(dz))
    return played


def stage_trial(s, rd):
    grass = _rect_cells(BROAD) + _rect_cells(ROOF) + _rect_cells(SMALL)
    K.stage(s, rd, station=STATION, terrain={"ground": dict(rect=(0, 0, 56, 56), terrain="Soil")}, things={
        "stub_a": dict(thing="Wall", at=STUB_A, stuff="BlocksGranite"),
        "stub_b": dict(thing="Wall", at=STUB_B, stuff="BlocksGranite"),
        "pillars": dict(thing="Wall", at=PILLARS, stuff="BlocksGranite"),
        "grass": dict(thing="Plant_Grass", at=grass),
        "roof": dict(thing="RM_IgnitionFixture_RoofEightByTwelve", at=ROOF_FIXTURE),
        "cool": dict(thing="RM_IgnitionFixture_CoolSmoke", at=COOL),
        "tracer": dict(thing="RM_IgnitionFixture_TarSmoke", at=TRACER),
        "script": dict(thing="RM_IgnitionFixture_WindScript_Steady", at=(1, 3)),
    })


def read_trial(s, rd):
    K.play(s, 300)
    rd.read("staged.roof", "map", "roofGrid.roofGrid[%d,%d].defName" % rd.at(LOFT_CELLS[1]))
    rd.map_field("staged.cool_smoke", "smokeHead", COOL)
    _sample(s, rd, "before", False)
    rd.shot("shot.before", (0, 0, 56, 56), "fire_weather_before")
    # the three fires: each arm lit along its west column, all on one tick
    with s.act.batch() as b:
        for r in (BROAD, ROOF, SMALL):
            for j in range(r[3]):
                b.place("Fire", rd.at((r[0], r[1] + j)))
    done = 0
    for p, at in zip(HOT, HOT_AT):
        K.play(s, at - done)
        done = at
        done += _sample(s, rd, p, True)
        rd.shot("shot." + p, (0, 30, 30, 26), "fire_weather_" + p)
    K.play(s, COOL_AT - done)
    _sample(s, rd, "cool", False)
    rd.cells("cool.burned", "burnedTick", LOFT_CELLS[:3])
    rd.shot("shot.cool", (0, 30, 30, 26), "fire_weather_cool")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


# ---------------------------------------------------------------- the pure half
def _bg(s, b):
    return s * math.cos(math.radians(b)), s * math.sin(math.radians(b))


def _unit(frm, to):
    dx, dz = to[0] - frm[0], to[1] - frm[1]
    n = math.hypot(dx, dz)
    return dx / n, dz / n


def _draws(arm, s, b, wx, wz):
    """-> the draw toward the arm's centre at each of its four readers: (local - background) . unit toward the centre."""
    bx, bz = _bg(s, b)
    out = []
    for c, x, z in zip(READERS[arm], wx, wz):
        ux, uz = _unit(c, CENTRE[arm])
        out.append((x - bx) * ux + (z - bz) * uz)
    return out


def _devs(s, b, wx, wz):
    bx, bz = _bg(s, b)
    return [math.hypot(x - bx, z - bz) for x, z in zip(wx, wz)]


def _plume(dens):
    x = sum(d * (c[0] - TRACER[0]) for d, c in zip(dens, RING))
    z = sum(d * (c[1] - TRACER[1]) for d, c in zip(dens, RING))
    return K.bearing(x, z)


def _keys(name):
    return ["%s.%s" % (p, name) for p in HOT]


def _peak(pred, n):
    """-> a predicate over (3 column strengths, then n groups of 3 hot-sample values) that applies `pred` to the values of
    the sample with the strongest column."""
    def f(*a):
        cols = a[:3]
        i = max(range(3), key=lambda j: cols[j])
        return pred(*[a[3 + g * 3 + i] for g in range(n)])
    return f


def _peak_check(R, rid, text, pred, *names):
    keys = _keys("column")
    for nm in names:
        keys += _keys(nm)
    return R.check(rid, text, _peak(pred, len(names)), *keys)


def _ember_ok(over, dx, dz, wx, wz):
    seen = [(a, b, c, d) for o, a, b, c, d in zip(over, dx, dz, wx, wz) if o > 0]
    if not seen:
        raise ValueError("no flight aloft over a near cell in this sample")
    return all(K.bearing(a, b) is not None and K.bearing(c, d) is not None and K.ang(K.bearing(a, b), K.bearing(c, d))
               <= QUARTER for a, b, c, d in seen)


# Rows no locked bar needs (live_plan.md, 2026-12-03; recorded on version/polish.md, "record:"): decided but not reported.
DROPPED = frozenset(['ember_follows_flow', 'staged_ember_aloft'])


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_background", "the steady background wind blows before and through the fire",
             lambda *s: all(x > 0 for x in s), "before.strength", *_keys("strength"))
    R.staged("staged_broad_front", "the front is broad: frontCellCount reaches the 12-cell ignition line in a hot sample",
             lambda *f: max(f) >= BROAD[3], *_keys("front"))
    R.staged("staged_arms_burned", "the broad, roofed and small patches burned (burnedTick at each centre >= 0)",
             lambda b: all(t >= 0 for t in b), "cool.burned")
    R.staged("staged_roof", "the roofed arm stands under a roof (roofGrid at its centre names a roof)",
             lambda r: isinstance(r, str) and r != "", "staged.roof")
    R.staged("staged_cool_smokes", "the cool source emits smoke over its cell", lambda d: d > 0, "staged.cool_smoke")
    R.staged("staged_ember_aloft", "an ember flight was aloft over a near cell of the broad front in a hot sample",
             lambda *o: any(sum(x) > 0 for x in o), *_keys("ember.over"))
    R.check("before_no_draw", "before ignition every broad near reader reads the background (deviation <= 1/10 of it)",
            lambda s, b, wx, wz: max(_devs(s, b, wx, wz)) <= TENTH * s,
            "before.strength", "before.bearing", "before.broad.wx", "before.broad.wz")
    _peak_check(R, "column_lofts", "the broad front raises a column (columnStrength > 0, broad loft > 0) at peak",
                lambda c, lo: c > 0 and lo[0] > 0, "column", "loft")
    gx0, gz0 = BROAD[0] - 3, BROAD[1] - 3
    gx1, gz1 = BROAD[0] + BROAD[2] + 2, BROAD[1] + BROAD[3] + 2
    _peak_check(R, "column_coherent", "the column's centre stands over the broad patch (grown by the 3-cell reader distance)",
                lambda x, z: gx0 <= x <= gx1 and gz0 <= z <= gz1, "colx", "colz")
    for i, d in enumerate(DIRS):
        _peak_check(R, "inflow_broad_" + d, "the %s near reader's air is drawn toward the broad fire (draw > 0) at peak" % d,
                    lambda s, b, wx, wz, i=i: _draws("broad", s, b, wx, wz)[i] > 0,
                    "strength", "bearing", "broad.wx", "broad.wz")
    far = (lambda s, b, x, z: K.bearing(x, z) is not None and K.ang(K.bearing(x, z), b) <= EIGHTH
           and abs(math.hypot(x, z) - s) <= TENTH * s)
    _peak_check(R, "far_background_hot", "the far reader keeps the background bearing and strength at peak", far,
                "strength", "bearing", "far.x", "far.z")
    R.check("far_background_cool", "the far reader keeps the background when the front has cooled", far,
            "cool.strength", "cool.bearing", "cool.far.x", "cool.far.z")
    R.check("draw_weakens", "the broad loft is weaker when cool than at peak (cool < max over the hot samples)",
            lambda c, *lo: c[0] < max(x[0] for x in lo), "cool.loft", *_keys("loft"))
    R.check("near_returns", "every broad near reader deviates less from the background when cool than at peak",
            lambda cs, cb, cwx, cwz, *a: all(
                c < p for c, p in zip(_devs(cs, cb, cwx, cwz), _peak(lambda s, b, wx, wz: _devs(s, b, wx, wz), 4)(*a))),
            "cool.strength", "cool.bearing", "cool.broad.wx", "cool.broad.wz",
            *(_keys("column") + _keys("strength") + _keys("bearing") + _keys("broad.wx") + _keys("broad.wz")))
    _peak_check(R, "small_smaller_loft", "the small fire lofts less than the broad front at peak",
                lambda lo: lo[2] < lo[0], "loft")
    _peak_check(R, "roof_damps_loft", "the roofed patch lofts less than the open broad front at peak",
                lambda lo: lo[1] < lo[0], "loft")
    for arm in ("small", "roof"):
        _peak_check(R, "%s_draws_less" % arm, "the %s arm's mean draw over its 4 readers is less than the broad's" % arm,
                    lambda s, b, bwx, bwz, wx, wz, arm=arm: K.mean(_draws(arm, s, b, wx, wz)) < K.mean(_draws("broad", s, b, bwx, bwz)),
                    "strength", "bearing", "broad.wx", "broad.wz", arm + ".wx", arm + ".wz")
    _peak_check(R, "cool_no_loft", "the cool smoke source raises no loft at peak", lambda lo: lo[3] == 0, "loft")
    _peak_check(R, "cool_no_inflow", "the cool source's readers read the background (deviation <= 1/10 of it) at peak",
                lambda s, b, wx, wz: max(_devs(s, b, wx, wz)) <= TENTH * s, "strength", "bearing", "cool.wx", "cool.wz")
    _peak_check(R, "smoke_follows_flow", "the tracer plume heads along the measured local flow (within one quarter)",
                lambda d, x, z: _plume(d) is not None and K.bearing(x, z) is not None and K.ang(_plume(d), K.bearing(x, z))
                <= QUARTER, "plume", "tracer.x", "tracer.z")
    toward = K.bearing(CENTRE["broad"][0] - TRACER[0], CENTRE["broad"][1] - TRACER[1])
    R.check("smoke_bends_toward_heat", "the tracer plume heads closer to the fire at peak than before ignition",
            lambda d0, *a: _plume(d0) is not None and _peak(lambda d: _plume(d) is not None and
                                                           K.ang(_plume(d), toward) < K.ang(_plume(d0), toward), 1)(*a),
            "before.plume", *(_keys("column") + _keys("plume")))
    _peak_check(R, "flow_bends_at_tracer", "the tracer's local flow is drawn toward the fire (draw > 0) at peak",
                lambda s, b, x, z: ((x - _bg(s, b)[0]) * _unit(TRACER, CENTRE["broad"])[0] +
                                    (z - _bg(s, b)[1]) * _unit(TRACER, CENTRE["broad"])[1]) > 0,
                "strength", "bearing", "tracer.x", "tracer.z")
    R.check("ember_follows_flow", "in every hot sample with a flight aloft near the front, each flight drifts with the local "
            "flow (within one quarter)",
            lambda *a: _embers_all(a), *[k for p in HOT for k in ("%s.ember.%s" % (p, f) for f in ("over", "dx", "dz", "wx", "wz"))])
    return [r for r in R.rows if r["id"] not in DROPPED]


def _embers_all(a):
    seen = 0
    for i in range(len(HOT)):
        over, dx, dz, wx, wz = a[i * 5:i * 5 + 5]
        if sum(over) > 0:
            seen += 1
            if not _ember_ok(over, dx, dz, wx, wz):
                return False
    if not seen:
        raise ValueError("no flight aloft over a near cell in any hot sample")
    return True


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    bx, bz = 1.0, 0.0
    g = {"staged.roof": "RoofConstructed", "staged.cool_smoke": 0.6, "cool.burned": [700, 650, 500]}
    pull = {"before": {"broad": 0, "roof": 0, "small": 0, "cool": 0},
            "hot": {"broad": 0.4, "roof": 0.1, "small": 0.15, "cool": 0},
            "cool": {"broad": 0.05, "roof": 0.0, "small": 0.0, "cool": 0}}
    loft = {"before": [0, 0, 0, 0], "hot": [2.0, 0.4, 0.5, 0], "cool": [0.1, 0, 0, 0]}
    col = {"hot0": 0.6, "hot1": 1.0, "hot2": 0.8}
    tu = _unit(TRACER, CENTRE["broad"])
    for p in ("before",) + HOT + ("cool",):
        kind = "hot" if p in HOT else p
        g.update({p + ".strength": 1.0, p + ".bearing": 0.0, p + ".column": col.get(p, 0.0),
                  p + ".colx": CENTRE["broad"][0] + 1, p + ".colz": CENTRE["broad"][1],
                  p + ".far.x": 1.0, p + ".far.z": 0.0, p + ".loft": list(loft[kind])})
        for arm in ARMS:
            k = pull[kind][arm]
            us = [_unit(c, CENTRE[arm]) for c in READERS[arm]]
            g["%s.%s.wx" % (p, arm)] = [bx + k * u[0] for u in us]
            g["%s.%s.wz" % (p, arm)] = [bz + k * u[1] for u in us]
        k = pull[kind]["broad"]
        tx, tz = bx + k * tu[0], bz + k * tu[1]
        g[p + ".tracer.x"], g[p + ".tracer.z"] = tx, tz
        hb = K.bearing(tx, tz)
        g[p + ".plume"] = [max(0.0, math.cos(math.radians(K.bearing(c[0] - TRACER[0], c[1] - TRACER[1]) - hb))) + 0.05
                           for c in RING]
        if p in HOT:
            us = [_unit(c, CENTRE["broad"]) for c in NEAR]
            wx = [bx + 0.3 * u[0] for u in us]
            wz = [bz + 0.3 * u[1] for u in us]
            g.update({p + ".front": 14, p + ".ember.over": [1 if i % 3 == 0 else 0 for i in range(len(NEAR))],
                      p + ".ember.wx": wx, p + ".ember.wz": wz,
                      p + ".ember.dx": [0.5 * x for x in wx], p + ".ember.dz": [0.5 * z for z in wz]})
    return g


GOOD = _good()
PLANTS = {
    # a global wind override: the far reader is turned toward the fire with the near ones
    "global_override": {"hot1.far.x": 0.2, "hot1.far.z": 1.0},
    # an unconditional sprite: the cool source and the roofed patch loft as much as the broad front
    "unconditional_column": {"hot1.loft": [2.0, 2.0, 0.5, 2.0]},
    # no draw: the near air at peak is the background (a picture of a column with air that never moves)
    "no_inflow": {"hot1.broad.wx": [1.0] * 4, "hot1.broad.wz": [0.0] * 4, "hot1.tracer.x": 1.0, "hot1.tracer.z": 0.0},
    # size does not matter: the small fire lofts as the broad one
    "small_same": {"hot1.loft": [2.0, 0.4, 2.0, 0]},
    # the draw never weakens: the cooled front still lofts at peak strength
    "never_cools": {"cool.loft": [2.0, 0, 0, 0]},
    # the roof does not damp the draw
    "roof_no_damp": {"hot1.roof.wx": GOOD["hot1.broad.wx"], "hot1.roof.wz": GOOD["hot1.broad.wz"]},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])

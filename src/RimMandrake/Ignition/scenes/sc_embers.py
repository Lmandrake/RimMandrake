"""Ignition scene sc_embers, bar embers: "A player sees sparks rise from fires, drift with the wind and light dry fuel only
where they land."

One weather ramp (RM_IgnitionFixture_WindScript_Ramp, toward bearing 0 = +x): true calm until +1800, the strength rising
linearly to the hard gale at +5400, the gale held after. Arms (each in its own band, downwind runs east):
  hearth    a vanilla Campfire at (8,56) with no fuel near it: the stable source through calm and the whole ramp
  front     a 12 x 24 grass field (x 4..15, z 4..27) lit along its west column at +4800, so it burns in the gale; a bare
            break x 16..18; beyond it a dry grass bank (z 4..11), a wet bank (z 12..19, RM_IgnitionFixture_SoakTwoSquare)
            and a bare inert band (z 20..27). The break is narrower than the engine proof's holding width at the ramp's
            top wind (7 cells at wind 18, design/specs/2026-12-01-ignition-ember-extreme/one_page.md), so the model
            crosses it; an 8-cell break lit at +3000 asked for a crossing the model itself rules out (repair 2026-12-03)
  heat      two grass patches lit on one tick at +5400 in the held gale: small 2 x 2 (z 32..33), big 6 x 6 (z 36..41)
  quench    a 4 x 4 grass patch (z 46..49) lit at +5600; a vanilla FirefoamPopper placed beside it at +5900 puts its fire
            out (vanilla Extinguish, radius 9.9) while its flights are aloft
  attached  a muffalo penned in granite; RM_IgnitionFixture_AttachFire sets it alight at +2400 (ordinary wind)
Samples: calm c0..c2 (+600, +1200, +1755; c2's pooled reads end at +1800); ramp r1..r6 (+2400 .. +5400, every 600) with drift reads m1..m5 halfway between; heat h0 (+5400), h1 (+5880);
quench q0 (the first 20-tick sample with the patch out, +5900..+6500), q1 (+6600); the bank at +8400.
Rows:
  staged_*              calm then gale; the hearth campfire stands at both hearth pictures; the front is broad;
                        flights were aloft over the quench area; the quench fire is out;
                        ember touch-downs happened on the wet and the inert band
  calm_sparks / calm_drifts_less / gale_longer_arcs   the calm hearth launches; its flights drift less and reach less
                        than the same hearth's in the gale
  every_window_flies    the hearth launches in every ramp window (no window where spotting is switched off)
  drift_rises / drift_smooth   mean flight drift x over the hearth rises through the ramp and no one step carries more than
                        half of the rise (a switch puts it in one step); drift_with_wind: in the gale every cell with a
                        flight drifts within one quarter (45) of the local wind
  attached_sparks       the burning muffalo's attached Fire launches flights in ordinary wind
  bank_lit_across_break / bank_ember_first / ember_lit_needs_landing   an ember lit the dry bank, before any direct spread
                        did, and every ember-lit cell had a touch-down no earlier than its lighting
  wet_unlit / inert_unlit   touch-downs on wet and nonfuel ground light nothing
  quench_flight_survives / quench_no_new_launch   touch-downs downwind of the quenched patch keep coming after it is
                        out, and nothing more launches from it
  heat_more_activity / heat_changes_reach   in the held gale the big patch launches more and reaches farther
The ratios (one half, one quarter) and the sample times are this scene's reading choices, never a mod number.
Not rows: the save-and-reload of an airborne flight (reload is not a scene verb), the cooled and the show-only flights
(no surface fixture launches a controlled flight), the absence of an ember letter (no letter read on the surface); the
pictures (shot.*) carry the arc, the glow and the touch-down.

    Staged in the bay of its scenario (dn_embers) on Ignition's quiet range by scenes/range_scenes.py; run it with
    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene <its scenario>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "embers", "sc_embers", "movingFireEnabled"
STATION = dict(size=(64, 64), margin=4)
# vanilla defs read in the game's own XML (Data/Core/Defs) on 2026-12-02: RimSage was not available in this session
VANILLA_VERIFIED = {"Fire", "Wall", "BlocksGranite", "Soil", "Muffalo", "FirefoamPopper"}

HEARTH = (8, 56)
FIELD = (4, 4, 12, 24)                               # x, z, w, h
DRY, WET, INERT = (19, 4, 8, 8), (19, 12, 8, 8), (19, 20, 8, 8)   # the bare break is x 16..18 (3 cells)
SMALL, BIG = (4, 32, 2, 2), (4, 36, 6, 6)
QPATCH = (4, 46, 4, 4)
POPPER = (6, 44)                                     # 2 south of the patch: inside the vanilla fuse radius 3
QDOWN = (8, 44, 33, 8)                               # the quench patch's landing area downwind
HDRIFT = (6, 54, 15, 5)                              # cells over and downwind of the hearth
BEAST = (52, 40)
CALM, RAMP = ("c0", "c1", "c2"), ("r1", "r2", "r3", "r4", "r5", "r6")
MIDS = ("m1", "m2", "m3", "m4", "m5")                 # drift reads halfway between ramp samples (+300 after each r1..r5)
SERIES = ("r1", "m1", "r2", "m2", "r3", "m3", "r4", "m4", "r5", "m5", "r6")   # drift_smooth reads this 11-point series
RAMP_INSTANTS = 12                                   # the ramp's pooled drift read: more flights, less scatter noise
HALF, QUARTER = 0.5, 45.0
INSTANTS, STEP = 4, 15                               # the pooled drift read of one hearth sample
STUB_A, STUB_B = (62, 1), (62, 62)


def _cells(r):
    return [(r[0] + i, r[1] + j) for j in range(r[3]) for i in range(r[2])]


def _ring(c):
    return [(c[0] + dx, c[1] + dz) for dz in (-1, 0, 1) for dx in (-1, 0, 1) if (dx, dz) != (0, 0)]


def contract():
    return K.standard_contract("sparks rise from fires, drift with the wind and light dry fuel only where they land",
                               ["stub_a", "stub_b"])


def _hearth(s, rd, p, drift, instants=None):
    """Read one hearth sample; the drift read is pooled over INSTANTS reads STEP ticks apart (a hearth's sparks live a few
    dozen ticks, so one instant often holds none: repair 2026-12-03). Returns the ticks it played."""
    rd.map_field(p + ".launched", "emberLaunchedFrom", HEARTH)
    reach = rd.map_field(p + ".reach", "emberReach", HEARTH)
    rd.map_field(p + ".strength", "windStrength")
    if not drift:
        return 0
    # the reach is the farthest latest reach over the pooled reads (one read holds one flight: repair 2026-12-03)
    far = reach["v"] if reach.get("state") == K.OK else None
    n = len(_cells(HDRIFT))
    over, dx, dz = [0.0] * n, [0.0] * n, [0.0] * n
    played = 0
    for k in range(instants or INSTANTS):
        if k:
            K.play(s, STEP)
            played += STEP
        if k:
            r = rd.map_field(p + ".reach", "emberReach", HEARTH)
            if r.get("state") == K.OK and far is not None:
                far = max(far, r["v"])
        o = rd.cells(p + ".over", "emberOver", _cells(HDRIFT))
        x = rd.cells(p + ".dx", "emberDriftX", _cells(HDRIFT))
        z = rd.cells(p + ".dz", "emberDriftZ", _cells(HDRIFT))
        if not all(r.get("state") == K.OK for r in (o, x, z)):
            return played
        for c in range(n):
            oc = o["v"][c]
            if oc > 0:
                tot = over[c] + oc
                dx[c] = (dx[c] * over[c] + x["v"][c] * oc) / tot
                dz[c] = (dz[c] * over[c] + z["v"][c] * oc) / tot
                over[c] = tot
    if far is not None:
        rd.put(p + ".reach", K.ok(far))
    rd.put(p + ".over", K.ok(over))
    rd.put(p + ".dx", K.ok(dx))
    rd.put(p + ".dz", K.ok(dz))
    return played


def _screen_twin(rd, key, rect, name):
    """The same picture from the game's on-screen frame at play zoom, for the judge; never a row. The off-screen captures
    of 2026-12-15 showed a dark square and no campfire on the hearth cell, where staged_hearth read the campfire standing."""
    try:
        rd.r[key] = K.ok(getattr(rd.s.shot(rect=rd.rect(rect), name=name, screen=True), "path", None))
    except Exception as e:
        rd.r[key] = K.unread("%s: %s" % (type(e).__name__, e))


def stage_trial(s, rd):
    grass = _cells(FIELD) + _cells(DRY) + _cells(WET) + _cells(SMALL) + _cells(BIG) + _cells(QPATCH)
    soak = [(WET[0] + 2 * i, WET[1] - 1 + 2 * j) for j in range(4) for i in range(4)]   # Soak2x2 wets dx 0..1, dz 1..2
    K.stage(s, rd, station=STATION, terrain={"ground": dict(rect=(0, 0, 64, 64), terrain="Soil")}, things={
        "stub_a": dict(thing="Wall", at=STUB_A, stuff="BlocksGranite"),
        "stub_b": dict(thing="Wall", at=STUB_B, stuff="BlocksGranite"),
        "pen": dict(thing="Wall", at=_ring(BEAST), stuff="BlocksGranite"),
        "grass": dict(thing="Plant_Grass", at=grass),
        "soak": dict(thing="RM_IgnitionFixture_SoakTwoSquare", at=soak),
        "hearth": dict(thing="Campfire", at=HEARTH),
        "script": dict(thing="RM_IgnitionFixture_WindScript_Ramp", at=(1, 62)),
    }, cast={"beast": dict(kind="Muffalo", at=BEAST)})


def read_trial(s, rd):
    done = 0
    for p, at in zip(CALM, (600, 1200, 1800 - (INSTANTS - 1) * STEP)):
        K.play(s, at - done)
        done = at
        if p == "c2":
            # c2 starts at +1755 so its pooled reads end at +1800, inside the fixture's calm; the calm is read at its
            # start (repair 2026-12-03: read after reads that began at +1800 it was +1845, past the calm)
            rd.map_field("staged.calm", "windCalm")
        done += _hearth(s, rd, p, p != "c0")
    rd.shot("shot.calm", (0, 48, 24, 16), "embers_calm_hearth")
    _screen_twin(rd, "shot.calm_screen", (0, 48, 24, 16), "embers_calm_hearth_screen")
    rd.pos("hearth.calm", "hearth")      # beside each hearth picture: does the campfire stand (rehearse5's showed none)
    for i, p in enumerate(RAMP):
        at = 2400 + 600 * i
        K.play(s, at - done)
        done = at
        done += _hearth(s, rd, p, True, RAMP_INSTANTS)
        if p == "r1":
            rd.map_field("attached.a0", "emberLaunchedAttached")
            s.act.place("RM_IgnitionFixture_AttachFire", rd.at((BEAST[0], BEAST[1] + 2)))
        if p == "r2":
            rd.map_field("attached.a1", "emberLaunchedAttached")
        if p == "r5":
            with s.act.batch() as b:
                for z in range(FIELD[1], FIELD[1] + FIELD[3]):
                    b.place("Fire", rd.at((FIELD[0], z)))
        if p == "r6":
            rd.map_field("staged.front", "frontCellCount")
            rd.shot("shot.front", (0, 0, 40, 30), "embers_front_ordinary")
        else:
            # the halfway drift read: a smooth steep law (the drift grows with a power of the strength) and a switch differ
            # only on a fine series (repair 2026-12-03: on six points the smooth law's last step carried 0.43 of the rise
            # and the scatter of two flights pushed it past one half)
            mid = at + 300
            K.play(s, mid - done)
            done = mid
            done += _hearth(s, rd, MIDS[i], True, RAMP_INSTANTS)
    rd.cells("r6.wx", "cellWindX", _cells(HDRIFT))
    rd.cells("r6.wz", "cellWindZ", _cells(HDRIFT))
    rd.shot("shot.gale", (0, 48, 24, 16), "embers_gale_hearth")
    _screen_twin(rd, "shot.gale_screen", (0, 48, 24, 16), "embers_gale_hearth_screen")
    rd.pos("hearth.gale", "hearth")
    # heat lane: matching grass, two sizes, one tick, the gale held
    rd.cells("h0.small", "emberLaunchedFrom", _cells(SMALL))
    rd.cells("h0.big", "emberLaunchedFrom", _cells(BIG))
    with s.act.batch() as b:
        for c in _cells(SMALL) + _cells(BIG):
            b.place("Fire", rd.at(c))
    K.play(s, 200)
    with s.act.batch() as b:
        for z in range(QPATCH[1], QPATCH[1] + QPATCH[3]):
            b.place("Fire", rd.at((QPATCH[0], z)))
    # the heat lane's reach: each cell's farthest latest reach over eight reads through the same 280 ticks (one read
    # holds one flight per cell; repair 2026-12-03)
    best = {}
    for k in range(8):
        K.play(s, 35)
        for key, cells in (("h1.small_reach", _cells(SMALL)), ("h1.big_reach", _cells(BIG))):
            got = rd.cells(key, "emberReach", cells)
            if got.get("state") == K.OK:
                best[key] = [max(a, b) for a, b in zip(best.get(key, got["v"]), got["v"])]
    for key, v in best.items():
        rd.put(key, K.ok(v))
    rd.cells("h1.small", "emberLaunchedFrom", _cells(SMALL))
    rd.cells("h1.big", "emberLaunchedFrom", _cells(BIG))
    # quench: flights aloft, then vanilla foam puts the patch out
    rd.cells("staged.q_aloft", "emberOver", _cells(QDOWN))
    s.act.place("FirefoamPopper", rd.at(POPPER))
    rd.shot("shot.quench", (0, 40, 44, 16), "embers_quench_aloft")
    # vanilla's proximity fuse looks every 250 ticks, then burns its wick: read the counts at the first sample with the
    # patch out, so "after it went out" starts when it went out (20-tick samples, inside one flight's time aloft)
    waited = 0
    while waited < 600:
        K.play(s, 20)
        waited += 20
        out = rd.cells("staged.q_out", "fireNow", _cells(QPATCH))
        if out.get("state") == K.OK and not any(out.get("v") or [True]):
            break
    rd.cells("q0.launched", "emberLaunchedFrom", _cells(QPATCH))
    rd.cells("q0.land", "emberLandCount", _cells(QDOWN))
    K.play(s, 720 - waited)
    rd.cells("q1.launched", "emberLaunchedFrom", _cells(QPATCH))
    rd.cells("q1.land", "emberLandCount", _cells(QDOWN))
    K.play(s, 8400 - 6600)
    for name, r in (("dry", DRY), ("wet", WET), ("inert", INERT)):
        rd.cells(name + ".lit", "litTick", _cells(r))
        rd.cells(name + ".land", "emberLandCount", _cells(r))
    rd.cells("dry.ember", "emberLitTick", _cells(DRY))
    rd.cells("dry.landtick", "emberLandTick", _cells(DRY))
    rd.cells("dry.spread", "spreadLitTick", _cells(DRY))
    rd.shot("shot.bank", (0, 0, 40, 30), "embers_bank_end")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


# ---------------------------------------------------------------- the pure half
def _drift(over, d):
    """-> the flight-weighted mean of a drift component over the cells with a flight aloft."""
    n = sum(o for o in over if o > 0)
    if n == 0:
        raise ValueError("no flight aloft over the hearth cells in this sample")
    return sum(o * x for o, x in zip(over, d) if o > 0) / float(n)


def _speed(over, dx, dz):
    return math.hypot(_drift(over, dx), _drift(over, dz))


def _ramp_drift(*a):
    """(over x n, dx x n) -> n weighted mean drifts x."""
    n = len(a) // 2
    return [_drift(o, d) for o, d in zip(a[:n], a[n:])]


def _smooth(*a):
    d = _ramp_drift(*a)
    rise = d[-1] - d[0]
    if rise <= 0:
        raise ValueError("the drift did not rise through the ramp (drift_rises reads it)")
    return max(d[i + 1] - d[i] for i in range(len(d) - 1)) <= HALF * rise


def _with_wind(over, dx, dz, wx, wz):
    seen = [(a, b, c, d) for o, a, b, c, d in zip(over, dx, dz, wx, wz) if o > 0]
    if not seen:
        raise ValueError("no flight aloft over the hearth cells in the gale sample")
    return all(K.bearing(a, b) is not None and K.bearing(c, d) is not None and
               K.ang(K.bearing(a, b), K.bearing(c, d)) <= QUARTER for a, b, c, d in seen)


def _keys(ps, name):
    return ["%s.%s" % (p, name) for p in ps]


# Rows no locked bar needs (live_plan.md, 2026-12-03; recorded on version/polish.md, "record:"): decided but not reported.
DROPPED = frozenset(['heat_changes_reach', 'quench_flight_survives', 'quench_no_new_launch', 'staged_quench_aloft', 'staged_quench_out'])


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_calm", "the weather is true calm during the calm samples", lambda c: bool(c), "staged.calm")
    R.staged("staged_gale", "the ramp ends stronger than it begins (r6 > r1 > 0)", lambda a, b: b > a > 0,
             "r1.strength", "r6.strength")
    # The hearth arm's source: the campfire stands on its cell at the calm and the gale pictures (rehearse5 of
    # 2026-12-15: both pictures showed no campfire there while the hearth rows passed; a gone campfire reads UNMEASURED).
    R.staged("staged_hearth", "the hearth campfire stands on its cell at the calm and the gale pictures",
             lambda a, b: tuple(a) == HEARTH and tuple(b) == HEARTH, "hearth.calm", "hearth.gale")
    R.staged("staged_front_broad", "the front is broad (frontCellCount >= half the 24-cell ignition line)",
             lambda f: f >= FIELD[3] // 2, "staged.front")
    R.staged("staged_quench_aloft", "flights were aloft over the quench patch's landing area when the foam was placed",
             lambda o: sum(o) > 0, "staged.q_aloft")
    R.staged("staged_quench_out", "the vanilla foam put the quench patch's fire out", lambda f: not any(f), "staged.q_out")
    R.staged("staged_wet_landings", "flights touched down on the wet bank", lambda n: sum(n) > 0, "wet.land")
    R.staged("staged_inert_landings", "flights touched down on the bare inert band", lambda n: sum(n) > 0, "inert.land")
    R.check("calm_sparks", "the calm hearth launches flights (c0 -> c2)", lambda a, b: b > a, "c0.launched", "c2.launched")
    R.check("calm_drifts_less", "calm flights over the hearth drift slower than the same hearth's gale flights",
            lambda o1, x1, z1, o2, x2, z2, o6, x6, z6: max(_speed(o1, x1, z1), _speed(o2, x2, z2)) < _speed(o6, x6, z6),
            "c1.over", "c1.dx", "c1.dz", "c2.over", "c2.dx", "c2.dz", "r6.over", "r6.dx", "r6.dz")
    R.check("gale_longer_arcs", "the hearth's latest reach in the gale exceeds its mean calm reach",
            lambda a, b, c, g: g > K.mean([a, b, c]), "c0.reach", "c1.reach", "c2.reach", "r6.reach")
    R.check("every_window_flies", "the hearth launches in every ramp window (none switched off)",
            lambda *n: all(n[i + 1] > n[i] for i in range(len(n) - 1)), "c2.launched", *_keys(RAMP, "launched"))
    R.check("drift_rises", "mean flight drift x over the hearth is higher at the gale than at the ramp's start",
            lambda *a: _ramp_drift(*a)[-1] > _ramp_drift(*a)[0], *(_keys(RAMP, "over") + _keys(RAMP, "dx")))
    R.check("drift_smooth", "no ramp step carries more than half of the drift's rise (no switch)",
            _smooth, *(_keys(SERIES, "over") + _keys(SERIES, "dx")))
    R.check("drift_with_wind", "in the gale every hearth cell with a flight drifts within one quarter of its local wind",
            _with_wind, "r6.over", "r6.dx", "r6.dz", "r6.wx", "r6.wz")
    R.check("attached_sparks", "the burning muffalo's attached Fire launches flights in ordinary wind",
            lambda a, b: b > a, "attached.a0", "attached.a1")
    R.check("bank_lit_across_break", "an ember touch-down lit the dry bank across the bare break",
            lambda e: any(t >= 0 for t in e), "dry.ember")
    R.check("bank_ember_first", "no direct spread lit the dry bank before its first ember lighting",
            lambda e, sp: all(t >= min(x for x in e if x >= 0) for t in sp if t >= 0), "dry.ember", "dry.spread")
    # Later touchdowns overwrite the recorded tick. With one touchdown, it must be the ignition itself.
    R.check("ember_lit_needs_landing", "an only touchdown coincides with ignition, and the latest cannot precede it",
            lambda e, n, lt: all((c == 1 and t == x) or (c > 1 and t >= x)
                                 for x, c, t in zip(e, n, lt) if x >= 0),
            "dry.ember", "dry.land", "dry.landtick")
    R.check("wet_unlit", "no cell of the wet bank lit", lambda l: all(t == -1 for t in l), "wet.lit")
    R.check("inert_unlit", "no fire stood on the bare inert band", lambda l: all(t == -1 for t in l), "inert.lit")
    R.check("quench_flight_survives", "touch-downs downwind of the quenched patch kept coming after its fire went out",
            lambda a, b: sum(b) > sum(a), "q0.land", "q1.land")
    R.check("quench_no_new_launch", "nothing launched from the quenched patch after it went out",
            lambda a, b: sum(b) == sum(a), "q0.launched", "q1.launched")
    R.check("heat_more_activity", "in the held gale the big patch launches more flights than the small one",
            lambda s0, b0, s1, b1: sum(b1) - sum(b0) > sum(s1) - sum(s0), "h0.small", "h0.big", "h1.small", "h1.big")
    R.check("heat_changes_reach", "in the held gale the big patch's farthest latest reach exceeds the small one's",
            lambda s, b: max(b) > max(s), "h1.small_reach", "h1.big_reach")
    return [r for r in R.rows if r["id"] not in DROPPED]


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    nd = len(_cells(HDRIFT))
    g = {"staged.calm": True, "staged.front": 18, "attached.a0": 0, "attached.a1": 4,
         "hearth.calm": list(HEARTH), "hearth.gale": list(HEARTH)}
    launched = 0
    for i, p in enumerate(CALM + RAMP):
        launched += 3 + i
        drift = 0.0 if p in CALM else 0.02 * i
        g.update({p + ".launched": launched, p + ".reach": 2.0 if p in CALM else 2.0 + 1.5 * i,
                  p + ".strength": 0.0 if p in CALM else 0.3 * (i - 2)})
        if p != "c0":
            g[p + ".over"] = [1 if k % 4 == 0 else 0 for k in range(nd)]
            g[p + ".dx"] = [drift + 0.001] * nd
            g[p + ".dz"] = [0.0005] * nd
    for i, p in enumerate(MIDS):
        g[p + ".over"] = [1 if k % 4 == 0 else 0 for k in range(nd)]
        g[p + ".dx"] = [0.02 * (i + 3.5) + 0.001] * nd
        g[p + ".dz"] = [0.0005] * nd
    g["r6.wx"], g["r6.wz"] = [1.0] * nd, [0.02] * nd
    ns, nb = len(_cells(SMALL)), len(_cells(BIG))
    g.update({"h0.small": [0] * ns, "h0.big": [0] * nb, "h1.small": [1] * ns, "h1.big": [2] * nb,
              "h1.small_reach": [3.0] * ns, "h1.big_reach": [7.0] * nb})
    nq, nl = len(_cells(QPATCH)), len(_cells(QDOWN))
    g.update({"q0.launched": [3] * nq, "q1.launched": [3] * nq, "q0.land": [0] * nl,
              "q1.land": [1 if k % 5 == 0 else 0 for k in range(nl)], "staged.q_aloft": [1] + [0] * (nl - 1),
              "staged.q_out": [False] * nq})
    n = len(_cells(DRY))
    ember = [-1] * n
    ember[3] = 5000
    g.update({"dry.ember": ember, "dry.land": [1 if t >= 0 else 0 for t in ember],
              "dry.landtick": [5000 if t >= 0 else -1 for t in ember],
              "dry.spread": [-1 if t >= 0 else 5300 for t in ember], "dry.lit": [5000 if t >= 0 else 5300 for t in ember],
              "wet.lit": [-1] * n, "wet.land": [1] + [0] * (n - 1), "inert.lit": [-1] * n, "inert.land": [2] + [0] * (n - 1)})
    return g


GOOD = _good()
_nd = len(_cells(HDRIFT))
PLANTS = {
    # an always-draw toggle that fails in ordinary wind: the attached Fire and the breezy hearth launch nothing
    "toggle_fails_ordinary": {"attached.a1": 0, "r2.launched": GOOD["r1.launched"], "r3.launched": GOOD["r1.launched"]},
    # a switch turns spotting on abruptly: no drift until r4, then all of it
    "switch_spotting": {"r2.dx": [0.021] * _nd, "r3.dx": [0.021] * _nd, "m1.dx": [0.021] * _nd, "m2.dx": [0.021] * _nd,
                        "m3.dx": [0.021] * _nd, "r4.dx": [0.1] * _nd},
    # ignition divorced from the actual landings: a lit cell no flight touched
    "divorced_ignition": {"dry.land": [0] * len(_cells(DRY))},
    # a wet landing lights
    "wet_lights": {"wet.lit": [6000] + [-1] * (len(_cells(WET)) - 1)},
    # heat has no effect with wind held
    "heat_no_effect": {"h1.big": [4] + [0] * (len(_cells(BIG)) - 1), "h1.big_reach": [3.0] * len(_cells(BIG)),
                       "h1.small": [1] * len(_cells(SMALL))},
    # flights that ignore the air: the gale drift runs against the local wind
    "drift_against_wind": {"r6.dx": [-0.101] * _nd},
    # calm sparks fly as far as the gale's
    "calm_far": {"c0.reach": 15.0, "c1.reach": 15.0, "c2.reach": 15.0},
}

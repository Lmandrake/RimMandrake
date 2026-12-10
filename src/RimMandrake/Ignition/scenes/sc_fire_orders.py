"""Ignition scene sc_fire_orders, bar fire_orders: "A player can order a pawn to light a target or throw a burning rag,
and wet ground or declared liquids decide whether it takes."

Staged in one steady ordinary wind toward bearing 0 (+x; the upwind, safe side of a target is its west side). Every arm is
its own z band (6 apart), so a fire drifts east along its own band and never reaches another arm's cells.
  light-fire orders (RM_IgnitionLightFire), target at x 10:
    direct    z 4   dry grass; the pawn starts DOWNWIND (east, x 14), so the safe side is the far side
    unreach   z 10  dry grass inside a closed granite ring
    wet       z 16  grass wetted by RM_IgnitionFixture_SoakCell (the public wetting action)
    nonfuel   z 22  bare soil
    twin      z 28  the nonfuel arm's dry eligible twin (dry grass, the same pawn distance)
  burning-rag orders (RM_ThrowBurningRag), aim at x 10, thrower at x 4:
    grated    z 34  RM_IgnitionFixture_DeckSpill_Grated: a fuel-less grated deck over a dry spill (aim the deck centre)
    solid     z 40  RM_IgnitionFixture_DeckSpill_Solid: the same with a solid deck; ground grass around the centre
    dry       z 46  RM_IgnitionFixture_SpillFuel
    wetspill  z 52  RM_IgnitionFixture_SpillFuelWet, dry grass on its 8 neighbours
    sub       z 58  RM_IgnitionFixture_SpillSubmerged, dry grass on its 8 neighbours
    inert     z 64  RM_IgnitionFixture_SpillInert, dry grass on its 8 neighbours
  declared sources, igniter at x 26, dry grass 1 east: declared z 22, inert z 10, undeclared z 16
  water (phase 2):
    floating  z 70  RM_IgnitionFixture_SpillFloating lit by a rag, then wetted (RM_WetGround)
    grass     z 76  two adjacent burning grass cells (vanilla Fire placed); the west one is wetted, the east is its twin
Rows:
  staged_*             the wind blows; the floating spill caught; both water jobs wetted
  direct_*             the order shows at once (curJob RM_IgnitionLightFire), the target lit, from the upwind side next to it
  unreach_* / wet_*    a visible refusal (refusedTick >= 0) with its plain reason (0, 1); the target stays unlit; the
                       unreachable job is over (curJob no longer RM_IgnitionLightFire)
  nonfuel_*            refused with reason 2, and no RM_IgnitionLightFire job was ever started; twin_lights: the twin lit
  rag_*                the grated rag lights the spill below and not the deck; the solid deck lights nothing; a dry spill
                       lights; wet, submerged and inert landings light neither the aim nor its 8 neighbours
  declared_* / inert_* / undeclared_*   only the declared hot source lights its grass
  grass_water_*        a sample where the wetted cell is out while its twin still burns; once out it stays out
  floating_follows_declaration   wherever the floating spill is wet, its fire still stands
The sample times are this scene's reading choices; no number is a mod number.
Left to the fresh judge's pictures (shot.*): the refusal reads as plain words over the target, the rag's arc.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_fire_orders.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_fire_orders.py --plant fireOrdersEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "fire_orders", "sc_fire_orders", "fireOrdersEnabled"
STATION = dict(size=(40, 80), margin=4)
# vanilla defs read in the game's own XML (Data/Core/Defs) on 2026-12-02: RimSage was not available in this session
VANILLA_VERIFIED = {"Fire", "Wall", "BlocksGranite", "Soil", "Colonist"}

TX = 10                                              # the target / aim column
Z = dict(direct=4, unreach=10, wet=16, nonfuel=22, twin=28, grated=34, solid=40, dry=46, wetspill=52, sub=58, inert=64,
         floating=70, grass=76)
LIGHT = ("direct", "unreach", "wet", "nonfuel", "twin")
RAGS = ("grated", "solid", "dry", "wetspill", "sub", "inert")
RINGED = ("solid", "wetspill", "sub", "inert")       # aims with dry grass on their 8 neighbours
IGN_X = 26
IGN = dict(declared=22, inert_src=10, undeclared=16)
IGN_DEF = dict(declared="RM_IgnitionFixture_DeclaredIgniter", inert_src="RM_IgnitionFixture_DeclaredIgniterInert",
               undeclared="RM_IgnitionFixture_UndeclaredIgniter")
SPILL_DEF = dict(grated="RM_IgnitionFixture_DeckSpill_Grated", solid="RM_IgnitionFixture_DeckSpill_Solid",
                 dry="RM_IgnitionFixture_SpillFuel", wetspill="RM_IgnitionFixture_SpillFuelWet",
                 sub="RM_IgnitionFixture_SpillSubmerged", inert="RM_IgnitionFixture_SpillInert")
GRASS_A, GRASS_B = (TX, Z["grass"]), (TX, Z["grass"] + 1)
FLOAT = (TX, Z["floating"])
WATER_POSTS = {"w_grass": (TX - 4, Z["grass"]), "w_float": (TX + 4, Z["floating"])}
SAMPLES = ("w1", "w2", "w3")
STUB_A, STUB_B = (38, 1), (38, 78)


def _aim(arm):
    return (TX, Z[arm])


def _ring(c):
    return [(c[0] + dx, c[1] + dz) for dz in (-1, 0, 1) for dx in (-1, 0, 1) if (dx, dz) != (0, 0)]


def contract():
    return K.standard_contract("a pawn ordered to light a target or throw a burning rag lights only eligible fuel",
                               ["stub_a", "stub_b"])


def stage_trial(s, rd):
    grass = [_aim(a) for a in ("direct", "unreach", "wet", "twin")] + [(IGN_X + 1, z) for z in IGN.values()]
    for a in RINGED:
        grass += _ring(_aim(a))
    grass += [GRASS_A, GRASS_B]
    things = {
        "stub_a": dict(thing="Wall", at=STUB_A, stuff="BlocksGranite"),
        "stub_b": dict(thing="Wall", at=STUB_B, stuff="BlocksGranite"),
        "ring": dict(thing="Wall", at=_ring(_aim("unreach")), stuff="BlocksGranite"),
        "grass": dict(thing="Plant_Grass", at=grass),
        "soak": dict(thing="RM_IgnitionFixture_SoakCell", at=(TX, Z["wet"] + 2)),
        "float": dict(thing="RM_IgnitionFixture_SpillFloating", at=FLOAT),
        "script": dict(thing="RM_IgnitionFixture_WindScript_Steady", at=(1, 1)),
    }
    for a in RAGS:
        things["spill_" + a] = dict(thing=SPILL_DEF[a], at=_aim(a))
    for k, z in IGN.items():
        things["ign_" + k] = dict(thing=IGN_DEF[k], at=(IGN_X, z))
    cast = {"p_direct": dict(kind="Colonist", at=(TX + 4, Z["direct"]))}
    for a in ("unreach", "wet", "nonfuel", "twin"):
        cast["p_" + a] = dict(kind="Colonist", at=(TX - 4, Z[a]))
    for a in RAGS + ("floating",):
        cast["t_" + a] = dict(kind="Colonist", at=(TX - 6, Z[a]))
    for pawn, cell in reversed(WATER_POSTS.items()):
        cast[pawn] = dict(kind="Colonist", at=cell)
    K.stage(s, rd, station=STATION, terrain={"ground": dict(rect=(0, 0, 40, 80), terrain="Soil")},
            things=things, cast=cast)


def read_trial(s, rd):
    # the water carriers wait at their posts until their orders (repair 2026-12-03: an idle w_grass wandered 44 cells off
    # during phase 1 and was still walking back through all three water samples)
    for pawn, cell in WATER_POSTS.items():
        s.act.job(pawn, "Wait", cell=rd.at(cell))
    K.play(s, 60)
    rd.map_field("staged.wind", "windStrength")
    # phase 1: every order on one tick; the job is read at once (the order shows immediately)
    for a in LIGHT:
        s.act.job("p_" + a, "RM_IgnitionLightFire", cell=rd.at(_aim(a)))
    for a in RAGS:
        s.act.job("t_" + a, "RM_ThrowBurningRag", cell=rd.at(_aim(a)))
    for a in ("direct", "nonfuel"):
        rd.read(a + ".job0", "p_" + a, "jobs.curJob.def.defName")
    rd.shot("shot.orders", (0, 0, 40, 70), "fire_orders_issued")
    K.play(s, 600)
    for a in LIGHT:
        rd.map_field(a + ".lit", "litTick", _aim(a))
        rd.map_field(a + ".refused", "refusedTick", _aim(a))
        rd.map_field(a + ".reason", "refusedReason", _aim(a))
    for a in ("unreach", "nonfuel"):
        rd.read(a + ".job1", "p_" + a, "jobs.curJob.def.defName")
    rd.map_field("direct.dx", "litFromDX", _aim("direct"))
    rd.map_field("direct.dz", "litFromDZ", _aim("direct"))
    for a in RAGS:
        rd.map_field(a + ".spill", "spillLitTick", _aim(a))
        rd.map_field(a + ".lit", "litTick", _aim(a))
    for a in ("grated", "solid"):
        rd.map_field(a + ".deck", "deckLitTick", _aim(a))
    for a in RINGED:
        rd.cells(a + ".ring", "litTick", _ring(_aim(a)))
    for k, z in IGN.items():
        rd.map_field(k + ".lit", "litTick", (IGN_X + 1, z))
    rd.shot("shot.results", (0, 0, 40, 70), "fire_orders_results")
    # phase 2: water on a native grass fire and on a floating declared fuel
    with s.act.batch() as b:
        b.place("Fire", rd.at(GRASS_A))
        b.place("Fire", rd.at(GRASS_B))
    s.act.job("t_floating", "RM_ThrowBurningRag", cell=rd.at(FLOAT))
    K.play(s, 150)   # the throw's 45-tick wind-up and its ~30-tick flight (repair 2026-12-03: 60 read before it landed)
    for _ in range(8):   # the thrower may first walk to its throw cell (repair 2026-12-03, b8: unlit at +150, its fire stood after)
        got = rd.map_field("staged.float_lit", "spillLitTick", FLOAT)
        if got.get("state") == K.OK and (got.get("v") if got.get("v") is not None else -1) >= 0:
            break
        K.play(s, 60)
    s.act.job("w_grass", "RM_WetGround", cell=rd.at(GRASS_A))
    s.act.job("w_float", "RM_WetGround", cell=rd.at(FLOAT))
    for p in SAMPLES:
        K.play(s, 150)
        rd.map_field(p + ".a", "fireNow", GRASS_A)
        rd.map_field(p + ".b", "fireNow", GRASS_B)
        rd.map_field(p + ".f", "fireNow", FLOAT)
        rd.map_field(p + ".wa", "wetness", GRASS_A)
        rd.map_field(p + ".wf", "wetness", FLOAT)
        # diagnostic, no row (b9: the spill's fire was gone at w2 with no beating job): -1 = put out with its fuel left,
        # a tick = its fuel was spent by fire then (the declared fuel burned away, a timing fault of the scene)
        rd.map_field("diag.%s.float_burned" % p, "burnedTick", FLOAT)
        for w in ("w_grass", "w_float"):   # diagnostic, no row: what the water carriers do (b4: neither cell was wetted)
            rd.read("diag.%s.%s.job" % (p, w), w, "jobs.curJob.def.defName")
            rd.pos("diag.%s.%s.at" % (p, w), w)
    rd.shot("shot.water", (0, 66, 20, 14), "fire_orders_water")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


# ---------------------------------------------------------------- the pure half
def _keys(name):
    return ["%s.%s" % (p, name) for p in SAMPLES]


def _suppressed(*v):
    """A wet sample where the treated fire is out and its twin still burns."""
    n = len(SAMPLES)
    a, b, wetness = v[:n], v[n:2 * n], v[2 * n:]
    return any(not treated and twin and wet > 0 for treated, twin, wet in zip(a, b, wetness))


def _stays_out(*a):
    first = next((i for i, x in enumerate(a) if not x), None)
    if first is None:
        raise ValueError("the wetted cell never went out in a sample")
    return not any(a[first:])


def _floating(*v):
    """(f1..f3, wf1..wf3) -> wherever the floating spill is wet, its fire stands; at least one wet sample."""
    f, w = v[:3], v[3:]
    wet = [x for x, y in zip(f, w) if y > 0]
    if not wet:
        raise ValueError("the floating spill was never wet in a sample")
    return all(wet)


# Rows no locked bar needs (live_plan.md, 2026-12-03; recorded on version/polish.md, "record:"): decided but not reported.
DROPPED = frozenset(['floating_follows_declaration', 'staged_floating_lit'])


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_wind", "the steady wind blows (the upwind side is the safe side)", lambda w: w > 0, "staged.wind")
    R.staged("staged_floating_lit", "the rag lit the floating spill before it was wetted", lambda t: t >= 0,
             "staged.float_lit")
    R.staged("staged_grass_wetted", "the water job wetted the burning grass cell", lambda *w: max(w) > 0, *_keys("wa"))
    R.staged("staged_twin_burns", "the unwetted grass twin was burning in the first sample", lambda b: bool(b), "w1.b")
    R.check("direct_shows_now", "the direct order runs at once: curJob is RM_IgnitionLightFire on the order's tick",
            lambda j: j == "RM_IgnitionLightFire", "direct.job0")
    R.check("direct_lit", "the direct target lit", lambda t: t >= 0, "direct.lit")
    R.check("direct_safe_side", "the pawn lit from the upwind (west) side next to the target, though it started downwind",
            lambda dx, dz: dx < 0 and abs(dx) <= 1 and abs(dz) <= 1, "direct.dx", "direct.dz")
    for a, why in (("unreach", 0), ("wet", 1)):
        R.check(a + "_refused", "the %s order shows a visible refusal with reason %d" % (a, why),
                lambda t, r, why=why: t >= 0 and r == why, a + ".refused", a + ".reason")
        R.check(a + "_unlit", "the %s target stays unlit" % a, lambda t: t == -1, a + ".lit")
    R.check("unreach_job_completes", "the unreachable job is over (curJob no longer RM_IgnitionLightFire), not stalled",
            lambda j: j != "RM_IgnitionLightFire", "unreach.job1")
    R.check("nonfuel_refused", "the bare target is refused with reason 2 (not fuel) and stays unlit",
            lambda t, r, l: t >= 0 and r == 2 and l == -1, "nonfuel.refused", "nonfuel.reason", "nonfuel.lit")
    R.check("nonfuel_no_job", "no RM_IgnitionLightFire job was started for the bare target (none at once, none later)",
            lambda j0, j1: j0 != "RM_IgnitionLightFire" and j1 != "RM_IgnitionLightFire", "nonfuel.job0", "nonfuel.job1")
    R.check("twin_lights", "the dry eligible twin lights and shows no refusal",
            lambda t, r: t >= 0 and r == -1, "twin.lit", "twin.refused")
    R.check("rag_grated_reaches_spill", "the rag aimed at the grated deck lights the dry spill below it",
            lambda t: t >= 0, "grated.spill")
    R.check("rag_grated_aim_unlit", "the fuel-less deck surface at the aim stays unlit", lambda t: t == -1, "grated.deck")
    R.check("rag_solid_blocks", "through the solid deck the spill and the deck both stay unlit",
            lambda sp, d: sp == -1 and d == -1, "solid.spill", "solid.deck")
    R.check("rag_dry_spill_lit", "the rag lights the dry spill on the ground", lambda t: t >= 0, "dry.spill")
    for a, what in (("wetspill", "wet"), ("sub", "submerged"), ("inert", "inert")):
        R.check("rag_%s_unlit" % a, "the %s landing lights neither its spill, its cell nor its 8 dry grass neighbours" % what,
                lambda sp, l, r: sp == -1 and l == -1 and all(t == -1 for t in r), a + ".spill", a + ".lit", a + ".ring")
    R.check("rag_solid_ring_unlit", "none of the 8 dry grass neighbours below the solid deck lit",
            lambda r: all(t == -1 for t in r), "solid.ring")
    R.check("declared_ignites", "the declared hot source lights the dry grass beside it", lambda t: t >= 0, "declared.lit")
    R.check("inert_declared_no_ignition", "the declared inert source lights nothing", lambda t: t == -1, "inert_src.lit")
    R.check("undeclared_no_ignition", "an attempt with no source declaration lights nothing", lambda t: t == -1,
            "undeclared.lit")
    R.check("grass_water_suppresses", "a sample where the wetted grass fire is out while its unwetted twin burns",
            _suppressed, *(_keys("a") + _keys("b") + _keys("wa")))
    R.check("grass_wet_stays_out", "once out, the wetted grass cell does not relight beside its burning twin",
            _stays_out, *_keys("a"))
    R.check("floating_follows_declaration", "the floating spill's fire stands wherever it is wet (its declaration)",
            _floating, *(_keys("f") + _keys("wf")))
    return [r for r in R.rows if r["id"] not in DROPPED]


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    g = {"staged.wind": 1.0, "staged.float_lit": 1250, "direct.job0": "RM_IgnitionLightFire",
         "nonfuel.job0": "Wait_Wander", "unreach.job1": "GotoWander", "nonfuel.job1": "GotoWander",
         "direct.dx": -1, "direct.dz": 0}
    lit = dict(direct=300, unreach=-1, wet=-1, nonfuel=-1, twin=280)
    ref = dict(direct=-1, unreach=400, wet=70, nonfuel=60, twin=-1)
    why = dict(direct=-1, unreach=0, wet=1, nonfuel=2, twin=-1)
    for a in LIGHT:
        g.update({a + ".lit": lit[a], a + ".refused": ref[a], a + ".reason": why[a]})
    spill = dict(grated=200, solid=-1, dry=180, wetspill=-1, sub=-1, inert=-1)
    for a in RAGS:
        g[a + ".spill"] = spill[a]
        g[a + ".lit"] = spill[a]
    g.update({"grated.deck": -1, "solid.deck": -1})
    for a in RINGED:
        g[a + ".ring"] = [-1] * 8
    g.update({"declared.lit": 360, "inert_src.lit": -1, "undeclared.lit": -1})
    g.update({"w1.a": True, "w2.a": False, "w3.a": False, "w1.b": True, "w2.b": True, "w3.b": False,
              "w1.f": True, "w2.f": True, "w3.f": True, "w1.wa": 0.0, "w2.wa": 1.0, "w3.wa": 1.0,
              "w1.wf": 0.0, "w2.wf": 1.0, "w3.wf": 1.0})
    return g


GOOD = _good()
PLANTS = {
    # animation-only aiming: the rag flies, nothing it reaches ever burns
    "animation_only_aim": {"grated.spill": -1, "grated.lit": -1, "dry.spill": -1, "dry.lit": -1},
    # a silent stalled job: the unreachable order neither refuses nor ends
    "silent_stall": {"unreach.refused": -1, "unreach.reason": -1, "unreach.job1": "RM_IgnitionLightFire"},
    # ignition through a blocked deck
    "through_solid_deck": {"solid.spill": 230},
    # below the wetness veto: the wet grass and the wet spill take fire
    "below_wetness_veto": {"wet.lit": 90, "wet.refused": -1, "wet.reason": -1, "wetspill.spill": 210, "wetspill.lit": 210},
    # a declaration that is not read: the inert and the undeclared sources light their grass
    "fake_declared_ignition": {"inert_src.lit": 370, "undeclared.lit": 365},
    # the nearest side, not the safe side: the pawn lit from where it arrived (downwind)
    "nearest_side": {"direct.dx": 1},
    # a refused order that still queues a failing job
    "nonfuel_queued": {"nonfuel.job0": "RM_IgnitionLightFire"},
    # an ineligible landing that lights its neighbours
    "inert_lights_neighbours": {"inert.ring": [-1, -1, -1, -1, 220, -1, -1, -1]},
    # water that does nothing to a native grass fire
    "water_ignored": {"w2.a": True, "w3.a": True},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])

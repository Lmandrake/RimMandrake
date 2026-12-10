"""Ignition scene sc_hot_wall, bar hot_wall: "A player can see a fierce fire heat the far face of a stone or metal wall
enough to endanger nearby pawns or light fuel against the wall."

Staged: two matched sealed wall runs, granite blocks (stone) and plasteel (metal: vanilla fire cannot take it, so a metal
result is conduction, never the wall burning), nine cells long on one line (x 12). On the near side (east) three oak trees
stand against the middle three cells of each run (Ignition's wood fuel, a long burn); two colonists light them with the mod's own light-fire order
(RM_IgnitionLightFire). The weather is RM_IgnitionFixture_WindScript_Steady (toward +x), so the far side (west) is UPWIND: smoke or
flame that reaches it went through the wall, not round it. On the far side: a colonist held at the stone run's face (the
near pawn), wood logs touching each run's far face, a wood-log stack five cells off the wall (distant fuel), a colonist
nine cells off (the distant foil). RM_IgnitionFixture_OutsideHome keeps the station out of the home area, so no colonist
beats the near fire (vanilla fights fires only in the home area; repair 2026-12-03, dn_steady_works pass 2: lighter_metal
beat its own fire out at +207..+240 after the order, and the dense map's other colonists beat the stone fires 94
times from +394). The mild control: a third granite run with a campfire two cells east of it (mild
near-side heat) and a wood-log stack touching its far face. Four samples: pre (before lighting), early (+120 after the
order), hot (+2500), cool (+30000: the near fuel is spent).
Rows (each a clause of the scene's expect or control):
  staged_*             the near fire burns at the hot sample and is out at the cool sample (sourceHeat at the near fuel), the
                       campfire has fuel, the near pawn still stands at the wall face (within one cell)
  far_heat_<wall>      the far face of each run is warmer at the hot sample than before lighting (stone AND metal)
  heat_builds_<wall>   conducted over time: the far face is cooler at the early sample than at the hot sample (not instant)
  heat_bounded_<wall>  the far-face heat stays inside the surface's 0..100 range (not unlimited)
  cue_local_<wall>     the hot-face cue shows at the heated middle cell and is weaker at the run's end cell (three cells past
                       the fuel: a scene choice, beyond the near fire's reach along the wall)
  near_pawn_distress   the near pawn receives radiant wall heat and wall-caused heat stress at the hot sample
  foil_safe            the distant foil receives no radiant heat and no stress
  touch_fuel_lit       sustained heat lit fuel touching a far face (the bar's "or": either run is enough)
  distant_unlit        the distant fuel is neither lit by the wall nor burned
  mild_no_danger       the mild near-side heat warms its far face less than the stone run's fire and lights nothing
  cools_<wall>         at the cool sample the far-face heat and the cue are below one tenth of the hot sample's (a scene
                       choice: "recede" read as an order of magnitude)
  no_stress_after      the near pawn carries no wall-caused stress at the cool sample
  wall_intact_<wall>   the run's middle cell has the same hit points at the cool sample as before lighting
  sealed_far_air       head-height smoke on the far side, at the last poll before either touch log lit (polled every 300
                       ticks from +900 to +2400 while the near fire burns), is no more than before lighting (no air leak;
                       repair 2026-12-03: the hot sample read the lit touch log's own smoke, 0.08-0.23 at b9)
Left to the fresh judge's look (shots): that the cue is a local glow and the far side shows no smoke or flame. Left to the
offline kernel suites: the conduction rate and the radiant falloff numbers (the mod's tuning, never a bar here).

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_hot_wall.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_hot_wall.py --plant hotWallsEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "hot_wall", "sc_hot_wall", "hotWallsEnabled"
STATION = dict(size=(30, 27), margin=4)
# vanilla defs this scene stages, each read in the game's own Data/*/Defs XML on 2026-12-02 (RimSage was not available):
# Wall (stuffCategories Metallic/Woody/Stony), BlocksGranite and Plasteel (stuff), WoodLog (item), Colonist (PawnKindDef),
# Wait (JobDef, Core JobDefs/Jobs_Misc.xml)
VANILLA_VERIFIED = {"Wall", "BlocksGranite", "Plasteel", "WoodLog", "Colonist", "Wait", "Plant_TreeOak"}
WALL_X = 12
RUNS = {"stone": ("BlocksGranite", 1), "metal": ("Plasteel", 12)}   # run -> (stuff, first z); each run is 9 cells
MID, END = 5, 1                     # offsets inside a run: the heated middle cell and the end cell three past the fuel
FUEL_DZ = (4, 5, 6)                 # the near fuel lies against these offsets
MILD_Z = 23                         # the mild run: z 23..25
CAMPFIRE = (14, 24)
NEAR_PAWN, FOIL = (11, 4), (3, 14)
TOUCH = {"stone": (11, 6), "metal": (11, 17)}
DISTANT, MILD_FUEL = (7, 5), (11, 24)
# far-side air readers three cells off each run's touch fuel (repair 2026-12-03, b8: the reader at (10, 16) stood diagonal
# to the metal run's touch log, which the wall's heat lit at +2220 as the bar wants, and read that fire's own smoke 0.027)
FAR_AIR = [(11, 3), (10, 3), (11, 14), (10, 14)]
# cool at +30000: the three trees light one another in turn and each burns the wood fuel's whole time (b5 read: all three
# still burning at +15000; repair 2026-12-03)
PHASES = (("early", 120), ("hot", 2500), ("cool", 30000))
POLLS = (900, 1200, 1500, 1800, 2100, 2400)   # far-air polls while the near fire burns and before the hot sample
LIGHTERS = {"stone": (16, 5), "metal": (16, 16)}
# OutsideHome (41 x 41 centred, the fixture def): from (19, 13) it covers station x -1..39, z -7..33, so the whole 30 x 27
# station, and it stays outside the shots (x 2..17); in dn_steady_works the nearest other member starts 54 cells east
HOME_CLEAR = (19, 13)
HOLD_LIGHTERS = 300                 # ticks after the order: both near fires were lit at +207 and +224 (b4 read), and a free
                                    # lighter put its fire out before +900 (repair 2026-12-03)


def _cell(run, dz, x=WALL_X):
    return (x, RUNS[run][1] + dz)


def contract():
    return K.standard_contract("fire heat passes through stone and metal walls over time and recedes",
                               ["stone[%d]" % MID, "metal[%d]" % MID, "mild[1]"])


def stage_trial(s, rd):
    things = {
        "wind": dict(thing="RM_IgnitionFixture_WindScript_Steady", at=(1, 1)),
        "mild": dict(thing="Wall", stuff="BlocksGranite", at=[(WALL_X, MILD_Z + i) for i in range(3)]),
        "campfire": dict(thing="Campfire", at=CAMPFIRE),
        "touch_stone": dict(thing="WoodLog", at=TOUCH["stone"]),
        "touch_metal": dict(thing="WoodLog", at=TOUCH["metal"]),
        "distant": dict(thing="WoodLog", at=DISTANT),
        "mild_fuel": dict(thing="WoodLog", at=MILD_FUEL),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=HOME_CLEAR),
    }
    for run, (stuff, z0) in RUNS.items():
        things[run] = dict(thing="Wall", stuff=stuff, at=[(WALL_X, z0 + i) for i in range(9)])
        # the near fuel is three trees (Ignition's wood fuel, a long burn): one placed wood log burned out before the hot
        # sample (repair 2026-12-03: sourceHeat 0 at +2500, far heat 1.4 / 3.9 of 100)
        things["fuel_" + run] = dict(thing="Plant_TreeOak", at=[_cell(run, dz, WALL_X + 1) for dz in FUEL_DZ])
    K.stage(s, rd, station=STATION, things=things, cast={
        "near": dict(kind="Colonist", at=NEAR_PAWN), "foil": dict(kind="Colonist", at=FOIL),
        "lighter_stone": dict(kind="Colonist", at=LIGHTERS["stone"]), "lighter_metal": dict(kind="Colonist", at=LIGHTERS["metal"]),
    })


def read_trial(s, rd):
    for who, at in (("near", NEAR_PAWN), ("foil", FOIL)):
        s.act.job(who, "Wait", cell=rd.at(at))
    K.play(s, 60)
    _sample(rd, "pre")
    for run in RUNS:
        rd.read("pre.%s.hp" % run, "%s[%d]" % (run, MID), "HitPoints")
    rd.read("staged.campfire_fuel", "campfire", "comp<CompRefuelable>.fuel")
    for run in RUNS:
        s.act.job("lighter_" + run, "RM_IgnitionLightFire", cell=rd.at(_cell(run, MID, WALL_X + 1)))
    done = 0
    for phase, at in PHASES:
        if done < HOLD_LIGHTERS <= at:
            # the lighters have lit their fires; hold them where they started (home_clear already keeps every colonist from
            # beating the near fire; the hold keeps the lighters still, away from the fire)
            K.play(s, HOLD_LIGHTERS - done)
            done = HOLD_LIGHTERS
            for run, cell in LIGHTERS.items():
                rd.cells("held.%s.lit" % run, "litTick", [_cell(run, dz, WALL_X + 1) for dz in FUEL_DZ])
                s.act.job("lighter_" + run, "Wait", cell=rd.at(cell))
        for k, pt in enumerate(POLLS):
            if done < pt <= at:
                K.play(s, pt - done)
                done = pt
                rd.cells("poll.%d.far_air" % k, "smokeHead", FAR_AIR)
                for run in RUNS:
                    rd.map_field("poll.%d.%s_lit" % (k, run), "wallLitTick", TOUCH[run])
        K.play(s, at - done)
        done = at
        for who, cell in (("near", NEAR_PAWN), ("foil", FOIL)):
            s.act.job(who, "Wait", cell=rd.at(cell))
        _sample(rd, phase)
        rd.shot("shot." + phase, (2, 0, 16, 27), "hot_wall_" + phase)
    for run in RUNS:
        rd.read("cool.%s.hp" % run, "%s[%d]" % (run, MID), "HitPoints")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def _sample(rd, ph):
    for run in RUNS:
        rd.map_field("%s.%s.far" % (ph, run), "wallFarHeat", _cell(run, MID))
        rd.map_field("%s.%s.cue" % (ph, run), "wallHotCue", _cell(run, MID))
        rd.map_field("%s.%s.cue_end" % (ph, run), "wallHotCue", _cell(run, END))
        rd.cells("%s.%s.fire" % (ph, run), "sourceHeat", [_cell(run, dz, WALL_X + 1) for dz in FUEL_DZ])
        rd.map_field("%s.%s.touch_lit" % (ph, run), "wallLitTick", TOUCH[run])
    rd.map_field(ph + ".mild.far", "wallFarHeat", (WALL_X, MILD_Z + 1))
    rd.map_field(ph + ".mild_fuel.lit", "wallLitTick", MILD_FUEL)
    rd.map_field(ph + ".distant.lit", "wallLitTick", DISTANT)
    rd.map_field(ph + ".distant.burned", "burnedTick", DISTANT)
    rd.cells(ph + ".far_air", "smokeHead", FAR_AIR)
    rd.pos(ph + ".near.pos", "near")
    for who in ("near", "foil"):
        rd.read("%s.%s.radiant" % (ph, who), who, S.comp("RM_CompHeatExposure", "radiant"))
        rd.read("%s.%s.stress" % (ph, who), who, S.comp("RM_CompHeatExposure", "stress"))


# Rows no locked bar needs (live_plan.md, 2026-12-03; recorded on version/polish.md, "record:"): decided but not reported.
DROPPED = frozenset(['sealed_far_air'])


def decide(readings):
    R = K.Rows(readings)
    for run in RUNS:
        R.staged("staged_fire_%s" % run, "the near fire against the %s run burns at the hot sample" % run,
                 lambda h: max(h) > 0, "hot.%s.fire" % run)
        R.staged("staged_out_%s" % run, "the near fire against the %s run is out at the cool sample" % run,
                 lambda c: max(c) == 0, "cool.%s.fire" % run)
    R.staged("staged_campfire", "the mild control's campfire has fuel", lambda f: f > 0, "staged.campfire_fuel")
    R.staged("staged_near_at_wall", "the near pawn still stands at the stone run's face (within one cell)",
             lambda p: max(abs(a - b) for a, b in zip(p, NEAR_PAWN)) <= 1, "hot.near.pos")
    for run in RUNS:
        R.check("far_heat_" + run, "the %s run's far face is warmer at the hot sample than before lighting" % run,
                lambda h, p: h > p, "hot.%s.far" % run, "pre.%s.far" % run)
        R.check("heat_builds_" + run, "heat crosses the %s run over time (early far face cooler than hot)" % run,
                lambda e, h: e < h, "early.%s.far" % run, "hot.%s.far" % run)
        R.check("heat_bounded_" + run, "the %s run's far-face heat stays inside 0..100" % run,
                lambda *h: all(0 <= x <= 100 for x in h), *["%s.%s.far" % (ph, run) for ph in ("pre", "early", "hot", "cool")])
        R.check("cue_local_" + run, "the %s run shows the hot-face cue at its heated middle, weaker at its end" % run,
                lambda c, e: c > 0 and e < c, "hot.%s.cue" % run, "hot.%s.cue_end" % run)
        R.check("cools_" + run, "the %s run's far-face heat and cue recede below one tenth once the fire is out" % run,
                lambda fh, fc, ch, cc: fc < fh / 10.0 and cc < ch / 10.0,
                "hot.%s.far" % run, "cool.%s.far" % run, "hot.%s.cue" % run, "cool.%s.cue" % run)
        R.check("wall_intact_" + run, "the %s run's middle cell keeps its hit points" % run,
                lambda a, b: b == a, "pre.%s.hp" % run, "cool.%s.hp" % run)
    R.check("near_pawn_distress", "the near pawn receives radiant wall heat and wall-caused stress at the hot sample",
            lambda r, s: r > 0 and s > 0, "hot.near.radiant", "hot.near.stress")
    R.check("foil_safe", "the distant foil receives no radiant heat and no stress at any sample",
            lambda *v: all(x == 0 for x in v), *["%s.foil.%s" % (ph, f) for ph in ("early", "hot", "cool")
                                                for f in ("radiant", "stress")])
    R.check("touch_fuel_lit", "sustained heat lit fuel touching a far face (stone or metal)",
            lambda a, b: a >= 0 or b >= 0, "cool.stone.touch_lit", "cool.metal.touch_lit")
    R.check("distant_unlit", "the distant fuel is neither lit through the wall nor burned",
            lambda lit, burned: lit == -1 and burned == -1, "cool.distant.lit", "cool.distant.burned")
    R.check("mild_no_danger", "the mild near-side heat warms its far face less than the stone fire does and lights nothing",
            lambda m, st, lit: m < st and lit == -1, "hot.mild.far", "hot.stone.far", "cool.mild_fuel.lit")
    R.check("no_stress_after", "after cooling the near pawn carries no wall-caused stress", lambda s: s == 0,
            "cool.near.stress")
    poll_keys = []
    for k in range(len(POLLS)):
        poll_keys += ["poll.%d.far_air" % k, "poll.%d.stone_lit" % k, "poll.%d.metal_lit" % k]
    R.check("sealed_far_air", "far-side head-height smoke at the last poll before either touch log lit is no more than "
            "before lighting (no leak)", _sealed, "pre.far_air", *poll_keys)
    return [r for r in R.rows if r["id"] not in DROPPED]


def _sealed(pre, *polls):
    """The last poll at which neither touch log had lit: its far air is no more than before lighting."""
    last = None
    for k in range(0, len(polls), 3):
        air, stone_lit, metal_lit = polls[k:k + 3]
        if stone_lit < 0 and metal_lit < 0:
            last = air
    if last is None:
        raise ValueError("a touch log lit before the first poll (+%d): no clean far-air reading" % POLLS[0])
    return all(a <= b for a, b in zip(last, pre))


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    g = {"staged.campfire_fuel": 20.0, "pre.stone.hp": 510, "pre.metal.hp": 840, "cool.stone.hp": 510, "cool.metal.hp": 840}
    heat = {"pre": (0.0, 0.0, [0.0] * 3, -1, 0.0, 0.0), "early": (2.0, 1.0, [40.0] * 3, -1, 0.0, 0.0),
            "hot": (55.0, 0.8, [60.0] * 3, -1, 0.6, 0.3), "cool": (1.0, 0.0, [0.0] * 3, 9000, 0.0, 0.0)}
    for ph, (far, cue, fire, lit, rad, stress) in heat.items():
        for run in RUNS:
            g.update({"%s.%s.far" % (ph, run): far, "%s.%s.cue" % (ph, run): cue, "%s.%s.cue_end" % (ph, run): cue / 4,
                      "%s.%s.fire" % (ph, run): fire, "%s.%s.touch_lit" % (ph, run): lit})
        g.update({ph + ".mild.far": far / 10, ph + ".mild_fuel.lit": -1, ph + ".distant.lit": -1,
                  ph + ".distant.burned": -1, ph + ".far_air": [0.0] * 4, ph + ".near.pos": (11, 4),
                  ph + ".near.radiant": rad, ph + ".near.stress": stress, ph + ".foil.radiant": 0.0, ph + ".foil.stress": 0.0})
    for k in range(len(POLLS)):
        g.update({"poll.%d.far_air" % k: [0.0] * 4, "poll.%d.stone_lit" % k: -1, "poll.%d.metal_lit" % k: -1 if k < 4 else 2220})
    return g


GOOD = _good()
PLANTS = {
    # the effect is stone-only: the metal run never warms, shows no cue
    "stone_only": {"hot.metal.far": 0.0, "early.metal.far": 0.0, "hot.metal.cue": 0.0, "hot.metal.cue_end": 0.0},
    # instant heat: the far face is fully hot 120 ticks after lighting
    "instant_heat": {"early.stone.far": 55.0, "early.metal.far": 55.0},
    # unlimited heat: the far face runs past the surface's range
    "unbounded": {"hot.stone.far": 400.0},
    # heat never recedes: the cue and the far face stay hot after the fire is out
    "no_cooling": {"cool.stone.far": 55.0, "cool.stone.cue": 0.8, "cool.near.stress": 0.3},
    # the distant foil burns: heat reaches fuel five cells off the wall
    "distant_lit": {"cool.distant.lit": 7000},
    # the mild control reproduces the danger: a campfire's heat lights the touching fuel
    "mild_ignites": {"cool.mild_fuel.lit": 6000},
    # the wall is damaged by the heat
    "wall_damaged": {"cool.stone.hp": 300},
    # the heat reaches the foil nine cells off
    "foil_heated": {"hot.foil.radiant": 0.2, "hot.foil.stress": 0.1},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])

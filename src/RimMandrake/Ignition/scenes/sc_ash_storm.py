"""Ignition scene sc_ash_storm, bar ash_storm: "During an ash storm the player watches wind-driven ash cross the map and bury
open paths and loose supplies while roofed ground stays clear, and sweeps the paths and the supplies clear after it."

The storm is a rule of Ignition (RM_AshStormKernel): a map-wide ash fall in a hard wind. Staged on soil: a map-wide declared
ash fall (RM_IgnitionFixture_AshFall, the AshAndBurn contract's public entry; it stands for a weather that declares its ash
through RM_IgnitionWeatherAsh: Pyrelands' Ash fall declares at Pyrelands 0.3.0, which T_HANDOFF_CENSUS_OFFLINE reads) under
a held gale (RM_IgnitionFixture_WindScript_Gale, toward +x, above RM_AshStormKernel.HardWind); an open path of four cells
with loose stacks A (Steel) and B (WoodLog) on it; a roofed lane (RM_IgnitionFixture_RoofLaneWhole on granite wall stubs)
with stack R (Steel) under it, the control; RM_IgnitionFixture_OutsideHome over the station so the stacks keep Moving Dunes'
sand eligibility (sc_ash's trap: nothing in the home area is buried); a colonist sweeper held (forced Wait) off the path.
Samples: S1 +600 (the storm is on, sheets in view), S2 +6000 (an open path buries within about two game hours of storm,
RM_AshStormKernel: about 97 air steps at the slowest offline), K1 after sweeping the path cell under A, K2 after sweeping B.
Rows (each a clause of the bar):
  storm_on              the map reads an ash storm while the gale holds (S1)
  path_buried           every open path cell holds ash at or over burial depth (S2)
  roof_clear            every roofed lane cell holds no ash (S2)
  mounds_A_B            one mound marks each of A and B, its contentIds hold that stack's ThingID, the stack is off the map
  roofed_R_loose        R still lies loose under the roof, no mound (control)
  sweep_A / sweep_B     sweeping uncovers each stack: no mound, the same ThingID loose once (on its cell or a neighbour), the same count; the swept cell
                        holds no burial ash
Left to the judge's look: the sheets crossing the view (shot.S1) and the buried yard (shot.S2). Left out: the real reload
(the act verbs have no reload: RIMMANDRAKE_BUILD_LOAD_CROSSING_ACT_REBINDS_ALIASES; offline T_ASH_STORM_OFFLINE reloads
mid-storm). Needs Moving Dunes (burial) and FlowWorks (the sweeper's shovel rule does not apply to ash; listed for parity
with sc_ash's tier).

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_ash_storm.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_ash_storm.py --plant ashStormEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import whole_reads as W  # noqa: E402

BAR, SCENE, FEATURE = "ash_storm", "sc_ash_storm", "ashStormEnabled"
STATION = dict(size=(26, 22), margin=4)
NEEDS_MODS = ["MovingDunes"]   # src/RimMandrake/MovingDunes -> mandrake.rm.movingdunes, composed into mandrake.rm.biomes
VANILLA_VERIFIED = {"Steel", "WoodLog", "Wall", "BlocksGranite", "Colonist", "Soil", "Wait"}   # sc_ash's reads, 2026-12-02
PATH = [(14, 12), (15, 12), (16, 12), (17, 12)]
PAY = {"A": ("Steel", (15, 12)), "B": ("WoodLog", (17, 12)), "R": ("Steel", (10, 10))}
ROOF = (10, 10)                                     # RoofLaneWhole: x 8..12, z 9..11; wall stubs on z 8
WALLS = [(x, 8) for x in range(8, 13)]
LANE_ROOF = [(x, z) for x in range(ROOF[0] - 2, ROOF[0] + 3) for z in range(ROOF[1] - 1, ROOF[1] + 2)]
HOME_CLEAR = (13, 11)
SWEEPER = (20, 3)
BURY = 0.35          # RM_AshKernel.BuryDepth
JOB_POLL, JOB_CAP = 60, 2400   # sc_ash's grain and hang guard (twice the longest measured order)


def contract():
    return K.standard_contract("an ash fall in a hard wind buries open paths and loose supplies, roofed ground stays clear, "
                               "and sweeping uncovers them", ["w%d" % i for i in range(len(WALLS))])


def stage_trial(s, rd):
    things = {"w%d" % i: dict(thing="Wall", at=c, stuff="BlocksGranite") for i, c in enumerate(WALLS)}
    things.update({
        "fall": dict(thing="RM_IgnitionFixture_AshFall", at=(2, 20)),
        "wind": dict(thing="RM_IgnitionFixture_WindScript_Gale", at=(1, 20)),
        "roof": dict(thing="RM_IgnitionFixture_RoofLaneWhole", at=ROOF),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=HOME_CLEAR),
    })
    for k, (d, c) in PAY.items():
        things["p" + k] = dict(thing=d, at=c)
    K.stage(s, rd, station=STATION, things=things, cast={"sweeper": dict(kind="Colonist", at=SWEEPER)},
            terrain={"soil": dict(rect=(0, 0, 26, 22), terrain="Soil")})


def read_trial(s, rd):
    s.act.job("sweeper", "Wait", cell=rd.at(SWEEPER))
    for k in PAY:
        rd.read("t0.%s.id" % k, "p" + k, "thingIDNumber")
        rd.read("t0.%s.count" % k, "p" + k, "stackCount")

    def site(ph, k):
        d, c = PAY[k]
        # radius 1, as sc_ash reads a recovered stack: Moving Dunes' Thing_BuriedCache.Reveal drops each stack Near its own
        # cell while the cache still stands on it, so the stack comes back on a neighbour (Ignition visit 1, 2026-12-11:
        # A and B each lay one cell east, same ThingID and count, Spawned; the radius-0 read saw [] and failed sweep_A/B)
        W.things(s, rd, "%s.%s.loose" % (ph, k), c, d, 1)
        rd.read("%s.%s.count" % (ph, k), "p" + k, "stackCount")
        W.mound(s, rd, "%s.%s" % (ph, k), c, 0)

    def order(ph, cell):
        """the sweeper's ordered sweep, waited for until it ends (JOB_POLL up to JOB_CAP), then he is held again"""
        s.act.job("sweeper", "RM_SweepAsh", cell=rd.at(cell))
        rd.read("%s.job_started" % ph, "sweeper", "jobs.curJob.def.defName")
        waited = 0
        while waited < JOB_CAP:
            K.play(s, JOB_POLL)
            waited += JOB_POLL
            j = rd.read("diag.%s.job_poll" % ph, "sweeper", "jobs.curJob.def.defName")
            if j["state"] == K.OK and j["v"] != "RM_SweepAsh":
                break
        rd.put("diag.%s.waited" % ph, K.ok(waited))
        s.act.job("sweeper", "Wait", cell=rd.at(SWEEPER))

    K.play(s, 600)
    rd.map_field("S1.storm", "ashStormNow")
    rd.shot("shot.S1", (0, 0, 26, 22), "ash_storm_S1_sheets")
    K.play(s, 5400)
    rd.cells("S2.path", "ashDepth", PATH)
    rd.cells("S2.roof", "ashDepth", LANE_ROOF)
    for k in PAY:
        site("S2", k)
    rd.shot("shot.S2", (6, 6, 16, 10), "ash_storm_S2_buried")
    order("K1", PAY["A"][1])
    site("K1", "A")
    rd.map_field("K1.A.depth", "ashDepth", PAY["A"][1])
    order("K2", PAY["B"][1])
    site("K2", "B")
    rd.map_field("K2.B.depth", "ashDepth", PAY["B"][1])
    rd.shot("shot.K2", (6, 6, 16, 10), "ash_storm_K2_swept")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def _tid(k):
    return "t0.%s.id" % k


def _buried(n, ids, loose, tid):
    """one mound, its contentIds name the stack, the stack is off the map"""
    return len(n) == 1 and tid in W.nums(ids) and W.nums(loose) == []


def _recovered(n, loose, cnt, tid, cnt0, depth):
    """no mound, exactly that ThingID loose once, the same count, the swept cell under burial depth"""
    return len(n) == 0 and W.nums(loose) == [tid] and cnt == cnt0 and depth < BURY


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_stacks", "the marked stacks have their counts (A, B, R)",
             lambda *c: all(x > 0 for x in c), *["t0.%s.count" % k for k in PAY])
    R.staged("staged_sweep_started_K1", "the sweep of A started its job", lambda j: j == "RM_SweepAsh", "K1.job_started")
    R.staged("staged_sweep_started_K2", "the sweep of B started its job", lambda j: j == "RM_SweepAsh", "K2.job_started")
    R.check("storm_on", "the map reads an ash storm while the gale holds (S1)", lambda v: v is True, "S1.storm")
    R.check("path_buried", "every open path cell holds burial-depth ash (S2)",
            lambda d: len(d) == len(PATH) and all(x >= BURY for x in d), "S2.path")
    R.check("roof_clear", "every roofed lane cell holds no ash (S2)", lambda d: len(d) == len(LANE_ROOF) and all(x == 0 for x in d), "S2.roof")
    for k in ("A", "B"):
        R.check("mound_" + k, "one mound marks %s, its contentIds hold %s's ThingID, %s is off the map (S2)" % (k, k, k),
                _buried, "S2.%s.mounds" % k, "S2.%s.payload" % k, "S2.%s.loose" % k, _tid(k))
    R.check("roofed_R_loose", "the roofed stack R still lies loose, no mound (control, S2)",
            lambda n, loose, t: len(n) == 0 and W.nums(loose) == [t], "S2.R.mounds", "S2.R.loose", _tid("R"))
    R.check("sweep_A", "sweeping uncovers A: no mound, the same ThingID loose once, the same count, the cell clear",
            _recovered, "K1.A.mounds", "K1.A.loose", "K1.A.count", _tid("A"), "t0.A.count", "K1.A.depth")
    R.check("sweep_B", "sweeping uncovers B: no mound, the same ThingID loose once, the same count, the cell clear",
            _recovered, "K2.B.mounds", "K2.B.loose", "K2.B.count", _tid("B"), "t0.B.count", "K2.B.depth")
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    g = {"t0.A.id": 101, "t0.B.id": 102, "t0.R.id": 103, "t0.A.count": 75, "t0.B.count": 75, "t0.R.count": 75,
         "S1.storm": True, "S2.path": [0.9, 1.1, 0.8, 0.7], "S2.roof": [0.0] * len(LANE_ROOF),
         "K1.job_started": "RM_SweepAsh", "K2.job_started": "RM_SweepAsh", "K1.A.depth": 0.0, "K2.B.depth": 0.0}
    for k, tid in (("A", 101), ("B", 102)):
        g.update({"S2.%s.mounds" % k: ["Thing_BuriedCache%d" % (900 + tid)], "S2.%s.payload" % k: ["Steel%d" % tid],
                  "S2.%s.loose" % k: [], "S2.%s.count" % k: 75})
    g.update({"S2.R.mounds": [], "S2.R.loose": ["Steel103"], "S2.R.payload": [], "S2.R.count": 75})
    for ph, k, tid in (("K1", "A", 101), ("K2", "B", 102)):
        g.update({"%s.%s.mounds" % (ph, k): [], "%s.%s.payload" % (ph, k): [], "%s.%s.loose" % (ph, k): ["Steel%d" % tid],
                  "%s.%s.count" % (ph, k): 75})
    return g


GOOD = _good()
PLANTS = {
    # no storm rule: a gale's ash fall reads no storm and lays only ordinary ash, short of burial depth
    "no_storm": {"S1.storm": False, "S2.path": [0.12, 0.15, 0.11, 0.10]},
    # ash falls under the roof
    "roof_leaks": {"S2.roof": [0.4] * len(LANE_ROOF), "S2.R.mounds": ["Thing_BuriedCache999"], "S2.R.loose": []},
    "roofed_stack_cell_leaks": {"S2.roof": [0.20 if c == PAY["R"][1] else 0.0 for c in LANE_ROOF]},
    # supplies are not buried (no mound, the stack still loose)
    "no_burial": {"S2.A.mounds": [], "S2.A.loose": ["Steel101"]},
    # stripes: half the path stays shallow (the fixed loft point the offline test found)
    "striped": {"S2.path": [0.9, 0.1, 0.8, 0.12]},
    # the sweep does not give the stack back
    "sweep_keeps_buried": {"K1.A.mounds": ["Thing_BuriedCache1001"], "K1.A.loose": [], "K1.A.depth": 0.6},
    # the sweep duplicates the stack
    "sweep_duplicates": {"K2.B.loose": ["Steel102", "Steel102"]},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])

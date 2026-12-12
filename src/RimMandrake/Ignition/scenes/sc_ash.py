"""Ignition scene sc_ash, bar ash: "A player sees ash drift onto exposed paths, sees a mound where supplies are buried and
can recover those supplies by clearing the ash."

Staged on soil: a declared ash fall from one point column (RM_IgnitionFixture_AshPlumeWhole at SRC, +0..+6000) under
RM_IgnitionFixture_WindScript_TurnNorth (toward +x, turning toward +z at +1500); a roofed lane (RoofLaneWhole, held by
granite wall stubs, the anchors) and its matched exposed lane one cell either side of the source line; marked loose
stacks A (Steel), B (WoodLog) and C (ComponentIndustrial, the untouched control) downwind of the turn, R (Steel) under
the roof; common grass and a fresh potato seedling side by side at matched depth, and a bush next to the column;
Moving Dunes caches through RM_IgnitionFixture_SandCacheWhole: S2 (a survival meal) where ash also falls, S1 (a
survival meal) where none does; one colonist who sweeps (RM_SweepAsh) and clears sand (vanilla ClearSnow, whose driver
clears snow and sand) with a shovel in his pack (FlowWorks' rule: no sand dug bare-handed); then rain
(RM_IgnitionFixture_RainWhole). RM_IgnitionFixture_OutsideHome over the station keeps A, B and C out of the home area:
ash keeps Moving Dunes' sand eligibility (plan.md §Scope), which buries no item in the home area or in storage (repair
2026-12-04, the fresh read of 0187fe656ed: pass 1 read no burial because the staged walls grew the home area over the
stacks; the mod change that dropped the eligibility instead is undone). Samples: P1 +1400 (before the turn), P2 +4500, P3 +6600
(the fall ended at +6000), K1 after sweeping A, K2 after sweeping S2, K3 after sweeping S1, K4 after clearing S2's sand,
K5 after the rain. The sweeper is held (a forced Wait) from the start and after each order, and K1-K4 read once the ordered
job has ended (K4 a cache's rare tick later); staged_sweep_ended_K1..K3 and staged_clear_ended record it, and
staged_sweep_started_K1..K3 and staged_clear_started record that each order started its job (read at once). Vanilla's sand
depth on S1 and S2 (map.sandGrid.depthGrid) is read beside each sand read: it only re-classes a FAIL whose cause it names. The rain (Fixtures.cs case Rain, added 2026-12-03; pass 1 had no case, so no rain fell) holds
vanilla Rain at full rate from placement to +4000 and K5 reads at +4500: about 67 air steps of 0.012 wash about 0.8
(RM_AshKernel.RainClearPerStep), while B needs at most 0.63 (its pass-1 path cost 8 is vanilla Medium, under 0.75, down
to RevealDepth 0.12) and the bush 0.245 (0.795 at P3 down to its show-through 0.55): about 3200 and 1250 ticks. The K4
sand order keeps its reply and the sweeper's job either side (diag.K4.*: pass 1 answered success false, reason lost).
Live pass 2 (2026-12-03) accepted the order and the job ended at once: Moving Dunes' Patch_ClearSand_Shovel_Driver fails a
clear on a sandy cell when FlowWorks' RM_Shovels.Ready is false (shovelRequired, default on, and no RM_DiggingTool in the
pack), and vanilla checks the fail conditions before the first toil. The sweeper now starts with a wooden RM_Shovel put into
his pack by RM_IgnitionFixture_PackItemsHere (staged_shovel_in_pack), so the clear runs whether the setting is on or off.
Rows (each a clause of the expect or the control):
  drift_east / drift_turns      before the turn the mean ash downwind (east ring) beats the upwind ring and the north
                                ring; across the turn the north ring gains more than the south and the east ring
  roof_lane_clear               every roofed lane cell reads 0 while each matched exposed cell reads more than 0
  mound_marks_A/B/C             one mound at the stack, its contentIds hold that stack's ThingID, the stack is off the map,
                                and one RM_AshMound (Ignition's drawn, selectable mound) stands on the stack's cell
  covered_no_mound              no mound (cache or drawn) by R and R still lies loose under the roof (control)
  ash_slows                     ash adds path cost on A's cell; a clean cell adds none
  grass_shows / seedling_hidden / bush_hidden_deep   ordinary ash leaves grass visible, can hide the seedling at the
                                same depth, and deeper ash hides the bush
  bush_alive / bush_reappears   the bush stands (one Plant_Bush) under the ash and is visible again after the rain
  sweep_recovers_A              A's mound (cache and drawn) is gone, exactly the same ThingID lies loose, the same count
  dry_control_C / B_waits       C (never cleared) and B (before its rain) still lie under their mounds after the sweep
  rain_recovers_B               the same for B after rain
  once_A                        A is still there exactly once after the rain (no duplicate)
  sand_keeps_S2 / sand_reveals_S2   sweeping ash over S2 leaves its sand cache hidden; clearing the sand gives the same
                                meal exactly once
  no_sand_payload_K3            sweeping ash neither opens, copies nor consumes the sand-only cache
Left out: the save/load payload identity (the reload verb is not built: RIMMANDRAKE_BUILD_LOAD_CROSSING_ACT_REBINDS_ALIASES);
the look of mound, grass and seedling (the pictures, for the fresh judge). The mound rows read that the drawn mound is
there (RM_AshMound on the cell: the Moving Dunes cache draws nothing, sealed refusal ash f082395126168b79);
selftest_ash_mound_visible.py reads that its def draws above the ash in a pale picture of its own. Needs Moving Dunes (mandrake.rm.movingdunes, composed into
mandrake.rm.biomes): NEEDS_MODS below, read by common.run into needs["mods"].

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_ash.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_ash.py --plant ashEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import whole_reads as W  # noqa: E402

BAR, SCENE, FEATURE = "ash", "sc_ash", "ashEnabled"
STATION = dict(size=(24, 26), margin=4)
NEEDS_MODS = ["MovingDunes",   # src/RimMandrake/MovingDunes -> mandrake.rm.movingdunes, composed into mandrake.rm.biomes (scene_world.wanted)
              "FlowWorks"]     # src/RimMandrake/FlowWorks -> mandrake.rm.flowworks: the sweeper's RM_Shovel (FlowWorks/About/About.xml)
VANILLA_VERIFIED = {"Steel", "WoodLog", "ComponentIndustrial", "MealSurvivalPack", "Wall", "BlocksGranite", "Plant_Potato",
                    "Plant_Bush", "Colonist", "Soil",   # read in the game's Data/Core XML, 2026-12-02 (ClearSnow: JobDef)
                    "RM_Shovel"}   # not vanilla: FlowWorks/Defs/Pits/ThingDefs/RM_Shovel.xml (stuff Metallic or Woody), 2026-12-03
SRC = (6, 12)
RING = {"E": [(8, 12), (9, 12), (10, 12)], "W": [(4, 12), (3, 12), (2, 12)],
        "N": [(6, 14), (6, 15), (6, 16)], "S": [(6, 10), (6, 9), (6, 8)]}
ROOF = (10, 10)                                     # RoofLaneWhole: x 8..12, z 9..11; wall stubs on z 8
WALLS = [(x, 8) for x in range(8, 13)]
LANE_ROOF, LANE_OPEN = [(9, 11), (10, 11), (11, 11)], [(9, 13), (10, 13), (11, 13)]
# repair 2026-12-03 (b9 on a0e68455: ash now lands across the smoke's width, so the fall thins with distance): the
# north ring read 0.52, 0.36, 0.24 at (6, 14..16) by +4500, and (6, 13) 1.48 by +6600; the old payloads (5, 15), (7, 15),
# (6, 17) stayed under burial depth (0.35) and the bush at (6, 13) stayed over its show-through depth after 4000 ticks
# of rain (which washes about 0.8). A, B and C now lie where the fall reaches burial depth; B and the bush where the rain
# can bring them back.
# repair 2026-12-03 (pass 2, dn_turn_north): C at (7, 13) was never buried (an offline port of RM_AshKernel, matched to 11
# live readings within 5%, gives it 0.20 by +6600, under burial depth 0.35), and the mound read's 3x3 square found A's
# mound beside it. C now lies at (7, 12), the one cell off the rings and the other stacks that the port buries in every
# case of a +-300-tick skew of the wind's turn: depth 0.40 to 0.50 by +6600, burial at +1020, before the turn. The mounds
# are read on the stack's own cell only (a cache spawns on the buried stack's cell: DuneBurialUtility.BuryThingsAt).
PAY = {"A": ("Steel", (6, 13)), "B": ("WoodLog", (6, 15)), "C": ("ComponentIndustrial", (7, 12)), "R": ("Steel", (11, 10))}
GRASS, SEED, BUSH = (5, 19), (7, 19), (6, 14)
SAND = {"S2": ((6, 23), (6, 22)), "S1": ((14, 3), (14, 2))}   # payload cell, its fixture (directly south)
CLEAN = (2, 3)                                      # upwind of both winds, no ash
HOME_CLEAR = (12, 13)   # OutsideHome (41 x 41 centred, the fixture def): x -8..32, z -7..33 holds the 24 x 26 station whole
SWEEPER = (16, 20)
EIGHTH = 1.0 / 8.0
MOUND = "RM_AshMound"   # Ignition's drawn mound over an ash cache (Game/AshMound.cs, Defs/ThingDefs/RM_Ignition_AshMound.xml)
JOB_POLL = 60       # one game second: the grain of the wait for an ordered job's end (a reading choice)
# the wait for an ordered job's end stops here and the read goes on, its staged row INVALID: it guards a job that never ends
# (a pawn stuck on a path), which would hold the dense clock; twice the 1216 ticks of S2's sand clear in pass 3 (walk and work,
# 20261203T231055), the longest order measured with the sweeper held near the station
JOB_CAP = 2400
REVEAL_WAIT = 300   # a sand cache opens on its own rare tick (Thing_BuriedCache.TickRare, every 250 ticks) once the sand is gone
SAND_REVEAL = 0.25  # Moving Dunes' reveal depth of a sand cache off a dune field (RM_CacheKernel.VanillaRevealDepth)


def contract():
    return K.standard_contract("a player sees ash drift, sees a mound over buried supplies and recovers them by clearing",
                               ["w%d" % i for i in range(len(WALLS))])


def stage_trial(s, rd):
    things = {"w%d" % i: dict(thing="Wall", at=c, stuff="BlocksGranite") for i, c in enumerate(WALLS)}
    things.update({
        "plume": dict(thing="RM_IgnitionFixture_AshPlumeWhole", at=SRC),
        "wind": dict(thing="RM_IgnitionFixture_WindScript_TurnNorth", at=(1, 24)),
        "roof": dict(thing="RM_IgnitionFixture_RoofLaneWhole", at=ROOF),
        "grass": dict(thing="Plant_Grass", at=GRASS), "seedling": dict(thing="Plant_Potato", at=SEED),
        "bush": dict(thing="Plant_Bush", at=BUSH),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=HOME_CLEAR),
    })
    for k, (d, c) in PAY.items():
        things["p" + k] = dict(thing=d, at=c)
    for k, (c, fx) in SAND.items():
        things["p" + k] = dict(thing="MealSurvivalPack", at=c)
        things["sand" + k] = dict(thing="RM_IgnitionFixture_SandCacheWhole", at=fx)
    # the sweeper's shovel, put into his pack by the fixture on his cell (pass 2: a bare-handed sand clear ends at once)
    things["shovel"] = dict(thing="RM_Shovel", at=SWEEPER, stuff="WoodLog")
    things["pack"] = dict(thing="RM_IgnitionFixture_PackItemsHere", at=SWEEPER)
    K.stage(s, rd, station=STATION, things=things, cast={"sweeper": dict(kind="Colonist", at=SWEEPER)},
                   terrain={"soil": dict(rect=(0, 0, 24, 26), terrain="Soil")})


def read_trial(s, rd):
    # repair 2026-12-04 (pass 4, dn_turn_north 20261204T024301): idle, the sweeper wandered (vanilla JobGiver_WanderColony) to
    # map (5, 8), 66 cells off the station, so A's sweep was still walking and working at the fixed +1200 K1 read (A's cell
    # 12.0 path cost, a Mote_ProgressBar on A and C); the next order cut it, so A was never recovered (once_A). He is held
    # (a forced Wait) from the start and after every order, and each read waits for the ordered job's end (_order).
    s.act.job("sweeper", "Wait", cell=rd.at(SWEEPER))
    for k in list(PAY) + list(SAND):
        rd.read("t0.%s.id" % k, "p" + k, "thingIDNumber")
        rd.read("t0.%s.count" % k, "p" + k, "stackCount")
    for k in ("seedling", "grass", "bush"):
        rd.read("t0.%s.growth" % k, k, "growthInt")
    rd.read("t0.bush.hide", "bush", "def.hideAtSnowOrSandDepth")
    W.things(s, rd, "t0.R.loose", PAY["R"][1], "Steel", 1)

    def rings(ph):
        for k, cells in RING.items():
            rd.cells("%s.ring%s" % (ph, k), "ashDepth", cells)
        rd.cells(ph + ".lane_roof", "ashDepth", LANE_ROOF)
        rd.cells(ph + ".lane_open", "ashDepth", LANE_OPEN)

    def plants(ph):
        for k, c in (("grass", GRASS), ("seedling", SEED), ("bush", BUSH)):
            rd.map_field("%s.%s.depth" % (ph, k), "ashDepth", c)
            rd.map_field("%s.%s.hidden" % (ph, k), "ashHidesPlant", c)
        W.things(s, rd, ph + ".bush.alive", BUSH, "Plant_Bush")

    def site(ph, k, mound=True):
        d, c = PAY[k] if k in PAY else ("MealSurvivalPack", SAND[k][0])
        W.things(s, rd, "%s.%s.loose" % (ph, k), c, d, 1)
        rd.read("%s.%s.count" % (ph, k), "p" + k, "stackCount")
        if mound:
            W.mound(s, rd, "%s.%s" % (ph, k), c, 0)   # the stack's own cell: A (6, 13) and C (7, 12) touch
            W.things(s, rd, "%s.%s.shown" % (ph, k), c, MOUND, 0)   # the mound a player sees on that cell

    def sand(ph, k):
        W.caches(s, rd, "%s.%s.cache" % (ph, k), SAND[k][0], None, 1)
        site(ph, k)
        # vanilla's own sand depth on the payload cell (Verse.SandGrid.depthGrid, a Unity NativeArray): Ignition writes no sand
        # after staging, so a cache that opens on its sand names the cause outside the mod (repair 2026-12-04, pass 4: S1 open
        # at K5 with no reading that could name why)
        rd.read("%s.%s.sand" % (ph, k), "map", "sandGrid.depthGrid[%d,%d]" % tuple(rd.at(SAND[k][0])))

    def order(ph, job, cell):
        """the sweeper's ordered job, waited for until it ends (JOB_POLL up to JOB_CAP), then he is held where he stands"""
        s.act.job("sweeper", job, cell=rd.at(cell))
        # repair 2026-12-04 (fresh read of 169c559a2d7): a refused order leaves him on his Wait, the first poll reads "not
        # the order", and the read went on as if the job had run (K3: the sand-only cache passed its sweep control with no
        # sweep). TryTakeOrderedJob starts an ordered job on an interruptible pawn in the same call (EnqueueFirst, then
        # EndJobWith InterruptForced), so the job read at once names it; staged_sweep_started_* / staged_clear_started
        rd.read("%s.job_started" % ph, "sweeper", "jobs.curJob.def.defName")
        waited = 0
        while waited < JOB_CAP:
            K.play(s, JOB_POLL)
            waited += JOB_POLL
            j = rd.read("diag.%s.job_poll" % ph, "sweeper", "jobs.curJob.def.defName")
            if j["state"] == K.OK and j["v"] != job:
                break
        rd.put("diag.%s.waited" % ph, K.ok(waited))
        rd.read("%s.sweeper_job" % ph, "sweeper", "jobs.curJob.def.defName")
        s.act.job("sweeper", "Wait", cell=rd.at(SWEEPER))

    K.play(s, 1400)
    rd.read("P1.pack", "pack", K.S.comp("RM_CompAirFixture", "applied"))
    rings("P1")
    rd.shot("shot.P1", (0, 4, 16, 16), "ash_P1_east")
    K.play(s, 3100)
    rings("P2")
    plants("P2")
    rd.map_field("P2.S2.depth", "ashDepth", SAND["S2"][0])
    for k in SAND:
        sand("P2", k)
    K.play(s, 2100)
    plants("P3")
    for k in PAY:
        site("P3", k)
    rd.map_field("P3.A.path", "ashPathCost", PAY["A"][1])
    rd.map_field("P3.clean.path", "ashPathCost", CLEAN)
    rd.shot("shot.P3", (0, 8, 16, 18), "ash_P3_mounds_and_plants")
    # the sweep of A, then of S2 (ash over sand), then of S1 (sand only), then S2's sand; a sweep opens the ash cache at once
    # (RM_IgnitionMapComponent.OnAshCleared), so K1-K3 read on the sweep's end
    order("K1", "RM_SweepAsh", PAY["A"][1])
    for k in ("A", "B", "C"):
        site("K1", k)
    rd.map_field("K1.A.path", "ashPathCost", PAY["A"][1])
    rd.shot("shot.K1", (2, 12, 8, 8), "ash_K1_swept")
    order("K2", "RM_SweepAsh", SAND["S2"][0])
    sand("K2", "S2")
    rd.map_field("K2.S2.depth", "ashDepth", SAND["S2"][0])
    order("K3", "RM_SweepAsh", SAND["S1"][0])
    sand("K3", "S1")
    # pass 1 (2026-12-03): this order answered success false and its reason was not kept; keep the reply and the
    # sweeper's job either side of it (diagnostics, never a row)
    rd.read("diag.K4.job_before", "sweeper", "jobs.curJob.def.defName")
    # repair 2026-12-04 (pass 3, dn_turn_north 20261203T231055: the clear ended Succeeded 16 ticks after a fixed +1200 read,
    # its work motes on S2's cells; pass 4, 20261204T024301: K4 read 3 ticks after the clear's end, before the cache's rare
    # tick, and found it shut): K4 reads REVEAL_WAIT after the clear has ended; staged_clear_ended records the end
    order("K4", "ClearSnow", SAND["S2"][0])
    K.play(s, REVEAL_WAIT)
    sand("K4", "S2")
    s.act.place("RM_IgnitionFixture_RainWhole", rd.at((1, 1)))
    K.play(s, 4500)
    for k in ("A", "B"):
        site("K5", k)
    rd.map_field("K5.B.path", "ashPathCost", PAY["B"][1])
    sand("K5", "S1")
    plants("K5")
    rd.shot("shot.K5", (0, 8, 16, 18), "ash_K5_after_rain")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def _tid(k):
    return "t0.%s.id" % k


def _buried(n, ids, loose, tid, shown):
    """one mound, its contentIds name the stack, the stack is off the map, and one drawn mound stands on the cell"""
    return len(n) == 1 and tid in W.nums(ids) and W.nums(loose) == [] and len(shown) == 1


def _recovered(n, loose, cnt, tid, cnt0, shown=()):
    """no mound (cache or drawn), exactly that ThingID loose once, the same count (a sand cache has no drawn mound: the
    S1 re-class below leaves `shown` out)"""
    return len(n) == 0 and W.nums(loose) == [tid] and cnt == cnt0 and list(shown) == []


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_stacks", "the marked stacks have their counts (A, B, C, R, S1, S2)",
             lambda *c: all(x > 0 for x in c), *["t0.%s.count" % k for k in ("A", "B", "C", "R", "S1", "S2")])
    # repair 2026-12-03 (b6: every placed plant starts at vanilla's growth 0.15, and the scene library sets no growth): the
    # bush is a LOW plant, judged by its own vanilla show-through depth (below 1), never by its size, so "deep ash hides
    # the bush" cannot pass on the very-small rule
    R.staged("staged_seedling", "the potato is a very small seedling (less than a quarter grown, the growth a player reads) "
             "and the bush is a low plant with its own show-through depth", lambda sd, h: sd < 0.25 and h < 1.0,
             "t0.seedling.growth", "t0.bush.hide")
    R.staged("staged_sand", "each sand fixture buried its meal in one Moving Dunes cache (P2)",
             lambda c2, c1, l2, l1: len(c2) == 1 and len(c1) == 1 and l2 == [] and l1 == [],
             "P2.S2.cache", "P2.S1.cache", "P2.S2.loose", "P2.S1.loose")
    pack = R.staged("staged_shovel_in_pack", "the sweeper carries a shovel in his pack (P1), so FlowWorks' shovel rule lets "
                    "him clear sand", lambda a: a is True, "P1.pack")
    R.staged("staged_overlap", "ash really lies over S2's sand cache (P2)", lambda d: d > 0, "P2.S2.depth")
    ended = R.staged("staged_clear_ended", "the sweeper's sand clear of S2 had ended when K4 read it (his job is no longer "
                     "ClearSnow)", lambda j: j != "ClearSnow", "K4.sweeper_job")
    swept = {ph: R.staged("staged_sweep_ended_" + ph, "the sweeper's ash sweep had ended when %s read it (his job is no longer "
                          "RM_SweepAsh)" % ph, lambda j: j != "RM_SweepAsh", ph + ".sweeper_job") for ph in ("K1", "K2", "K3")}
    # an order the game refused ran no job: its reads are no reading of a sweep or a clear (fresh read of 169c559a2d7)
    started = {ph: R.staged("staged_sweep_started_" + ph, "the %s sweep order started the sweep (his job read at once after "
                            "the order is RM_SweepAsh)" % ph, lambda j: j == "RM_SweepAsh", ph + ".job_started")
               for ph in ("K1", "K2", "K3")}
    started["K4"] = R.staged("staged_clear_started", "the K4 sand clear order started the clear (his job read at once after "
                             "the order is ClearSnow)", lambda j: j == "ClearSnow", "K4.job_started")
    R.staged("staged_matched_plants", "grass and seedling lie under matched ash (depths within one eighth of each other, P3)",
             lambda g, sd: g > 0 and sd > 0 and abs(g - sd) <= EIGHTH * max(g, sd), "P3.grass.depth", "P3.seedling.depth")
    R.check("drift_east", "before the turn ash lands downwind: the east ring's mean beats the west's and the north's",
            lambda e, w, n: K.mean(e) > K.mean(w) and K.mean(e) > K.mean(n), "P1.ringE", "P1.ringW", "P1.ringN")
    R.check("drift_turns", "after the turn the north ring gains more than the south ring and more than the east ring",
            lambda n1, n2, s1, s2, e1, e2: K.mean(n2) - K.mean(n1) > K.mean(s2) - K.mean(s1)
            and K.mean(n2) - K.mean(n1) > K.mean(e2) - K.mean(e1),
            "P1.ringN", "P2.ringN", "P1.ringS", "P2.ringS", "P1.ringE", "P2.ringE")
    for ph in ("P1", "P2"):
        R.check("roof_lane_clear_" + ph, "the roofed lane stays clear (every cell 0) while each matched exposed cell has ash (%s)"
                % ph, lambda r, o: all(x == 0 for x in r) and all(x > 0 for x in o), ph + ".lane_roof", ph + ".lane_open")
    for k in ("A", "B", "C"):
        R.check("mound_marks_" + k, "one visible mound marks %s: its contentIds hold %s's ThingID, %s is off the map and "
                "one drawn %s stands on the cell (P3)" % (k, k, k, MOUND), _buried,
                "P3.%s.mounds" % k, "P3.%s.payload" % k, "P3.%s.loose" % k, _tid(k), "P3.%s.shown" % k)
    R.check("covered_no_mound", "no mound (cache or drawn) by the roofed stack R, which still lies loose there (control, P3)",
            lambda n, loose, t, sh: len(n) == 0 and W.nums(loose) == [t] and sh == [],
            "P3.R.mounds", "P3.R.loose", _tid("R"), "P3.R.shown")
    R.check("ash_slows", "ash on A's path adds path cost; a clean cell adds none (P3)",
            lambda a, c: a > 0 and c == 0, "P3.A.path", "P3.clean.path")
    R.check("grass_shows", "ordinary ash leaves the grass visible (P3)", lambda d, h: d > 0 and h is False,
            "P3.grass.depth", "P3.grass.hidden")
    R.check("seedling_hidden", "the same ash covers the very small seedling (P3)", lambda h, g: h is True and g is False,
            "P3.seedling.hidden", "P3.grass.hidden")
    R.check("bush_hidden_deep", "deeper ash (more than at the grass) hides the bush (P3)",
            lambda h, db, dg: h is True and db > dg, "P3.bush.hidden", "P3.bush.depth", "P3.grass.depth")
    R.check("bush_alive", "the hidden bush stays alive: one Plant_Bush stands there under the ash and after the rain",
            lambda a, b: len(a) == 1 and len(b) == 1, "P3.bush.alive", "K5.bush.alive")
    R.check("bush_reappears", "the bush shows again once the rain has lowered the ash", lambda h: h is False, "K5.bush.hidden")
    R.check("sweep_recovers_A", "sweeping recovers A: no mound (cache or drawn), the same ThingID loose once, the same count",
            _recovered, "K1.A.mounds", "K1.A.loose", "K1.A.count", _tid("A"), "t0.A.count", "K1.A.shown")
    R.check("sweep_restores_travel", "after the sweep A's cell adds no ash path cost", lambda p: p == 0, "K1.A.path")
    R.check("dry_control_C", "the untouched marked stack C stays buried under its mound after A's sweep (control)",
            _buried, "K1.C.mounds", "K1.C.payload", "K1.C.loose", _tid("C"), "K1.C.shown")
    R.check("B_waits_for_rain", "B, not yet cleared, stays buried under its mound after A's sweep",
            _buried, "K1.B.mounds", "K1.B.payload", "K1.B.loose", _tid("B"), "K1.B.shown")
    R.check("rain_recovers_B", "rain recovers B: no mound (cache or drawn), the same ThingID loose once, the same count",
            _recovered, "K5.B.mounds", "K5.B.loose", "K5.B.count", _tid("B"), "t0.B.count", "K5.B.shown")
    R.check("rain_restores_travel", "after the rain B's cell adds no ash path cost", lambda p: p == 0, "K5.B.path")
    R.check("once_A", "the rain neither duplicates nor removes the recovered A", lambda loose, t: W.nums(loose) == [t],
            "K5.A.loose", _tid("A"))
    R.check("sand_keeps_S2", "sweeping the ash over S2 clears the ash but leaves the sand cache hidden and the meal buried",
            lambda c, loose, d: len(c) == 1 and loose == [] and d == 0, "K2.S2.cache", "K2.S2.loose", "K2.S2.depth")
    R.check("sand_reveals_S2", "clearing S2's sand gives the same meal exactly once and no mound",
            lambda c, n, loose, cnt, t, c0: len(c) == 0 and len(n) == 0 and W.nums(loose) == [t] and cnt == c0,
            "K4.S2.cache", "K4.S2.mounds", "K4.S2.loose", "K4.S2.count", _tid("S2"), "t0.S2.count")
    reveal = R.rows[-1]
    if reveal["verdict"] == "FAIL" and pack["verdict"] == "INVALID":
        reveal["verdict"], reveal["text"] = "INVALID", reveal["text"] + " -- no shovel in the pack: the clear was refused"
    elif reveal["verdict"] in ("FAIL", "UNMEASURED") and started["K4"]["verdict"] == "INVALID":
        reveal["verdict"], reveal["text"] = "INVALID", reveal["text"] + " -- the clear order started no clear"
    elif reveal["verdict"] in ("FAIL", "UNMEASURED") and ended["verdict"] == "INVALID":
        reveal["verdict"], reveal["text"] = "INVALID", reveal["text"] + " -- the clear had not ended when K4 read it"
    elif reveal["verdict"] == "FAIL" and _sand(R, "K4.S2.sand") is not None and _sand(R, "K4.S2.sand") > SAND_REVEAL:
        reveal["verdict"], reveal["text"] = "INVALID", reveal["text"] + " -- the clear left S2's sand at %.3f, above the reveal " \
            "depth %.2f" % (_sand(R, "K4.S2.sand"), SAND_REVEAL)
    # no_sand_payload_K5 (rain) removed after live pass 5 (polish.md record): no bar needs it, and twice the staged sand
    # pile eroded under the reveal depth in the rain window by a process outside Ignition; K5's S1 reads stay as diagnostics
    for ph, what in (("K3", "sweeping ash"),):
        R.check("no_sand_payload_%s" % ph, "%s does not open, copy or consume the sand-only cache S1, nor make a mound" % what,
                lambda c, n, loose: len(c) == 1 and len(n) == 0 and loose == [],
                "%s.S1.cache" % ph, "%s.S1.mounds" % ph, "%s.S1.loose" % ph)
        row, d = R.rows[-1], _sand(R, ph + ".S1.sand")
        prefix = ph + ".S1."
        reveal_reads = [R.r.get(key, K.unread("never read")) for key in
                        (prefix + "cache", prefix + "mounds", prefix + "loose", prefix + "count",
                         _tid("S1"), "t0.S1.count")]
        if (row["verdict"] == "FAIL" and d is not None and d <= SAND_REVEAL
                and all(g["state"] == K.OK for g in reveal_reads)):
            cache, mounds, loose, count, tid, original_count = (g["v"] for g in reveal_reads)
            if cache or not _recovered(mounds, loose, count, tid, original_count):
                continue
            row["verdict"], row["text"] = "INVALID", row["text"] + (" -- S1's vanilla sand fell to %.3f (reveal depth %.2f), and "
                                                                    "Ignition writes no sand after staging" % (d, SAND_REVEAL))
    # the K1-K3 rows read on a sweep that ended; a sweep still running makes them INVALID, never FAIL (pass 4)
    for row in R.rows:
        ph = next((p for p in ("K1", "K2", "K3") if row["id"].split(":")[-1] in _READS_AT[p]), None)
        if ph and row["verdict"] in ("FAIL", "UNMEASURED") and started[ph]["verdict"] == "INVALID":
            row["verdict"], row["text"] = "INVALID", row["text"] + " -- the %s sweep order started no sweep" % ph
        elif ph and row["verdict"] in ("FAIL", "UNMEASURED") and swept[ph]["verdict"] == "INVALID":
            row["verdict"], row["text"] = "INVALID", row["text"] + " -- the %s sweep had not ended when it was read" % ph
    return R.rows


def _sand(R, key):
    """a vanilla sand depth read (a diagnostic that only re-classes a FAIL): its value, or None when it was not read"""
    g = R.r.get(key)
    return g["v"] if g and g.get("state") == K.OK and isinstance(g.get("v"), (int, float)) else None


# the rows that read at K1, K2 and K3 (each read waits for its sweep's end)
_READS_AT = {"K1": ("sweep_recovers_A", "sweep_restores_travel", "dry_control_C", "B_waits_for_rain"),
             "K2": ("sand_keeps_S2",), "K3": ("no_sand_payload_K3",)}


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
IDS = {"A": 101, "B": 102, "C": 103, "R": 104, "S1": 105, "S2": 106}
CNT = {"A": 75, "B": 50, "C": 5, "R": 40, "S1": 10, "S2": 10}


def _good():
    g = {}
    for k in IDS:
        g[_tid(k)] = IDS[k]
        g["t0.%s.count" % k] = CNT[k]
    g.update({"t0.seedling.growth": 0.05, "t0.grass.growth": 0.6, "t0.bush.growth": 0.6, "t0.bush.hide": 0.5, "t0.R.loose": ["thing:Steel104"]})
    g.update({"P1.ringE": [0.30, 0.25, 0.2], "P1.ringW": [0.02, 0.01, 0.0], "P1.ringN": [0.05, 0.03, 0.02],
              "P1.ringS": [0.05, 0.03, 0.02], "P1.lane_roof": [0.0, 0.0, 0.0], "P1.lane_open": [0.1, 0.1, 0.08]})
    g.update({"P2.ringE": [0.35, 0.28, 0.22], "P2.ringW": [0.03, 0.01, 0.0], "P2.ringN": [0.6, 0.5, 0.4],
              "P2.ringS": [0.06, 0.04, 0.02], "P2.lane_roof": [0.0, 0.0, 0.0], "P2.lane_open": [0.12, 0.11, 0.09],
              "P2.S2.depth": 0.1})
    for ph in ("P2", "P3"):
        g.update({ph + ".grass.depth": 0.2, ph + ".seedling.depth": 0.19, ph + ".bush.depth": 0.8,
                  ph + ".grass.hidden": False, ph + ".seedling.hidden": True, ph + ".bush.hidden": True,
                  ph + ".bush.alive": ["thing:Plant_Bush900"]})
    g.update({"K5.grass.depth": 0.0, "K5.seedling.depth": 0.0, "K5.bush.depth": 0.05, "K5.grass.hidden": False,
              "K5.seedling.hidden": False, "K5.bush.hidden": False, "K5.bush.alive": ["thing:Plant_Bush900"]})

    def site(ph, k, buried, mound=True, defn=None):
        g["%s.%s.loose" % (ph, k)] = [] if buried else ["thing:%s%d" % (defn or "X", IDS[k])]
        g["%s.%s.count" % (ph, k)] = CNT[k]
        if mound:
            g["%s.%s.mounds" % (ph, k)] = ["thing:RM_Dunes_BuriedCache%d" % (900 + IDS[k])] if buried else []
            g["%s.%s.payload" % (ph, k)] = ["Pay%d" % IDS[k]] if buried else []
            g["%s.%s.shown" % (ph, k)] = ["thing:%s%d" % (MOUND, 700 + IDS[k])] if buried else []

    for k in ("A", "B", "C"):
        site("P3", k, True)
    site("P3", "R", False)
    site("K1", "A", False)
    site("K1", "B", True)
    site("K1", "C", True)
    site("K5", "A", False)
    site("K5", "B", False)
    for ph, k, cache in (("P2", "S2", 1), ("P2", "S1", 1), ("K2", "S2", 1), ("K3", "S1", 1), ("K4", "S2", 0),
                         ("K5", "S1", 1)):
        g["%s.%s.cache" % (ph, k)] = ["thing:RM_Dunes_BuriedCache%d" % (800 + IDS[k])] * cache
        site(ph, k, cache == 1)
        g["%s.%s.mounds" % (ph, k)], g["%s.%s.payload" % (ph, k)], g["%s.%s.shown" % (ph, k)] = [], [], []
    g["P1.pack"] = True
    g["K4.sweeper_job"] = "Wait_MaintainPosture"   # pass 3: the job the act tool gave him after the clear's end
    g.update({"K1.sweeper_job": "Wait_MaintainPosture", "K2.sweeper_job": "Wait_MaintainPosture",
              "K3.sweeper_job": "Wait_MaintainPosture"})
    g.update({"K1.job_started": "RM_SweepAsh", "K2.job_started": "RM_SweepAsh", "K3.job_started": "RM_SweepAsh",
              "K4.job_started": "ClearSnow"})
    g.update({"K4.S2.sand": 0.0, "K3.S1.sand": 1.0, "K5.S1.sand": 0.95, "P2.S2.sand": 1.0, "P2.S1.sand": 1.0, "K2.S2.sand": 1.0})
    g.update({"P3.A.path": 12, "P3.clean.path": 0, "K1.A.path": 0, "K5.B.path": 0, "K2.S2.depth": 0.0})
    for k in ("shot.P1", "shot.P3", "shot.K1", "shot.K5"):
        g[k] = "fake.png"
    return g


GOOD = _good()
PLANTS = {
    # static deposition: the turn changes nothing, the north ring gains no more than the east ring
    "static_deposition": {"P2.ringN": [0.05, 0.03, 0.02], "P2.ringE": [0.6, 0.5, 0.4]},
    # the roof is ignored: ash settles under it like open ground
    "roof_ignored": {"P2.lane_roof": [0.1, 0.1, 0.08]},
    # a decorative mound: it stands at A but marks nothing
    "decorative_mound": {"P3.A.payload": []},
    # no mound at all: the stack just vanishes under the ash
    "missing_mound": {"P3.B.mounds": [], "P3.B.payload": []},
    # the judged fault (sealed refusal ash f082395126168b79): the cache buries A but nothing is drawn on the cell
    "invisible_mound": {"P3.A.shown": []},
    # the drawn mound outlives the sweep that gave A back
    "mound_left_after_sweep": {"K1.A.shown": ["thing:RM_AshMound801"]},
    # pass 2 (dn_turn_north): C never buried and still loose, while a read beside A finds A's mound and A's Steel
    "C_unburied_beside_A": {"P3.C.mounds": ["thing:RM_Dunes_BuriedCache901"], "P3.C.payload": ["Steel101"],
                            "P3.C.loose": ["thing:ComponentIndustrial103"]},
    # the sweep spawns a new replacement stack instead of the buried one
    "replacement_supplies": {"K1.A.loose": ["thing:Steel555"]},
    # the rain duplicates B (the payload revealed twice)
    "rain_duplicates": {"K5.B.loose": ["thing:WoodLog102", "thing:WoodLog102b777"]},
    # the ash sweep opens the sand-only cache (sand state confused with ash)
    "sweep_opens_sand": {"K3.S1.cache": [], "K3.S1.loose": ["thing:MealSurvivalPack105"]},
    # deep ash kills the bush instead of hiding it
    "bush_killed": {"K5.bush.alive": []},
    # ash never slows the path
    "no_slowdown": {"P3.A.path": 0},
    # pass 2 (dn_turn_north): the sand clear, with a shovel in the pack, leaves the cache shut and the meal buried
    "sand_clear_refused": {"K4.S2.cache": ["thing:RM_Dunes_BuriedCache906"], "K4.S2.loose": []},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])

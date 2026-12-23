#!/usr/bin/env python3
"""sc_fire_catches_and_runs (bar fire_catches_and_runs, restated for 0.3.0): the scene's offline half decides what it claims.

  1. the pure parts of fire_catches_live.py: the probe's lines parse (a fire with no Ignition burn record reads -1); head,
     backing and front are read along and across the wind; the front is T_FIRE_PACE_MODEL_OFFLINE's own measure; the
     downwind reading is taken at the last hour whose backing is short of the upwind edge; the share, the unrecorded
     fires, the row pick, the corridor, the opportunity (valid, and each check NOT on its own planted break), the verdict
     (each row False on its own planted fault, None when no read is short of the edge), the end, the capture size.
  2. its numbers against their sources: FlankWidth and HealReach from RM_BurnKernel.cs; Ignition's shipped Fire pace from
     RM_MovingFireKernel.cs (a planted kernel's number read back); DOWNWIND_RATIO against Ignition's travel
     (RM_FireEdgeKernel.TravelTicks, ported here and pinned to its C# constants) at the scene's forced wind strength
     (PyrelandsFireFront.SetFrontWindForTest); FRONT_HOURS from the decider; the grass defName from the Defs; the probe's
     methods in FireEcologyHook.cs, its block read-only; DAY_REACH and HALF_W against the model's day-one burn.
  3. the chain on a game scripted by the burn model: one pass at Ignition's shipped pace, stage, burn, verdict and log
     PASS; FAIL on each planted forbidden effect or missing reading (a spark that never takes, vanilla's windless spread
     with moving fire off (PYRE_PLANT_FCR_VANILLA_FIRE, the live planted reading), a fire with no Ignition record, a new
     error line); UNMEASURED on each planted invalid opportunity (a pawn in every corridor, the weather turned, a firebreak,
     an incomplete plant read, a burn cut short).
  4. the record: validation.py registers the chain; the test table's row names the bar, the chain and its command.

Run: python3 <this file>   exit 0 = every check PASS. Each section prints its worst value, its limit and its cases.
"""
import importlib.util
import json
import math
import os
import random
import re
import sys
import tempfile
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CONCEPT = os.path.join(ROOT, "design", "concepts", "Pyrelands")
N = {"run": 0, "bad": 0}


def check(name, ok, detail=""):
    N["run"] += 1
    if not ok:
        N["bad"] += 1
        print("FAIL  %s -- %s" % (name, str(detail)[:300]))


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


W = load("fire_catches_live", "fire_catches_live.py")
TK = load("fire_catches_take010", "fire_catches_take010.py")
sys.path[:0] = [HERE, os.path.join(HERE, "..", "Utils"), os.path.join(HERE, "..", "Utils", "modcheck")]
import pyre_burn_sim as M  # noqa: E402
import selftest_pyrelands_fire_pace as FP  # noqa: E402
import validation as V  # noqa: E402

# ---- 1. pure parts
line = "tick=5000;open=9;stamps=1;fires=13:40:2600|12:40:-1|20:41:-1;burned=12:40|13:40"
r = W.parse_burn(line)
check("parse_burn reads fires with carriedAt (-1 kept) and burned cells", r and r["fires"] == [(13, 40, 2600), (12, 40, -1),
      (20, 41, -1)] and r["burned"] == {(12, 40), (13, 40)} and r["open"] == 9 and r["stamps"], r)
check("parse_burn of an empty burn", W.parse_burn("tick=1;open=5;stamps=1;fires=;burned=") == {
    "tick": 1, "open": 5, "stamps": True, "fires": [], "burned": set()})
check("parse_burn of an error line is None", W.parse_burn("error=no current map") is None)
check("parse_burn of a non-string is None", W.parse_burn(None) is None)
# the carry's geometry (RM_BurnKernel: WindProbes, FlankPlan, HealDirs), east and north
east = W.carry_steps(90, alone=True)
check("carry_steps alone east: the carry's targets, d 1..CARRY_REACH straight or diagonal",
      east == sorted((d, e) for d in range(1, W.CARRY_REACH + 1) for e in (0, d, -d)), east)
full = set(W.carry_steps(90))
check("carry_steps east: a flank or heal lights one cell beside or one back beside the target, never behind the source",
      set(east) <= full and (0, 1) in full and (0, -1) in full and (1, 3) in full and (2, -3) in full
      and all(dx >= 0 for dx, dz in full) and (0, 0) not in full and max(abs(dz) for dx, dz in full) == W.CARRY_REACH + 1,
      sorted(full))
north = W.carry_steps(0, alone=True)
check("carry_steps alone north (bearing 0 = +z) is east turned", sorted((dz, -dx) for dx, dz in north) == east
      or sorted((dz, dx) for dx, dz in north) == east, north)
try:
    W.carry_steps(45)
    check("carry_steps refuses a wind off a compass quarter", False)
except ValueError:
    check("carry_steps refuses a wind off a compass quarter", True)
lane = set((x, 40) for x in range(12, 30))
check("flood follows a lane of fuel from the start", W.flood(lane, (12, 40), 90) == lane)
gap = lane - {(16, 40), (17, 40), (18, 40)}
check("flood stops at a gap wider than CARRY_REACH", W.flood(gap, (12, 40), 90) == set((x, 40) for x in range(12, 16)))
check("flood never steps upwind", W.flood({(12, 40), (11, 40), (10, 40)}, (12, 40), 90) == {(12, 40)})
check("ungoverned: -1 at one read only is a fire not yet carried", W.ungoverned(
    [(1, {"fires": [(13, 40, -1)]}), (2, {"fires": [(13, 40, 2600), (15, 40, -1)]})]) == [])
check("ungoverned: -1 at two successive reads is a fire Ignition did not light", W.ungoverned(
    [(1, {"fires": [(13, 40, -1)]}), (2, {"fires": [(13, 40, -1)]}), (3, {"fires": []})]) == [(13, 40)])
check("ungoverned: -1 at two reads with one between is not successive", W.ungoverned(
    [(1, {"fires": [(13, 40, -1)]}), (2, {"fires": []}), (3, {"fires": [(13, 40, -1)]})]) == [])
band = set((x, z) for x in range(12, 163) for z in range(30, 51))
check("fuel_walk: an unbroken band walks the reach", W.fuel_walk(band, (12, 40), 90, 150, 30) == 150)
brk = band - set((x, z) for x in (18, 19, 20) for z in range(30, 51))
check("fuel_walk: a firebreak 3 cells wide across the band stops it", W.fuel_walk(brk, (12, 40), 90, 150, 30) == 5)
# live 2026-11-27 z 40: bare ground 4 cells downwind, grass around it to the north; both builds stopped at head 5
patch = band - set((x, z) for x in range(15, 22) for z in range(34, 47))
check("fuel_walk: a bare patch ahead of the spark stops the lone line though grass goes round it",
      W.fuel_walk(patch, (12, 40), 90, 150, 30) <= 3, W.fuel_walk(patch, (12, 40), 90, 150, 30))
check("fuel_walk: no fuel at the spark walks 0", W.fuel_walk(band - {(12, 40)}, (12, 40), 90, 150, 30) == 0)
check("share counts burning or black cells over open ground", abs(W.share(r) - 3 / 9.0) < 1e-9, W.share(r))
check("head along east", abs(W.head({(12, 40), (30, 2)}, (12, 40), 90) - 18) < 1e-9)
check("head along north", abs(W.head({(12, 40), (12, 55)}, (12, 40), 0) - 15) < 1e-9)
check("back: the furthest cell upwind of the spark, 0 for none upwind", W.back({(12, 40), (9, 41), (30, 40)}, (12, 40), 90)
      == 3 and W.back({(12, 40), (20, 40)}, (12, 40), 90) == 0 and W.back(set(), (12, 40), 90) == 0)
check("front_width east: across is z, gaps up to HealReach pass",
      W.front_width([(20, z) for z in (0, 1, 2, 8, 9)], 90) == 10 and W.front_width([(20, z) for z in (0, 1, 2, 9)], 90) == 3)
check("front_width of nothing is 0", W.front_width([], 90) == 0)
rng = random.Random(7)
worst = 0
for case in range(200):                                   # the decider's own measure on random burns, eight compass steps
    bearing = rng.choice([0, 45, 90, 135, 180, 225, 270, 315, 100, 200])
    cells = set((rng.randrange(60), rng.randrange(60)) for _ in range(rng.randrange(1, 40)))
    a = np.zeros((60, 60))
    for x, z in cells:
        a[z, x] = 0.3
    d = abs(W.front_width(cells, bearing) - FP.front_width(a, bearing, 5))
    worst = max(worst, d)
print("[fcr-self] front_width against the decider's: worst difference %d limit 0 cases 200" % worst)
check("front_width is T_FIRE_PACE_MODEL_OFFLINE's front_width on 200 random burns", worst == 0, worst)
check("candidate rows keep HALF_W off the edges", W.candidate_rows((250, 250)) == list(range(30, 220, 10)))
c_ok = {"cells": "100", "open": "95", "ember": "90", "emberAt": "1", "pawns": "0", "buildings": "0", "edge": "237"}
c_lo = dict(c_ok, ember="60")
c_pawn = dict(c_ok, ember="99", pawns="1")
check("pick_row: the most ember grass, no pawn", W.pick_row([(30, c_lo), (40, c_ok), (50, c_pawn)]) == (40, c_ok))
check("pick_row: ties to the lowest row", W.pick_row([(60, c_ok), (40, c_ok)])[0] == 40)
check("pick_row: none clean is None", W.pick_row([(30, c_pawn), (40, None)]) is None)
check("pick_row: walks given, a row short of the reach is passed over", W.pick_row(
    [(40, c_ok), (50, c_lo)], {40: 5, 50: 150}, 150) == (50, c_lo))
check("pick_row: walks given, no row walks is None", W.pick_row([(40, c_ok)], {40: 5}, 150) is None)
# SITE (Pyrelands 0.3.0 visit 1, the rebuilt registered site: 19 rows, 0 clean): a row whose only fault is a ruin is a
# candidate for the stage to clear; a pawn in the corridor never is
c_ruin = dict(c_ok, ember="95", buildings="3")
check("pick_row: a ruin's row is no clean row", W.pick_row([(40, c_ruin)]) is None)
check("pick_row: buildings_ok takes the ruin's row, never a pawn's", W.pick_row([(40, c_ruin), (50, c_pawn)], buildings_ok=True)
      == (40, c_ruin) and W.pick_row([(50, c_pawn)], buildings_ok=True) is None)
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fire_catches_live.py")).read()
_stage = _src[_src.index("    def stage(t, p"):_src.index("    def burn(t, p")]
check("stage: the site's colonists are sheltered off the band before the rows are read",
      0 < _stage.index("V._r6_shelter(t)") < _stage.index("for z in candidate_rows(size)"))
check("stage: buildings are cleared cell by cell (natural rock is never mined), then the row is read again",
      "clear_buildings(t, (SPARK_X, alt[0]), size)" in _stage and 'group="BuildingArtificial"' in _src)
check("corridor_rect stays inside the map", W.corridor_rect((12, 20), (250, 250)) == (12, 0, W.DAY_REACH + 1, 51)
      and W.corridor_rect((200, 230), (250, 250)) == (200, 200, 50, 50), W.corridor_rect((12, 20), (250, 250)))
ok, why, orows = W.opportunity(c_ok, ["Clear"] * 24, 150)
check("opportunity: a valid corridor and a clear day hold", ok and len(orows) == 6, why)
for name, corr, wx in (("spark cell holds ember grass", dict(c_ok, emberAt="0"), None),
                       ("corridor ember grass to the edge", c_lo, None),
                       ("pawns in a day's front", dict(c_ok, pawns="2"), None),
                       ("buildings in a day's front", dict(c_ok, buildings="1"), None),
                       ("weather clear at every read", c_ok, ["Clear"] * 5 + ["Rain"])):
    ok, why, orows = W.opportunity(corr, wx or ["Clear"] * 24, 150)
    bad = [x["check"] for x in orows if not x["ok"]]
    check("opportunity: planted %r breaks only its own check" % name, not ok and bad == [name], (bad, why))
check("opportunity of no corridor is invalid", not W.opportunity(None, ["Clear"], 150)[0])
for walk in (5, None):
    ok, why, orows = W.opportunity(c_ok, ["Clear"] * 24, walk)
    bad = [x["check"] for x in orows if not x["ok"]]
    check("opportunity: a walk of %r breaks only the walk check" % walk, not ok and bad == [
        "the plants carry a line a day's reach"], (bad, why))


def burn_read(fires, burned, open_=1000):
    return {"tick": 0, "open": open_, "stamps": True, "fires": list(fires), "burned": set(burned)}


SP = (12, 100)
ROOM = SP[0]
DW_ROW = "the burn runs downwind (head over upwind backing)"


def disc(c, r):
    return set((c[0] + dx, c[1] + dz) for dx in range(-r, r + 1) for dz in range(-r, r + 1) if dx * dx + dz * dz <= r * r)


good = [(1, burn_read([(12, 100, 5), (13, 100, 7)], [SP])),
        (5, burn_read([(30, z, 9) for z in range(95, 108)], [(x, 100) for x in range(10, 30)])),
        (24, burn_read([(90, z, 9) for z in range(90, 110)], [(x, 100) for x in range(8, 90)]))]
rows = W.verdict(good, SP, 90, ROOM)
check("verdict: a good day holds every row", all(x["ok"] is True for x in rows) and len(rows) == 5, rows)
check("verdict rows carry worst, limit and cases", all(set(x) == {"check", "ok", "worst", "limit", "cases"} for x in rows))
fh = [x for x in rows if x["check"].startswith("a front")][0]
check("verdict: the front's hour is the first with FlankWidth across", fh["worst"] == 5, fh)
dw = [x for x in rows if x["check"] == DW_ROW][0]
check("verdict: the downwind reading is the last hour short of the edge, head over back", dw["worst"] == {
    "hour": 24, "head": 78.0, "back": 4.0}, dw)
# the backing meets the upwind edge (x = 0) at hour 24: the reading falls back to hour 5, where the edge caps nothing
edge = [good[0], good[1], (24, burn_read(good[2][1]["fires"], [(x, 100) for x in range(0, 90)]))]
dwe = [x for x in W.verdict(edge, SP, 90, ROOM) if x["check"] == DW_ROW][0]
check("verdict: a backing at the upwind edge is never read; the last read short of it is", dwe["ok"] is True
      and dwe["worst"]["hour"] == 5, dwe)
check("downwind: no read short of the edge is None", W.downwind([(1, burn_read([(0, 100, 3)], [(1, 100)]))], SP, 90, ROOM)
      is None)


def only_false(rows, name):
    return [x["check"] for x in rows if x["ok"] is False] == [name]


round_burn = [(h, burn_read([(x, z, 9) for x, z in disc(SP, r) if abs(x - SP[0]) + abs(z - SP[1]) >= r - 1],
                            [c for c in disc(SP, r) if c[0] >= 0])) for h, r in ((1, 2), (5, 6), (24, 10))]
faults = (("the spark burns at hour 1", [(1, burn_read([], [SP]))] + good[1:]),
          ("a front FlankWidth wide by hour 24", [good[0], (24, burn_read([(90, z, 9) for z in range(95, 104)],
                                                                          [(x, 100) for x in range(12, 90)]))]),
          (DW_ROW, [good[0], (5, burn_read([(30, z, 9) for z in range(95, 108)], [(x, 100) for x in range(3, 30)])),
                    (24, burn_read([(18, z, 9) for z in range(90, 110)], [(x, 100) for x in range(4, 18)]))]),
          (DW_ROW, round_burn),
          ("a scorched trail behind the front at the end", good[:2] + [(24, burn_read(good[2][1]["fires"], []))]),
          ("a fire Ignition's edge did not light", [good[0], (5, burn_read(good[1][1]["fires"] + [(31, 100, -1)],
                                                                         good[1][1]["burned"])),
                                                   (24, burn_read(good[2][1]["fires"] + [(31, 100, -1)], good[2][1]["burned"]))]))
for name, hourly in faults:
    rows = W.verdict(hourly, SP, 90, ROOM)
    check("verdict: planted fault breaks only %r" % name, only_false(rows, name), [(x["check"], x["ok"], x["worst"]) for x in rows])
rows = W.verdict(good[:2] + [(24, burn_read(good[2][1]["fires"], good[2][1]["burned"], open_=150))], SP, 90, ROOM)
check("verdict: a burned share over half is no row of 0.3.0's bar (recorded in the manifest only)",
      all(x["ok"] is True for x in rows) and not [x for x in rows if "share" in x["check"]], rows)
check("end at the day", W.end_reached(24, good[0][1], SP, 90, 237) and not W.end_reached(23, good[0][1], SP, 90, 237))
check("end at the edge", W.end_reached(3, burn_read([(248, 100, 9)], []), SP, 90, 237))
worst_px, least_ppc = 0, 999
for rect in ((0, 0, 250, 250), (10, 10, 3, 3), (0, 0, 40, 200), (5, 5, 151, 61), (0, 0, 237, 160)):
    least_ppc = min(least_ppc, W.shot_ppc(rect))
    if max(rect[2], rect[3]) * W.PPC_FLOOR <= W.SHOT_PX:
        worst_px = max(worst_px, max(rect[2], rect[3]) * W.shot_ppc(rect))
print("[fcr-self] capture: least px per cell %d limit >= PPC_FLOOR %d (the game's zoom-out stop 8.3, fcr_c4); long side "
      "worst %d px limit %d where the floor allows, cases 5" % (least_ppc, W.PPC_FLOOR, worst_px, W.SHOT_PX))
check("captures never ask below PPC_FLOOR, and PPC_FLOOR is above the measured 8.3 px/cell stop", least_ppc >= W.PPC_FLOOR
      and W.PPC_FLOOR > 8.3, least_ppc)
check("captures stay at or under SHOT_PX wherever the floor allows", worst_px <= W.SHOT_PX, worst_px)
check("shot_rect pads and clips", W.shot_rect({(0, 0), (10, 4)}, (250, 250)) == (0, 0, 16, 10))
check("error_lines keeps errors and exceptions only", W.error_lines([{"type": "Error", "text": "a"}, {"type": "Warning",
      "text": "b"}, {"level": "exception", "text": "c"}]) == ["a", "c"])

# ---- 2. numbers against their sources
check("FLANK_WIDTH is RM_BurnKernel.FlankWidth", W.FLANK_WIDTH == FP.kconst("FlankWidth"), (W.FLANK_WIDTH, FP.kconst("FlankWidth")))
check("HEAL_REACH is RM_BurnKernel.HealReach", W.HEAL_REACH == FP.kconst("HealReach"), (W.HEAL_REACH, FP.kconst("HealReach")))
check("PACE_DEFAULT is RM_MovingFireKernel.DefaultFirePace", W.PACE_DEFAULT == W.ignition_const("DefaultFirePace"),
      (W.PACE_DEFAULT, W.ignition_const("DefaultFirePace")))
# read from the C#, never a copied number: the module's reader follows a planted kernel file
_k = os.path.join(tempfile.mkdtemp(prefix="fcr_kernel_"), "RM_MovingFireKernel.cs")
with open(_k, "w", encoding="utf-8") as _f:
    _f.write("public const double MinFirePace = 0.37;\npublic const double DefaultFirePace = 1.25;\n")
check("the shipped pace is read from RM_MovingFireKernel.cs (a planted kernel's 1.25 is read as 1.25)",
      W.ignition_const("DefaultFirePace", _k) == 1.25, W.ignition_const("DefaultFirePace", _k))
check("CARRY_REACH is RM_BurnKernel.WindCarryReach", W.CARRY_REACH == FP.kconst("WindCarryReach"),
      (W.CARRY_REACH, FP.kconst("WindCarryReach")))
# DOWNWIND_RATIO against Ignition's own travel: RM_FireEdgeKernel.TravelTicks, ported below and pinned to its C# text,
# at the wind strength the scene forces (PyrelandsFireFront.SetFrontWindForTest's WindForcingSegment)
_edge = open(os.path.join(HERE, "..", "Ignition", "Source", "Kernel", "RM_FireEdgeKernel.cs"), encoding="utf-8").read()
_tt = _edge[_edge.index("public static double TravelTicks("):]
_tt = _tt[:_tt.index("public static int LifetimeTicks(")]
for frag in ("dryness * (0.065 + 0.13 * dryness * dryness)", "strength * (0.025 + 0.16 * Math.Max(0.0, -dot))",
             "Math.Pow(wind.Strength, 1.67), dryness", "0.048 * powStrength * dryness * dryness * (posDot * posDot * posDot)",
             "Math.Min(6.0, (slow + fast) * pace * flammability)"):
    check("TravelTicks' port matches the C#: %s" % frag, frag in _tt, frag)


def travel_speed(strength, dryness, dot):
    slow = dryness * (0.065 + 0.13 * dryness * dryness) / (1.0 + strength * (0.025 + 0.16 * max(0.0, -dot)))
    fast = 0.048 * strength ** 1.67 * dryness * dryness * max(0.0, dot) ** 3
    return min(6.0, slow + fast)


_ff = open(os.path.join(HERE, "Source", "PyrelandsFireFront.cs"), encoding="utf-8").read()
_m = re.search(r"new WindForcingSegment\(0, 6000, (\d+), (\d+), bearing\)", _ff)
strength = float(_m.group(1)) if _m and _m.group(1) == _m.group(2) else None
ratios = [travel_speed(strength, d, 1.0) / travel_speed(strength, d, -1.0) for d in (0.2, 0.5, 0.8, 1.0)] if strength else []
calm = [travel_speed(0.0, d, 1.0) / travel_speed(0.0, d, -1.0) for d in (0.2, 0.5, 0.8, 1.0)]
print("[fcr-self] Ignition's travel downwind over upwind at the scene's wind strength %s, dryness 0.2..1: least %.2f limit >= 1.5 x DOWNWIND_RATIO "
      "%.1f; in calm (vanilla-like, no wind) %.2f limit < DOWNWIND_RATIO; cases %d" % (
          strength, min(ratios or [0]), W.DOWNWIND_RATIO, max(calm), len(ratios)))
check("the scene forces one wind strength (SetFrontWindForTest)", strength is not None, _m and _m.group(0))
check("DOWNWIND_RATIO leaves Ignition's forced-wind travel a margin of 1.5 at any dryness (about 6 on dry ground, 4 at 0.2)",
      ratios and min(ratios) >= 1.5 * W.DOWNWIND_RATIO, ratios)
check("DOWNWIND_RATIO is above a windless fire's 1 (the planted vanilla reading can FAIL it)", max(calm) < W.DOWNWIND_RATIO,
      calm)
check("FRONT_HOURS is the decider's", W.FRONT_HOURS == FP.FRONT_HOURS)
check("SPARK_SIZE is the decider's lit size", W.SPARK_SIZE == FP.LIT_SIZE, (W.SPARK_SIZE, FP.LIT_SIZE))
check("DIRS8 is the model's", W.DIRS8 == M.DIRS8)
defs = "".join(open(os.path.join(dp, f), encoding="utf-8", errors="replace").read()
               for dp, _, fs in os.walk(os.path.join(HERE, "Defs")) for f in fs if f.endswith(".xml"))
check("the grass defName is a def", "<defName>%s</defName>" % W.GRASS in defs)
hook = open(os.path.join(HERE, "Source", "FireEcologyHook.cs"), encoding="utf-8").read()
check("the probe's type and methods are in FireEcologyHook.cs", W.PROBE == "RimMandrake.Pyrelands.FireCatchesProbe"
      and "public static class FireCatchesProbe" in hook and "public static string Corridor(string args)" in hook
      and "public static string Burn(string args)" in hook and "namespace RimMandrake.Pyrelands" in hook)
block = TK.probe_block(hook)
check("the probe block is marked and holds the whole class", block and block.count("public static class") == 1
      and "public static string Burn" in block and block.strip().endswith(TK.END), (block or "")[-80:])
tag_like = "namespace RimMandrake.Pyrelands\n{\n    class X { }\n}\n"
merged = TK.inject(tag_like, block)
check("inject puts the block inside the namespace, once", merged and merged.rstrip().endswith("}") and
      merged.index("class FireCatchesProbe") < merged.rstrip().rindex("}") and TK.inject(merged, block) is None)
check("the probe block reads nothing the burn writes (no assignment to a burn field)",
      not re.search(r"\b(SetValue|burnTick\s*\[[^\]]*\]\s*=|\.Destroy\(|TryStartFire)", block or ""))

DAY = W.DAY
worst_al = worst_ac = 0.0
worst_over = -999.0     # the model's day-one head less the fuel_walk of its map: a firebreak the model passes is > 0
min_walk = 999
cases = 0
for cover in (0.70, 0.97):                      # the model's day-one burn at the slider's high end, east wind (the chain's)
    for blobs in (0, 14):
        for seed in range(3):
            plant, plantable = M.synthetic_map(250, seed, cover=cover, blobs=blobs)
            s = M.Sim(plant, plantable, seed, weather=False, clock=False, keepalive=False, wind=90.0, carried=True,
                      fire_pace=FP.kconst("FirePacePercentMax"))
            zs, xs = np.nonzero(plant[:, :40] == 1)
            k = int(np.argmin((xs - W.SPARK_X) ** 2 + (zs - 125) ** 2))
            x0, z0 = int(xs[k]), int(zs[k])
            s.start(z0, x0, W.SPARK_SIZE)
            while s.tick < DAY:
                s.beat()
            zb, xb = np.nonzero((s.burn >= 0) | (s.size > 0))
            worst_al = max(worst_al, float((xb - x0).max()))
            worst_ac = max(worst_ac, float(np.abs(zb - z0).max()))
            fz, fx = np.nonzero(plant != 0)
            walk = W.fuel_walk(set(zip(fx.tolist(), fz.tolist())), (x0, z0), 90, W.DAY_REACH, W.HALF_W)
            min_walk = min(min_walk, walk)
            worst_over = max(worst_over, float((xb - x0).max()) - walk)
            cases += 1
print("[fcr-self] model day-one reach at pace %d: along worst %.1f limit DAY_REACH %d, |across| worst %.1f limit HALF_W %d, "
      "cases %d" % (FP.kconst("FirePacePercentMax"), worst_al, W.DAY_REACH, worst_ac, W.HALF_W, cases))
check("DAY_REACH holds the model's day-one head at the high end", worst_al <= W.DAY_REACH, worst_al)
check("HALF_W holds the model's day-one spread across at the high end", worst_ac <= W.HALF_W, worst_ac)
print("[fcr-self] model burn against fuel_walk: head less walk worst %.1f limit <= 0; walk least %d (the maps' own); cases %d"
      % (worst_over, min_walk, cases))
check("no model burn passes its map's firebreak (head <= fuel_walk)", worst_over <= 0, worst_over)
# firebreaks carved: live 2026-11-27 z 40 (bare ground 3..9 cells downwind, grass round it; the model on the dumped live
# plants and both builds stop at head 5, fuel_walk reads 5) and a bare band 2 cells wide across the whole corridor. Bare
# and unplantable: the model sprouts grass on plantable bare ground within the day (37 sprouts in a plantable band by hour
# 12), which the stage's planting fills before the burn; fuel_walk is a bound over the ground nothing grows on
worst_cut, cut_walks = -999.0, []
for name, cut in (("patch", lambda x0, z0: (slice(z0 - 6, z0 + 7), slice(x0 + 3, x0 + 10))),
                  ("band", lambda x0, z0: (slice(None), slice(x0 + 40, x0 + 42)))):
    for pace in (FP.kconst("FirePacePercentDefault"), FP.kconst("FirePacePercentMax")):
        plant, plantable = M.synthetic_map(250, 1, cover=0.97, blobs=0)
        x0, z0 = W.SPARK_X, 125
        plant[z0, x0] = 1
        plant[cut(x0, z0)], plantable[cut(x0, z0)] = 0, False
        fz, fx = np.nonzero(plant != 0)
        walk = W.fuel_walk(set(zip(fx.tolist(), fz.tolist())), (x0, z0), 90, W.DAY_REACH, W.HALF_W)
        s = M.Sim(plant, plantable, 1, weather=False, clock=False, keepalive=False, wind=90.0, carried=True, fire_pace=pace)
        s.start(z0, x0, W.SPARK_SIZE)
        while s.tick < DAY:
            s.beat()
        zb, xb = np.nonzero((s.burn >= 0) | (s.size > 0))
        worst_cut = max(worst_cut, float((xb - x0).max()) - walk)
        cut_walks.append((name, pace, walk, int((xb - x0).max())))
print("[fcr-self] carved firebreaks: head less walk worst %.1f limit <= 0, (case, pace, walk, head) %r, cases %d" % (
    worst_cut, cut_walks, len(cut_walks)))
check("a carved firebreak stops the model where fuel_walk says (head <= walk < DAY_REACH)", worst_cut <= 0 and all(
    w < W.DAY_REACH for _, _, w, _ in cut_walks), cut_walks)


# ---- 3. the shipped chain on a game scripted by the burn model
SIM_PDEF = FP.kconst("FirePacePercentDefault")
VANILLA_REACH = 3        # cells an hour a windless vanilla spread grows from the spark in the scripted game, every way


class Game(object):
    """A 250 x 250 synthetic map burned by pyre_burn_sim at the shipped pace, east wind (Ignition's moving fire on), or by a
    windless round spread (moving fire off: vanilla's own); the probe's replies read its arrays."""

    def __init__(self, pace=W.PACE_DEFAULT, seed=1, cover=0.97):
        self.seed, self.cover, self.pace0, self.cuts = seed, cover, pace, []
        self.loads = []          # at each load of the registered site: how many sparks were lit before it
        self.lit_paces = []      # Ignition's firePace setting at each spark (None: take mode leaves firePace unset)
        self.plant, self.plantable = M.synthetic_map(250, seed, cover=cover)
        self.sim = self.new_sim(pace)
        self.weather, self.log, self.dud, self.pawn_rows, self.flood_at, self.stray_at, self.rain_at = \
            "Clear", [], False, False, None, None, None
        self.stray, self.shots, self.lit, self.settings, self.ign_settings = [], [], [], {}, {}
        self.wind_calls = []     # (type, args) of SetFrontWindForTest calls
        self.unread_at = None   # the hour from which the probe's Burn answers unreadably (a read cut short)
        self.put_out = []       # cells of the site's own burn that the stage's extinguish blackens at the spark's tick
        self.plant_reads, self.plants_cut = [], False   # jawa/list_things group=Plant: the rects read; an incomplete read
        self.ungov_at = None    # planted: the spark cell burning with no Ignition record from this hour
        self.vanilla_from = None  # moving fire off at the spark: (tick, cell) of a windless round spread
        self.extra = []                         # (x, z, carriedAt) fires those plant
        self.ruins0 = []        # the site's ruin cells (BuildingArtificial): back at every reload, gone when destroyed
        self.ruins = []
        self.shelters = 0       # validation._r6_shelter calls (the site's colonists walled in off the band)
        self.shot_fail_at = None  # planted: the capture of this hour is refused (live fcr 2026-12-15: hour 8 band refused)

    def new_sim(self, pace):
        return M.Sim(self.plant, self.plantable, self.seed, weather=False, clock=False, keepalive=False, wind=90.0,
                     carried=True, fire_pace=SIM_PDEF)

    def pace(self):
        return self.ign_settings.get("firePace", self.pace0)

    def set(self, values):
        """Mod settings are the game's, not the map's: they stay over a reload."""
        self.settings.update(values)

    def set_ignition(self, values):
        """Ignition mod settings stay over a reload; firePace sets the carry clock."""
        self.ign_settings.update(values)
        if "firePace" in values and len(self.lit) == (self.loads[-1] if self.loads else 0):   # no spark on this map yet
            self.sim = self.new_sim(self.pace())

    def reload(self):
        """A fresh load of the registered site: the save's own map back (the stage's planting and the burn gone; a
        planted firebreak is the site's, it stays), the clock at the save's."""
        self.loads.append(len(self.lit))
        self.plant, self.plantable = M.synthetic_map(250, self.seed, cover=self.cover)
        self.sim = self.new_sim(self.pace())
        for a in self.cuts:
            self.cut(*a, keep=False)
        self.stray, self.extra, self.weather, self.vanilla_from = [], [], "Clear", None
        self.ruins = list(self.ruins0)

    def cut(self, x0, x1, plantable=False, keep=True):
        """A bare band across the whole map over columns x0..x1-1 (unplantable: a firebreak nothing grows over)."""
        if keep:
            self.cuts.append((x0, x1, plantable))
        for arr in (self.plant, self.sim.plant):
            arr[:, x0:x1] = 0
        self.sim.hp[:, x0:x1] = 0.0
        self.plantable[:, x0:x1] = plantable
        self.sim.plantable[:, x0:x1] = plantable

    @property
    def tick(self):
        return self.sim.tick

    def corridor(self, args):
        x, z, b, ln, hw = (int(v) for v in args.split(","))
        sl = (slice(max(0, z - hw), min(250, z + hw + 1)), slice(x, min(250, x + ln + 1)))
        cells = self.plant[sl].size
        ruins = sum(1 for rx, rz in self.ruins if sl[0].start <= rz < sl[0].stop and sl[1].start <= rx < sl[1].stop)
        return "cells=%d;open=%d;ember=%d;emberAt=%d;pawns=%d;buildings=%d;edge=%d" % (
            cells, int(self.plantable[sl].sum()), int((self.plant[sl] == 1).sum()), int(self.plant[z, x] == 1),
            1 if self.pawn_rows else 0, ruins, 249 - x)

    def burn(self, since):
        s = self.sim
        if self.unread_at is not None and s.tick // 2500 >= self.unread_at:
            return "error=planted unreadable"
        if self.vanilla_from is not None:   # vanilla's windless spread: a round burn, its ring burning, no Ignition record
            t0, (cx, cz) = self.vanilla_from
            r = 1 + VANILLA_REACH * (s.tick - t0) // 2500
            disc = [(x, z) for x in range(max(0, cx - r), min(250, cx + r + 1)) for z in range(max(0, cz - r), min(250, cz + r + 1))
                    if (x - cx) ** 2 + (z - cz) ** 2 <= r * r and self.plant[z, x] != 0]
            ring = [c for c in disc if (c[0] - cx) ** 2 + (c[1] - cz) ** 2 > (r - 2) ** 2]
            return "tick=%d;open=%d;stamps=1;fires=%s;burned=%s" % (s.tick, int(self.plantable.sum()),
                                                                     "|".join("%d:%d:-1" % c for c in ring),
                                                                     "|".join("%d:%d" % c for c in disc))
        zs, xs = np.nonzero(s.size > 0)
        # PyrelandsIgnitionBridge.BurnTickFromIgnition: Ignition records every fire its edge lights at once (its lit
        # tick); a fire it never lit reads -1
        fires = ["%d:%d:%d" % (x, z, max(0, int(s.burn[z, x]))) for z, x in zip(zs, xs)]
        fires += ["%d:%d:-1" % c for c in self.stray]
        fires += ["%d:%d:%d" % c for c in self.extra]
        zb, xb = np.nonzero(s.burn >= since)
        return "tick=%d;open=%d;stamps=1;fires=%s;burned=%s" % (s.tick, int(self.plantable.sum()), "|".join(fires),
                                                                 "|".join("%d:%d" % (x, z) for z, x in zip(zb, xb)))

    def advance(self, n):
        end = self.sim.tick + n
        while self.sim.tick < end:
            self.sim.beat()
        h = self.sim.tick // 2500
        if self.flood_at is not None and h >= self.flood_at:
            self.sim.burn[self.plantable & (self.sim.burn < 0)] = self.sim.tick
        if self.stray_at is not None and h >= self.stray_at:
            self.stray = [(200, 10)]
        if self.rain_at is not None and h >= self.rain_at:
            self.weather = "Rain"
        sz = self.lit[0][1] if self.lit else 125
        self.extra = [(W.SPARK_X, sz, -1)] if self.ungov_at is not None and h >= self.ungov_at else []


def run(game, env=None):
    out = {"verdicts": {}, "notes": [], "why": {}}

    class Stop(Exception):
        pass

    class Comp(object):
        def __init__(self, name):
            self.name = name

        def __enter__(self):
            return self

        def __exit__(self, et, ev, tb):
            if et is None:
                out["verdicts"][self.name] = "PASS"
            elif et is Stop:
                out["verdicts"][self.name] = ev.args[0]
                out["why"][self.name] = ev.args[1]
                return True
            return False

    class Session(object):
        def _ticks(self):
            return game.tick

    class T(object):
        session, upstream_failed = Session(), False

        def bridge_call(self, tool, **p):
            if tool == "jawa/weather_set":
                game.weather = p["weather"]
            elif tool == "jawa/static_call" and p.get("type") == W.PROBE:
                return {"success": True, "result": getattr(game, {"Corridor": "corridor", "Burn": "burn"}[p["method"]])(
                    p["args"] if p["method"] == "Corridor" else int(p["args"]))}
            elif tool == "jawa/list_things" and p.get("group") == "Plant":
                x, z, w, h = (int(v) for v in p["rect"].split(","))
                zs, xs = np.nonzero(game.sim.plant[z:z + h, x:x + w] != 0)
                th = [{"def": W.GRASS if game.sim.plant[z + a, x + b] == 1 else "Plant_Grass", "x": x + int(b), "z": z + int(a)}
                      for a, b in zip(zs, xs)]
                game.plant_reads.append(tuple((x, z, w, h)))
                full = len(th) <= int(p.get("limit") or 0) and not game.plants_cut
                return {"success": True, "things": th[:int(p.get("limit") or 0)], "countMatched": len(th),
                        "isCompleteList": full}
            elif tool == "jawa/list_things" and p.get("group") == "BuildingArtificial":
                x, z, w, h = (int(v) for v in p["rect"].split(","))
                th = [{"def": "AncientWall", "x": rx, "z": rz} for rx, rz in game.ruins if x <= rx < x + w and z <= rz < z + h]
                return {"success": True, "things": th, "isCompleteList": True}
            elif tool == "jawa/destroy_batch" and p.get("categories") == "Building":
                gone = set(tuple(int(v) for v in r.split(",")[:2]) for r in p["rects"].split(";"))
                game.ruins = [c for c in game.ruins if c not in gone]
                return {"success": True}
            elif tool == "jawa/static_call" and p.get("method") == "SetFrontWindForTest":
                game.wind_calls.append((p.get("type"), str(p.get("args"))))
                return {"success": True, "result": "True"}
            elif tool == "jawa/mod_settings_field" and p.get("action") == "get":
                bag = game.ign_settings if p.get("typeName") == V.IGNITION_SETTINGS else game.settings
                return {"success": True, "value": bag.get(p.get("field"))}
            elif tool == "jawa/map_fire" and p.get("action") == "start":
                x, z, w, h = (int(v) for v in p["rect"].split(","))
                game.lit.append((x, z, p.get("fireSize")))
                game.lit_paces.append(game.ign_settings.get("firePace"))
                if game.dud:
                    pass
                elif game.ign_settings.get("movingFireEnabled") is False:
                    game.vanilla_from = (game.tick, (x, z))
                else:
                    game.sim.start(z, x, p["fireSize"])
            return {"success": True}

        def screenshot(self, name=None, rect=None, ppc=None, padding=1):
            # the suite pads `rect` by `padding` cells unclamped (play_zoom.shoot): off the map is refused there
            x, z, w, h = rect
            if game.shot_fail_at and name == "fcr_h%02d" % game.shot_fail_at:
                raise Stop("UNMEASURED", "UNMEASURED: play-zoom band %s: Requested cell rectangle does not fit in the viewport "
                                         "at the selected camera root size" % name)
            if x - padding < 0 or z - padding < 0 or x + w + padding > 250 or z + h + padding > 250:
                raise Stop("UNMEASURED", "UNMEASURED: play-zoom shot %s returned no image: requested rect (%d, %d, %d, %d) "
                                         "is out of bounds" % (name, x - padding, z - padding, w + 2 * padding, h + 2 * padding))
            game.shots.append((name, rect, ppc))
            return "D:\\fake\\%s.png" % name

    def plants(t, what, rect, growth=1.0):
        x, z, w, h = rect
        sl = (slice(z, z + h), slice(x, x + w))
        grow = game.plantable[sl] & (game.plant[sl] != 1)   # set_plants: ember grass on the plantable cells only
        for arr in (game.plant, game.sim.plant):
            arr[sl] = np.where(grow, 1, arr[sl])
        game.sim.hp[sl] = np.where(grow, M.HP[1], game.sim.hp[sl])

    def stop(v):
        def f(*a):
            raise Stop(v, a[-1])
        return f

    def log_since(t, mark):
        return game.log

    chains = {}
    ns = types.SimpleNamespace(
        _teardown=lambda **k: (lambda fn: fn), _comp=lambda t, n, **k: Comp(n), _live=lambda t: True,
        _independent=lambda t: None, _load_registered_site=lambda t, scene=None: (game.reload(), (1, None))[1], _on_site=lambda t: None,
        _note=lambda t, n, v: out["notes"].append((n, v)), _wait=lambda t, n: game.advance(n),
        _extinguish=lambda t: [game.sim.burn.__setitem__((z, x), game.tick) for x, z in game.put_out], _ash=lambda t, r=None: {"weather": game.weather}, _map_size=lambda t: (250, 250),
        _plants=plants, _rs=V._rs, _log_mark=lambda t: "m", _log_since=log_since,
        _set=lambda t, v: game.set(v), _set_ignition=lambda t, v: game.set_ignition(v),
        _session_call=lambda t, tool, **kw: t.bridge_call(tool, **kw),
        _r6_shelter=lambda t: setattr(game, "shelters", game.shelters + 1),
        SETTINGS=V.SETTINGS, IGNITION_SETTINGS=V.IGNITION_SETTINGS, _unmeasured=stop("UNMEASURED"), _fail=stop("FAIL"))
    W.register(types.SimpleNamespace(chain=lambda n: (lambda fn: chains.setdefault(n, fn))), ns)
    keep = dict((k, os.environ.get(k)) for k in (W.PLANT_VANILLA_ENV, W.OUT_ENV))
    for k in keep:
        os.environ.pop(k, None)
    tmp = tempfile.mkdtemp(prefix="fcr_chain_")
    os.environ[W.OUT_ENV] = tmp
    os.environ.update(env or {})
    try:
        chains["fire_catches_and_runs"](T())
    finally:
        for k in keep:
            os.environ.pop(k, None)
            if keep[k] is not None:
                os.environ[k] = keep[k]
    m = os.path.join(tmp, "manifest.json")
    out["manifest"] = json.load(open(m, encoding="utf-8")) if os.path.exists(m) else None
    return out


COMPS = ("fire_catches_stage", "fire_catches_burn", "fire_catches_verdict", "fire_catches_no_error_line")
g = Game()
x = run(g)
man = x["manifest"] or {}
rows = dict((rw["check"], rw) for rw in man.get("rows", []))
print("[fcr-self] model chain: head %s, front at hour %s, downwind %s, scorched %s, unrecorded %s, hours %s" % (
    man.get("head"), rows.get("a front FlankWidth wide by hour 24", {}).get("worst"), rows.get(DW_ROW, {}).get("worst"),
    rows.get("a scorched trail behind the front at the end", {}).get("worst"),
    rows.get("a fire Ignition's edge did not light", {}).get("worst"), man.get("hours")))
check("the chain on the model at the shipped pace: every component PASS", all(x["verdicts"].get(c) == "PASS" for c in COMPS),
      (x["verdicts"], x["why"]))
check("... every verdict row holds", rows and len(rows) == 5 and all(rw["ok"] is True for rw in rows.values()), rows)
check("... the manifest keeps the share and the head and backing of every hour (readings, no verdict)",
      len(man.get("share_by_hour") or []) == man.get("hours") and len(man.get("head_back_by_hour") or []) == man.get("hours")
      and man.get("pace") == W.PACE_DEFAULT and man.get("planted_fault") is None, {k: man.get(k) for k in ("hours", "pace")})
check("... Pyrelands settings hold only HOLD_OFF; Ignition settings hold windEnabled, movingFireEnabled and shipped firePace",
      g.settings == W.HOLD_OFF
      and g.ign_settings == {"windEnabled": True, "movingFireEnabled": True, "firePace": W.PACE_DEFAULT},
      (g.settings, g.ign_settings))
check("... Ignition wind fixture is held east (0), renewed hourly and cleared (-1) on teardown",
      g.wind_calls and g.wind_calls[0] == (W.FRONT, str(W.IGN_BEARING)) and g.wind_calls[-1] == (W.FRONT, "-1")
      and len(g.wind_calls) > 4, (len(g.wind_calls), g.wind_calls[:2], g.wind_calls[-2:]))
check("... the biome's other fire sources held off, the burn line on (one spark; live 2026-11-27 read foreign fires)",
      all(g.settings.get(k) is False for k in ("fireClockEnabled", "fireHawkSpreadEnabled", "scorchFruitEnabled"))
      and g.settings.get("burnLineEnabled") is True, g.settings)
covered = set((x0 + i, z0 + j) for x0, z0, w, h in g.plant_reads for i in range(w) for j in range(h))
check("... the stage reads every plant from the spark column a day's reach on, every map row, in FUEL_ROWS reads",
      covered >= set((x, z) for x in range(W.SPARK_X, W.SPARK_X + W.DAY_REACH + 1) for z in range(250))
      and max(h for _, _, _, h in g.plant_reads) <= W.FUEL_ROWS, g.plant_reads[:6])
check("... the stage's fuel_walk is the map's: a day's reach", man.get("walk") == W.DAY_REACH, man.get("walk"))
check("... one load of the site and one spark, one cell, at SPARK_SIZE", g.loads == [0] and len(g.lit) == 1
      and g.lit[0] == (W.SPARK_X, g.lit[0][1], W.SPARK_SIZE) and g.shelters == 1, (g.loads, g.lit, g.shelters))
check("... captures named by hour, none asked below PPC_FLOOR", g.shots and all(s[2] >= W.PPC_FLOOR for s in g.shots)
      and [s[0] for s in g.shots][0] == "fcr_h01", g.shots)
_src3 = open(os.path.join(HERE, "fire_catches_live.py"), encoding="utf-8").read()
check("... wild animals are cleared from the spark's column to the map's east edge (fcr_c5: a fire-hawk past the old band)",
      "t._clear_pawns(V._rs((SPARK_X, 0, size[0] - SPARK_X, size[1])))" in _src3)
# the live planted reading: Ignition's moving fire off, vanilla's own windless spread burns the spark
gv = Game()
xv = run(gv, env={W.PLANT_VANILLA_ENV: "1"})
rv = [rw["check"] for rw in (xv["manifest"] or {}).get("rows", []) if rw["ok"] is False]
print("[fcr-self] planted vanilla fire (moving fire off): verdict %s, rows NOT %r, downwind %r, moving fire after %r cases 1" % (
    xv["verdicts"].get("fire_catches_verdict"), rv, [rw["worst"] for rw in (xv["manifest"] or {}).get("rows", [])
                                                     if rw["check"] == DW_ROW], gv.ign_settings.get("movingFireEnabled")))
check("planted vanilla fire: the stage sets movingFireEnabled off, the verdict FAILs on the downwind row, the switch is "
      "put back on after", xv["verdicts"].get("fire_catches_verdict") == "FAIL"
      and DW_ROW in rv and gv.ign_settings.get("movingFireEnabled") is True
      and (xv["manifest"] or {}).get("planted_fault") == W.PLANT_VANILLA_ENV, (xv["verdicts"], xv["why"], rv))
# SITE (Pyrelands 0.3.0 visit 1, the rebuilt registered site: 19 rows, 0 clean): a ruin in every row's corridor; the stage
# clears the best row's ruins and the chain runs
gr = Game()
gr.ruins0 = [(80, z) for z in range(0, 250, 5)]
gr.ruins = list(gr.ruins0)
xr = run(gr)
check("ruins in every corridor: the stage clears the picked row's and the chain reaches its verdict rows",
      all(xr["verdicts"].get(c) == "PASS" for c in ("fire_catches_stage", "fire_catches_burn")) and gr.shelters == 1
      and any(n.startswith("buildings cleared from a corridor") for n, _v in xr["notes"]), (xr["verdicts"], xr["why"], gr.shelters))
gr2 = Game()
gr2.ruins0 = [(80, z) for z in range(0, 250, 5)]
gr2.ruins = list(gr2.ruins0)
gr2.pawn_rows = True
xr2 = run(gr2)
check("foil: a pawn in every corridor still leaves the stage UNMEASURED (no ruin clearing makes a pawn's row clean)",
      xr2["verdicts"].get("fire_catches_stage") == "UNMEASURED", (xr2["verdicts"], xr2["why"]))
for label, setup, comp, want in (
        ("a spark that never takes", lambda gm: setattr(gm, "dud", True), "fire_catches_verdict", "FAIL"),
        ("a fire with no Ignition record (a stray) from hour 3", lambda gm: setattr(gm, "stray_at", 3), "fire_catches_verdict",
         "FAIL"),
        ("a new error line", lambda gm: gm.log.append({"type": "Error", "text": "planted"}), "fire_catches_no_error_line",
         "FAIL"),
        ("a pawn in every corridor", lambda gm: setattr(gm, "pawn_rows", True), "fire_catches_stage", "UNMEASURED"),
        ("the weather turned at hour 5", lambda gm: setattr(gm, "rain_at", 5), "fire_catches_verdict", "UNMEASURED")):
    gm = Game()
    setup(gm)
    y = run(gm)
    check("planted %s: the %s is %s" % (label, comp, want), y["verdicts"].get(comp) == want, (y["verdicts"], y["why"]))
gm = Game()
gm.flood_at = 6
y = run(gm)
check("a burn over half the open ground is no FAIL of 0.3.0's bar: the verdict holds, the share is in the manifest",
      y["verdicts"].get("fire_catches_verdict") == "PASS" and max(v for _h, v in (y["manifest"] or {}).get("share_by_hour", [(0, 0)]))
      > 0.5, (y["verdicts"], y["why"]))
gm = Game()
gm.unread_at = 3
y = run(gm)
check("planted a burn cut short at hour 3: the verdict is UNMEASURED (no verdict on a partial burn)",
      y["verdicts"].get("fire_catches_burn") == "UNMEASURED" and y["verdicts"].get("fire_catches_verdict") == "UNMEASURED"
      and "before its end" in y["why"].get("fire_catches_verdict", ""), (y["verdicts"], y["why"]))
gm = Game()
gm.shot_fail_at = 2
y = run(gm)
_fs = [s for s in (y["manifest"] or {}).get("shots", []) if s.get("hour") == 2]
check("planted a refused capture at hour 2: the burn reads on to its end and the verdict stands; the manifest keeps the "
      "refusal (live 2026-12-15: an hour-8 band refused ended the burn, no verdict)",
      y["verdicts"].get("fire_catches_burn") == "PASS" and y["verdicts"].get("fire_catches_verdict") == "PASS"
      and len(_fs) == 1 and _fs[0].get("path") is None and "does not fit" in (_fs[0].get("error") or "")
      and (y["manifest"] or {}).get("hours", 0) > 2, (y["verdicts"], y["why"], _fs))
later_hour = next(hour for hour in W.CAPTURE_HOURS if hour > gm.shot_fail_at)
later_name = "fcr_h%02d" % later_hour
check("the next scheduled capture after the refusal reaches the manifest",
      any(name == later_name for name, _, _ in gm.shots)
      and any(s.get("hour") == later_hour and s.get("path") == "D:\\fake\\%s.png" % later_name
              for s in (y["manifest"] or {}).get("shots", [])), gm.shots)
gm = Game(cover=0.40)
y = run(gm)
check("thin grass on every row: the stage grows the corridor and the opportunity is valid", y["manifest"] and
      y["manifest"]["planted"] and y["manifest"]["valid"], (y["manifest"] or {}).get("why"))
gm = Game()
gm.ungov_at = 3
y = run(gm)
rows3 = (y["manifest"] or {}).get("rows") or []
check("planted the spark cell burning with no Ignition record from hour 3: the verdict FAILs on that row alone",
      y["verdicts"].get("fire_catches_verdict") == "FAIL"
      and [rw["check"] for rw in rows3 if rw["ok"] is False] == ["a fire Ignition's edge did not light"],
      ([(rw["check"], rw["ok"]) for rw in rows3], y["why"]))
gm = Game()
gm.cut(W.SPARK_X + 40, W.SPARK_X + 42)
y = run(gm)
check("planted a firebreak across every row (bare, unplantable, 2 cells): the stage is UNMEASURED, a firebreak, no burn",
      y["verdicts"].get("fire_catches_stage") == "UNMEASURED" and "firebreak" in y["why"].get("fire_catches_stage", "")
      and not gm.lit, (y["verdicts"], y["why"], gm.lit))
gm = Game()
gm.cut(W.SPARK_X + 40, W.SPARK_X + 42, plantable=True)
y = run(gm)
check("planted a bare plantable band across every row: the stage grows it over and the opportunity is valid", y["manifest"]
      and y["manifest"]["planted"] and y["manifest"]["valid"] and y["manifest"]["walk"] == W.DAY_REACH,
      (y["verdicts"], y["why"], (y["manifest"] or {}).get("walk")))
gm = Game()
gm.plants_cut = True
y = run(gm)
check("planted an incomplete plant read: the stage is UNMEASURED and lights nothing", y["verdicts"].get("fire_catches_stage")
      == "UNMEASURED" and "plants unreadable" in y["why"].get("fire_catches_stage", "") and not gm.lit, (y["verdicts"], y["why"]))

# ---- 4. the record
check("validation.py registers fire_catches_and_runs", any(
    getattr(k, "name", None) == "fire_catches_and_runs" or k == "fire_catches_and_runs"
    or (isinstance(k, tuple) and k[0] == "fire_catches_and_runs") for k in V.suite.chains))
tt = json.load(open(os.path.join(CONCEPT, "version", "test_table.json"), encoding="utf-8"))
row = (tt["tests"].get("sc_fire_catches_and_runs") or {}) if isinstance(tt.get("tests"), dict) else {}
check("the table's row is the bar's and its entry is the registered chain", row.get("for_bar") == "fire_catches_and_runs"
      and row.get("entry") == "fire_catches_and_runs" and str(row.get("file", "")).endswith("Pyrelands/validation.py"),
      {k: row.get(k) for k in ("for_bar", "file", "entry")})
check("the table's command names the chain", re.search(r"--chains fire_catches_and_runs\b", str(row.get("command"))) is not None,
      row.get("command"))
check("the chain's docstring carries the table's command", str(row.get("command")) in (W.__doc__ or ""), row.get("command"))

print("%s: %d checks, %d failed" % (os.path.basename(__file__), N["run"], N["bad"]))
sys.exit(1 if N["bad"] else 0)

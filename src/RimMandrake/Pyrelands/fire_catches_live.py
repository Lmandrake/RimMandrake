"""sc_fire_catches_and_runs (bar fire_catches_and_runs, restated for 0.3.0 in design/concepts/Pyrelands/record.json:
"A spark that lands in standing grass ... takes hold and grows instead of guttering out, and on the same day it was lit a
single burning spot becomes a downwind front that the player must answer, with a scorched trail behind it"; vision.md
0.3.0 line 20: the bar "drops the 0.1.0 comparison and the retired never-a-flood clause"). One chain of the Pyrelands
suite (validation.py registers it through register()). Owner: "The fire barely catches... I had expected faster spread."

  fire_catches_and_runs  One pass on Ignition's fire (0.3.0: Ignition's moving edge, RM_FireEdgeKernel, spreads every
                         ground fire; Pyrelands' own carry is retired). A fresh load of the registered Pyrelands site
                         (the suite's fresh map), weather forced clear, Ignition wind pointed east
                         (PyrelandsFireFront.SetFrontWindForTest(0), strength 4, renewed hourly), moving fire on at
                         Ignition's shipped Fire pace (DefaultFirePace, read back from the game). The spark: one cell lit by
                         jawa/map_fire start (FireUtility.TryStartFireIn) at fire size 0.1 on the row whose downwind
                         corridor holds the most standing ember grass among the rows whose plants carry a line a day's
                         reach (fuel_walk). When no such row reaches COVER_MIN, or none walks, the stage grows ember grass
                         over the best clean corridor (set_plants, plantable cells only) and reads it again; the manifest
                         names what it planted. A firebreak still there (bare ground nothing grows on) is UNMEASURED.
    valid opportunity    the spark cell holds ember grass, the corridor downwind of it to the edge is at least COVER_MIN
                         ember grass, its plants let a line walk a day's reach from the spark (fuel_walk: no firebreak),
                         the weather stayed clear, no pawn and no building lies in the corridor (DAY_REACH x 2 HALF_W).
                         Wild animals east of the spark are taken off the map first (fcr_c5, 2026-12-10: a wild fire-hawk
                         downed by the burn beyond the old band stopped the advance), the site's colonists wait in
                         validation's sealed shelter. Otherwise UNMEASURED, never a verdict on the mod.
    success              the spark burns at hour 1 (it takes hold); a front FLANK_WIDTH wide by FRONT_HOURS (a single spot
                         becomes a front the same day); the burn runs downwind: the head's travel downwind is at least
                         DOWNWIND_RATIO times the burn's backing upwind, read at the last hour whose backing has not met
                         the upwind map edge (downwind()); a scorched trail of black cells stands behind the front at the
                         end; a blind judge reads a grass fire that has become a downwind front (read beside the run on
                         the manifest's captures, its answer a row component of its own).
    forbidden            a fire Ignition's edge did not light (no Ignition burn record at two successive hourly reads:
                         ungoverned()); a new Player.log error line. The burning or black share of open ground is
                         recorded in the manifest only: 0.3.0 dropped the never-a-flood clause from this bar
                         (sc_burn_line_walks decides the burned share).
    end                  one game day, or the head at the corridor's east end. Reads every hour, captures at CAPTURE_HOURS
                         and at the end.
    planted              PYRE_PLANT_FCR_VANILLA_FIRE=1: the same pass with Ignition's moving fire off, so vanilla's own
                         spread (no wind, no edge) burns the spark: a state known bad for a bar that says the fire runs
                         downwind on Ignition's fire. The verdict must read FAIL.

Run (the pyrelands tier, a free game, python.exe, the bridge env of that game):
    python.exe src/RimMandrake/Utils/northstar_driver/cli.py run --mod Pyrelands --plan src/RimMandrake/Pyrelands/northstar_plan.py --no-record --chains fire_catches_and_runs
Offline: python3 src/RimMandrake/Pyrelands/selftest_pyrelands_fire_catches.py
"""
import datetime
import json
import math
import os
import re

GRASS = "RM_FE_Plant_EmberGrass"
FRONT = "RimMandrake.Pyrelands.PyrelandsFireFront"   # SetFrontWindForTest: Ignition's wind fixture (6000 ticks a call)
PROBE = "RimMandrake.Pyrelands.FireCatchesProbe"     # FireEcologyHook.cs: Corridor, Burn (read-only)
HOUR, DAY = 2500, 60000                 # GenDate.TicksPerHour, TicksPerDay
SPARK_SIZE = 0.1                        # the contract: FireUtility.TryStartFireIn at size 0.1
BEARING = 90                            # compass east (+x) for FireCatchesProbe.Corridor and axes()
IGN_BEARING = (90 - BEARING) % 360      # Ignition east (0 = +x, 90 = +z) for PyrelandsFireFront.SetFrontWindForTest
FLANK_WIDTH = 10                        # RM_BurnKernel.FlankWidth (the selftest reads it from the C# file)
HEAL_REACH = 5                          # RM_BurnKernel.HealReach: the front's gaps passed (the selftest reads it too)
CARRY_REACH = 2                         # RM_BurnKernel.WindCarryReach: a carry lights at most 2 cells on (the selftest
                                        # reads it); a heal or a flank lights one cell beside the carry's target
FRONT_HOURS = 24                        # bar: "on the day it is lit it is a front" (selftest_pyrelands_fire_pace.FRONT_HOURS)
DOWNWIND_RATIO = 2.0                    # bar "a downwind front": the head goes at least twice as far downwind as the burn
                                        # backs upwind. Ignition's travel (RM_FireEdgeKernel.TravelTicks) at the scene's
                                        # forced wind (strength 4, PyrelandsFireFront.SetFrontWindForTest) is about 6 times
                                        # faster straight downwind than straight upwind at any dryness (the selftest
                                        # recomputes it); vanilla's own spread has no wind, about 1 (the planted reading)
COVER_MIN = 0.70                        # the lowest cover T_FIRE_PACE_MODEL_OFFLINE reads: the live corridor stays inside it
DAY_REACH = 150                         # MEASURED: the model's worst day-one head at the slider's high end (250) is 134
                                        # cells (blobbed maps; 113 at the default 200); the selftest re-measures it
HALF_W = 30                             # MEASURED: the model's worst day-one |across| at 200 and 250, 26.0 cells (re-measured
                                        # by the selftest)
SPARK_X = 12                            # cells in from the west edge: room behind the spark, the head's whole map ahead
ROW_STEP = 10                           # candidate spark rows, every 10 cells, HALF_W off the north and south edges
FUEL_ROWS = 50                          # map rows per jawa/list_things read of the plants (live 2026-11-27: 5 reads, 2.8 s)
FUEL_LIMIT = (DAY_REACH + 1) * FUEL_ROWS      # one plant a cell at most: a read never truncates (isCompleteList is checked too)
CAPTURE_HOURS = (1, 2, 4, 6, 8, 12, 16, 20, 24)   # the hour-1 spark, then the burn every 2 hours to the 8th, every 4 after, and
                                        # the end. Visit 1 (fcr_c6, fcr_c7, 2026-12-10): at the shipped pace the head reaches
                                        # the corridor's end at hour 10, so (1, 6, 12, 24) gave the judge 1, 6 and the end
                                        # frame only, taken after the head had left the map: two fresh judges split YES/NO
                                        # on near-identical runs. The judge sees the front's travel, not one jump
SHOT_PX = 1500                          # a capture's long side at most (the agents' image limit), above PPC_FLOOR
PPC_FLOOR = 10                          # MEASURED: the game will not zoom out past about 8.3 px per cell (fcr_c4, 2026-12-10:
                                        # a 6 px/cell ask of the whole corridor read 8.3 twice and stopped the burn at hour
                                        # 10); a wider burn is shot at this floor in bands and stitched (play_zoom.shoot)
PLAY_PPC = 64                           # validation.R6_PLAY_PPC, the cap
HOLD_OFF = {"burnLineEnabled": True, "fireClockEnabled": False, "fireHawkSpreadEnabled": False,   # RM_PyrelandsSettings
            "scorchFruitEnabled": False}                    # fields, in 0.1.0 and now; the stage's isolation (register())
PLANT_VANILLA_ENV = "PYRE_PLANT_FCR_VANILLA_FIRE"   # planted: Ignition's moving fire off, vanilla's spread burns (FAIL)
OUT_ENV = "RM_FCR_DIR"
KERNEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Source", "Kernel", "RM_BurnKernel.cs")
IGN_KERNEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Ignition", "Source", "Kernel", "RM_MovingFireKernel.cs")


SCENE = "sc_fire_catches_and_runs"   # its bay in range_saves.json: the standing save its own fresh load reads

def kernel_const(name, path=KERNEL):
    """An int constant of RM_BurnKernel.cs, read from the C# (never a copied number); None when the file or name is gone."""
    try:
        with open(path, encoding="utf-8") as f:
            m = re.search(r"const int %s = (\d+);" % name, f.read())
    except OSError:
        return None
    return int(m.group(1)) if m else None


def ignition_const(name, path=IGN_KERNEL):
    """A double constant of Ignition's RM_MovingFireKernel.cs, read from the C#; None when absent."""
    try:
        with open(path, encoding="utf-8") as f:
            m = re.search(r"const double %s = ([0-9.]+);" % name, f.read())
    except OSError:
        return None
    return float(m.group(1)) if m else None


# Ignition's shipped Fire pace (RM_MovingFireKernel.cs DefaultFirePace): the pace the pass runs at, read back from the game
PACE_DEFAULT = ignition_const("DefaultFirePace")


def _pace_eq(got, want):
    return isinstance(got, (int, float)) and isinstance(want, (int, float)) and abs(float(got) - float(want)) <= 1e-3


def kv(line):
    """Pure. "a=1;b=x" -> {"a": "1", "b": "x"}; None for an error= line or a non-string."""
    if not isinstance(line, str) or line.startswith("error="):
        return None
    out = {}
    for part in line.split(";"):
        k, _, v = part.partition("=")
        if k:
            out[k] = v
    return out


def parse_burn(line):
    """Pure. FireCatchesProbe.Burn's line -> {"tick", "open", "stamps", "fires": [(x, z, carriedAt)], "burned": {(x, z)}}."""
    d = kv(line)
    if d is None or "fires" not in d or "burned" not in d:
        return None
    fires = [tuple(int(a) for a in c.split(":")) for c in d["fires"].split("|") if c]
    burned = set(tuple(int(a) for a in c.split(":")) for c in d["burned"].split("|") if c)
    return {"tick": int(d.get("tick", -1)), "open": int(d.get("open", 0)), "stamps": d.get("stamps") == "1",
            "fires": fires, "burned": burned}


def axes(bearing):
    r = math.radians(bearing)
    return math.sin(r), math.cos(r)


def along_across(cell, spark, bearing):
    wx, wz = axes(bearing)
    dx, dz = cell[0] - spark[0], cell[1] - spark[1]
    return dx * wx + dz * wz, dx * wz - dz * wx


def head(cells, spark, bearing):
    """Pure. The furthest along-wind distance of any cell from the spark (0 for none)."""
    return max([along_across(c, spark, bearing)[0] for c in cells] or [0.0])


DIRS8 = [(0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1)]   # pyre_burn_sim.DIRS8, clockwise from +z


def front_width(fire_cells, bearing, heal_reach=None):
    """Pure. T_FIRE_PACE_MODEL_OFFLINE's front (selftest_pyrelands_fire_pace.front_width, FlankPlan's measure): the burning
    cells projected on the perpendicular of the wind's snapped compass step (a diagonal step counts one cell per two units
    of x + z), the longest run with gaps up to HealReach passed; 0 for none."""
    heal = HEAL_REACH if heal_reach is None else heal_reach
    step = int(math.floor((bearing % 360.0) / 45.0 + 0.5)) % 8
    px, pz = DIRS8[(step + 2) % 8]
    a = sorted(set((x * px + z * pz) // (2 if px and pz else 1) for x, z in fire_cells))
    if not a:
        return 0
    best = run = 1
    for i in range(1, len(a)):
        run = run + (a[i] - a[i - 1]) if a[i] - a[i - 1] <= heal + 1 else 1
        best = max(best, run)
    return int(best)


def share(read):
    """Pure. (burning or black cells) / open cells of the map."""
    cells = set(read["burned"]) | set((f[0], f[1]) for f in read["fires"])
    return len(cells) / float(max(1, read["open"]))


def carry_steps(bearing, alone=False):
    """Pure. Every offset from a fire at which the wind can light a cell, from RM_BurnKernel's geometry: the carry's target
    T (WindProbes: d = 1..CARRY_REACH on, straight or on either diagonal), a flank (FlankPlan) or a heal (HealDirs at 90
    degrees) one cell beside T, a heal at 135 degrees one cell back beside T. alone=True keeps the carry's targets only:
    the walk of the line by its carry alone (a flank opens on the ground's noise, a heal only toward another lane).
    A wind on a compass quarter only (the scene's 90)."""
    if bearing % 90:
        raise ValueError("carry_steps: bearing %r is not on a compass quarter" % bearing)
    wx, wz = (int(round(v)) for v in axes(bearing))
    out = set()
    for d in range(1, CARRY_REACH + 1):
        for e in (0, d, -d):
            for da, dc in ((0, 0),) if alone else ((0, 0), (0, 1), (0, -1), (-1, 1), (-1, -1)):
                al, ac = d + da, e + dc
                if (al, ac) != (0, 0):
                    out.add((al * wx + ac * wz, al * wz - ac * wx))
    return sorted(out)


def flood(cells, start, bearing, keep=None, alone=False):
    """Pure. The cells of `cells` that a chain of carry steps reaches from `start` (start itself in), each inside keep(c)."""
    cells, steps = set(cells), carry_steps(bearing, alone)
    seen, todo = {tuple(start)}, [tuple(start)]
    while todo:
        x, z = todo.pop()
        for dx, dz in steps:
            c = (x + dx, z + dz)
            if c in cells and c not in seen and (keep is None or keep(c)):
                seen.add(c)
                todo.append(c)
    return seen


def back(cells, spark, bearing):
    """Pure. How far upwind of the spark the burn has backed: the furthest upwind along-wind distance (0 for none)."""
    return max([0.0] + [-along_across(c, spark, bearing)[0] for c in cells])


def downwind(hourly, spark, bearing, room):
    """Pure. -> (hour, head, back) at the last hourly read whose upwind backing is still short of the upwind map edge
    (back < room - 1: room is the cells between the spark and that edge), so the map edge never caps the backing that the
    head is compared with; None when no read holds a burning or black cell short of the edge."""
    out = None
    for h, r in hourly:
        cells = set(r["burned"]) | set((f[0], f[1]) for f in r["fires"])
        if not cells:
            continue
        bk = back(cells, spark, bearing)
        if bk < room - 1:
            out = (h, round(head(cells, spark, bearing), 1), round(bk, 1))
    return out


def ungoverned(hourly):
    """Pure. hourly: [(hour, parse_burn read)]. Cells burning with no Ignition burn record (the probe's third field,
    PyrelandsIgnitionBridge.BurnTickFromIgnition, -1) at two successive reads: a fire Ignition's edge did not light, so it
    burns by another rule than Ignition's fire (a fire Ignition lights is recorded at once)."""
    out, prev = set(), set()
    for _, r in hourly:
        now = set((f[0], f[1]) for f in r["fires"] if f[2] < 0)
        out |= now & prev
        prev = now
    return sorted(out)


def fuel_walk(fuel, spark, bearing, reach, half_w):
    """Pure. The furthest along-wind distance a carried line could walk from the spark over these fuel cells (plants), in
    the corridor (0..reach along, |across| <= half_w): every lit cell lies a carry step from its source. Less than reach
    is a firebreak the head cannot pass, on either build."""
    def keep(c):
        al, ac = along_across(c, spark, bearing)
        return 0 <= al <= reach and abs(ac) <= half_w
    if tuple(spark) not in set(fuel):   # a spark on bare ground lights nothing
        return 0
    return int(round(head(flood(fuel, spark, bearing, keep, alone=True), spark, bearing)))


def cover(corr):
    """Pure. A Corridor dict -> ember grass cells / corridor cells (water and rock count against it); 0 for none."""
    cells = int((corr or {}).get("cells") or 0)
    return int(corr["ember"]) / float(cells) if cells else 0.0


def corridor_rect(spark, size):
    """Pure. The east-wind corridor as a map rect (x, z, w, h): along [0, DAY_REACH], across +-HALF_W, inside the map."""
    x0, z0 = spark[0], max(0, spark[1] - HALF_W)
    x1, z1 = min(size[0] - 1, spark[0] + DAY_REACH), min(size[1] - 1, spark[1] + HALF_W)
    return x0, z0, x1 - x0 + 1, z1 - z0 + 1


def candidate_rows(size, half_w=HALF_W, step=ROW_STEP):
    """Pure. Map size (sx, sz) -> the spark rows z, each HALF_W off the north and south edges."""
    return list(range(half_w, size[1] - half_w, step))


STAGE_TRIES = 4   # spark rows a free stage tries before it reads UNMEASURED (each costs a corridor plant and a plants read)


def pick_row(reads, walks=None, need=None, buildings_ok=False):
    """Pure. [(z, Corridor dict)] -> (z, dict) with the most ember grass per corridor cell, no pawn and no building, and
    (walks given: {z: fuel_walk}) a walk of at least `need`; ties to the lowest z; None when no row is clean.
    buildings_ok: a row whose only fault is a building (a ruin the stage then clears) is a candidate too."""
    ok = [(z, d) for z, d in reads if d and int(d["pawns"]) == 0 and (buildings_ok or int(d["buildings"]) == 0)
          and int(d["cells"]) > 0 and (walks is None or walks.get(z, -1) >= need)]
    if not ok:
        return None
    return max(ok, key=lambda r: (cover(r[1]), -r[0]))


def opportunity(corr, weathers, walk=None, need=DAY_REACH):
    """Pure. (the picked corridor's Corridor dict, [weather at each hourly read], its fuel_walk, the walk it needs) ->
    (ok, why, rows). ok False is no valid opportunity (UNMEASURED)."""
    rows = []

    def row(name, ok, worst, limit, cases):
        rows.append({"check": name, "ok": bool(ok), "worst": worst, "limit": limit, "cases": cases})

    cells = int(corr["cells"]) if corr else 0
    cov = cover(corr)
    row("spark cell holds ember grass", bool(corr) and corr.get("emberAt") == "1", corr and corr.get("emberAt"), "1", 1)
    row("corridor ember grass to the edge", cov >= COVER_MIN, round(cov, 3), ">= %.2f" % COVER_MIN, cells)
    row("the plants carry a line a day's reach", walk is not None and walk >= need, walk,
        ">= %d cells on (fuel_walk)" % need, 1)
    row("pawns in a day's front", bool(corr) and int(corr["pawns"]) == 0, corr and corr.get("pawns"), "== 0", cells)
    row("buildings in a day's front", bool(corr) and int(corr["buildings"]) == 0, corr and corr.get("buildings"), "== 0", cells)
    notclear = [w for w in weathers if w != "Clear"]
    row("weather clear at every read", bool(weathers) and not notclear, notclear[:1] or "Clear", "Clear", len(weathers))
    bad = [r for r in rows if not r["ok"]]
    if bad:
        return False, "; ".join("%s %r (limit %s)" % (r["check"], r["worst"], r["limit"]) for r in bad), rows
    return True, "%d of %d opportunity checks hold" % (len(rows), len(rows)), rows


def verdict(hourly, spark, bearing, room):
    """Pure. hourly: [(hour, parse_burn read)] in hour order, the last at the end (day or edge); room: cells from the spark
    to the upwind map edge. -> rows, each with its worst value, its limit and its case count; "ok" None is UNMEASURED (a
    reading the run could not have). The blind judge's reading is a row component of its own, read beside the run."""
    rows = []

    def row(name, ok, worst, limit, cases):
        rows.append({"check": name, "ok": ok, "worst": worst, "limit": limit, "cases": cases})

    by_h = dict(hourly)
    h1 = by_h.get(1)
    row("the spark burns at hour 1", bool(h1) and len(h1["fires"]) > 0, len(h1["fires"]) if h1 else None, "> 0 fires", 1)
    front_h = None
    for h, r in hourly:
        if front_width([(f[0], f[1]) for f in r["fires"]], bearing) >= FLANK_WIDTH:
            front_h = h
            break
    row("a front FlankWidth wide by hour %d" % FRONT_HOURS, front_h is not None and front_h <= FRONT_HOURS,
        front_h, "<= %d h, width >= %d" % (FRONT_HOURS, FLANK_WIDTH), len(hourly))
    dw = downwind(hourly, spark, bearing, room)
    row("the burn runs downwind (head over upwind backing)", None if dw is None else dw[1] >= DOWNWIND_RATIO * max(dw[2], 1.0),
        None if dw is None else {"hour": dw[0], "head": dw[1], "back": dw[2]},
        ">= %g x max(back, 1), at the last read whose backing is short of the upwind edge (%d cells)%s" % (
            DOWNWIND_RATIO, room, "" if dw else "; owed: no read short of the edge"), len(hourly))
    last = hourly[-1][1] if hourly else None
    black = sorted(set(last["burned"]) - set((f[0], f[1]) for f in last["fires"])) if last else []
    row("a scorched trail behind the front at the end", bool(black), len(black), "> 0 black cells", 1)
    free = ungoverned(hourly)
    row("a fire Ignition's edge did not light", not free and bool(hourly), len(free), "== 0 (first %r)" % free[:3],
        len(hourly))
    return rows


def end_reached(hour, read, spark, bearing, edge):
    """Pure. The chain's end: one game day, or the head at the map edge."""
    if hour >= DAY // HOUR:
        return True
    cells = set(read["burned"]) | set((f[0], f[1]) for f in read["fires"])
    return head(cells, spark, bearing) >= edge - 1


def shot_rect(cells, size, pad=5):
    """Pure. The burn's bounding box plus `pad`, inside the map -> (x, z, w, h); None for no cells."""
    if not cells:
        return None
    xs, zs = [c[0] for c in cells], [c[1] for c in cells]
    x0, z0 = max(0, min(xs) - pad), max(0, min(zs) - pad)
    x1, z1 = min(size[0] - 1, max(xs) + pad), min(size[1] - 1, max(zs) + pad)
    return x0, z0, x1 - x0 + 1, z1 - z0 + 1


def shot_ppc(rect):
    """Pure. Pixels per cell so the capture's long side stays at or under SHOT_PX, at most play zoom, at least PPC_FLOOR
    (a wider burn is shot in bands at the floor and stitched by play_zoom.shoot)."""
    return max(PPC_FLOOR, min(PLAY_PPC, SHOT_PX // max(rect[2], rect[3])))


def error_lines(lines):
    """Pure. _log_since lines -> the error and exception lines."""
    return [str(m.get("text", ""))[:240] for m in lines or []
            if str(m.get("type") or m.get("level") or "").lower() in ("error", "exception")]


def out_dir(stamp=None):
    """$RM_FCR_DIR, else D:\\ClaudeWork\\rimmandrake\\fire_catches\\<stamp> (scratch: the judge reads it)."""
    base = os.environ.get(OUT_ENV)
    if not base:
        root = r"D:\ClaudeWork\rimmandrake\fire_catches" if os.name == "nt" else "/mnt/d/ClaudeWork/rimmandrake/fire_catches"
        base = os.path.join(root, stamp or datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
    return base


def write_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, default=str)
    return path


def register(suite, V):
    """Adds fire_catches_and_runs to the Pyrelands suite. V is validation.py's namespace."""
    state = {}

    def call(t, cls, method, args):
        r = t.bridge_call("jawa/static_call", type=cls, method=method, args=str(args))
        return (r or {}).get("result") if V._live(t) else None

    def plants(t, size):
        """The cells holding a plant along the corridors' reach, every row; None for an incomplete read."""
        fuel = set()
        for z0 in range(0, size[1], FUEL_ROWS):
            r = t.bridge_call("jawa/list_things", rect=V._rs((SPARK_X, z0, DAY_REACH + 1, min(FUEL_ROWS, size[1] - z0))),
                              group="Plant", limit=FUEL_LIMIT)
            if not r or r.get("isCompleteList") is not True:
                return None
            fuel |= set((int(p["x"]), int(p["z"])) for p in r.get("things") or [])
        return fuel

    def clear_buildings(t, spark, size):
        """Destroy every artificial building (BuildingArtificial: the ProbeCorridor's own count) in the spark's corridor,
        cell by cell, so natural rock is never mined. -> {"rect", "cells", "defs"}."""
        rect = corridor_rect(spark, size)
        r = t.bridge_call("jawa/list_things", rect=V._rs(rect), group="BuildingArtificial", limit=5000) or {}
        rows = r.get("things") or []
        cells = sorted(set((int(b["x"]), int(b["z"])) for b in rows if b.get("x") is not None))
        if cells:
            t.bridge_call("jawa/destroy_batch", rects=";".join("%d,%d,1,1" % c for c in cells), categories="Building")
        return {"rect": rect, "cells": len(cells), "defs": sorted(set(str(b.get("def")) for b in rows))[:12],
                "complete": r.get("isCompleteList")}

    def weather(t):
        a = V._ash(t, "0,0,1,1")
        return a.get("weather") if a else None

    def pace_read(t):
        """Ignition's RM_IgnitionSettings.firePace, read back after the set (None: unreadable)."""
        r = t.bridge_call("jawa/mod_settings_field", typeName=V.IGNITION_SETTINGS, action="get", field="firePace")
        try:
            return round(float(str((r or {}).get("value"))), 4)
        except (TypeError, ValueError):
            return None

    def hold_wind(t):
        """Hold Ignition's wind pointing east (one SetFrontWindForTest forcing lasts 6000 ticks, so renewed hourly)."""
        wind = call(t, FRONT, "SetFrontWindForTest", IGN_BEARING)
        if V._live(t) and str(wind).strip().lower() != "true":
            V._unmeasured(t, "could not stage Ignition wind %d (compass %d): %r" % (IGN_BEARING, BEARING, wind))
        return wind

    def stage(t, p, pace, moving=True, row=None):
        """The pass's stage into p: a fresh load of the registered site, the spark row picked (row: forced to that row), the
        corridor grown if thin, Ignition at `pace` with moving fire `moving` (False only for the planted reading)."""
        if V._live(t):
            mid, why = V._load_registered_site(t, SCENE)   # the contract: a fresh map
            if mid is None:
                V._unmeasured(t, "SITE: %s" % why)
            V._on_site(t)
        t.bridge_call("jawa/weather_set", weather="Clear", lockWeather=True)
        V._extinguish(t)
        # one spark: the biome's other fire sources held off for the run (the fire clock's fronts and scar arc, the
        # fire hawks' twigs, scorch fruit), while Ignition's wind and moving fire stay on at the asked firePace
        V._set(t, HOLD_OFF)
        V._set_ignition(t, dict(windEnabled=True, movingFireEnabled=bool(moving), firePace=pace))
        wind = hold_wind(t)
        size = V._map_size(t) if V._live(t) else (250, 250)
        if V._live(t) and callable(getattr(t, "_clear_pawns", None)):
            # SITE (Pyrelands 0.2.0 visit 1, 2026-11-29, the registered site): a corridor is 150 by 61 cells, and wild animals
            # wander through most of them: fire_catches_7 and _9 found 0 clean rows of 17-18, and _8's shipped pass found the
            # baseline's row taken, each UNMEASURED. In both passes the wild
            # animals in the corridors' band are taken off the map first (suite._clear_pawns: never the site's colonists); the
            # fire's spread over plants is the claim, not the animals.
            # SITE (Pyrelands 0.3.0 visit 1, fcr_c5, 2026-12-10): Ignition's shipped pace runs the head to the corridor's
            # east end in about 10 hours, past DAY_REACH, and a wild fire-hawk downed beyond the old band stopped the
            # advance at hour 9 (safe_advance: downed). Every wild animal east of the spark is taken off the map.
            p["clearedPawns"] = t._clear_pawns(V._rs((SPARK_X, 0, size[0] - SPARK_X, size[1])))
        if V._live(t):
            # SITE (Pyrelands 0.3.0 visit 1, 2026-12-10, ArchBig, the rebuilt registered site v030): 19 spark rows, 0
            # clean (fire_catches_2..4): the site's own colonists, whom _clear_pawns never takes, stood in the corridors'
            # band, and the site's ruins stood in the rest. The colonists wait in validation's sealed shelter
            # (R6_SHELTER, on PAD_SLEEP, east of the band); a ruin in the picked corridor is cleared below.
            p["shelter"] = V._r6_shelter(t)
        reads = []
        for z in candidate_rows(size) if row is None else [row]:
            reads.append((z, kv(call(t, PROBE, "Corridor", "%d,%d,%d,%d,%d" % (SPARK_X, z, BEARING, DAY_REACH, HALF_W)))))
        need = min(DAY_REACH, size[0] - 1 - SPARK_X)
        fuel = plants(t, size) if V._live(t) else set()
        if fuel is None:
            V._unmeasured(t, "the corridor's plants unreadable (jawa/list_things incomplete)")
        walks = dict((z, fuel_walk(fuel, (SPARK_X, z), BEARING, need, HALF_W)) for z, _ in reads)
        # a row whose plants carry a line a day's reach first (live 2026-11-27: z 40, the best cover, holds a bare patch
        # 4 cells downwind; both builds stopped at head 5 and its fuel_walk reads 5); a clean row else, planted below
        # SITE (Pyrelands 0.2.0 visit 1, 2026-11-29, ArchSmall, the registered site): the baseline picked z 40, whose thin
        # corridor was planted and then still walked 5 of 150 (a bare patch 4 cells downwind, as on 2026-11-27): the run
        # read UNMEASURED with 10 walkable rows left. A freely picked row that is still a firebreak after planting is
        # dropped and the next best row is staged, up to STAGE_TRIES rows; a forced row (the shipped pass) is not.
        tried, cleared = [], {}
        while True:
            pick = (pick_row(reads, walks, need) or pick_row(reads)) if V._live(t) else (size[1] // 2 if row is None else row, None)
            if pick is None and V._live(t):
                # no clean row: the best pawn-free row's corridor is cleared of its buildings (the site's ruins; the
                # claim is a grass fire's spread, and a building in a day's reach spoils the opportunity) and read again
                alt = pick_row(reads, walks, need, buildings_ok=True) or pick_row(reads, buildings_ok=True)
                if alt is not None and alt[0] not in cleared:
                    cleared[alt[0]] = clear_buildings(t, (SPARK_X, alt[0]), size)
                    reads = [(rz, kv(call(t, PROBE, "Corridor", "%d,%d,%d,%d,%d" % (SPARK_X, rz, BEARING, DAY_REACH, HALF_W))))
                             if rz == alt[0] else (rz, rd) for rz, rd in reads]
                    continue
            if pick is None:
                clean = sum(1 for _z, d in reads if d and int(d["pawns"]) == 0 and int(d["buildings"]) == 0 and int(d["cells"]) > 0)
                V._unmeasured(t, "no spark row holds a corridor clear of pawns and buildings (%d rows, %d clean, %d walkable, "
                                 "dropped after planting %r)" % (len(reads), clean, sum(1 for w in walks.values() if w >= need), tried)
                              if row is None else "the baseline's spark row %d no longer holds a clean corridor" % row)
            z, corr = pick
            spark = (SPARK_X, z)
            planted = None
            if V._live(t) and corr and (cover(corr) < COVER_MIN or walks.get(z, -1) < need):
                # staging: the site's own grass is too thin, or broken by a firebreak, on every clean row; grow ember grass
                # over the corridor's plantable cells (set_plants skips the rest) so the opportunity is the contract's,
                # then read it again
                planted = corridor_rect(spark, size)
                V._plants(t, GRASS, planted, growth=1.0)
            elif V._live(t) and corr and corr.get("emberAt") != "1":   # staging: the spark cell's own blade, grown
                planted = (SPARK_X, z, 1, 1)
                V._plants(t, GRASS, planted, growth=1.0)
            if planted:
                corr = kv(call(t, PROBE, "Corridor", "%d,%d,%d,%d,%d" % (SPARK_X, z, BEARING, DAY_REACH, HALF_W)))
                fuel = plants(t, size)
                if fuel is None:
                    V._unmeasured(t, "the planted corridor's plants unreadable (jawa/list_things incomplete)")
            walk = fuel_walk(fuel, spark, BEARING, need, HALF_W) if V._live(t) else None
            print("[fcr-check] stage (pace %s): wind set %r (asked %d); spark %r; corridor %r; rows read %d; fuel_walk %r of %d "
                  "(walkable rows %d of %d)" % (pace, wind, BEARING, spark, corr, len(reads), walk, need,
                                                sum(1 for w in walks.values() if w >= need), len(walks)), flush=True)
            if not V._live(t) or row is not None or walk is None or walk >= need or len(tried) + 1 >= STAGE_TRIES:
                break
            tried.append((z, walk))
            print("[fcr-check] stage: row %d walks %d of %d after planting; next row (%d tried)" % (z, walk, need, len(tried)),
                  flush=True)
            # every remaining row's corridor is read again too: after a planting the first reads no longer describe the map (visit 1,
            # fire_catches_7: one row dropped, then '0 clean' among 18 rows that were clean before it)
            reads = [(rz, kv(call(t, PROBE, "Corridor", "%d,%d,%d,%d,%d" % (SPARK_X, rz, BEARING, DAY_REACH, HALF_W))))
                     for rz, _rd in reads if rz != z]
            # the planting changed the map's fuel: every row's walk is read again on it (visit 1: the planted run kept the
            # pre-planting walks and found no row among 17 after two drops)
            walks = dict((rz, fuel_walk(fuel, (SPARK_X, rz), BEARING, need, HALF_W)) for rz, _rd in reads)
        if tried:
            V._note(t, "spark rows dropped as firebreaks after planting (pace %s)" % pace, tried)
        if cleared:
            V._note(t, "buildings cleared from a corridor (pace %s)" % pace, cleared)
        p["clearedBuildings"] = cleared
        if V._live(t) and walk < need:
            V._unmeasured(t, "a firebreak: the plants carry a line %d of %d cells from the spark %r" % (walk, need, spark))
        # set only past every stage check: the burn lights no spark on an UNMEASURED stage
        p.update(spark=spark, corr=corr, wind=wind, size=size, edge=int((corr or {}).get("edge") or size[0]),
                 planted=planted, walk=walk, need=need)
        V._note(t, "the spark row and its corridor (pace %s)" % pace,
                {"spark": spark, "corridor": corr, "rows": len(reads), "wind": wind})
        p["mark"] = V._log_mark(t)

    def burn(t, p, shoot=True):
        """One pass's burn: one spark lit, a read every hour to the day end or the edge, captures when shoot."""
        if not V._live(t):
            return
        if "spark" not in p:   # _comp frees the next row after an UNMEASURED stage: no spark row, nothing to light
            V._unmeasured(t, "no spark lit: the stage set no spark row")
        spark = p["spark"]
        since = t.session._ticks()
        # what is black before the spark is lit is not the spark's: the stage's extinguish of the site's own standing
        # burn stamps its cells at this very tick (live 2026-11-27: 2 cells 171 along the wind read as the hour-1 head)
        pre = parse_burn(call(t, PROBE, "Burn", since))
        if pre is None:
            V._unmeasured(t, "FireCatchesProbe.Burn unreadable before the spark")
        print("[fcr-check] before the spark: fires %d %s, burned %d %s (set aside)" % (
            len(pre["fires"]), pre["fires"][:4], len(pre["burned"]), sorted(pre["burned"])[:4]), flush=True)
        if pre["fires"]:
            V._unmeasured(t, "not one spark: %d fires burn before it is lit (%s)" % (len(pre["fires"]), pre["fires"][:4]))
        p["pre_burned"] = pre["burned"]
        lit = t.bridge_call("jawa/map_fire", action="start", rect=V._rs((spark[0], spark[1], 1, 1)), fireSize=SPARK_SIZE)
        hourly, weathers, shots = [], [], []
        p.update(hourly=hourly, weathers=weathers, shots=shots)   # kept as read: a burn cut short still leaves its hours
        for hour in range(1, DAY // HOUR + 1):
            hold_wind(t)
            V._wait(t, HOUR)
            if not V._live(t):
                break
            r = parse_burn(call(t, PROBE, "Burn", since))
            if r is None:
                V._unmeasured(t, "FireCatchesProbe.Burn unreadable at hour %d" % hour)
            r["burned"] -= pre["burned"]
            hourly.append((hour, r))
            weathers.append(weather(t))
            cells = r["burned"] | set((f[0], f[1]) for f in r["fires"])
            print("[fcr-check] hour %d: fires %d, burned %d, head %.1f, back %.1f, width %d, share %.4f, unrecorded %d" % (
                hour, len(r["fires"]), len(r["burned"]), head(cells, spark, BEARING), back(cells, spark, BEARING),
                front_width([(f[0], f[1]) for f in r["fires"]], BEARING), share(r),
                sum(1 for f in r["fires"] if f[2] < 0)), flush=True)
            print("[fcr-check] hour %d: the head cell %s, the back cell %s, tick %d" % (
                hour, max(cells, key=lambda c: along_across(c, spark, BEARING)[0]) if cells else None,
                min(cells, key=lambda c: along_across(c, spark, BEARING)[0]) if cells else None, r["tick"]), flush=True)
            done = end_reached(hour, r, spark, BEARING, p["edge"])
            if shoot and (hour in CAPTURE_HOURS or done):
                rect = shot_rect(r["burned"] | set((f[0], f[1]) for f in r["fires"]), p["size"])
                if rect:
                    # padding=0: shot_rect already pads and keeps inside the map; the suite's own padding cell
                    # (play_zoom.shoot pads unclamped) asked for x = -1 at the map's west edge and stopped both
                    # continuation-2 runs at hour 6 (fcr_c2, fcr_c3)
                    shot = {"hour": hour, "rect": rect, "path": None}
                    try:
                        shot["path"] = t.screenshot(name="fcr_h%02d" % hour, rect=tuple(rect), ppc=shot_ppc(rect),
                                                    padding=0)
                    except Exception as e:   # a picture is for the eye, no verdict row reads it: a refused capture
                        # is kept in the manifest and the burn reads on (live 2026-12-15: the hour-8 play-zoom band
                        # 73x77 was refused by the viewport and ended the burn with no verdict)
                        shot["error"] = str(e)[:300]
                        print("[fcr-check] hour %d: capture refused, the burn reads on: %s" % (hour, shot["error"]),
                              flush=True)
                    shots.append(shot)
            if done:
                p["ended"] = hour
                break
        p["lit"] = lit

    @suite.chain("fire_catches_and_runs")
    @V._teardown(fire=True, weather=True)
    def fire_catches_and_runs(t):
        state.clear()
        state["dir"] = out_dir()
        vanilla = os.environ.get(PLANT_VANILLA_ENV) == "1"
        try:
            with V._comp(t, "fire_catches_stage"):
                if PACE_DEFAULT is None:
                    V._unmeasured(t, "DefaultFirePace unreadable in %s" % IGN_KERNEL)
                if vanilla:
                    V._note(t, "PLANTED FAULT", "%s=1: Ignition's moving fire off for the pass, vanilla's own spread burns "
                                                "the spark" % PLANT_VANILLA_ENV)
                stage(t, state, PACE_DEFAULT, moving=not vanilla)
                state["pace"] = pace_read(t) if V._live(t) else PACE_DEFAULT
                print("[fcr-check] firePace read back %r (asked %s), moving fire %s" % (state["pace"], PACE_DEFAULT,
                                                                                      not vanilla), flush=True)
                if not _pace_eq(state["pace"], PACE_DEFAULT):
                    V._unmeasured(t, "the game reads firePace %r, not the shipped %s" % (state["pace"], PACE_DEFAULT))
            V._independent(t)
            with V._comp(t, "fire_catches_burn"):
                burn(t, state)
            V._independent(t)
            with V._comp(t, "fire_catches_verdict"):
                if V._live(t):
                    if "hourly" not in state:
                        V._unmeasured(t, "no burn to judge: the stage set no spark row")
                    spark = state["spark"]
                    if not state.get("ended"):   # a burn cut short (an UNMEASURED read or capture) is no reading and no verdict
                        V._unmeasured(t, "the burn stopped at hour %d, before its end (a day or the edge): no verdict"
                                      % len(state["hourly"]))
                    ok, why, orows = opportunity(state["corr"], state["weathers"], state.get("walk"),
                                                 state.get("need", DAY_REACH))
                    room = spark[0]   # the east wind's upwind map edge is x = 0
                    rows = verdict(state["hourly"], spark, BEARING, room)
                    hb = [(h, round(head(r["burned"] | set((f[0], f[1]) for f in r["fires"]), spark, BEARING), 1),
                           round(back(r["burned"] | set((f[0], f[1]) for f in r["fires"]), spark, BEARING), 1))
                          for h, r in state["hourly"]]
                    man = {"scene": "sc_fire_catches_and_runs", "spark": spark, "corridor": state["corr"], "valid": ok,
                           "why": why, "opportunity": orows, "planted": state.get("planted"), "walk": state.get("walk"),
                           "shots": state["shots"], "head": hb[-1][1] if hb else None, "hours": len(state["hourly"]),
                           "pace": state.get("pace"), "planted_fault": PLANT_VANILLA_ENV if vanilla else None,
                           "rows": rows, "share_by_hour": [(h, round(share(r), 4)) for h, r in state["hourly"]],
                           "head_back_by_hour": hb}
                    state["manifest"] = write_json(os.path.join(state["dir"], "manifest.json"), man)
                    for r in orows + rows:
                        print("[fcr-check] %s: %s worst=%r limit=%s cases=%d" % (
                            r["check"], {True: "ok", False: "NOT", None: "UNMEASURED"}[r["ok"]], r["worst"], r["limit"],
                            r["cases"]), flush=True)
                    V._note(t, "the burn's reads, the captures, the manifest", {"manifest": state["manifest"], "why": why})
                    if not ok:
                        V._unmeasured(t, why)
                    bad = [r for r in rows if r["ok"] is False]
                    if bad:
                        V._fail("; ".join("%s %r (limit %s)" % (r["check"], r["worst"], r["limit"]) for r in bad))
                    if any(r["ok"] is None for r in rows):
                        V._unmeasured(t, "owed: %s" % ", ".join(r["check"] for r in rows if r["ok"] is None))
            V._independent(t)
            with V._comp(t, "fire_catches_no_error_line"):
                lines = V._log_since(t, state.get("mark"))
                if V._live(t):
                    errs = error_lines(lines)
                    print("[fcr-check] error lines: %d (limit 0) of %d lines read" % (len(errs), len(lines)), flush=True)
                    if errs:
                        V._fail("%d new error line(s) in the log: %r" % (len(errs), errs[:2]))
        finally:
            if V._live(t):
                if vanilla:   # the planted reading turned Ignition's moving fire off: the next chain gets the shipped switch
                    V._set_ignition(t, {"movingFireEnabled": True})
                sc = getattr(V, "_session_call", None)
                try:
                    if callable(sc):
                        sc(t, "jawa/static_call", type=FRONT, method="SetFrontWindForTest", args="-1")
                    else:
                        call(t, FRONT, "SetFrontWindForTest", -1)
                except Exception as e:  # noqa: BLE001 - fixture expires by itself within 6000 ticks
                    if type(e).__name__ == "_NoGame":
                        raise

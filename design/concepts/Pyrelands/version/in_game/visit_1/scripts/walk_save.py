"""Pyrelands 0.3.0 visit 1 (from 0.2.0 visit 1's walk_save.py): stage the labelled savegame for his walk on the freshly reloaded visit site, sign each station,
label the cells changed since his last look, stage the creature pens, and save as a keeper (never over an existing name).

python.exe, ArchBig held, the site reloaded first (northstar_site.py --reload-only, tag v030v1big, tile 4326), paused.
    python.exe ...\\walk_save.py NAME
Stations sit in open deep-ash windows found from the live terrain (no rock, no water, no building), plus the map's own
charred ruin. 0.1.0's five (1 burn front, 2 creatures, 3 scorch-fruit, 4 roofed grass, 5 charred ruin) and 0.2.0's
new bars: 4 roofed grass gets its AFTER twin (dead grass under the roof), 6 a single spark in standing grass
(fire_catches_and_runs), 7 grass under light and deep ash beside bare ash (grass_still_seen_under_ash). 0.3.0: fire, smoke and loose ash are Ignition's; the ash under grass is laid through
PyrelandsIgnitionBridge.LayAsh (Ignition's one store); the scorch-fruit of stations 1 and 6 is born of their burns and now
stands after them (visit 1 fixes ef09a9b4ad, baa256ee4a). The smoke weather (pyre_smoke_weather_chokes, one_ash_one_smoke_harm)
is map-wide, so it is a second save, NAME_SMOKE, made from the same map afterwards (walk_smoke.py)."""
import json, os, sys, time
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7))
for p in ("Utils", "Utils/modcheck"):
    sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", *p.split("/")))
import reviewmap as RM  # noqa: E402
import walk_pens as WP  # noqa: E402
import look_changed_labels as LC  # noqa: E402
NAME = sys.argv[1]
EVID = os.path.join(ROOT, "design/concepts/Pyrelands/version/in_game/visit_1/evidence")
PY = "src/RimMandrake/Pyrelands/"
IG = "src/RimMandrake/Ignition/"
B = RM.LiveBridge()
c = B.call
out = {"name": NAME}
c("rimworld/set_time_speed", speed=0)
r = c("jawa/get_terrain_batch", rects="0,0,250,250")
cells = {}
for op in str(r.get("ops") or "").split(";"):
    d, _, rr = op.partition(":")
    try:
        ox, oz, ow, oh = (int(v) for v in rr.split(","))
    except ValueError:
        continue
    for cx in range(ox, ox + ow):
        for cz in range(oz, oz + oh):
            cells[(cx, cz)] = d
ex = c("jawa/export_things", rect="0,0,250,250", includePawns=False, includeItems=False, limit=100000)
solid = set((int(t.get("x", -1)), int(t.get("z", -1))) for t in ex.get("things") or [] if t.get("def") not in (None,)
            and "Plant" not in str(t.get("category", "")) and not str(t.get("def", "")).startswith("RM_FE_Plant"))
walls = [w for w in ex.get("things") or [] if "Wall" in str(w.get("def")) and w.get("paint") == "RM_FE_Charred"]


def open_window(x, z, w, hh):
    return all(str(cells.get((cx, cz), "")).startswith("RM_FE_Ash") and (cx, cz) not in solid
               for cx in range(x, x + w) for cz in range(z, z + hh))


wins = []
for z in range(20, 230, 4):
    for x in range(20, 230, 4):
        if open_window(x, z, 20, 16) and all(abs(x - a) > 36 or abs(z - b) > 30 for a, b in wins):
            wins.append((x, z))
out["windows"] = wins[:10]
if len(wins) < 6:
    print(json.dumps(out)); sys.exit("UNMEASURED: only %d open 20x16 ash windows" % len(wins))
(fx, fz), (cx_, cz_), (sx, sz), (rx, rz), (kx, kz), (ax, az) = wins[:6]
c("jawa/map_fire", action="extinguish", rect="0,0,250,250")
c("jawa/weather_set", weather="Clear")
c("jawa/weather_set", unlock=True)
sp = lambda ops: c("jawa/set_plants", ops=ops, growth=1.0)  # noqa: E731
# 1. a live burn front in fresh ember grass
sp("RM_FE_Plant_EmberGrass:%d,%d,20,16" % (fx, fz))
out["front"] = c("jawa/map_fire", action="start", rect="%d,%d,2,16" % (fx, fz), fireSize=1.2).get("firesStarted")
# 3. scorch-fruit standing in ash
sp("RM_FE_Plant_ScorchFruit:%d,%d,4,4" % (sx + 8, sz + 6))
# 4. roofed grass: START (fresh grass, the roof just built) and AFTER (the dead grass a roof leaves), an open patch between
sp("RM_FE_Plant_EmberGrass:%d,%d,5,5;RM_FE_Plant_EmberGrass:%d,%d,5,5;RM_FE_DeadGrass:%d,%d,5,5" % (rx + 1, rz + 5, rx + 8, rz + 5, rx + 15, rz + 5))
c("jawa/set_roof_batch", ops="RoofConstructed:%d,%d,5,5;RoofConstructed:%d,%d,5,5" % (rx + 1, rz + 5, rx + 15, rz + 5))
# 6. one spark (a fire of size 0.1) at the west edge of a field of standing ember grass
sp("RM_FE_Plant_EmberGrass:%d,%d,20,16" % (kx, kz))
out["spark"] = c("jawa/map_fire", action="start", rect="%d,%d,1,1" % (kx + 1, kz + 8), fireSize=0.1).get("firesStarted")
# 7. grass under ash: grass with no ash, under light ash (0.25) and deep ash (0.75), and bare ground under deep ash
sp("RM_FE_Plant_EmberGrass:%d,%d,4,6;RM_FE_Plant_EmberGrass:%d,%d,4,6;RM_FE_Plant_EmberGrass:%d,%d,4,6" % (ax + 1, az + 5, ax + 6, az + 5, ax + 11, az + 5))
sp("CLEAR:%d,%d,4,6" % (ax + 16, az + 5))
lay = lambda rect, d: c("jawa/static_call", type="RimMandrake.Pyrelands.PyrelandsIgnitionBridge", method="LayAsh", args="%s|%s" % (rect, d))  # noqa: E731
out["ash"] = [(lay("%d,%d,4,6" % (ax + 6, az + 5), 0.25) or {}).get("result"), (lay("%d,%d,4,6" % (ax + 11, az + 5), 0.75) or {}).get("result"),
              (lay("%d,%d,4,6" % (ax + 16, az + 5), 0.75) or {}).get("result")]
# a fire lit on a paused map is not drawn before its first ticks (visit 8): the save must show the fires at once
out["advance"] = (c("jawa/safe_advance", ticks=600) or {}).get("message")
c("rimworld/set_time_speed", speed=0)
# 2. the creatures, wild, after the advance (in 600 ticks they walk out of their station, visit 9)
for i in range(6):
    c("jawa/spawn_pawn", kindDef="RM_Ullai", x=cx_ + 2 + i * 2, z=cz_ + 4, faction="none", count=1)
c("jawa/spawn_pawn", kindDef="RM_FurnaceBeast", x=cx_ + 8, z=cz_ + 10, faction="none", count=1)
for i in range(2):
    c("jawa/spawn_pawn", kindDef="RM_Ashwallow", x=cx_ + 15 + i * 2, z=cz_ + 10, faction="none", count=1)
ruin = None
if len(walls) >= 4:
    pts = [(int(w.get("x", 0)), int(w.get("z", 0))) for w in walls]
    ruin = max(pts, key=lambda a: sum(abs(a[0] - b[0]) <= 8 and abs(a[1] - b[1]) <= 8 for b in pts))
    if sum(abs(ruin[0] - b[0]) <= 8 and abs(ruin[1] - b[1]) <= 8 for b in pts) < 4:
        ruin = None
# key, name, sign cell, look, do, decide, capture rect, the files the cell is made of (look_changed_labels)
ST = [("1", "burn front", (fx + 10, fz + 17), "a line of fire at the left edge of fresh ember grass", "unpause and watch for a day at speed 3",
       "does it spread like a natural grass fire, and turn with the wind?", (fx, fz, 20, 16), [PY + "Source/MapComponent_BurnLine.cs", PY + "Source/PyrelandsFireFront.cs", IG + "Source/Game/Fire.cs"]),
      ("2", "creatures", (cx_ + 10, cz_ + 17), "a herd of 6 ullai, one furnace-beast, 2 ashwallows", "look while it is paused: once the clock runs they leave",
       "do they read well?", (cx_, cz_, 20, 16), [PY + "Defs/ThingDefs_Races"]),
      ("3", "scorch-fruit", (sx + 10, sz + 12), "16 pods standing in bare ash, set by hand; real ones come up in the burned ground of stations 1 and 6 and stay after the fire",
       "", "", (sx + 4, sz + 2, 12, 12), [PY + "Defs/ThingDefs_ScorchFruit/ScorchFruit.xml", PY + "Source/FireEcologyHook.cs", IG + "Source/Game/Fire.cs"]),
      ("4", "roofed grass START", (rx + 3, rz + 12), "fresh ember grass under a roof built just now (left); an open patch (middle)",
       "run one day: the roofed patch wilts, then dies plant by plant", "does it read as grass wilting, then dead grass?", (rx, rz + 3, 13, 9),
       [PY + "Source/Kernel/RM_RoofWitherKernel.cs", PY + "Defs/ThingDefs_Plants/DeadGrass.xml"]),
      ("4", "roofed grass AFTER", (rx + 17, rz + 12), "the same roofed patch as a roof leaves it a day later: dead grass, which colonists can cut and which crumbles in about two days",
       "", "does dead grass read as dead grass, not bare ground?", (rx + 13, rz + 3, 8, 9),
       [PY + "Source/Kernel/RM_RoofWitherKernel.cs", PY + "Defs/ThingDefs_Plants/DeadGrass.xml"]),
      ("6", "one spark", (kx + 10, kz + 17), "one small fire (as a lightning strike or a fire-hawk's twig starts) at the left edge of standing grass, 600 ticks old",
       "unpause at speed 3 for a day", "does the spark catch and run as a front you must answer the same day?", (kx, kz, 20, 16),
       [IG + "Source/Game/Fire.cs", IG + "Source/Kernel/RM_FireEdgeKernel.cs", IG + "Source/Kernel/RM_EmberKernel.cs"]),
      ("7", "grass under ash", (ax + 10, az + 13), "four patches, left to right: grass with no ash, grass under light ash (0.25), grass under deep ash (0.75), bare ground under deep ash (0.75)",
       "", "can you see the grass under the deep ash, and tell it from the bare patch?", (ax, az + 3, 21, 9),
       [PY + "Source/PyrelandsIgnitionBridge.cs", IG + "Source/Game/HeatAshSky.cs", PY + "Defs/ThingDefs_Plants/EmberGrass.xml"])]
if ruin:
    ST.append(("5", "charred ruin", (ruin[0], ruin[1] + 6), "blackened walls on deep ash, made with the map", "", "",
               (ruin[0] - 8, ruin[1] - 6, 16, 12), [PY + "Source"]))
CELLS = [{"key": "%s%s" % (k, "a" if n.endswith("AFTER") else ""), "name": n, "inputs": inp} for k, n, _, _, _, _, _, inp in ST]
lab = LC.label_cells("Pyrelands", CELLS)
out["labels"], out["label_why"], out["notes"] = lab["labels"], lab["why"], lab["notes"]
if lab["why"]:   # could not look: the save would carry no changed-since-your-last-look labels; stop before staging the save
    print(json.dumps(out, indent=1)); sys.exit("NOT SAVED: look_changed_labels could not look: %s" % lab["why"])
signs = []
for (k, n, (x, z), l, d, e, _, _), cell in zip(ST, CELLS):
    signs.append(RM.sign_book(x, z, k, LC.sign_name(n, lab["labels"].get(cell["key"])), look=l, do=d, decide=e))
if lab["notes"]:
    signs.append(RM.sign_book(wins[0][0] - 4, wins[0][1] - 4, "0", "notes", look="; ".join(lab["notes"])))
st = c("jawa/storyteller_swap", storytellerDef="Cassandra", difficultyDef="Peaceful")
c("jawa/incident_queue_clear")
c("jawa/kill_hostiles")
pr = RM.place_signs(B, signs)
out["signs_placed"], out["signs_refused"] = len(pr.get("placed") or []), pr.get("refused")
for _, _, _, _, _, _, (qx, qz, qw, qh), _ in ST:
    c("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % (qx, qz, qw, qh))
out["shots"] = []
for k, n, _, _, _, _, (qx, qz, qw, qh), _ in ST:
    p = os.path.join(r"D:\ClaudeWork\rimmandrake\showings\pyre030_visit1_walk", "station_%s_%s.png" % (k, n.replace(" ", "_")))  # over 1 MB: outside the repo; scripts/tojpg.py makes the record copies
    os.makedirs(os.path.dirname(p), exist_ok=True)
    cap = c("jawa/artboard_capture", x=qx, z=qz, w=qw, h=qh, ppc=48, path=p)
    out["shots"].append((k, n, cap.get("success"), p))
pens = WP.stage(B, "Pyrelands")
out["pens"] = {k: pens.get(k) for k in ("ok", "why", "rows", "not_loaded")}
out["storyteller"] = (st or {}).get("after")
c("rimworld/set_time_speed", speed=0)
out["save"] = RM.save_keeper(B, NAME, saves=RM.SAVES, signs=signs + (pens.get("signs") or []))
if out["save"].get("ok"):
    out["look_record"] = LC.record("Pyrelands", NAME, CELLS)
out["stations"] = [(k, n, xz, rect) for k, n, xz, _, _, _, rect, _ in ST]
json.dump(out, open(os.path.join(EVID, "walk_save.json"), "w"), indent=1)
print(json.dumps(out, indent=1)[:4000])
sys.exit(0 if out["save"].get("ok") else 1)

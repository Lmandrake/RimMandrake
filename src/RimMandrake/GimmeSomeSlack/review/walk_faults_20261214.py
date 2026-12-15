"""walk_faults_20261214.py -- the two faults of his sitting of 2026-12-14 (11:18 PM PST), staged, read and captured at close
zoom (line RIMMANDRAKE_GIMME_SOME_SLACK_WALK_FAULTS_OF_2026_12_14). python.exe, the bridge of the game held, tier gimmesomeslack.

    python.exe src\\RimMandrake\\GimmeSomeSlack\\review\\walk_faults_20261214.py <out dir> [--origin X,Z] [--no-stage]

Fault 1, "Power cord goes RIGHT into a lamp midsection rather than underneath its base as intended": Scrapper standing lamps
fed by a floor cord from the north, east, south and west, two Scrapper lamps fed by a pole's drop wire (his picture's case), and
the other one-cell powered buildings whose art stands on a base (ArtFootRegistry.Census), each fed from the east. Reads: the
census, and GimmeSomeSlackProbe.ScrapperArt (the drop end DeviceHome gives, and the bar request the battery sends to GenDraw).
Fault 2, "Battery pack shows battern indicator not lined up with graphic": a battery of each look in each facing on a run of
that look, captured at empty, half and full.
Prints one row per read: PASS / FAIL / COULD NOT LOOK. Exit 0 all PASS, 1 any FAIL, 2 could not stage or read."""
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
GSS = os.path.dirname(HERE)
sys.path[:0] = [GSS, os.path.join(GSS, "northstar"), os.path.join(os.path.dirname(GSS), "Utils")]
import validation as V  # noqa: E402
import validation_aerial as VA  # noqa: E402

LOOKS = ["Scrapper", "Industrial", "Modern", "Futuristic"]
KEY = {"Modern": "Modern_Orange"}
rows = []
shots = []


def row(name, verdict, detail):
    rows.append((name, verdict, detail))
    print("%-14s %s  %s" % (verdict, name, json.dumps(detail, default=str)[:700]), flush=True)


class Plan:
    def __init__(self, x0, z0):
        self.x0, self.z0 = x0, z0
        self.site = (x0, z0, 64, 40)
        # fault 1: a lamp at the centre of each 9x9 bay, its cord's run of three conduit cells and its battery on one side
        self.sides = {"north": (0, 1), "east": (1, 0), "south": (0, -1), "west": (-1, 0)}
        self.lamp_bays = {side: (x0 + 5 + 10 * i, z0 + 30) for i, side in enumerate(self.sides)}
        self.mast = (x0 + 47, z0 + 31)
        self.drop_lamps = [(x0 + 49, z0 + 30), (x0 + 45, z0 + 32)]     # south-east of the mast (his picture) and north-west
        self.tall_row = z0 + 21                                        # the other standing buildings, each fed from the east
        # fault 2: one run per look, the batteries north of it, facing north, east, south, west
        self.bat_rows = {look: z0 + 2 + 4 * i for i, look in enumerate(LOOKS)}
        self.bat_x = [x0 + 2, x0 + 6, x0 + 10, x0 + 14]


def battery_ids(B, rect):
    out = []
    for t in B.call("jawa/list_things", defName="Battery", rect="%d,%d,%d,%d" % rect, limit=80).get("things") or []:
        out.append((t.get("id") or t.get("thingId"), t.get("x"), t.get("z"), t.get("rotation") or t.get("rot")))
    return out


def charge(B, rect, pct):
    n = 0
    for tid, _x, _z, _r in battery_ids(B, rect):
        B.call("jawa/battery_set", thing=tid, mode="setPct", value=pct)
        n += 1
    return n


def census(B):
    r = B.call("jawa/static_call", type="RimMandrake.GimmeSomeSlack.ArtFootRegistry", method="Census", args="")
    text = r.get("result") or r.get("value") or r.get("text") or ""
    return text if isinstance(text, str) else json.dumps(text)


def stage(B, P, standing):
    r = "%d,%d,%d,%d" % P.site
    B.call("jawa/destroy_batch", rects=r, categories="All")
    B.call("jawa/set_terrain_batch", ops="Soil:" + r, clearOverlays=True)
    B.call("jawa/set_fog", action="unfog", rect=r)
    B.call("jawa/set_roof_batch", ops="None:" + r)
    B.ap("cclearpicks")
    # fault 1, floor cords from each side
    for side, (dx, dz) in P.sides.items():
        lx, lz = P.lamp_bays[side]
        run = [(lx + dx * k, lz + dz * k) for k in (1, 2, 3)]
        bx, bz = lx + dx * 4, lz + dz * 4
        if dz < 0:
            bz -= 1                                                    # a battery to the south: its two cells end next to the run
        B.call("jawa/build_batch", ops=V.ops("PowerConduit", run) + ";Battery:%d,%d,0" % (bx, bz), faction="player", wipeExisting=False)
        B.call("jawa/map_commit")
        print("lamp", side, B.ap("cplace:StandingLamp:Scrapper:%d,%d:god" % (lx, lz)).get("success"))
    # fault 1, the pole's drop wire: the battery and its run to the mast, then the lamps (vanilla wires each to the mast)
    mx, mz = P.mast
    B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (mx, mz - 6), faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops=V.ops("PowerConduit", [(mx, mz - 4), (mx, mz - 3), (mx, mz - 2), (mx, mz - 1)]) + ";RM_AerialMast:%d,%d" % P.mast,
           faction="player", wipeExisting=False)
    B.call("jawa/map_commit"); B.ticks(3)
    for lx, lz in P.drop_lamps:
        print("drop lamp", B.ap("cplace:StandingLamp:Scrapper:%d,%d:god" % (lx, lz)).get("success"))
    B.call("jawa/map_commit"); B.ticks(3)
    # fault 1, the other standing buildings (vanilla art and other defs), each fed from the east by a run and a battery
    for i, d in enumerate(standing):
        x = P.x0 + 3 + 8 * i
        z = P.tall_row
        B.call("jawa/build_batch", ops="%s:%d,%d;" % (d, x, z) + V.ops("PowerConduit", [(x + 1, z), (x + 2, z), (x + 3, z)]) + ";Battery:%d,%d,0" % (x + 4, z),
               faction="player", wipeExisting=False)
    # fault 2: a run of each look, an unstyled battery of each facing north of it, then the run restyled (the batteries follow)
    for look in LOOKS:
        z = P.bat_rows[look]
        B.ap("cline:PowerConduit:%s:%d,%d:%d,%d:god" % (KEY.get(look, look), P.bat_x[0] - 1, z, P.bat_x[-1] + 2, z))
        ops = ";".join("Battery:%d,%d,%d" % (x, z + 1, rot) for rot, x in enumerate(P.bat_x))
        print("batteries", look, B.call("jawa/build_batch", ops=ops, faction="player", wipeExisting=False).get("survived"))
    B.call("jawa/map_commit")
    B.ticks(5)
    B.ap("cprocess")
    for look in LOOKS:
        B.ap("crestyle:%d,%d:%s" % (P.bat_x[0], P.bat_rows[look], KEY.get(look, look)))
    B.ap("cprocess")
    charge(B, P.site, 1.0)
    B.ticks(30)


def shot(B, name, rect, root, out):
    log = []
    d = V.shot(B, name, rect, log, pad=0, root=root)
    if d and os.path.exists(str(d)):
        dst = os.path.join(out, name + ".png")
        shutil.copy(str(d), dst)
        shots.append(dst)
        print("shot", dst, flush=True)
    else:
        row("capture " + name, "COULD NOT LOOK", log[-1:])


def read_and_shoot(B, P, out, standing):
    V.frame_fit(B, P.site)
    time.sleep(1.0)
    B.probe("rebuild"); B.probe("poll"); B.ap("poll")
    text = census(B)
    with open(os.path.join(out, "art_foot_census.txt"), "w", encoding="utf-8") as f:
        f.write(text)
    row("census", "PASS" if "StandingLamp" in text else "COULD NOT LOOK", {"lines": text.count("\n") + 1})
    # the probe of the fresh read: the drop end DeviceHome gives the south-east drop lamp, the bar the north Scrapper battery sends
    lamps = [t for t in B.call("jawa/list_things", defName="StandingLamp", rect="%d,%d,%d,%d" % (P.drop_lamps[0] + (1, 1)), limit=4).get("things") or []]
    bats = [b for b in battery_ids(B, P.site) if b[2] == P.bat_rows["Scrapper"] + 1 and b[1] == P.bat_x[0]]
    if lamps and bats:
        r = B.call("jawa/static_call", type="RimMandrake.GimmeSomeSlack.GimmeSomeSlackProbe", method="ScrapperArt",
                   args="%s|%s" % (lamps[0].get("id") or lamps[0].get("thingId"), bats[0][0]))
        res = r.get("result") or r.get("value") or r
        with open(os.path.join(out, "scrapper_art_live.json"), "w", encoding="utf-8") as f:
            f.write(res if isinstance(res, str) else json.dumps(res))
        row("scrapper_art_probe", "PASS" if isinstance(res, str) and "dropDz" in res else "COULD NOT LOOK", {"reply": str(res)[:400]})
    else:
        row("scrapper_art_probe", "COULD NOT LOOK", {"lamps": len(lamps), "bats": bats})
    # captures, close zoom (root 1.6 = about 3 cells high)
    for side, (lx, lz) in P.lamp_bays.items():
        dx, dz = P.sides[side]
        shot(B, "lamp_floor_cord_from_" + side, (lx - 1 + min(dx, 0) * 2, lz - 1 + min(dz, 0) * 2, 3 + abs(dx) * 2, 3 + abs(dz) * 2), 1.8, out)
    for i, (lx, lz) in enumerate(P.drop_lamps):
        shot(B, "lamp_drop_wire_%s" % ("south_east_of_mast" if i == 0 else "north_west_of_mast"), (lx - 2, lz - 2, 5, 5), 2.0, out)
    shot(B, "lamp_drop_wire_overview", (P.mast[0] - 4, P.mast[1] - 7, 9, 10), 4.0, out)
    for i, d in enumerate(standing):
        x = P.x0 + 3 + 8 * i
        shot(B, "tall_%s_cord_from_east" % d, (x - 1, P.tall_row - 1, 4, 3), 1.8, out)
    for pct, tag in ((0.0, "empty"), (0.5, "half"), (1.0, "full")):
        charge(B, P.site, pct)
        B.ticks(2)
        time.sleep(0.5)
        for look in LOOKS:
            z = P.bat_rows[look]
            shot(B, "battery_%s_%s" % (look, tag), (P.bat_x[0] - 1, z, P.bat_x[-1] - P.bat_x[0] + 4, 4), 2.6, out)
    # the bar each battery reads, for the record
    bars = {}
    for tid, x, z, rot in battery_ids(B, P.site):
        r = B.call("jawa/static_call", type="RimMandrake.GimmeSomeSlack.BatteryGaugeDraw", method="Read", args=str(tid))
        bars["%s@%s,%s" % (tid, x, z)] = r.get("result") or r.get("value") or r
    with open(os.path.join(out, "battery_bars.json"), "w", encoding="utf-8") as f:
        json.dump(bars, f, indent=1, default=str)
    vanilla = [k for k, v in bars.items() if str(v).startswith("vanilla")]
    row("battery_looks_draw_their_window", "PASS" if bars and not vanilla else "FAIL" if bars else "COULD NOT LOOK",
        {"batteries": len(bars), "vanilla_bars": vanilla[:6]})


def main(a):
    out = a[0]
    os.makedirs(out, exist_ok=True)
    x0, z0 = (int(v) for v in (a[a.index("--origin") + 1].split(",") if "--origin" in a else ("20", "20")))
    P = Plan(x0, z0)
    B = VA.A()
    text = census(B)
    standing = []
    for line in text.splitlines():
        name = line.split(" ", 1)[0]
        if "standing=True" in line and "/" not in name and name not in standing:
            standing.append(name)
    print("standing defs:", standing, flush=True)
    standing = [d for d in standing][:5]
    if "SunLamp" not in standing:
        standing.append("SunLamp")                                     # a control: a tall building that is not a standing lamp
    if "--no-stage" not in a:
        stage(B, P, standing)
    read_and_shoot(B, P, out, standing)
    with open(os.path.join(out, "rows.json"), "w", encoding="utf-8") as f:
        json.dump({"rows": rows, "shots": shots, "standing": standing}, f, indent=1, default=str)
    bad = [r for r in rows if r[1] != "PASS"]
    return 0 if not bad else 2 if any(r[1] == "COULD NOT LOOK" for r in bad) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

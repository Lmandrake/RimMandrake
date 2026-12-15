"""walk_faults_20261214.py -- the two faults of his sitting of 2026-12-14 (11:18 PM PST), staged, read and captured at close
zoom (line RIMMANDRAKE_GIMME_SOME_SLACK_WALK_FAULTS_OF_2026_12_14). python.exe, the bridge of the game held, tier gimmesomeslack.

    python.exe src\\RimMandrake\\GimmeSomeSlack\\review\\walk_faults_20261214.py <out dir> [--origin X,Z] [--no-stage]

Fault 1, "Power cord goes RIGHT into a lamp midsection rather than underneath its base as intended": standing lamps of each of
the four looks fed by a floor cord from the north, east, south and west, two lamps of each look fed by a pole's drop wire (his
picture's case), and
the other one-cell powered buildings whose art stands on a base (ArtFootRegistry.Census), each fed from the east. Reads: the
census, and GimmeSomeSlackProbe.ScrapperArt (the drop end DeviceHome gives, and the bar request the battery sends to GenDraw).
Fault 2, "Battery pack shows battern indicator not lined up with graphic": a battery of each look in each facing on a run of
that look, captured at empty, half and full, and the Scrapper ones once more at the game's normal zoom.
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
NORMAL_ROOT = 24                                                       # the game's camera root size at the start of a game
KEY = {"Modern": "Modern_Orange"}
rows = []
shots = []


def row(name, verdict, detail):
    rows.append((name, verdict, detail))
    print("%-14s %s  %s" % (verdict, name, json.dumps(detail, default=str)[:700]), flush=True)


TALL_PER_ROW = 7


class Plan:
    def __init__(self, x0, z0, n_tall=6):
        self.x0, self.z0 = x0, z0
        # the other standing buildings, each fed from the east, TALL_PER_ROW to a row, rows 4 cells apart
        self.tall_rows = max(1, -(-n_tall // TALL_PER_ROW))
        base = z0 + 21 + 4 * self.tall_rows + 9                       # the first lamp row; its south battery stands 5 below
        # fault 1, for each lamp look: a lamp at the centre of each 9x9 bay, its cord's run of three conduit cells and its
        # battery on one side; then a mast with two lamps on its drop wire. One row of bays per look, 12 cells apart.
        self.sides = {"north": (0, 1), "east": (1, 0), "south": (0, -1), "west": (-1, 0)}
        self.lamp_bays = {(look, side): (x0 + 5 + 10 * i, base + 12 * j)
                          for j, look in enumerate(LOOKS) for i, side in enumerate(self.sides)}
        self.masts = {look: (x0 + 47, base + 1 + 12 * j) for j, look in enumerate(LOOKS)}
        # south-east of the mast (his picture) and north-west
        self.drop_lamps = {look: [(mx + 2, mz - 1), (mx - 2, mz + 1)] for look, (mx, mz) in self.masts.items()}
        self.site = (x0, z0, 64, base + 12 * (len(LOOKS) - 1) + 7 - z0)
        # fault 2: one run per look, the batteries north of it, facing north, east, south, west
        self.bat_rows = {look: z0 + 2 + 4 * i for i, look in enumerate(LOOKS)}
        self.bat_x = [x0 + 2, x0 + 6, x0 + 10, x0 + 14]

    def battery_cells(self, look):
        # A south-facing battery extends one cell south of its anchor. Keep that cell beside the run.
        z = self.bat_rows[look]
        return {(x, z + (2 if rot == 2 else 1)): rot for rot, x in enumerate(self.bat_x)}

    def tall_cell(self, i):
        return self.x0 + 3 + 8 * (i % TALL_PER_ROW), self.z0 + 21 + 4 * (i // TALL_PER_ROW)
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
    for (look, side), (lx, lz) in P.lamp_bays.items():
        dx, dz = P.sides[side]
        run = [(lx + dx * k, lz + dz * k) for k in (1, 2, 3)]
        bx, bz = lx + dx * 4, lz + dz * 4
        if dz < 0:
            bz -= 1                                                    # a battery to the south: its two cells end next to the run
        B.call("jawa/build_batch", ops=V.ops("PowerConduit", run) + ";Battery:%d,%d,0" % (bx, bz), faction="player", wipeExisting=False)
        B.call("jawa/map_commit")
        print("lamp", look, side, B.ap("cplace:StandingLamp:%s:%d,%d:god" % (look, lx, lz)).get("success"))
    # fault 1, the pole's drop wire: the battery and its run to the mast, then the lamps (vanilla wires each to the mast)
    for look, (mx, mz) in P.masts.items():
        B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (mx, mz - 6), faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops=V.ops("PowerConduit", [(mx, mz - 4), (mx, mz - 3), (mx, mz - 2), (mx, mz - 1)]) + ";RM_AerialMast:%d,%d" % (mx, mz),
               faction="player", wipeExisting=False)
        B.call("jawa/map_commit"); B.ticks(3)
        for lx, lz in P.drop_lamps[look]:
            print("drop lamp", look, B.ap("cplace:StandingLamp:%s:%d,%d:god" % (look, lx, lz)).get("success"))
        B.call("jawa/map_commit"); B.ticks(3)
    # fault 1, the other standing buildings (vanilla art and other defs), each fed from the east by a run and a battery
    for i, d in enumerate(standing):
        x, z = P.tall_cell(i)
        B.call("jawa/build_batch", ops="%s:%d,%d;" % (d, x, z) + V.ops("PowerConduit", [(x + 1, z), (x + 2, z), (x + 3, z)]) + ";Battery:%d,%d,0" % (x + 4, z),
               faction="player", wipeExisting=False)
    # fault 2: a run of each look, an unstyled battery of each facing north of it, then the run restyled (the batteries follow)
    for look in LOOKS:
        z = P.bat_rows[look]
        B.ap("cline:PowerConduit:%s:%d,%d:%d,%d:god" % (KEY.get(look, look), P.bat_x[0] - 1, z, P.bat_x[-1] + 2, z))
        ops = ";".join("Battery:%d,%d,%d" % (x, bz, rot) for (x, bz), rot in P.battery_cells(look).items())
        print("batteries", look, B.call("jawa/build_batch", ops=ops, faction="player", wipeExisting=False).get("survived"))
    B.call("jawa/map_commit")
    B.ticks(5)
    B.ap("cprocess")
    for look in LOOKS:
        B.ap("crestyle:%d,%d:%s" % (P.bat_x[0], P.bat_rows[look], KEY.get(look, look)))
    B.ap("cprocess")
    charge(B, P.site, 1.0)
    B.ticks(30)


def lit(B, P):
    """Advance until every standing lamp is powered. The net switches its consumers on a few at a time, so 30 ticks after
    the build left all 24 lamps off (2026-12-15 ArchSmall: off at tick 319, on at 439), and an unpowered lamp draws the
    no-power bolt over its base, the very place the captures must show. -> the count missing or still off (0 when all are lit)."""
    expected = set(P.lamp_bays.values())
    for pair in P.drop_lamps.values():
        expected.update(pair)
    lamps = B.call("jawa/list_things", defName="StandingLamp", rect="%d,%d,%d,%d" % P.site, limit=200).get("things") or []
    by_cell = {(t["x"], t["z"]): t["id"] for t in lamps}
    missing = sorted(expected - by_cell.keys())
    lamp_ids = [by_cell[cell] for cell in sorted(expected & by_cell.keys())]
    for attempt in range(21):  # initial read plus up to 20 x 30 ticks, five times the measured delay
        if attempt:
            B.ticks(30)
        off = [tid for tid in lamp_ids if not B.call("jawa/power_net", thing=tid).get("powerOnBefore")]
        if missing or not off:
            break
    row("lamps_lit", "COULD NOT LOOK" if missing or off else "PASS", {"missing": missing, "off": off[:6]})
    return len(missing) + len(off)


def shot(B, name, rect, root, out):
    """Capture rect at camera root `root`. The cells a root shows depend on the window's shape (ArchSmall's window needed
    2.5 for a 3x5 rect that 1.8 fitted on ArchBig, 2026-12-15): when the game refuses, take once the root it says it needs."""
    r = {}
    for _ in range(2):
        # a name the game has not written: a reused name can crop the OLD picture (validation.shot)
        r = B.call("rimworld/screenshot_cell_rect", x=rect[0], z=rect[1], width=rect[2], height=rect[3], paddingCells=0,
                   fileName="%s_%d" % (name, time.time_ns() // 1000000), suppressMessage=True, rootSize=root)
        need = r.get("requiredRootSize")
        if r.get("success") is False and need and float(need) > root:
            root = float(need) + 0.1
            continue
        break
    src = r.get("path") or r.get("filePath")
    if src and os.path.exists(str(src)):
        dst = os.path.join(out, name + ".png")
        shutil.copy(str(src), dst)
        shots.append(dst)
        print("shot", dst, "root", root, flush=True)
    else:
        row("capture " + name, "COULD NOT LOOK", {"root": root, "reply": str(r.get("message") or r)[:300]})


def read_and_shoot(B, P, out, standing):
    if lit(B, P):
        return
    V.frame_fit(B, P.site)
    time.sleep(1.0)
    B.probe("rebuild"); B.probe("poll"); B.ap("poll")
    text = census(B)
    with open(os.path.join(out, "art_foot_census.txt"), "w", encoding="utf-8") as f:
        f.write(text)
    row("census", "PASS" if "StandingLamp" in text else "COULD NOT LOOK", {"lines": text.count("\n") + 1})
    # the probe of the fresh read: the drop end DeviceHome gives the south-east drop lamp, the bar the north Scrapper battery sends
    lamps = [t for t in B.call("jawa/list_things", defName="StandingLamp", rect="%d,%d,%d,%d" % (P.drop_lamps["Scrapper"][0] + (1, 1)), limit=4).get("things") or []]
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
    for (look, side), (lx, lz) in P.lamp_bays.items():
        dx, dz = P.sides[side]
        shot(B, "lamp_%s_floor_cord_from_%s" % (look, side), (lx - 1 + min(dx, 0) * 2, lz - 1 + min(dz, 0) * 2, 3 + abs(dx) * 2, 3 + abs(dz) * 2), 1.8, out)
    for look, pair in P.drop_lamps.items():
        for i, (lx, lz) in enumerate(pair):
            shot(B, "lamp_%s_drop_wire_%s" % (look, "south_east_of_mast" if i == 0 else "north_west_of_mast"), (lx - 2, lz - 2, 5, 5), 2.0, out)
        mx, mz = P.masts[look]
        shot(B, "lamp_%s_drop_wire_overview" % look, (mx - 4, mz - 7, 9, 10), 4.0, out)
    for i, d in enumerate(standing):
        x, z = P.tall_cell(i)
        shot(B, "tall_%s_cord_from_east" % d, (x - 1, z - 1, 4, 3), 1.8, out)
    for pct, tag in ((0.0, "empty"), (0.5, "half"), (1.0, "full")):
        charge(B, P.site, pct)
        B.ticks(2)
        time.sleep(0.5)
        for look in LOOKS:
            z = P.bat_rows[look]
            shot(B, "battery_%s_%s" % (look, tag), (P.bat_x[0] - 1, z, P.bat_x[-1] - P.bat_x[0] + 4, 4), 2.6, out)
        if tag == "half":                                              # can the Scrapper bar be read at the game's normal zoom?
            z = P.bat_rows["Scrapper"]
            shot(B, "battery_Scrapper_half_normal_zoom", (P.bat_x[0] - 1, z, P.bat_x[-1] - P.bat_x[0] + 4, 4), NORMAL_ROOT, out)
    # the bar each battery reads, for the record
    # the styled batteries are the ones on the look rows; the plain batteries that feed the lamps carry no look, so they
    # keep the vanilla bar (the control: a run that read them as faults counted 36 batteries, 16 of them plain)
    rows_rect = (P.x0, P.z0, P.bat_x[-1] - P.x0 + 3, P.bat_rows[LOOKS[-1]] - P.z0 + 4)
    styled = {(x, z) for _t, x, z, _r in battery_ids(B, rows_rect)}
    expected = {cell: (look, str(rot)) for look in LOOKS for cell, rot in P.battery_cells(look).items()}
    bars, plain, facings = {}, {}, {look: set() for look in LOOKS}
    for tid, x, z, rot in battery_ids(B, P.site):
        r = B.call("jawa/static_call", type="RimMandrake.GimmeSomeSlack.BatteryGaugeDraw", method="Read", args=str(tid))
        (bars if (x, z) in styled else plain)["%s@%s,%s" % (tid, x, z)] = r.get("result") or r.get("value") or r
        if (x, z) in styled and (x, z) in expected:
            look, facing = expected[x, z]
            if str(rot) == facing:
                facings[look].add(facing)
    with open(os.path.join(out, "battery_bars.json"), "w", encoding="utf-8") as f:
        json.dump({"styled": bars, "plain": plain}, f, indent=1, default=str)
    vanilla = [k for k, v in bars.items() if str(v).startswith("vanilla")]
    lacking = any(f != {"0", "1", "2", "3"} for f in facings.values())
    row("battery_looks_draw_their_window", "COULD NOT LOOK" if not bars or lacking else "FAIL" if vanilla else "PASS",
        {"batteries": len(bars), "vanilla_bars": vanilla[:6], "facings": {k: sorted(v) for k, v in facings.items()}})
    styled_plain = [k for k, v in plain.items() if not str(v).startswith("vanilla")]
    row("plain_batteries_keep_vanilla_bar", "PASS" if plain and not styled_plain else "FAIL" if plain else "COULD NOT LOOK",
        {"batteries": len(plain), "not_vanilla": styled_plain[:6]})


def main(a):
    out = a[0]
    os.makedirs(out, exist_ok=True)
    x0, z0 = (int(v) for v in (a[a.index("--origin") + 1].split(",") if "--origin" in a else ("20", "20")))
    B = VA.A()
    text = census(B)
    standing = []
    for line in text.splitlines():
        name = line.split(" ", 1)[0]
        if "standing=True" in line and "/" not in name and name not in standing:
            standing.append(name)
    print("standing defs:", standing, flush=True)
    if "SunLamp" not in standing:
        standing.append("SunLamp")                                     # a control: a tall building that is not a standing lamp
    P = Plan(x0, z0, len(standing))
    print("site", P.site, flush=True)
    if "--no-stage" not in a:
        stage(B, P, standing)
    read_and_shoot(B, P, out, standing)
    with open(os.path.join(out, "rows.json"), "w", encoding="utf-8") as f:
        json.dump({"rows": rows, "shots": shots, "standing": standing}, f, indent=1, default=str)
    bad = [r for r in rows if r[1] != "PASS"]
    return 0 if not bad else 2 if any(r[1] == "COULD NOT LOOK" for r in bad) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

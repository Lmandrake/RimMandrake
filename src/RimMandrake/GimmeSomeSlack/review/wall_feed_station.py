"""wall_feed_station.py -- walk station wall_lamps_four_looks after his walk of 2026-12-15 7:26 AM (ArchBig): "There is no reason to be
drawing power lines running to the wall-installed lamps. They have their own in-wall conduit to draw from. So those wires are unneeded
and unwanted." Line RIMMANDRAKE_GIMME_SOME_SLACK_WALK_FAULT_HE_SAW_7_25; the rule is Source/Core/WallFeed.cs.

    python.exe src\\RimMandrake\\GimmeSomeSlack\\review\\wall_feed_station.py <out dir> [--read-only] [--tag NAME] [--save NAME]

On the loaded walk save (the station's planned rect, walk_order.plan): adds one bay to the station, a steel wall with NO conduit in it
below the station's wall lamps, a floor cord in front of it on its own battery, and one wall lamp of each look on its face. The station's
other walls keep the conduit inside them. Idempotent: the bay's rect is cleared first. --read-only adds nothing.
Reads (GimmeSomeSlackProbe "wallfeed"): every wall lamp on a wall holding a conduit draws no cord (cords 0, no strand over it); every
lamp of the new bay keeps its cord, and the cord reaches it; no wall plate lies on any wall lamp's spot. Captures at close zoom.
Prints one row per read: PASS / FAIL / COULD NOT LOOK. Exit 0 all PASS, 1 any FAIL, 2 could not stage or read."""
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
GSS = os.path.dirname(HERE)
sys.path[:0] = [GSS, os.path.join(GSS, "northstar"), os.path.join(os.path.dirname(GSS), "Utils"), HERE]
import scene_rows  # noqa: E402
import validation as V  # noqa: E402
import validation_aerial as VA  # noqa: E402

LOOKS = ("Scrapper", "Industrial", "Modern", "Futuristic")
rows = []
shots = []


def row(name, verdict, detail):
    rows.append((name, verdict, detail))
    print("%-14s %s  %s" % (verdict, name, json.dumps(detail, default=str)[:900]), flush=True)


def station_rect():
    import walk_stage as W
    cfg = W.load_config("GimmeSomeSlack")
    return tuple(next(s["rect"] for s in cfg["stations"] if s["name"] == "wall_lamps_four_looks"))


class Plan:
    """The station's own cells (scene_rows.wall_lamp_layout from SC0 = rect + 2) and the new bay under its north wall's lamps."""

    def __init__(self, rect):
        self.rect = rect
        self.x, self.z = rect[0] + 2, rect[1] + 2
        x, z = self.x, self.z
        self.bay = (x, z - 2, 20, 5)                        # rows z-2 .. z+2: free on the walked save (x+0 .. x+19)
        self.wall = [(wx, z + 2) for wx in range(x + 2, x + 19)]
        self.cord = ((x + 2, z - 1), (x + 18, z - 1))
        self.battery = (x + 1, z - 1)
        self.lamps = {(x + 4 + 4 * i, z + 1): look for i, look in enumerate(LOOKS)}
        self.north = (x + 1, z + 5, 26, 5)                  # the north wall in its wall run, its lamps, the floor cord in front
        sx, sz = scene_rows.SC0
        self.north_lamps = {(x + lx - sx, z + lz - sz) for lx, lz in scene_rows.wall_lamp_layout()["each"]}
        self.whole = rect


def wallfeed(B, rect):
    return B.probe("wallfeed:%d,%d,%d,%d" % rect)


def stage_bay(B, P):
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % P.bay, categories="Building,Item,Plant,Filth")
    B.call("jawa/build_batch", ops=V.ops("Wall", P.wall), stuff="Steel", faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops="Battery:%d,%d,0" % P.battery, faction="player", wipeExisting=False)
    B.ap("cline:PowerConduit:Industrial:%d,%d:%d,%d:god" % (P.cord[0] + P.cord[1]))
    B.ap("cprocess")
    B.ticks(2)
    placed = [B.ap("cplace:WallLamp:%s:%d,%d:god" % (look, c[0], c[1])) for c, look in P.lamps.items()]
    B.ap("cprocess")
    B.call("jawa/map_commit")
    for t in B.call("jawa/list_things", defName="Battery", rect="%d,%d,%d,%d" % P.bay, limit=8).get("things") or []:
        B.call("jawa/battery_set", thing=t.get("id") or t.get("thingId"), mode="setPct", value=1.0)
    B.ticks(60)
    bad = [p for p in placed if not p.get("success")]
    row("bay_staged", "PASS" if not bad else "COULD NOT LOOK", {"lamps": len(placed), "refused": bad[:4]})
    return not bad


def shot(B, name, rect, root, out):
    log = []
    d = V.shot(B, name, rect, log, pad=0, root=root)
    if not d:
        # a root too close for the rect: the refusal names the root it needs; shoot once more there
        cam = B.call("rimworld/screenshot_cell_rect", x=rect[0], z=rect[1], width=rect[2], height=rect[3], paddingCells=0,
                     rootSize=root or 20, fileName="%s_fit_%d" % (name, time.time_ns() // 1000000), suppressMessage=True)
        need = cam.get("requiredRootSize")
        if isinstance(need, (int, float)):
            d = V.shot(B, name, rect, log, pad=0, root=need * 1.03)
    if d and os.path.exists(str(d)):
        dst = os.path.join(out, name + ".png")
        shutil.copy(str(d), dst)
        shots.append(dst)
        print("shot", dst, flush=True)
    else:
        row("capture " + name, "COULD NOT LOOK", log[-1:])


def read(B, P, out, tag):
    B.probe("rebuild")
    B.probe("poll")
    time.sleep(0.5)
    r = wallfeed(B, P.whole)
    with open(os.path.join(out, "wallfeed_%s.json" % tag), "w", encoding="utf-8") as f:
        json.dump(r, f, indent=1)
    devs = r.get("devices") if isinstance(r, dict) else None
    if not r.get("success") or devs is None:
        # a build before the wallfeed read (the walked build): the world snapshot, with each lamp's connectParent, for the cause
        d = B.probe("worlddump:wallfeed_%s" % tag)
        row("wallfeed_read_" + tag, "COULD NOT LOOK", {"reply": r, "worlddump": d})
        return None
    bay = {(d["x"], d["z"]): d for d in devs if (d["x"], d["z"]) in P.lamps}
    fed = [d for d in devs if d.get("homeConduit")]
    missing = sorted(P.north_lamps - {(d["x"], d["z"]) for d in fed if d.get("def") == "WallLamp"})
    corded = [(d["id"], d["x"], d["z"], d["cords"], d["pointsAt"], d.get("connectParent")) for d in fed if d["cords"] or d["pointsAt"]]
    row("in_wall_lamps_draw_no_cord_" + tag, "COULD NOT LOOK" if missing else ("FAIL" if corded else "PASS"),
        {"missing": missing, "onConduitWalls": len(fed), "withCord": corded[:12]})
    if bay or tag != "before":
        miss = [c for c in P.lamps if c not in bay]
        lost = [(d["id"], d["x"], d["z"], d["cords"], d["pointsAt"]) for d in bay.values() if d.get("homeConduit") or d["cords"] < 1 or d["pointsAt"] < 1]
        row("no_conduit_lamps_keep_cord_" + tag, "COULD NOT LOOK" if miss else ("FAIL" if lost else "PASS"),
            {"lamps": len(bay), "missing": miss, "noCordOrConduit": lost})
    plates = r.get("platesOnDevices") or []
    row("no_plate_on_a_lamp_" + tag, "FAIL" if plates else "PASS", {"plates": plates[:8]})
    return r


def main(a):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out")
    ap.add_argument("--read-only", action="store_true")
    ap.add_argument("--tag", default="after")
    ap.add_argument("--save", default=None, help="save the game under this name when every read passed")
    a = ap.parse_args(a)
    os.makedirs(a.out, exist_ok=True)
    B = VA.A()
    P = Plan(station_rect())
    B.call("rimworld/pause_game", pause=True)
    if not a.read_only and not stage_bay(B, P):
        return 2
    V.frame_fit(B, P.north)
    time.sleep(1.0)
    got = read(B, P, a.out, a.tag)
    if got is None and not a.read_only:
        return 2
    shot(B, "%s_north_wall_conduit_inside" % a.tag, P.north, 4.6, a.out)
    shot(B, "%s_north_wall_west_half" % a.tag, (P.x + 1, P.z + 5, 13, 5), 2.6, a.out)
    shot(B, "%s_north_wall_east_half" % a.tag, (P.x + 13, P.z + 5, 13, 5), 2.6, a.out)
    if not a.read_only or a.tag != "before":
        shot(B, "%s_bay_no_conduit" % a.tag, P.bay, 3.6, a.out)
        for c, look in P.lamps.items():
            shot(B, "%s_bay_lamp_%s" % (a.tag, look), (c[0] - 1, c[1] - 3, 3, 5), 1.8, a.out)
    shot(B, "%s_station_whole" % a.tag, P.whole, None, a.out)
    with open(os.path.join(a.out, "rows_%s.json" % a.tag), "w", encoding="utf-8") as f:
        json.dump({"rows": rows, "shots": shots, "rect": P.whole, "bay": P.bay, "lamps": [list(c) + [l] for c, l in P.lamps.items()]}, f, indent=1)
    fail = [r for r in rows if r[1] == "FAIL"]
    blind = [r for r in rows if r[1] == "COULD NOT LOOK"]
    if a.save and not fail and not blind:
        s = B.call("rimworld/save_game", saveName=a.save)
        row("saved", "PASS" if s.get("success") is not False else "COULD NOT LOOK", {"save": a.save, "reply": s})
    print("RESULT %s: %d rows, %d FAIL, %d COULD NOT LOOK, %d shots" % (a.tag, len(rows), len(fail), len(blind), len(shots)), flush=True)
    return 1 if fail else 2 if blind else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

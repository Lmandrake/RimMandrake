#!/usr/bin/env python3
"""save_fog_live.py -- a saved jungle map: the cost of the crowns over the fog, and pictures (setting off and on) of the place where most
plants hang over unexplored rock.

    python3 src/RimMandrake/SouthDrawsFront/save_fog_live.py --game Steve1 --save <name> --out <folder> [--at rock:107,214]

Needs the bridge lock held by the caller. It moves the camera over the whole map at the widest zoom, so every section is built,
and prints CrownsOverFog.Report: builds with their total and longest time, and the mean time a frame. The save is not written.
"""
import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage_fog_live as F  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--game", required=True)
    ap.add_argument("--save")
    ap.add_argument("--out", required=True)
    ap.add_argument("--at", action="append", default=[], metavar="NAME:X,Z", help="also a picture round this cell, off and on (may repeat)")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    g = F.Game(a.game)
    if a.save:
        print(json.dumps(g.call("rimworld/load_game_ready", _timeout=280, saveName=a.save, ignoreModCompatibility=True))[:200])
        g.call("jawa/clear_ui")
    try:
        look(g, out, a.at)
    finally:
        g.switch(True)           # the setting's own default
    return 0


def look(g, out, at):
    g.call("rimworld/pause_game", pause=True)
    size = g.call("jawa/map_info")
    sx, sz = size.get("sizeX", 250), size.get("sizeZ", 250)
    print("map", sx, sz)
    g.switch(True)
    g.report("Reset")
    for x in range(30, sx, 60):
        for z in range(30, sz, 60):
            g.call("rimworld/jump_camera_to_cell", x=x, z=z)
            g.call("rimworld/set_camera_zoom", rootSize=60)
    print("whole map:", g.report())
    g.report("Reset")
    time.sleep(5)                # wait-for: five seconds of frames to take the mean of
    print("standing still, widest zoom:", g.report())
    places = g.report("Places")
    print("places:", places)
    views = [("save%d" % n, m[0], m[1]) for n, m in enumerate(re.findall(r"(\d+),(\d+):\d+", places)[:3])]
    views += [re.fullmatch(r"(\w+):(\d+),(\d+)", v).groups() for v in at]
    for name, mx, mz in views:
        x, z = max(1, int(mx) - F.W // 2), max(1, int(mz) - F.H // 2)
        g.call("rimworld/jump_camera_to_cell", x=x + F.W // 2, z=z + F.H // 2)
        for label, on in (("off", False), ("on", True)):
            g.switch(on)
            time.sleep(2)        # wait-for: the frames that print the map mesh again after the switch
            g.shot(out, "%s_%s" % (name, label), x, z)
        print("  picture %s at %d,%d" % (name, x, z))


if __name__ == "__main__":
    sys.exit(main())

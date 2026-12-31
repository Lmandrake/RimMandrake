#!/usr/bin/env python3
"""ground.py - how bright the painted ground is beside each name, read from the running game. Page: boundary.md beside this file.

    ground.py <game> <labels.json> <ground.csv> [--planet <dump>] [--keep <folder for the pictures>]

For each name of labels.json the camera looks at the middle of the name from a height that shows its whole line, a picture is taken, and
the brightness (0 black, 1 white) is read on two tracks beside the line, just over and just under the letters. The median goes to
ground.csv (name, brightness, readings). build.py gives a name light ink where its ground is darker than BRIGHT_FROM and dark ink where
it is brighter: the ink follows the painting, not a guess from the kind of land. The game must show the planet with our names on, and
the caller holds the game. It writes nothing to the planet.

Exit 0 written, 2 the game did not do it (the line says why; nothing is written).
"""
import argparse
import csv
import math
import os
import statistics
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "src", "RimMandrake", "Utils")
sys.path[:0] = [HERE, os.path.join(UTILS, "maptable"), UTILS]
import letters as L  # noqa: E402

FOV_HALF = math.radians(10.0)      # the camera of the world map sees 20 degrees
SETTLE_S = 1.6                     # wait-for: the camera stops after a look
BESIDE = 0.030                     # the tracks lie this far over and under the line, as a share of the height of the screen
STEPS, PATCH = 40, 4               # readings along each track; a reading is the mean of a square of 2 * PATCH + 1 points


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("game")
    a.add_argument("labels")
    a.add_argument("out")
    a.add_argument("--planet", help="a dump of the planet, for the middle of each tile (default: that of build.py)")
    a.add_argument("--keep")
    a = a.parse_args(argv)
    import json
    import numpy as np
    from PIL import Image
    import build as B
    import planet as P
    import game as G
    G.use_game(a.game)
    with open(a.labels, encoding="utf-8") as fh:
        labels = json.load(fh)
    vec = P.read_dump(a.planet or B.PLANET).geom.vec
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        where = a.keep or tmp
        os.makedirs(where, exist_ok=True)
        try:
            with G.Game(folder=tmp) as g:
                try:
                    g.call("jawa/world_selection", select=-1)
                except G.GameSays:
                    pass
                g.call("jawa/static_call", type="RimMandrake.Biomes.RM_WorldSeaLooks", method="Switch", args="clock|40")
                try:
                    for l in labels:
                        bow = L.Bow(*[tuple(p) for p in l["points"]])
                        height = max(190.0, min(700.0, 100.0 + 100.0 * (bow.length / 0.6) / (2.0 * math.tan(FOV_HALF))))
                        g.look(l["tile"], height, select=False)
                        time.sleep(SETTLE_S)      # wait-for: the world camera to reach the asked place before the ground is read from the picture
                        shot = g.picture(os.path.join(where, "ground_%s.png" % l["name"].replace(" ", "_").replace("'", "")))
                        im = np.asarray(Image.open(shot).convert("RGB"), dtype=np.float32)
                        high, wide = im.shape[0], im.shape[1]
                        c = L._unit(tuple(vec[l["tile"]]))
                        east = L._unit(L._cross(c, (0.0, 1.0, 0.0)))
                        north = L._cross(east, c)
                        scale = high / (2.0 * math.tan(FOV_HALF) * (height - 100.0) / 100.0)      # points of the screen for one radian at the ground
                        got = []
                        for i in range(STEPS):
                            p, _, up = bow.at(bow.length * (i + 0.5) / STEPS)
                            for side in (-1.0, 1.0):
                                q = tuple(p[k] + side * up[k] * BESIDE * high / scale - c[k] for k in range(3))
                                x, y = int(wide / 2 + L._dot(q, east) * scale), int(high / 2 - L._dot(q, north) * scale)
                                if PATCH <= x < wide - PATCH and PATCH <= y < high - PATCH:
                                    part = im[y - PATCH:y + PATCH + 1, x - PATCH:x + PATCH + 1].reshape(-1, 3).mean(axis=0)
                                    got.append(float(part[0] * 0.299 + part[1] * 0.587 + part[2] * 0.114) / 255.0)
                        if len(got) < STEPS:
                            raise G.GameSays("only %d readings of the ground beside %s lie in the picture" % (len(got), l["name"]))
                        rows.append((l["name"], statistics.median(got), len(got)))
                        print("%-18s %.3f  (%d readings, camera height %.0f)" % (l["name"], rows[-1][1], len(got), height), flush=True)
                finally:
                    try:
                        g.call("jawa/static_call", type="RimMandrake.Biomes.RM_WorldSeaLooks", method="Switch", args="clock|-1")
                    except G.GameSays:
                        pass
        except G.GameSays as error:
            print("NOT DONE: %s" % error)
            return 2
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(("name", "brightness", "readings"))
        for name, lum, n in rows:
            w.writerow((name, "%.3f" % lum, n))
    print("%d names read; written to %s" % (len(rows), a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())

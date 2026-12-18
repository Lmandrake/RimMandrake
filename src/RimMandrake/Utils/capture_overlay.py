#!/usr/bin/env python3
"""capture_overlay.py - draw a map-cell grid and thing ids over a screenshot, from a jawa/screen_cells reading.

Does: cell (x,z) bottom-left corner is at sx = origin.sx + (x-origin.x)*cellPx, sy = origin.sy - (z-origin.z)*cellPx
(screen y down, map z up). Draws a thin line on every cell edge over the view, a heavier line and an x/z label every
--every cells, and each thing's id at its cell centre with a marker and dark background. A screenshot whose size differs
from screen.w/h gets every coordinate scaled by the ratio. Writes a NEW png (the input is never overwritten); prints one
JSON line {ok, out, things_drawn, things_offscreen, grid_cells, scale}. Needs Pillow; WSL python3 is enough.
Page: design/specs/2026-12-17-game-ready-overlay/boundary.md
"""
import argparse
import json
import os
import sys

THIN = (255, 255, 255, 70)      # our own choice: faint white, visible on dark and light ground
HEAVY = (255, 220, 0, 200)
MARK = (255, 0, 255, 255)
LABEL_BG = (0, 0, 0, 200)
LABEL_FG = (255, 255, 255, 255)


def load_reading(src):
    """A path to a JSON file, or a JSON string; the reply may also be an MCP content envelope."""
    s = src.strip()
    if not s.startswith("{"):
        with open(src, encoding="utf-8") as f:
            s = f.read()
    d = json.loads(s)
    if isinstance(d, dict) and isinstance(d.get("content"), list) and d["content"]:
        d = json.loads(d["content"][0].get("text") or "{}")
    if not isinstance(d, dict) or d.get("success") is False:
        raise ValueError("screen_cells reading is not a success: %s" % str(d)[:120])  # cut-ok: an error message quotes the head of the reply; the whole reply is the caller's file
    for k in ("screen", "cellPx", "origin", "view", "things"):
        if k not in d:
            raise ValueError("screen_cells reading lacks %r" % k)
    return d


def overlay(png_in, reading, out_path, every=5):
    from PIL import Image, ImageDraw
    if os.path.abspath(out_path) == os.path.abspath(png_in):
        raise ValueError("refusing to overwrite the input screenshot")
    base = Image.open(png_in).convert("RGBA")
    W, H = base.size
    sw, sh = reading["screen"]["w"], reading["screen"]["h"]
    kx, ky = W / float(sw), H / float(sh)
    scale = [round(kx, 6), round(ky, 6)]
    cell = reading["cellPx"]
    o, v = reading["origin"], reading["view"]
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)

    def px(x, z):  # bottom-left corner of cell (x,z), in image pixels
        return (o["sx"] + (x - o["x"]) * cell) * kx, (o["sy"] - (z - o["z"]) * cell) * ky

    x0, x1, z0, z1 = v["minX"], v["maxX"] + 1, v["minZ"], v["maxZ"] + 1   # edges, inclusive view
    left, bottom = px(x0, z0)
    right, top = px(x1, z1)
    for x in range(x0, x1 + 1):
        heavy = x % every == 0
        X = round(px(x, z0)[0])
        dr.line([(X, top), (X, bottom)], fill=HEAVY if heavy else THIN, width=2 if heavy else 1)
    for z in range(z0, z1 + 1):
        heavy = z % every == 0
        Y = round(px(x0, z)[1])
        dr.line([(left, Y), (right, Y)], fill=HEAVY if heavy else THIN, width=2 if heavy else 1)
    for x in range(x0, x1):
        for z in range(z0, z1):
            if x % every == 0 and z % every == 0:
                X, Y = px(x, z)
                t = "%d,%d" % (x, z)
                bb = dr.textbbox((X + 2, Y - 12), t)
                dr.rectangle(bb, fill=LABEL_BG)
                dr.text((X + 2, Y - 12), t, fill=LABEL_FG)
    drawn = off = 0
    for t in reading["things"]:
        X, Y = t["sx"] * kx, t["sy"] * ky
        if not (0 <= X < W and 0 <= Y < H):
            off += 1
            continue
        dr.ellipse([X - 3, Y - 3, X + 3, Y + 3], fill=MARK, outline=(0, 0, 0, 255))
        bb = dr.textbbox((X + 5, Y - 5), str(t["id"]))
        dr.rectangle([bb[0] - 1, bb[1] - 1, bb[2] + 1, bb[3] + 1], fill=LABEL_BG)
        dr.text((X + 5, Y - 5), str(t["id"]), fill=LABEL_FG)
        drawn += 1
    Image.alpha_composite(base, layer).convert("RGB").save(out_path, "PNG")
    return {"ok": True, "out": out_path, "things_drawn": drawn, "things_offscreen": off,
            "grid_cells": (x1 - x0) * (z1 - z0), "scale": scale}


def main(argv=None):
    p = argparse.ArgumentParser(prog="capture_overlay.py")
    p.add_argument("png")
    p.add_argument("cells", help="jawa/screen_cells JSON: file path or JSON string")
    p.add_argument("--out")
    p.add_argument("--every", type=int, default=5)
    a = p.parse_args(argv)
    try:
        out = a.out or os.path.splitext(a.png)[0] + "_overlay.png"
        res = overlay(a.png, load_reading(a.cells), out, max(1, a.every))
    except (OSError, ValueError, KeyError, ImportError) as e:
        print("FAIL: %s" % e)
        return 1
    if res["scale"][0] != 1.0 or res["scale"][1] != 1.0:
        print("note: screenshot size differs from screen.w/h; coordinates scaled by %s" % res["scale"], file=sys.stderr)
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())

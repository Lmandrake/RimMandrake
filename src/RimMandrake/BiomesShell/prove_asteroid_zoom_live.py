#!/usr/bin/env python3
"""Live proof of the way in to an asteroid of the world map. Page: design/specs/2026-12-30-asteroid-line/zoom.md.

The user, 2026-12-31: "When he tried to zoom in on the asteroids, they vanished before he could really see them clearly. He should be able to zoom in enough to see
them well and select them, THEN they should vanish if he scrolls further in still."

The wheel is turned step by step through the game's own reading of it, from the farthest place in to the ground and out again, toward one thing in orbit:
  line     an asteroid of the line, in the middle of the screen, nothing chosen       day, night   the same for one over the day side and one over the night side
  chosen   the same, chosen from the first step on, so the orbit stays the chosen layer
  button   the orbit chosen by its button from close by
  pointer  an asteroid beside the middle, with the mouse on it
  place    an orbital platform: a thing in orbit with an icon of the game (made for the walk, taken away after it)
Rows of each walk:
  grows-to-a-rock         it grows with each step, and while it is still whole it is a fifth of the screen's height wide or more.
  found-while-seen        at every step where it is seen, the game finds it under a mouse on its middle and near its edge.
  goes-only-after         it is whole until it is that large, and gone before the ground is reached; then the game finds nothing of it.
  comes-back              on the way out it is as large, as strong and at the same place as at that height on the way in.
  clicked-on-its-stone    rocks only: the width that the click and the brackets go by is that of the stone in the picture, measured as what goes when the rocks are switched off.
  stays-under-the-mouse   pointer only: it keeps its place on the screen until it is gone.
  stays-chosen            chosen only: it is chosen at every step where it is seen, in both layers.
  click, double-click     --mouse: a click and a double click on its picture choose it, once in orbit and twice over the ground.

It needs a game with pictures and our planet loaded. Never save after it. The caller holds the game:
    python3 src/RimMandrake/BiomesShell/prove_asteroid_zoom_live.py --game <game> --pictures <folder> [--only line,day] [--mouse] [--strip]
--strip: pictures of the walks at fixed heights, in <folder>/strip_<walk>_<height>.png. It writes <folder>/walk_<walk>.json. Exit 0 PASS, 1 FAIL, 2 UNMEASURED.
"""
import argparse
import csv
import json
import math
import os
import re
import subprocess
import sys
import time

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]
from prove_world_settlements_live import CLICK, MOUSE  # noqa: E402

ZOOM, OURS, FX, SEA = ("RimMandrake.Biomes." + n for n in ("RM_WorldZoom", "RM_WorldAsteroids", "RM_WorldEffects", "RM_WorldSeaLooks"))
WALKS = ("line", "day", "night", "chosen", "button", "pointer", "place")
LARGE = 1 / 10.0                # half the width of a rock that is seen well, as a share of the height of the screen: 108 of 1080 lines
SEEN = 0.05                     # RM_WorldZoomKernel.SeenFrom
STRIP = (1390, 1000, 700, 500, 380, 300, 250, 215, 184, 172, 158)
SETTLE_S = 20.0                 # danger: a camera that never stops holds the proof. It stops in under 2 s.
DOUBLE = CLICK.replace("(0x202, 0x10), (0x208, 0)", "(0x202, 0x10), (0x203, 0x11), (0x202, 0x10), (0x208, 0)").replace("time.sleep(.1)", "time.sleep(.05)")


def stone(shown, hidden, n):
    """How wide and how high a rock is in a picture, in pixels: the rows and columns through it that change when the rocks are switched off, its shadow left out."""
    a, b = (np.asarray(Image.open(p).convert("RGB")).astype(int) for p in (shown, hidden))
    r, x, y = int(n["half"] * 1.9), int(n["x"]), int(n["y"])
    top, left = max(y - r, 0), max(x - r, 0)
    a, b = a[top:y + r, left:x + r], b[top:y + r, left:x + r]
    if not a.size:
        return (0, 0)
    dim = a.sum(axis=2) / np.maximum(b.sum(axis=2), 1)                       # the shadow of the rock darkens the ground to 0.38 at most and leaves its colour
    other = (np.abs(a - b).max(axis=2) > 24) & ((dim > 1.05) | (dim < 0.36) | (np.abs(a - b * dim[..., None]).max(axis=2) > 12))
    across, down = (np.flatnonzero(other.mean(axis=k) > 0.02) for k in (0, 1))
    return (int(across[-1] - across[0] + 1), int(down[-1] - down[0] + 1)) if len(across) and len(down) else (0, 0)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--pictures", required=True)
    a.add_argument("--only", default="line,day,night,chosen,button,pointer,place")
    a.add_argument("--mouse", action="store_true")
    a.add_argument("--strip", action="store_true")
    a.add_argument("--heights", default=",".join(map(str, STRIP)))
    a = a.parse_args()
    import game as G
    G.use_game(a.game)
    out, rows = os.path.abspath(a.pictures), []
    os.makedirs(os.path.join(out, "dump"), exist_ok=True)

    def row(walk, promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-8s %-22s %s" % (rows[-1], walk, promise, said), flush=True)

    try:
        with G.Game(folder=os.path.join(out, "dump")) as g:
            def ask(type, method, *args):
                return str(g.call("jawa/static_call", type=type, method=method, **({"args": "|".join(map(str, args))} if args else {}))["result"])

            def zoom(what=None, value=""):
                n = dict(re.findall(r"(\w+)=(\S+)", ask(ZOOM, "Switch", what, value) if what else ask(ZOOM, "Info")))
                return n["layer"], float(n["height"]), float(n["wanted"])

            def settle():
                end = time.time() + SETTLE_S
                while True:
                    layer, height, wanted = zoom()
                    if abs(height - wanted) < 0.3:
                        return layer, height
                    if time.time() > end:
                        raise G.GameSays("the camera did not stop: %s, height %.1f, wanted %.1f" % (layer, height, wanted))
                    time.sleep(0.03)   # wait-for: the camera glides

            def chosen():
                return [o.get("tile") for o in g.call("jawa/world_selection").get("objects", ())]

            def exactly(height):
                g.look(altitude=height - (300 if zoom()[0] == "Orbit" else 0), select=False)
                return settle()

            def state(tile):
                """What the mod and the game say of it now: half its width in pixels, how strong it is, where it stands, and whether the game finds it."""
                layer, height, _ = zoom()
                said = ours_where(tile)
                n = {k: float(v) for k, v in re.findall(r"\b(x|y|half|seen|show)=([-\d.]+)", said)}
                n["half"] = n.pop("seen", n["half"])                                    # as wide as the stone is seen; a build from before this page says only the square
                n.setdefault("show", 1.0 if n["half"] > 0 else 0.0)              # a build from before this page does not say it
                got = ask(OURS, "Switch", "find", tile).split(" | ") if tile in rocks else [str(tile)] + [ask(ZOOM, "Switch", "find", tile)] * 2
                return dict(n, layer=layer, height=round(height, 1), found=got[1:] == [str(tile)] * 2, any=str(tile) in got[1:], here="hidden=False" in said, chosen=tile in chosen())

            def ours_where(tile):
                return ask(OURS, "Switch", "where", tile) if tile in rocks else ask(ZOOM, "Switch", "where", tile)

            wide, high = (int(ask("UnityEngine.Screen", "get_" + k)) for k in ("width", "height"))
            pid = subprocess.run([sys.executable, os.path.join(UTILS, "game_instance.py"), "pid", a.game], capture_output=True, text=True).stdout.strip()
            g.look(0, 620, select=False)
            time.sleep(2)   # wait-for: the planet is there
            ask(SEA, "Switch", "clock", "40")
            try:
                ask(FX, "Switch", "look", "80,5,1100")
                time.sleep(1.5)   # wait-for: the rocks are drawn for the first time
                info = ask(OURS, "Info")
                rocks = [int(t) for t in re.findall(r"^(\d+) [-\d.]+ \d", info, re.M)]
                if not rocks:
                    raise G.GameSays("no asteroid of ours: " + info[:300])
                with open(os.path.join(ROOT, "world", "world_orbit_tiles_sub5.csv"), encoding="utf-8") as fh:
                    at = {int(r["tile"]): (float(r["long"]), float(r["lat"])) for r in csv.DictReader(fh)}
                sunny = {t: math.cos(math.radians(at[t][0])) * math.cos(math.radians(at[t][1])) for t in rocks}      # the sun stands over 0, 0
                line = min((t for t in rocks if abs(sunny[t]) < 0.2 and abs(at[t][1]) < 50), key=lambda t: abs(at[t][1] - 25))
                aims = {"line": line, "chosen": line, "button": line, "pointer": line, "day": max(rocks, key=sunny.get), "night": min(rocks, key=sunny.get)}
                print("window %dx%d, %d rocks; " % (wide, high, len(rocks)) + ", ".join("%s %d at %.0f,%.0f" % ((k, t) + at[t]) for k, t in aims.items()), flush=True)
                click = lambda code, n: subprocess.run(["python.exe", "-c", code, pid, "%.0f" % n["x"], "%.0f" % n["y"]], capture_output=True, text=True, cwd="/mnt/c").returncode

                def unchoose():
                    g.call("jawa/world_selection", select=0)          # a tile far from here takes the choice; -1 only reads, and a click on what is chosen goes on to the tile below it

                for walk in [w for w in WALKS if w in a.only.split(",")]:
                    if walk == "place":
                        tile = int(ask(ZOOM, "Switch", "place", "DestroyedSpaceSettlement"))
                        where = at[tile]
                    else:
                        tile = aims[walk]
                        where = at[tile]
                    ask(MOUSE, "QueueMouseMove", "-1,-1")
                    unchoose()
                    try:
                        if walk == "button":
                            ask(FX, "Switch", "look", "%.2f,%.2f,424" % where)
                            zoom("layer", "Orbit")
                        else:
                            ask(FX, "Switch", "look", "%.2f,%.2f,%d" % (where[0] - (3 if walk == "pointer" else 0), where[1] - (2 if walk == "pointer" else 0), 1000 if walk == "pointer" else 1395))
                        settle()
                        time.sleep(0.3)   # wait-for: a frame draws it there
                        if walk == "chosen":
                            ask(OURS, "Switch", "select", tile)
                        if walk == "pointer":
                            n = state(tile)
                            ask(MOUSE, "QueueMouseMove", "%.0f,%.0f" % (n["x"], high - n["y"]))
                            time.sleep(0.4)   # wait-for: a frame sees the mouse
                        way = [dict(state(tile), way="in")]
                        while way[-1]["height"] > 132:
                            zoom("wheel", "-1")
                            settle()
                            way.append(dict(state(tile), way="in"))
                        top = way[0]["height"]
                        while way[-1]["height"] < top * 0.93:
                            zoom("wheel", "1")
                            settle()
                            way.append(dict(state(tile), way="out"))
                        with open(os.path.join(out, "walk_%s.json" % walk), "w", encoding="utf-8") as fh:
                            json.dump(way, fh, indent=0)
                        into, back = [s for s in way if s["way"] == "in"], [s for s in way if s["way"] == "out"]
                        seen = [s for s in into if s["show"] > SEEN]
                        whole = [s for s in seen if s["show"] > 0.97]
                        most = max((s["half"] for s in whole if s["found"]), default=0)
                        shrinks = [s["height"] for p, s in zip(whole, whole[1:]) if s["half"] < p["half"] - 0.5]
                        need = LARGE * high if walk != "place" else 0
                        row(walk, "grows-to-a-rock", "half its width goes from %.0f to %.0f pixels while the game finds it (wanted: %.0f of %d lines); smaller again at the heights %s"
                            % (into[0]["half"], most, need, high, shrinks or "none"), most >= max(need, 1.5 * into[0]["half"]) and not shrinks)
                        lost = [(s["layer"], s["height"]) for s in way if s["show"] > SEEN and not s["found"]]
                        row(walk, "found-while-seen", "seen at %d steps, not found at: %s" % (sum(s["show"] > SEEN for s in way), lost or "none"), not lost and len(seen) > 5)
                        early = [s["height"] for i, s in enumerate(into[1:], 1) if s["show"] <= 0.97 and max(q["half"] for q in into[:i]) < need]
                        last = into[-1]
                        row(walk, "goes-only-after", "it fades before it is that large at: %s; whole down to the height %s, then %s; at %.0f it shows %.2f, found: %s" % (
                            early or "none", whole[-1]["height"] if whole else "-", " ".join("%.0f:%.2f" % (s["height"], s["show"]) for s in into[len(whole):][:5]), last["height"], last["show"], last["any"]),
                            not early and bool(whole) and last["show"] < 0.003 and not last["any"])
                        bad = []
                        for h in (170, 190, 240, 420, 700):                       # the steps out do not end on the heights of the steps in: between two steps in, it must lie between them
                            near = min(back, key=lambda s: abs(s["height"] - h))
                            hi = [s for s in into if s["height"] >= near["height"]]
                            lo = [s for s in into if s["height"] <= near["height"]]
                            if not hi or not lo:
                                continue
                            p, q = hi[-1], lo[0]
                            for k, slack in (("half", 1.0), ("show", 0.02), ("x", 2.0), ("y", 2.0)):
                                if max(p["show"], q["show"]) > 0.003 and min(p["half"], q["half"]) > 0 and not min(p[k], q[k]) - slack <= near[k] <= max(p[k], q[k]) + slack:
                                    bad.append("%s %.1f at %.0f, on the way in %.1f and %.1f" % (k, near[k], near["height"], p[k], q[k]))
                        row(walk, "comes-back", "; ".join(bad) or "the same size, strength and place at five heights", not bad and any(s["show"] > 0.97 for s in back))
                        if walk != "place":
                            ask(MOUSE, "QueueMouseMove", "-1,-1")
                            ask(FX, "Switch", "look", "%.2f,%.2f,215" % where)
                            settle()
                            time.sleep(0.5)   # wait-for: a frame draws it there
                            n, shots = state(tile), []
                            try:
                                for on in ("true", "false"):
                                    ask(OURS, "Switch", "on", on)
                                    time.sleep(0.4)   # wait-for: a frame draws it so
                                    shots.append(os.path.join(out, "stone_%s_%s.png" % (walk, on)))
                                    g.picture(shots[-1])
                            finally:
                                ask(OURS, "Switch", "on", "true")
                            wide_, high_ = stone(*shots, n)
                            row(walk, "clicked-on-its-stone", "in the picture the stone is %.0f by %.0f pixels, the click goes by %.0f" % (wide_, high_, 2 * n["half"]),
                                n["half"] > 0 and abs((wide_ + high_) / 2 / (2 * n["half"]) - 1) < 0.12)
                        if walk == "pointer":
                            off = [(s["height"], round(math.hypot(s["x"] - into[0]["x"], s["y"] - into[0]["y"]), 1)) for s in way if s["show"] > SEEN]
                            worst = max(off, key=lambda v: v[1]) if off else None
                            row(walk, "stays-under-the-mouse", "it began %.0f,%.0f pixels from the middle; farthest from there: %s" % (into[0]["x"] - wide / 2, into[0]["y"] - high / 2, worst or "never seen"),
                                worst is not None and worst[1] <= 4)
                        if walk == "chosen":
                            dropped = [(s["layer"], s["height"]) for s in way if not s["chosen"]]
                            row(walk, "stays-chosen", "layers on the way: %s; not chosen at: %s" % (" ".join(sorted({s["layer"] for s in way})), dropped or "none"), not dropped)
                        if a.strip or a.mouse:
                            ask(FX, "Switch", "look", "%.2f,%.2f,1395" % where)
                            zoom("layer", "Orbit")
                            for h in map(int, a.heights.split(",")) if a.strip else ():
                                while zoom()[2] > h:
                                    zoom("wheel", "-1")
                                    settle()
                                exactly(h)
                                time.sleep(0.8)   # wait-for: the clouds and the belt come to rest
                                if walk == "chosen" and h == 500:
                                    ask(OURS, "Switch", "select", tile)
                                g.picture(os.path.join(out, "strip_%s_%04d.png" % (walk, h)))
                        if a.mouse and walk in ("line", "night", "place"):
                            for layer, h in (("Orbit", 1150), ("Surface", 600), ("Surface", 190)):
                                for name, code in (("click", CLICK), ("double-click", DOUBLE)):
                                    ask(FX, "Switch", "look", "%.2f,%.2f,%d" % (where + (h,)))
                                    zoom("layer", layer)
                                    exactly(h)
                                    unchoose()
                                    g.call("jawa/clear_ui")
                                    time.sleep(0.4)   # wait-for: a frame draws it there
                                    n = state(tile)
                                    ask(MOUSE, "QueueMouseMove", "%.0f,%.0f" % (n["x"], high - n["y"]))
                                    time.sleep(0.4)   # wait-for: a frame sees the mouse
                                    rc = click(code, n)
                                    time.sleep(0.4)   # wait-for: a frame hears the button
                                    got = chosen()
                                    row(walk, name, "%s at %d, a rock of %.0f pixels: chosen %s" % (layer, h, n["half"], got), tile in got if rc == 0 else None)
                            g.picture(os.path.join(out, "chosen_%s.png" % walk))
                    finally:
                        if walk == "place":
                            ask(ZOOM, "Switch", "unplace", tile)
            finally:
                for call in ((ZOOM, "Switch", "layer", "Surface"), (SEA, "Switch", "clock", "-1"), (MOUSE, "QueueMouseMove", "-1,-1")):
                    try:
                        ask(*call)
                    except G.GameSays:
                        pass
    except G.GameSays as error:
        rows.append("UNMEASURED")
        print("UNMEASURED: %s" % error)
    got = "FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows or not rows else "PASS"
    print("RESULT: %s (%d readings)" % (got, len(rows)))
    return {"PASS": 0, "FAIL": 1}.get(got, 2)


if __name__ == "__main__":
    sys.exit(main())

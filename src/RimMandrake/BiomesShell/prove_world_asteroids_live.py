#!/usr/bin/env python3
"""Live proof of the asteroids of the world map, and their pictures. Page: design/specs/2026-12-30-asteroid-line/look.md.

  every-asteroid-is-a-rock     the mod draws as many rocks as the bridge counts asteroids in the orbit.
  lit-side-to-the-sun          measured on the picture: against the empty sky the light part of each rock lies toward the sun, from three camera places.
  the-game-finds-the-rock      the game's own search under a mouse on a rock, in its middle and toward its edge, finds that asteroid.
  switch-gives-the-icons-back  off: another picture; on again: the first picture, with the clock held.
  click-selects                a click on a rock selects its asteroid. Only with --mouse.
  cost                         time of a frame with the switch off and on in turn, for the whole planet and close by.

It needs a game with pictures and a disposable save with the asteroids of our planet. It writes nothing to a save. The caller holds the game:
    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "asteroids proof" -- \\
        python3 src/RimMandrake/BiomesShell/prove_world_asteroids_live.py --game <game> --pictures <folder> [--mouse] [--only pictures|checks|mouse|cost|quest]
Exit 0 PASS, 1 FAIL, 2 UNMEASURED.
"""
import argparse
import os
import re
import shutil
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]
from prove_world_sea_looks_live import STILL, change  # noqa: E402
from prove_world_settlements_live import CLICK, MOUSE  # noqa: E402

OURS, FX, SEA, BELT = ("RimMandrake.Biomes." + n for n in ("RM_WorldAsteroids", "RM_WorldEffects", "RM_WorldSeaLooks", "RM_WorldBelt"))
# picture: longitude, latitude, distance from the middle of the planet (the sun stands over longitude 0, some degrees north or south with the season)
VIEWS = {"1_sun_side": "0,5,1100", "2_edge_of_day": "80,5,900", "3_night_side": "180,5,1100", "4_oblique": "35,28,1100", "5_close": "88,2,430", "6_edge_near": "75,0,600",
         "7_close_oblique": "60,20,470", "8_ground_view": "88,2,400"}
# several cameras for each way of the light, because from one only a few rocks stand free of their neighbours; the rings are off for these
SKY = {way: ["%d,%d,%d" % (lon, lat, far) for lon in lons for lat in (-30, 5, 30) for far in (720, 1100)] for way, lons in
       {"sun behind the eye": (-40, 40), "sun from the left": (65, 80), "sun from the right": (-65, -80), "sun behind the rocks": (125, -125)}.items()}


def light_way(picture, x, y, half, sun):
    """How far the light of a rock leans toward the sun: -1 to 1, measured on the picture itself. None: the rock is not alone before the dark sky."""
    import numpy as np
    from PIL import Image
    im = np.asarray(Image.open(picture).convert("L")).astype(float)
    h, w = im.shape
    r = int(half * 1.5) + 2
    x, y = int(round(x)), int(round(y))
    if not (r < x < w - r and r < y < h - r):
        return None
    cut = im[y - r:y + r + 1, x - r:x + r + 1]
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    d = np.hypot(xx, yy)
    around = cut[(d > half * 1.12) & (d <= r)]
    if np.percentile(around, 90) - np.percentile(around, 10) > 24:                      # another thing than a star stands behind it
        return None
    lit = np.clip(cut - np.percentile(around, 90) - 4, 0, None) * (d <= half * 1.08)
    if lit.sum() < 40 * half:
        return None
    n = (sun[0] ** 2 + sun[1] ** 2) ** 0.5
    return float((lit * (xx * sun[0] - yy * sun[1])).sum() / lit.sum() / half / n) if n > 0.35 else None


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--pictures", required=True)
    a.add_argument("--mouse", action="store_true")
    a.add_argument("--only", choices=("pictures", "checks", "mouse", "cost", "quest"))
    a.add_argument("--views", default="", help="only these pictures, with commas")
    a.add_argument("--before", action="store_true", help="each picture also with the icons of the game")
    a = a.parse_args()
    import game as G
    G.use_game(a.game)
    out, rows = os.path.abspath(a.pictures), []
    os.makedirs(os.path.join(out, "dump"), exist_ok=True)

    def row(promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-28s %s" % (rows[-1], promise, said), flush=True)

    try:
        with G.Game(folder=os.path.join(out, "dump")) as g:
            def ask(type, method, *args):
                return str(g.call("jawa/static_call", type=type, method=method, **({"args": "|".join(args)} if args else {}))["result"])

            def ours(what, value=""):
                return ask(OURS, "Switch", what, str(value))

            def look(view):
                ask(FX, "Switch", "look", VIEWS.get(view, view))
                time.sleep(1.6)   # wait-for: the camera stops

            def picture(name, menus=False):
                to = os.path.join(out, name + ".png")
                if not menus:
                    return g.picture(to)
                src, end = G.unix(g.call("jawa/take_screenshot", fileName="asteroids_%d" % int(time.time() * 1000))["filePath"]), time.time() + G.SHOT_S
                while not os.path.exists(src) and time.time() < end:
                    time.sleep(0.3)   # wait-for: the picture lands
                time.sleep(0.7)       # wait-for: it is written whole
                shutil.move(src, to)
                return to

            def where(tile):
                said = ours("where", tile)
                return {k: float(v) for k, v in re.findall(r"\b(x|y|half|sunx|suny)=([-\d.]+)", said)}, "hidden=True" in said

            wide, high = (int(ask("UnityEngine.Screen", "get_" + k)) for k in ("width", "height"))
            real = {p["tile"] for p in g.places() if p.get("layer") == "Orbit" and "steroid" in str(p.get("def") or p.get("defName") or p.get("label"))}
            g.look(0, 620, select=False)   # it opens the planet; the switch below only moves the camera
            time.sleep(2)                  # wait-for: the planet is there
            look("4_oblique")
            info, end = ask(OURS, "Info"), time.time() + 60
            while "rocks=0 " in info and time.time() < end:   # a slow machine draws it later
                time.sleep(1)   # wait-for: the next frame that draws the planet
                info = ask(OURS, "Info")
            print(info, flush=True)
            tiles = [int(t) for t in re.findall(r"^(\d+) [-\d.]+ \d", info, re.M)]
            row("every-asteroid-is-a-rock", "%d rocks of ours, %d asteroids in the orbit" % (len(tiles), len(real)), bool(tiles) and set(tiles) == real)
            ask(SEA, "Switch", "clock", "40")
            try:
                if a.only in (None, "pictures"):
                    for name in VIEWS:
                        if a.views and name not in a.views.split(","):
                            continue
                        look(name)
                        picture(name)
                        if a.before:
                            ours("on", "false")
                            time.sleep(1)   # wait-for: the game draws its own icons
                            picture(name + "_before")
                            ours("on", "true")
                        print("picture", name, flush=True)
                if a.only in (None, "checks"):
                    ask(FX, "Switch", "only", "none")
                    ask(BELT, "Switch", "on", "false")   # its rubble stands behind the rocks (belt.md), and these rows measure one rock before the sky
                    for n, (view, places) in enumerate(SKY.items()):
                        got = []
                        for m, place in enumerate(places):
                            look(place)
                            seen = picture("light_%d_%d" % (n, m))
                            stand = {t: at for t in tiles for at, hidden in (where(t),) if not hidden and at}
                            for t, at in stand.items():
                                # the light of a neighbour inside the measured square (1.5 half) is not the light of this rock
                                if at["half"] <= 4 or any(u != t and max(abs(b["x"] - at["x"]), abs(b["y"] - at["y"])) < 1.5 * at["half"] + 2 + b["half"] for u, b in stand.items()):
                                    continue
                                v = light_way(seen, at["x"], at["y"], at["half"], (at["sunx"], at["suny"]))
                                if v is not None:
                                    got.append((round(v, 2), t, m))
                        # one ROCK may be lopsided, and it is so in each picture of it: rocks are counted, not readings. Light from a wrong side turns the most of them round
                        rocks = {x[1] for x in got}
                        bad, mean = [x for x in got if x[0] <= 0], statistics.median(x[0] for x in got) if got else 0
                        row("lit-side-to-the-sun", "%s: %d readings of %d rocks before the sky lean %.2f toward the sun, away from it: %s" % (view, len(got), len(rocks), mean, bad or "none"),
                            mean > 0.12 and len({x[1] for x in bad}) <= len(rocks) // 10 if len(rocks) >= 10 else None)   # of fewer, one lopsided rock is more than one in ten
                    ask(FX, "Switch", "only", "")
                    ask(BELT, "Switch", "on", "true")
                    for view in ("4_oblique", "5_close", "1_sun_side"):
                        look(view)
                        seen = {t: at for t in tiles for at, hidden in (where(t),) if not hidden and at and 20 < at["x"] < wide - 20 and 20 < at["y"] < high - 20}
                        lost, alone = [], 0
                        for t, at in seen.items():
                            if any(u != t and ((b["x"] - at["x"]) ** 2 + (b["y"] - at["y"]) ** 2) ** 0.5 < 0.9 * max(15, at["half"]) + max(15, b["half"]) for u, b in seen.items()):
                                continue                       # two that touch on the screen: the game takes the nearer one
                            alone += 1
                            said = ours("find", t).split(" | ")
                            if said[1:] != [str(t)] * 2:
                                lost.append(" / ".join(said))
                        row("the-game-finds-the-rock", "%s: %d rocks that stand alone on the screen, another found: %s" % (view, alone, "; ".join(lost) or "none"), not lost if alone else None)
                    look("4_oblique")
                    on = picture("switch_on")
                    ours("on", "false")
                    time.sleep(1.5)   # wait-for: the game draws its own icons
                    off = picture("switch_off")
                    ours("on", "true")
                    time.sleep(1.5)   # wait-for: ours are drawn again
                    again = picture("switch_on_again")
                    from PIL import Image
                    first, second = (Image.open(p).convert("RGB") for p in (on, off))
                    turned = []                                # at each rock: a planet with few of them changes little as a whole
                    for t in tiles:
                        at, hidden = where(t)
                        if at and not hidden and 20 < at["x"] < wide - 20 and 20 < at["y"] < high - 20:
                            box = tuple(int(v) for v in (at["x"] - 15, at["y"] - 15, at["x"] + 15, at["y"] + 15))
                            turned.append(change(first.crop(box), second.crop(box), 1.0))
                    row("switch-gives-the-icons-back", "off changes the picture at the rocks by %s, on again the whole by %.2f" % (" ".join("%.1f" % v for v in turned), change(on, again, 0.6)),
                        min(turned) > 1.0 and change(on, again, 0.6) <= STILL if turned else None)
                if a.mouse and a.only is None or a.only == "mouse":
                    pid = subprocess.run([sys.executable, os.path.join(UTILS, "game_instance.py"), "pid", a.game], capture_output=True, text=True).stdout.strip()
                    for view in ("5_close", "4_oblique"):
                        look(view)
                        g.call("jawa/clear_ui")
                        mid = [(abs(at["x"] - wide / 2) + abs(at["y"] - high / 2), t, at) for t in tiles for at, hidden in (where(t),) if not hidden and at and at["half"] > 0
                               and 0.2 * high < at["y"] < 0.7 * high and 0.3 * wide < at["x"] < 0.8 * wide]
                        if not mid:
                            row("click-selects", view + ": no rock in the middle", None)
                            continue
                        _, t, at = min(mid, key=lambda m: m[0])
                        ask(MOUSE, "QueueMouseMove", "%s,%s" % (at["x"], high - at["y"]))   # the game counts from the bottom
                        time.sleep(0.5)   # wait-for: a frame sees the mouse
                        picture("mouse_" + view, menus=True)
                        said = subprocess.run(["python.exe", "-c", CLICK, pid, str(at["x"]), str(at["y"])], capture_output=True, text=True, cwd="/mnt/c")
                        time.sleep(0.4)   # wait-for: a frame hears the button
                        got = [o.get("tile") for o in g.call("jawa/world_selection").get("objects", ())]
                        picture("click_" + view, menus=True)
                        row("click-selects", "%s: a click on the rock of tile %d selected %s" % (view, t, got), got == [t] if said.returncode == 0 else None)
                    ask(MOUSE, "QueueMouseMove", "-1,-1")
                if a.only == "quest":                              # it changes the world in memory: last of all, and never save after it
                    g.call("jawa/fire_quest", questDef="OpportunitySite_Asteroid", accept=True)
                    look("4_oblique")
                    info = ask(OURS, "Info")
                    new = [int(t) for t in re.findall(r"^(\d+) [-\d.]+ \d", info, re.M) if int(t) not in tiles]
                    row("quest-carries-a-lamp", "new asteroids of a quest: %s; %s" % (new, info.split(" processor")[0]), "lamps=%d" % len(new) in info if new else None)
                    for n in range(6 if new else 0):
                        ask(SEA, "Switch", "clock", str(40 + n * 0.45))
                        time.sleep(0.4)   # wait-for: a frame with that clock
                        picture("quest_%d" % n)
                    if new:
                        print("the rock of the quest: " + ours("where", new[0]))
                if a.only in (None, "cost"):
                    ask(SEA, "Switch", "clock", "-1")
                    was = ask("UnityEngine.QualitySettings", "get_vSyncCount"), ask("UnityEngine.Application", "get_targetFrameRate")
                    ask("Waylith.EngineWindow", "SetVSyncMode", "Off")
                    ask("UnityEngine.Application", "set_targetFrameRate", "1000")
                    try:
                        def frame():
                            n0, t0 = int(ask("UnityEngine.Time", "get_frameCount")), time.perf_counter()
                            time.sleep(6)   # wait-for: enough frames to count
                            n1, t1 = int(ask("UnityEngine.Time", "get_frameCount")), time.perf_counter()
                            return (t1 - t0) * 1000 / max(1, n1 - n0)
                        for view in ("4_oblique", "5_close"):
                            look(view)
                            got = {"true": [], "false": []}
                            for _ in range(5):
                                for v in ("false", "true"):
                                    ours("on", v)
                                    time.sleep(1)   # wait-for: the switch acts
                                    got[v].append(frame())
                            print("ms for a frame, off: %s | on: %s" % tuple(" ".join("%.2f" % x for x in got[v]) for v in ("false", "true")))
                            d = statistics.median(got["true"]) - statistics.median(got["false"])
                            cpu = re.search(r"processor=([\d.]+)", ask(OURS, "Info"))[1]
                            row("cost", "%s: %.2f ms for a frame without, %.2f ms with (%+.2f ms) in a window of %dx%d; our drawing takes %s ms on the processor"
                                % (view, statistics.median(got["false"]), statistics.median(got["true"]), d, wide, high, cpu), d < 0.5)
                    finally:
                        ask("Waylith.EngineWindow", "SetVSyncMode", "Off" if was[0] == "0" else "VSync")
                        ask("UnityEngine.Application", "set_targetFrameRate", was[1])
            finally:
                for call in ((OURS, "Switch", "on", "true"), (BELT, "Switch", "on", "true"), (FX, "Switch", "only", ""), (SEA, "Switch", "clock", "-1")):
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

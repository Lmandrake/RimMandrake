#!/usr/bin/env python3
"""Live proof of the zoom of the planet: one smooth, reversible motion. Page: design/specs/2026-12-30-world-map-settlements/boundary.md.

The wheel is turned step by step through the game's own reading of it (RM_WorldZoom.Switch "wheel"), out from close by to the view from orbit and in again.
  the-game-alone           our join is off: where the wheel leaves the ground and where it comes back. It must read two heights, or this proof is blind.
  the-seals-come-back      his own steps (2026-12-31): out as far as the game goes, then in one step at a time. The seals come back at the height where they went.
  one-join                 our join is on: the wheel comes back within one step of the height where it left.
  one-height-one-view      at eight heights the way out and the way in show the same: the layer, the seals, and the picture with the clock held.
  own-is-marked            the seal of the player stands at every step, in both layers.
  seals-shrink-and-thin    on the whole globe few seals stand, never more on the way out; none but the player's from the height 1000 on.
  the-camera-glides        at the join the camera goes from where it was to where it is to be, with no jump.
  the-join-shows-nothing   at the height of the join the ground and the orbit give the same picture.
  the-button-chooses       the view from orbit, chosen by its button from close by, stays while the wheel turns one step in, and the ground is back by its button.

It needs a game with pictures and our planet loaded, a map open or not. It writes nothing to the planet. The caller holds the game:
    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "zoom proof" -- \\
        python3 src/RimMandrake/BiomesShell/prove_world_zoom_live.py --game <game> --pictures <folder> [--over 20791]
It writes <folder>/walk.json (every step) and the pictures out_<height>.png and in_<height>.png. Exit 0 PASS, 1 FAIL, 2 UNMEASURED.
"""
import argparse
import json
import math
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]
from prove_world_sea_looks_live import STILL, change  # noqa: E402

ZOOM, OURS, SEA = ("RimMandrake.Biomes." + n for n in ("RM_WorldZoom", "RM_WorldSettlements", "RM_WorldSeaLooks"))
HEIGHTS = (160, 420, 600, 794, 860, 930, 1060, 1200)      # 794 is the height of his picture; the join is at 1100
LAYER_UP = {"Surface": 0, "Orbit": 300}                    # how much higher the camera of a layer stands than the game's own number says
FEW = 18                                                   # seals on the whole globe
ALL = 0.9                                                  # the part of the picture that is compared
SETTLE_S = 20.0                                            # danger: a camera that never stops holds the proof. It stops in under 2 s.


def wholly_on_planet(at, over, height, size):
    """Whether a seal on the tile in the direction `at` lay wholly on the planet, seen from this height over the direction `over`. size: the width of the seal
    as a share of the width of the planet on the screen. The rim test of k_seals_only_go (selftest_world_settlements.py)."""
    c, h = max(-1.0, min(1.0, sum(x * y for x, y in zip(at, over)))), height / 100.0
    if c * h <= 1:                                                      # behind the planet
        return False
    spot = math.sqrt(1 - c * c) * math.sqrt(h * h - 1) / (h - c)        # from the middle of the planet on the screen, as a share of its radius
    return 1 - spot >= 1.2 * size


def came_back(walk, vec, over, least=576):
    """(height, tiles) for each step of the way out, from the height `least` on, at which a seal of another people stands that did not stand a step before,
    though it lay wholly on the planet then. One nearer the rim is not drawn, and comes as the planet shows more of itself.
    vec: the direction of each tile; over: the tile under the camera."""
    w, back = [p for p in walk if p["way"] == "out"], []
    for p, q in zip(w, w[1:]):
        seen = p if p["width"] else q                                   # a seal keeps its size on the planet from 380 on
        new = [t for t in sorted(set(q["others"]) - set(p["others"])) if wholly_on_planet(vec[t], vec[over], p["height"], seen["width"] / seen["planet"])]
        if q["height"] >= least and new:
            back.append((q["height"], new))
    return back


def shrink_and_thin(walk, widths, vec, over):
    """The row seals-shrink-and-thin from the steps of the walk: what it says, and whether it holds. widths: of the seals at the heights 420 and 794."""
    globe = [p for p in walk if p["way"] == "out" and p["height"] >= 576]
    few, far = max(p["seals"] for p in globe), max(p["seals"] for p in walk if p["way"] in ("out", "in") and p["height"] >= 1000)
    back = came_back(walk, vec, over)
    return ("whole globe: at most %d seals; on the way out %s; come back on the way out: %s; from 1000 on at most %d; width at 420 %.0f, at 794 %.0f"
            % ((few, [p["seals"] for p in globe], back or "none", far) + tuple(widths)), 1 < few <= FEW and far <= 1 and not back)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--pictures", required=True)
    a.add_argument("--over", type=int, default=20791, help="the tile under the camera")
    a = a.parse_args()
    import game as G
    import worldgeom
    G.use_game(a.game)
    out, rows, walk = os.path.abspath(a.pictures), [], []
    os.makedirs(os.path.join(out, "dump"), exist_ok=True)

    def row(promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-24s %s" % (rows[-1], promise, said), flush=True)

    try:
        with G.Game(folder=os.path.join(out, "dump")) as g:
            def ask(type, method, *args):
                return str(g.call("jawa/static_call", type=type, method=method, **({"args": "|".join(args)} if args else {}))["result"])

            def zoom(what=None, value=""):
                said = ask(ZOOM, "Switch", what, value) if what else ask(ZOOM, "Info")
                n = dict(re.findall(r"(\w+)=(\S+)", said))
                return n["layer"], float(n["height"]), float(n["wanted"])

            def seals():
                """The seals that stand, {tile: (own, strength, width)}, when none comes or goes any more, and the width of the planet on the screen."""
                end = time.time() + SETTLE_S
                while True:
                    said = ask(OURS, "Standing")
                    if "fading=False" in said or time.time() > end:
                        return {"stand": {int(t): (bool(own), float(s), float(w)) for t, own, s, w in re.findall(r" (\d+)(own)?:([\d.]+):([\d.]+)", said)},
                                "planet": float(re.search(r"planet=([\d.]+)", said)[1])}

            def settle():
                end = time.time() + SETTLE_S
                while True:
                    layer, height, wanted = zoom()
                    if abs(height - wanted) < 0.3:
                        return layer, height
                    if time.time() > end:
                        raise G.GameSays("the camera did not stop: %s, height %.1f, wanted %.1f" % (layer, height, wanted))
                    time.sleep(0.05)   # wait-for: the camera glides

            def exactly(height):
                """The camera at this height in the layer that is chosen: the steps of the wheel do not end on round heights."""
                g.look(altitude=height - LAYER_UP[zoom()[0]], select=False)
                return settle()

            def step(n, way, note=True):
                zoom("wheel", str(n))
                layer, height = settle()
                said = seals() if note else {"stand": {}, "planet": 0.0}
                stand = said["stand"]
                walk.append({"way": way, "layer": layer, "height": round(height, 1), "own": any(s[0] and s[1] > 0.9 for s in stand.values()), "seals": sum(1 for s in stand.values() if s[1] > 0.05),
                             "others": sorted(t for t, s in stand.items() if not s[0] and s[1] > 0.05),
                             "width": max([s[2] for s in stand.values() if not s[0]] or [0]), "planet": said["planet"]})
                return layer, height

            def begin():
                zoom("layer", "Surface")
                g.look(a.over, 160, select=False)
                settle()

            def turns(way, what):
                """The heights just before and just after this changed on this walk: the last time on the way out, the first time on the way in."""
                w = [p for p in walk if p["way"] == way]
                got = [(p["height"], q["height"]) for p, q in zip(w, w[1:]) if what(p) != what(q)]
                return got[-1 if way.endswith("out") else 0] if got else None

            def flips(way):
                return turns(way, lambda p: p["layer"])

            def others(way):
                return turns(way, lambda p: p["seals"] > p["own"])

            try:
                g.call("jawa/world_selection", select=-1)
            except G.GameSays:
                pass
            try:
                begin()
                time.sleep(4)   # wait-for: the planet is drawn for the first time
                ask(SEA, "Switch", "clock", "40")

                # the game's own two heights
                zoom("on", "false")
                while step(1, "game out")[1] < 1399:
                    pass
                while step(-1, "game in")[1] > 300:
                    pass
                zoom("on", "true")
                left, back = flips("game out"), flips("game in")
                row("the-game-alone", "the wheel leaves the ground between %s and comes back between %s" % (left, back), bool(left and back) and left[1] - back[0] > 100)
                gone, again = others("game out"), others("game in")
                print("           the seals of others go between %s and are back between %s" % (gone, again), flush=True)

                begin()
                seen = {}
                for way, sign, heights in (("out", 1, HEIGHTS), ("in", -1, HEIGHTS[::-1])):
                    for h in heights:
                        # out: as far as the wheel goes without passing it; in: until it is passed. So the wheel chose the layer, and no step passes the join for a trim of the height
                        while zoom()[2] * 1.07 < h if way == "out" else zoom()[2] > h:
                            step(sign, way)
                        exactly(h)
                        stand = seals()["stand"]
                        time.sleep(1.2)   # wait-for: the clouds come to rest
                        seen[way, h] = (zoom()[0], stand, g.picture(os.path.join(out, "%s_%d.png" % (way, h))))
                    if way == "out":
                        while step(1, "top")[1] < 1399:   # as far as the game goes
                            pass
                        step(-1, "in")
                for h in HEIGHTS:
                    (l1, s1, p1), (l2, s2, p2) = seen["out", h], seen["in", h]
                    d = change(p1, p2, ALL)
                    row("one-height-one-view", "height %d: %s and %s, %d and %d seals, the pictures differ by %.2f" % (h, l1, l2, len(s1), len(s2), d), l1 == l2 and s1 == s2 and d <= STILL)
                left, back = flips("out"), flips("in")
                row("one-join", "the wheel leaves the ground between %s and comes back between %s" % (left, back),
                    bool(left and back) and left[0] <= 1100 <= left[1] and back[1] <= 1100 <= back[0])
                gone, again = others("out"), others("in")
                row("the-seals-come-back", "the seals of others go between %s and are back between %s" % (gone, again), bool(gone and again) and again[1] <= gone[1] and gone[0] <= again[0])
                mine = [p for p in walk if p["way"] in ("out", "in")]
                row("own-is-marked", "seen at %d of %d steps" % (sum(p["own"] for p in mine), len(mine)), all(p["own"] for p in mine))
                row("seals-shrink-and-thin", *shrink_and_thin(walk, [max([s[2] for s in seen["out", h][1].values() if not s[0]] or [0]) for h in (420, 794)], worldgeom.Geometry(21872).vec, a.over))

                begin()
                bad, said = [], []
                for n, start in ((1, 1090), (-1, 1110)):
                    zoom("layer", "Surface" if n > 0 else "Orbit")
                    before = exactly(start)
                    way = [zoom("wheel", str(n))]
                    while abs(way[-1][1] - way[-1][2]) > 0.3 and len(way) < 200:
                        way.append(zoom())
                    path = [before[1]] + [w[1] for w in way]
                    said.append("%s to %s, %s" % (before[0], way[-1][0], " ".join("%.0f" % h for h in path[:8])))
                    if before[0] == way[-1][0] or any((q - p) * n < -0.5 for p, q in zip(path, path[1:])) or not all(min(start, way[-1][2]) - 1 <= h <= max(start, way[-1][2]) + 1 for h in path):
                        bad.append(start)
                row("the-camera-glides", " | ".join(said), not bad)

                zoom("layer", "Surface")
                exactly(1100)
                time.sleep(2)   # wait-for: the clouds come to rest
                below = g.picture(os.path.join(out, "join_ground.png"))
                zoom("layer", "Orbit")
                exactly(1100)
                time.sleep(2)   # wait-for: the clouds come to rest
                d = change(below, g.picture(os.path.join(out, "join_orbit.png")), ALL)
                row("the-join-shows-nothing", "the ground and the orbit, both seen from 1100, differ by %.2f" % d, d <= STILL)

                begin()
                exactly(400)
                zoom("layer", "Orbit")
                there = settle()
                still = step(-1, "button")
                zoom("layer", "Surface")
                home = settle()
                row("the-button-chooses", "from 400 to %s at %.0f, a step in: %s at %.0f, the button back: %s at %.0f" % (there + still + home),
                    (there[0], still[0], home[0]) == ("Orbit", "Orbit", "Surface"))
            finally:
                with open(os.path.join(out, "walk.json"), "w", encoding="utf-8") as fh:
                    json.dump(walk, fh, indent=0)
                for call in ((ZOOM, "Switch", "on", "true"), (ZOOM, "Switch", "layer", "Surface"), (SEA, "Switch", "clock", "-1")):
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

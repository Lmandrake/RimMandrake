#!/usr/bin/env python3
"""Live proof of the signs of the marked places from afar and close by, with pictures. Page: design/specs/2026-12-30-marked-places/boundary.md.

  planet-of-the-plan   the marked places on the planet are those that the plan gives this planet: no other mark of a called-out kind stands there.
  few-from-afar        the signs in the window at three heights, by day and in the dark, all of them (the slider at 0) and as shipped; on the whole
                       globe the shipped signs of one family stand apart, and no sign lies on a seal.
  parts-on-the-way     on the way down no sign goes: each sign that stands higher up stands lower down too, where it is still in the window and
                       not at the rim of the planet.
  each-has-its-own     close by, each place that the clan knows has its sign, on or beside its tile, with its name.
  click-finds-it       the real mouse on a sign at each height: the tip names the place, and a click selects its tile. Only with --mouse.

It needs a game with pictures and our planet loaded. It writes nothing to the planet. The caller holds the game:
    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "place signs proof" -- \\
        python3 src/RimMandrake/BiomesShell/prove_place_signs_live.py --game <game> --pictures <folder> [--mouse] [--plan <called_out_tiles.csv>]
Exit 0 PASS, 1 FAIL, 2 UNMEASURED.
"""
import argparse
import csv
import math
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS, HERE]
from prove_world_settlements_live import CLICK, MOUSE, OURS, SEA  # noqa: E402

SIGNS, PLACES = "RimMandrake.Biomes.RM_PlaceSigns", "RimMandrake.Biomes.RM_KnownPlaces"
WHOLE, MIDDLE, CLOSE = 620, 260, 128
VIEWS = {"globe_day": (11909, WHOLE), "globe_day_2": (17011, WHOLE), "globe_dark": (None, WHOLE), "middle_day": (16882, MIDDLE), "middle_dark": (None, MIDDLE),
         "close_day": (None, CLOSE), "close_dark": (None, CLOSE)}      # None: on a place that the clan knows, by day and in the dark
MOST = 40                  # signs on one picture of the whole globe; the seals on it are 46 at most
EDGE = 30                  # pixels: a sign nearer to the edge of the window than this is not looked for
FAR_GAP = 0.088            # of the height of the window: RM_KnownPlacesKernel.FarGap
# The page's rim: ground seen from the side has room for fewer signs. On the heights of parts-on-the-way the kernel's facing / reach falls on the way
# down only where the lower camera sees the ground at a facing under 0.17 (computed 2026-12-30), so only there may the rim take a sign.
RIM = 0.25                 # and a sign that would hang over the edge of the planet is not drawn: at 420 and lower that takes ground at a facing under 0.22


def read_view(text):
    """The answer of RM_PlaceSigns.View -> ({reach, size, known, near, signs}, under, {tile: (x, y, stands for, family, title)})."""
    head, *rows = text.split("\n")
    said = {k: float(v) for k, v in re.findall(r"(\w+)=([\d.]+)", head.split(" under=")[0])}
    out = {}
    for r in rows:
        tile, x, y, n, family, title = r.split("\t")
        out[int(tile)] = (float(x), float(y), int(n), family, title)
    return said, re.search(r" under=(.*) \|", head)[1], out


def too_near(signs, gap):
    """The pairs of signs of one family that stand nearer than `gap` pixels."""
    rows = sorted(signs.items())
    return [(a, b) for i, (a, p) in enumerate(rows) for b, q in rows[:i] if p[3] == q[3] and math.hypot(p[0] - q[0], p[1] - q[1]) < gap]


def gone(high, low, inside):
    """The signs that stand at the higher camera and not at the lower one, of those whose place is `inside` the lower window."""
    return sorted(t for t in high if t not in low and inside(t))


def at_rim(cos, height):
    """Is the ground at this angle from under the camera seen from the side? The facing of RM_KnownPlacesKernel.Shows; the planet has the radius 100."""
    return (height * cos - 100.0) / math.sqrt(height * height - 200.0 * height * cos + 10000.0) < RIM


def went(high, low, inside, cos_of, height):
    """The signs that went on the way down to the camera at `height`. cos_of: the cosine of the angle between a tile and the tile under the camera."""
    return [t for t in gone(high, low, inside) if not at_rim(cos_of(t), height)]


def parts_hold(lost):
    return not lost


def afar_ok(height, signs, every, near, covered, fading):
    """One picture from afar. signs: as shipped; every: with the slider at 0."""
    return bool(signs or not every) and covered == 0 and not fading and (height != WHOLE or not near and len(signs) <= MOST)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--pictures", required=True)
    a.add_argument("--plan", help="the called_out_tiles.csv that was stamped on this planet; a planet where the clan has flown knows more")
    a.add_argument("--mouse", action="store_true")
    a = a.parse_args()
    import game as G
    G.use_game(a.game)
    out, rows = os.path.abspath(a.pictures), []
    os.makedirs(os.path.join(out, "dump"), exist_ok=True)

    def row(promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-20s %s" % (rows[-1], promise, said), flush=True)

    try:
        with G.Game(folder=os.path.join(out, "dump")) as g:
            def ask(type, method, *args):
                return str(g.call("jawa/static_call", type=type, method=method, **({"args": "|".join(map(str, args))} if args else {}))["result"])

            def look(tile, height, wait=1.6):
                g.look(tile, height, select=False)
                time.sleep(wait)   # wait-for: the camera stops

            def view():
                return read_view(ask(SIGNS, "View"))

            def places():
                return {int(r[0]): r for r in (l.split("\t") for l in ask(PLACES, "List").splitlines())}

            try:
                g.call("jawa/world_selection", select=-1)
            except G.GameSays:
                pass
            wide, high = (int(ask("UnityEngine.Screen", "get_" + k)) for k in ("width", "height"))
            look(11909, WHOLE)
            time.sleep(4)   # wait-for: the planet is drawn for the first time
            print(ask(PLACES, "Info"), "| window %dx%d" % (wide, high), flush=True)
            all_places = places()
            known = {t: r for t, r in all_places.items() if r[1] != "Unknown"}
            why = lambda w: sum(w in r[2].split() for r in known.values())
            if a.plan:
                with open(a.plan, encoding="utf-8") as fh:
                    plan = {}
                    for r in csv.DictReader(fh):
                        plan.setdefault(int(r["tile"]), []).append(r["shown"])
                odd = sorted(set(plan) ^ set(all_places)) + sorted(t for t in plan if t in all_places and (all(w == "found" for w in plan[t])) != (all_places[t][1] == "Unknown"))
                row("planet-of-the-plan", "%d places, %d known (%d famous, %d by a road of the day side); %d are not as the plan says %s" % (
                    len(all_places), len(known), why("famous"), why("road"), len(odd), odd[:6]), not odd)
            else:
                print("%d places, %d known (%d famous, %d by a road of the day side)" % (len(all_places), len(known), why("famous"), why("road")))
            ask(SEA, "Switch", "clock", "40")
            try:
                n = g.call("jawa/world_info_get")["tilesCount"]
                import worldgeom
                V = worldgeom.Geometry(n).vec
                by_light = sorted(known, key=lambda t: float(V[t][0]))      # the first is the darkest
                here = dict(dict.fromkeys(("globe_dark", "middle_dark", "close_dark"), by_light[0]), close_day=by_light[-len(by_light) // 5])
                stood = {}
                for name, (tile, height) in VIEWS.items():
                    tile = here.get(name, tile)
                    look(tile, height)
                    ask(SIGNS, "Thin", 0)
                    time.sleep(0.4)   # wait-for: a frame draws them
                    every = view()
                    g.picture(os.path.join(out, name + "_every_sign.png"))
                    ask(SIGNS, "Thin", 1)
                    time.sleep(0.4)   # wait-for: a frame draws them
                    said, _, signs = view()
                    g.picture(os.path.join(out, name + ".png"))
                    stood[name] = signs
                    crowd = ask(OURS, "Crowd")
                    covered = int(re.search(r"covered=(\d+)", crowd)[1])
                    near = too_near(signs, FAR_GAP * high * 0.55) if height == WHOLE else []      # a step aside takes some of the gap
                    ok = afar_ok(height, signs, every[2], near, covered, said["fading"])
                    row("few-from-afar", "%s, tile %d, height %d: %d signs with the slider at 0, %d as shipped (%s); %d of one family too near, %d on a seal, %d neither whole nor gone" % (
                        name, tile, height, len(every[2]), len(signs), " ".join("%s %d" % (f, sum(s[3] == f for s in signs.values())) for f in sorted({s[3] for s in signs.values()})),
                        len(near), covered, said["fading"]), ok)

                for tile in (11909, 17011, by_light[0]):
                    last, lost, counts = None, [], []
                    for height in (900, WHOLE, 420, 330, MIDDLE, 210, 180, CLOSE):
                        look(tile, height)
                        signs = view()[2]
                        if last is not None:
                            ask(SIGNS, "Thin", 0)
                            time.sleep(0.3)   # wait-for: a frame draws them all, so each place of the window says where it is
                            full = view()[2]
                            ask(SIGNS, "Thin", 1)
                            inside = lambda t: t in full and EDGE < full[t][0] < wide - EDGE and EDGE < full[t][1] < high - EDGE
                            lost += [(height, t) for t in went(last, signs, inside, lambda t: float(V[t] @ V[tile]), height)]
                        last = signs
                        counts.append(len(signs))
                    row("parts-on-the-way", "over tile %d, from 900 down to %d: %s signs; %d went on the way %s" % (tile, CLOSE, " ".join(map(str, counts)), len(lost), lost[:4]), parts_hold(lost))

                none, noname, seen = [], [], 0
                for t, r in known.items():
                    look(t, CLOSE, 0.35)
                    for _ in range(6):
                        signs = view()[2]
                        if t in signs and math.hypot(signs[t][0] - wide / 2, signs[t][1] - high / 2) < high / 4:
                            break
                        time.sleep(0.4)   # wait-for: the camera has come to the tile
                    else:
                        none.append(t)
                        continue
                    seen += 1
                    if signs[t][4] != r[4]:
                        noname.append(t)
                row("each-has-its-own", "%d of %d known places have their sign at height %d; without: %s; another name: %s" % (seen, len(known), CLOSE, none[:8], noname[:8]), not none and not noname and seen > 0)

                if a.mouse:
                    pid = subprocess.run([sys.executable, os.path.join(UTILS, "game_instance.py"), "pid", a.game], capture_output=True, text=True).stdout.strip()
                    try:
                        for name in ("globe_day", "globe_dark", "middle_day", "close_day", "close_dark"):
                            tile, height = here.get(name, VIEWS[name][0]), VIEWS[name][1]
                            look(tile, height)
                            signs = view()[2]
                            if not signs:
                                row("click-finds-it", "%s: no sign in the window" % name, None)
                                continue
                            t = max(signs, key=lambda k: (signs[k][2], -math.hypot(signs[k][0] - wide / 2, signs[k][1] - high / 2)))      # the one that stands for the most
                            x, y, stands, family, title = signs[t]
                            ask(MOUSE, "QueueMouseMove", "%s,%s" % (x, high - y))
                            time.sleep(0.5)   # wait-for: a frame sees the mouse
                            under = view()[1]
                            subprocess.run(["python.exe", "-c", CLICK, pid, str(x), str(y)], capture_output=True, text=True, cwd="/mnt/c")
                            time.sleep(0.4)   # wait-for: a frame hears the button
                            got = g.selected()
                            row("click-finds-it", "%s: the sign of %s, for %d more: the tip says %r; the click selected tile %s, wanted %d" % (name, title, stands, under[:160], got, t),
                                under.startswith("%d %s" % (t, title)) and got == t and (not stands or "This sign stands for" in under))
                            try:
                                g.call("jawa/world_selection", select=-1)
                            except G.GameSays:
                                pass
                    finally:
                        ask(MOUSE, "QueueMouseMove", "-1,-1")
            finally:
                for call in ((SIGNS, "Thin", 1), (SEA, "Switch", "clock", "-1")):
                    try:
                        ask(*call)
                    except G.GameSays:
                        pass
    except G.GameSays as error:
        row("the game", str(error), None)
    got = "FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows or not rows else "PASS"
    print("RESULT: %s (%d readings)" % (got, len(rows)))
    return {"PASS": 0, "FAIL": 1}.get(got, 2)


if __name__ == "__main__":
    sys.exit(main())

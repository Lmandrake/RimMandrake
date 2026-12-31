#!/usr/bin/env python3
"""Live proof of the belt of rubble round the terminator, and its pictures. Page: design/specs/2026-12-30-asteroid-line/belt.md.

  the-belt-is-there         the game draws thousands of pieces, and the picture of the whole globe changes when they come.
  each-kind-is-drawn        the rocks alone, the gravel alone and the dust alone each change the picture. (One was missing once, and the count said that it was there.)
  the-asteroids-stay-found  with the belt on, the game's own search under a mouse finds each asteroid that stands alone on the screen.
  it-drifts                 with the clock moved by ten minutes the belt stands elsewhere, and with the clock held it stands still.
  the-slider-acts           at 20% and at 200% other counts are drawn, at once.
  faint-over-the-ground     while the ground is viewed close by, nothing of the belt is seen.
  cost                      time of a frame, and share of the card, with the belt off and on in turn, and with every effect and the belt off and on.

It needs a game with pictures and a disposable save of our planet. It writes nothing to a save. The caller holds the game:
    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "belt proof" -- \\
        python3 src/RimMandrake/BiomesShell/prove_asteroid_belt_live.py --game <game> --pictures <folder> [--only pictures|checks|cost] [--views 1_face_on,..]
Exit 0 PASS, 1 FAIL, 2 UNMEASURED.
"""
import argparse
import os
import re
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS, HERE]
from prove_world_sea_looks_live import STILL, change  # noqa: E402

BELT, OURS, FX, SEA = ("RimMandrake.Biomes." + n for n in ("RM_WorldBelt", "RM_WorldAsteroids", "RM_WorldEffects", "RM_WorldSeaLooks"))
# picture: longitude, latitude, distance from the middle of the planet. The sun stands over longitude 0. From 425 on the orbit is viewed.
VIEWS = {"1_face_on": "0,5,1100", "2_edge_on": "80,5,1100", "3_night_side": "180,5,1100", "4_oblique": "35,28,1100", "5_along_the_terminator": "88,55,900",
         "6_middle": "75,0,600", "7_close": "88,2,430", "8_close_other_side": "-92,30,430", "9_ground_view_high": "88,2,400", "10_ground_view": "88,2,260"}
LIMIT_MS = 1.0        # of all effects together (design/specs/2026-12-30-world-map-effects/boundary.md)


def card_share(seconds):
    """Median share of the graphics card in use, percent, over some seconds; None when nvidia-smi does not answer."""
    exe = "/mnt/c/Windows/System32/nvidia-smi.exe"
    got, end = [], time.time() + seconds
    while time.time() < end:
        try:
            r = subprocess.run([exe, "--query-gpu=utilization.gpu,clocks.gr", "--format=csv,noheader,nounits"], capture_output=True, text=True)
        except OSError:
            r = None
        if r is None or r.returncode:
            left = end - time.time()
            if left > 0:
                time.sleep(left)   # wait-for: finish the frame-count window even without nvidia-smi
            return None
        got.append(float(r.stdout.split(",")[0]))
        time.sleep(0.2)   # wait-for: the next sample of the card
    return statistics.median(got) if got else None


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--pictures", required=True)
    a.add_argument("--only", choices=("pictures", "checks", "cost"))
    a.add_argument("--views", default="", help="only these pictures, with commas")
    a = a.parse_args()
    import game as G
    G.use_game(a.game)
    out, rows = os.path.abspath(a.pictures), []
    os.makedirs(os.path.join(out, "dump"), exist_ok=True)

    def row(promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-26s %s" % (rows[-1], promise, said), flush=True)

    try:
        with G.Game(folder=os.path.join(out, "dump")) as g:
            def ask(type, method, *args):
                return str(g.call("jawa/static_call", type=type, method=method, **({"args": "|".join(args)} if args else {}))["result"])

            def belt(what, value):
                said = ask(BELT, "Switch", what, value)
                time.sleep(1.2)   # wait-for: a frame with the new setting
                return said

            def look(view):
                ask(FX, "Switch", "look", VIEWS.get(view, view))
                time.sleep(1.6)   # wait-for: the camera stops and the belt has come or gone

            def picture(name):
                return g.picture(os.path.join(out, name + ".png"))

            wide, high = (int(ask("UnityEngine.Screen", "get_" + k)) for k in ("width", "height"))
            g.look(0, 620, select=False)   # it opens the planet; the switch below only moves the camera
            time.sleep(2)                  # wait-for: the planet is there
            look("4_oblique")
            info, end = ask(BELT, "Info"), time.time() + 60
            while "never drawn" in info and time.time() < end:
                time.sleep(1)   # wait-for: the next frame that draws the planet
                info = ask(BELT, "Info")
            print(info, flush=True)
            counts = {k: int(v) for k, v in re.findall(r"(rocks|gravel|dust)=(\d+)", info)}
            ask(SEA, "Switch", "clock", "40")
            try:
                if a.only in (None, "checks"):
                    look("1_face_on")
                    on = picture("check_on")
                    belt("on", "false")
                    off = picture("check_off")
                    belt("on", "true")
                    again = picture("check_on_again")
                    row("the-belt-is-there", "%s; off changes the picture by %.2f, on again by %.2f" % (counts, change(on, off, 0.6), change(on, again, 0.6)),
                        counts["rocks"] > 3000 and change(on, off, 0.6) > STILL and change(on, again, 0.6) <= STILL)
                    kinds = {}
                    for kind in ("dust", "gravel", "rocks"):
                        belt("only", kind)
                        kinds[kind] = change(picture("check_only_" + kind), off, 0.6)
                    belt("only", "")
                    row("each-kind-is-drawn", "alone, each changes the picture by: %s" % ", ".join("%s %.2f" % k for k in kinds.items()), min(kinds.values()) > STILL)
                    ask(FX, "Switch", "only", "none")            # the clouds move with the same clock
                    turned = {}
                    for v in ("false", "true"):
                        belt("on", v)
                        was = picture("check_drift_was_" + v)
                        ask(SEA, "Switch", "clock", "640")
                        time.sleep(1)     # wait-for: a frame with that clock
                        turned[v] = change(was, picture("check_drift_" + v), 0.6)
                        ask(SEA, "Switch", "clock", "40")
                    ask(FX, "Switch", "only", "")
                    row("it-drifts", "ten minutes of the clock change the picture by %.2f with the belt, by %.2f without it" % (turned["true"], turned["false"]), turned["true"] > turned["false"] + STILL)
                    ask(SEA, "Switch", "clock", "40")
                    less, more = belt("density", "0.2") and ask(BELT, "Info"), belt("density", "2") and ask(BELT, "Info")
                    picture("check_200")
                    belt("density", "1")
                    n = [int(re.search(r"rocks=(\d+)", s)[1]) for s in (less, more)]
                    row("the-slider-acts", "20%%: %d rocks, 200%%: %d (%s)" % (n[0], n[1], more.split("| ")[-1]), n[0] < counts["rocks"] / 4 and n[1] > 1.9 * counts["rocks"])
                    for view in ("4_oblique", "7_close", "1_face_on"):
                        look(view)
                        stand = {}
                        for t in re.findall(r"^(\d+) [-\d.]+ \d", ask(OURS, "Info"), re.M):
                            said = ask(OURS, "Switch", "where", t)
                            at = {k: float(v) for k, v in re.findall(r"\b(x|y|half)=([-\d.]+)", said)}
                            if at and "hidden=True" not in said and 20 < at["x"] < wide - 20 and 20 < at["y"] < high - 20:
                                stand[t] = at
                        free = [t for t, p in stand.items() if all(u == t or ((q["x"] - p["x"]) ** 2 + (q["y"] - p["y"]) ** 2) ** 0.5 >= 0.9 * max(15, p["half"]) + max(15, q["half"]) for u, q in stand.items())]
                        lost = [s for s in (ask(OURS, "Switch", "find", t) for t in free) if len(set(s.split(" | "))) > 1]
                        row("the-asteroids-stay-found", "%s: %d asteroids that stand alone, another found: %s" % (view, len(free), "; ".join(lost) or "none"), not lost if free else None)
                    look("10_ground_view")
                    on = picture("check_ground_on")
                    belt("on", "false")
                    left = change(on, picture("check_ground_off"), 0.6)
                    belt("on", "true")
                    row("faint-over-the-ground", "over the ground, from 260, the belt changes the picture by %.2f" % left, left <= STILL)
                if a.only in (None, "pictures"):
                    for name in VIEWS:
                        if a.views and name not in a.views.split(","):
                            continue
                        look(name)
                        picture(name)
                        belt("on", "false")
                        picture(name + "_before")
                        belt("on", "true")
                        print("picture", name, flush=True)
                if a.only in (None, "cost"):
                    ask(SEA, "Switch", "clock", "-1")
                    was = ask("UnityEngine.QualitySettings", "get_vSyncCount"), ask("UnityEngine.Application", "get_targetFrameRate")
                    ask("Waylith.EngineWindow", "SetVSyncMode", "Off")
                    ask("UnityEngine.Application", "set_targetFrameRate", "1000")

                    def frame():
                        n0, t0 = int(ask("UnityEngine.Time", "get_frameCount")), time.perf_counter()
                        share = card_share(5)
                        n1, t1 = int(ask("UnityEngine.Time", "get_frameCount")), time.perf_counter()
                        return (t1 - t0) * 1000 / max(1, n1 - n0), share

                    def everything(v):
                        ask(FX, "Switch", "only", "" if v == "true" else "none")
                        ask(BELT, "Switch", "on", v)

                    try:
                        for view in ("1_face_on", "2_edge_on", "7_close"):
                            look(view)
                            for what, turn in (("the belt", lambda v: ask(BELT, "Switch", "on", v)), ("all effects and the belt", everything)):
                                got = {"true": [], "false": []}
                                for _ in range(5):
                                    for v in ("false", "true"):
                                        turn(v)
                                        time.sleep(1)   # wait-for: the switch acts
                                        got[v].append(frame())
                                ms = {v: statistics.median(x for x, _ in got[v]) for v in got}
                                spread = max(max(x for x, _ in got[v]) - min(x for x, _ in got[v]) for v in got)
                                print("   ms for a frame, off: %s | on: %s | share of the card, off %s, on %s" % tuple(
                                    [" ".join("%.2f" % x for x, _ in got[v]) for v in ("false", "true")] + [" ".join("%s" % s for _, s in got[v]) for v in ("false", "true")]))
                                d = ms["true"] - ms["false"]
                                row("cost", "%s, %s: %.2f ms for a frame without, %.2f ms with (%+.2f ms, single turns differ by up to %.2f) at %dx%d; %s" % (
                                    view, what, ms["false"], ms["true"], d, spread, wide, high, re.search(r"processor=[\d.]+ ms", ask(BELT, "Info"))[0]),
                                    None if spread > 2 * LIMIT_MS else d < LIMIT_MS)
                                turn("true")
                    finally:
                        ask("Waylith.EngineWindow", "SetVSyncMode", "Off" if was[0] == "0" else "VSync")
                        ask("UnityEngine.Application", "set_targetFrameRate", was[1])
            finally:
                for call in ((BELT, "Switch", "on", "true"), (BELT, "Switch", "only", ""), (BELT, "Switch", "density", "1"), (FX, "Switch", "only", ""), (SEA, "Switch", "clock", "-1")):
                    try:
                        ask(*call)
                    except G.GameSays:
                        pass
    except G.GameSays as error:
        rows.append("UNMEASURED")
        print("UNMEASURED: %s" % error)
    got = "FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows else "PASS"
    print("RESULT: %s (%d readings)" % (got, len(rows)))
    return {"PASS": 0, "FAIL": 1}.get(got, 2)


if __name__ == "__main__":
    sys.exit(main())

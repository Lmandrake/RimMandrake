#!/usr/bin/env python3
"""Live proof of a tour: the walks of several mods in one game, each on its own map (JawaBenchStationPosts.cs, JawaBenchMapRest.cs).

  signs-of-every-map     labels put on two maps come back on both after a save and a plain load of it.
  the-tour-is-one-round  the posts know every map: "Next" at the last station of a map leads to the first stop of the next map, the post
                         "Skip this mod" of a board leads there too, and "Back" from there leads to the last station of the map before.
  a-click-changes-map    each of these three by a mouse click, and the camera stands at the sign. Needs a game that draws (--no-clicks: left out
                         and said to be UNMEASURED).
  the-others-wait        jawa/map_rest on: while the map in view runs, every creature of another map stays as it was (place, job, hunger), also
                         after he goes to the other map; with the rest off the same seconds change that map (the control).
  a-load-ends-the-rest   after a load the rest reads off and every map runs again.

The caller holds the game. --save: a COPY of a save with two or more maps; this proof writes one save of its own beside it (ProveTour).
    python3 src/RimMandrake/bridgetools/prove_tour_maps.py --game NomadH3 --save Tour_t3 [--no-clicks]
Exit 0 PASS, 1 FAIL, 2 UNMEASURED.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [HERE, os.path.join(UTILS, "maptable"), UTILS]
import prove_station_posts as P  # noqa: E402  the click that the game hears
TAG, OWN = "provetour", "ProveTour"


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--save", required=True)
    a.add_argument("--seconds", type=float, default=6)
    a.add_argument("--no-clicks", action="store_true", help="the game draws no picture, so nobody can click in it")
    a = a.parse_args()
    import game as G
    G.use_game(a.game)
    rows = []

    def row(promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-22s %s" % (rows[-1], promise, said), flush=True)

    try:
        with G.Game(folder=UTILS) as g:
            def load(name):
                g.call("rimworld/load_game_ready", saveName=name, timeoutMs=300000, ignoreModCompatibility=True)
                time.sleep(3)   # wait-for: the first frame reads the signs of the save
                g.call("rimworld/pause_game", pause=True)

            def label(action, **k):
                return g.call("jawa/review_label", action=action, **k)

            def view(m):
                g.call("jawa/set_current_map", mapId=m)

            def scene(m):
                view(m)
                return json.dumps(g.call("jawa/site_state")["pawns"], sort_keys=True)

            def run_some():
                g.call("rimworld/set_time_speed", speed="Superfast")
                time.sleep(a.seconds)   # wait-for: the map in view runs
                g.call("rimworld/pause_game", pause=True)

            load(a.save)
            rest = g.call("jawa/map_rest", action="on")
            maps = [rest["view"]] + rest["resting"]
            if len(maps) < 2:
                raise G.GameSays("%s has one map: no tour" % a.save)
            one, two = maps[0], maps[1]
            # a tour of two mods: a board and two stations, then a board and one station
            for m in maps:
                label("clear", mapId=m)
            put = {one: ["60|60|ONE 1.0: THIS WALK", "60|100|S1, first", "100|100|S2, second"], two: ["60|60|TWO 2.0: THIS WALK", "100|60|S3, third"]}
            for m, ops in put.items():
                label("add", mapId=m, tag=TAG, ops="\n".join(ops))
            g.call("rimworld/save_game", saveName=OWN)
            load(OWN)
            if a.no_clicks:             # the first drawn frame reads the signs, and this game draws none
                label("load_sidecar", saveName=OWN)
            back = {m: sorted(x["text"] for x in label("list", mapId=m)["labels"]) for m in put}
            want = {m: sorted(o.split("|")[2] for o in ops) for m, ops in put.items()}
            row("signs-of-every-map", "after a save and a load: %s" % back, back == want)
            view(one)
            tour = label("list")["posts"]["tour"]
            row("the-tour-is-one-round", "the posts read the maps %s" % json.dumps(tour), [t["map"] for t in tour] == [one, two])

            if a.no_clicks:
                row("a-click-changes-map", "this game draws no picture", None)
            else:
                pid = subprocess.run([sys.executable, os.path.join(UTILS, "game_instance.py"), "pid", a.game], capture_output=True, text=True).stdout.strip()

                def ask(type, method, *args):
                    return str(g.call("jawa/static_call", type=type, method=method, **({"args": "|".join(map(str, args))} if args else {}))["result"])

                high = int(ask("UnityEngine.Screen", "get_height"))

                def click(start, text):
                    """Stand at a stop, click the post whose text holds `text` -> (the map in view, the stop) after it. start None: click
                    the post of the board where the camera stands."""
                    if start is not None:
                        label("go", station=start)
                        time.sleep(1)   # wait-for: the camera stands and a frame is drawn
                    drawn = label("list")["posts"]["drawn"] or []
                    hit = [d for d in drawn if text in (d.get("text") or "") and (start is not None or d.get("from") == 0)]
                    if not hit:
                        return "no post %r among %s" % (text, [d.get("text") for d in drawn]), None
                    ask(P.MOUSE, "QueueMouseMove", "%s,%s" % (hit[0]["px"], high - hit[0]["py"]))
                    time.sleep(0.3)   # wait-for: a frame sees the mouse
                    r = subprocess.run(["python.exe", "-c", P.SEND, pid, "left", str(hit[0]["px"]), str(hit[0]["py"])], capture_output=True, text=True, cwd="/mnt/c")
                    if r.returncode:
                        raise G.GameSays("the window could not be reached: %s" % (r.stderr or r.stdout)[-200:])
                    time.sleep(0.7)   # wait-for: a frame hears the button, the next one draws the new place
                    p = label("list")["posts"]
                    return g.call("jawa/map_info")["mapId"], p["at"]

                for promise, start, text, where in (("the last station leads on", "2", "Next mod", (two, 0)), ("the board can be passed", "", "Skip this mod", (two, 0)),
                                                    ("the way back", "3", "Back", (two, 0)),
                                                    ("back over to the map before", None, "Back", (one, 2)), ("the end leads to the start", "3", "first mod", (one, 0))):
                    got = click(start, text)
                    row("a-click-changes-map", "%s: map and stop %s, wanted %s" % (promise, got, where), tuple(got) == where)
                ask(P.MOUSE, "QueueMouseMove", "-1,-1")

            view(one)
            g.call("jawa/map_rest", action="on")
            was = scene(two)
            view(one)
            home = scene(one)
            run_some()
            ran = scene(one) != home
            stood = scene(two) == was
            row("the-others-wait", "map %s ran for %s s at speed 3: %s; map %s stayed as it was: %s; %s" % (
                one, a.seconds, ran, two, stood, {k: v for k, v in g.call("jawa/map_rest", action="status").items() if k in ("restedMapTicks", "lastFault")}), ran and stood)
            home, was = scene(one), scene(two)          # he goes to map two, which stays in view
            run_some()
            ran = scene(two) != was
            stood = scene(one) == home
            row("the-others-wait", "he went to map %s: it ran: %s; map %s stayed as it was: %s" % (two, ran, one, stood), ran and stood)
            g.call("jawa/map_rest", action="off")
            was = scene(two)                            # read now: it changed in the run above
            view(one)
            run_some()
            row("the-others-wait", "the control: with the rest off, map %s changed in the same seconds" % two, scene(two) != was or None)
            g.call("jawa/map_rest", action="on")
            load(OWN)
            on = g.call("jawa/map_rest", action="status")["on"]
            was, home = scene(two), scene(one)          # map one stays in view
            run_some()
            ran = {m: scene(m) != before for m, before in ((one, home), (two, was))}
            row("a-load-ends-the-rest", "on: %s; the maps that ran: %s" % (on, ran), on is False and all(ran.values()))
    except G.GameSays as error:
        row("the game", str(error), None)
    got = "FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows or not rows else "PASS"
    print("RESULT: %s (%d readings)" % (got, len(rows)))
    return {"PASS": 0, "FAIL": 1}.get(got, 2)


if __name__ == "__main__":
    sys.exit(main())

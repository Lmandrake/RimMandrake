#!/usr/bin/env python3
"""Live: zooming all the way in on the planet stays on the surface, and a player on the sea floor gets back by zooming out.

    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "zoom route" -- \\
        python3 src/RimMandrake/DivingInteraction/northstar/prove_zoom_route_live.py --game <game> [--save <name>] [--pictures <folder>]

The zoom is the game's own: the key of MapZoom_In (PageUp) and MapZoom_Out (PageDown) goes through the root OnGUI pass
(rimworld/press_key), so WorldCameraDriver.WorldCameraDriverOnGUI decides, as it does for the mouse wheel. No field is set by hand but
the start: the surface selected, the camera at 200.

--save loads that save first (a copy: the load itself is what brings the route back). --pictures needs a game with pictures; it
takes the nearest view of the surface and, on purpose, the view of the sea floor from near and from far.
It writes nothing to a save. Exit 0 PASS, 1 FAIL (a check failed, also when the run stopped later), 2 UNMEASURED (no check failed, and
the run could not finish: no game, no world, no sea-floor layer, a key that moved nothing, a refused call).
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]

UTIL, FLOOR, BUTTON = "RimMandrake.DivingInteraction.RM_SeabedLayerUtility", "RM_SeabedLayer", "sea floor"
NEAREST, STEPS, LOAD_S = 125.0, 30, 600.0     # WorldCameraDriver.MinAltitude; more steps than the whole range needs
# LOAD_S, danger: a load that never ends holds the game. The save of the planet loads in under a minute.
ROWS = []    # each check that was measured: it passed or not. A run that stops after a FAIL is still a FAIL.


class Unmeasured(Exception):
    pass


def view_floor(g):
    """Click the button of the planet view that shows the sea floor."""
    for t in g.call("rimworld/get_ui_layout").get("targets", []):
        if BUTTON in str(t.get("label") or t.get("text") or "").lower():
            g.call("rimworld/click_ui_target", targetId=t["targetId"])
            time.sleep(1)  # wait-for: the click to pass through the next frame
            return
    raise Unmeasured("the planet view shows no button with '%s'" % BUTTON)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--save")
    a.add_argument("--pictures")
    a.add_argument("--tile", type=int, default=11922, help="surface tile in the middle of the view")
    a = a.parse_args()
    import game as G
    G.use_game(a.game)

    def row(name, ok, said):
        ROWS.append(ok)
        print("%s %s: %s" % ("PASS" if ok else "FAIL", name, said), flush=True)

    with G.Game(folder=a.pictures or HERE) as g:
        def altitude():
            return g.call("jawa/world_selection")["altitude"]

        def selected():
            return str(g.call("jawa/static_call", type=UTIL, method="ViewedLayer")["result"])

        def zoom(key):
            """STEPS presses of the key, as fast as the bridge takes them. -> [(layer, altitude)], one for each change of layer."""
            seen = [(selected(), altitude())]
            for _ in range(STEPS):
                g.call("rimworld/press_key", key=key)
                now = selected()
                if now != seen[-1][0]:
                    seen.append((now, altitude()))
            time.sleep(1.5)  # wait-for: the camera to glide to its height
            seen.append((selected(), altitude()))
            return seen

        def shot(name):
            if a.pictures:
                g.call("jawa/clear_ui")
                print("picture", g.picture(os.path.join(os.path.abspath(a.pictures), name + ".png")), flush=True)

        if a.save:
            g.to_menu()
            try:
                g.call("rimworld/load_game", saveName=a.save, ignoreModCompatibility=True)
            except G.GameSays as e:
                print("load:", e, flush=True)
            end = time.time() + LOAD_S
            while g.call("rimworld/get_game_info").get("state", {}).get("programState") != "Playing":
                if time.time() > end:
                    raise Unmeasured("the save %s did not load in %d s" % (a.save, LOAD_S))
                time.sleep(1)  # wait-for: the save to be playing (polled above)
            time.sleep(3)  # wait-for: the first drawn frames after the load
        names = [l["def"] for l in g.call("jawa/world_layers")["layers"]]
        if FLOOR not in names:
            raise Unmeasured("this world has no sea-floor layer: %s" % names)
        probe = g.call("jawa/seabed_layer_probe")
        row("no-route-after-the-load", probe.get("zoomInDefName") != FLOOR, "surface.zoomInToLayer is %s, the floor's zoomOutToLayer is %s"
            % (probe.get("zoomInDefName"), probe.get("zoomOutDefName")))
        row("connected-both-ways", probe["hasConnSurfaceToLayer"] and probe["hasConnLayerToSurface"], "surface to floor %s, floor to surface %s"
            % (probe["hasConnSurfaceToLayer"], probe["hasConnLayerToSurface"]))

        g.call("jawa/world_view", show=True, centerTile=a.tile, altitude=200.0, northUp=True)
        start = selected()
        if start == FLOOR:
            raise Unmeasured("the view starts on the sea floor")
        seen = zoom("PageUp")
        if seen[-1][1] > 190:
            raise Unmeasured("the zoom key moved nothing: %s" % seen)
        row("zoom-in-stays", all(l == start for l, _ in seen) and abs(seen[-1][1] - NEAREST) < 2, "all the way in: %s" % seen)
        shot("surface_nearest")

        # On purpose, as the player does it: the button "View sea floor" of the planet view.
        view_floor(g)
        row("floor-can-be-viewed", selected() == FLOOR, "after its button the view is on %s" % selected())
        shot("floor_near")
        seen = zoom("PageUp")
        row("floor-view-stays-near", seen[-1][0] == FLOOR, "zoomed in on the floor: %s" % seen)
        seen = zoom("PageDown")
        row("floor-zooms-out-to-the-surface", start in [l for l, _ in seen], "all the way out from the floor: %s" % seen)
    return 0 if all(ROWS) else 1


if __name__ == "__main__":
    try:
        code = main()
    except Exception as e:      # no game, no world, a refused call, a reply without its field: nothing more was measured
        print("UNMEASURED: %s: %s" % (type(e).__name__, e))
        code = 2 if all(ROWS) else 1
    sys.exit(code)

#!/usr/bin/env python3
"""Live check: a plain look at the world draws every planet layer without an error.

What a player would see: on a list with Baroque Biomes the world map shows no cloud layer and the log takes a red error
every frame: 'Error drawing planet layer WorldLayer WorldDrawLayer_Clouds: System.NullReferenceException' at
WorldDrawLayer_Clouds.Render() (the layer's material is null: the game sets it only in Regenerate, and Render uses it
before the base class can regenerate the layer). Measured on ArchBig 2026-12-13, DirectSun's small list, a quicktest
game: 250 such errors in 4 s of world view, none on the map view before or after; on the minimal list (no Baroque
Biomes, no Weather Suite) the same look logs none (item RIMMANDRAKE_SHOW_DIRECTSUN_REPAIRED_SCENES_BOTH_WAYS_LIVE).

    python.exe src\\RimMandrake\\BiomesShell\\live_world_view_layers.py [seconds]

Run it under Windows Python from the clone root, with the game's environment (game_instance.py env <game>) and the
game's bridge held. It starts a quicktest game when the game stands at the main menu, shows the world for [seconds]
(default 4), reads the errors logged meanwhile, and puts the map view back.
Exit 0: PASS, no planet or global layer error. 1: FAIL, with the count and the layers named. 2: COULD NOT LOOK.

    python3 src/RimMandrake/BiomesShell/live_world_view_layers.py --selftest
Offline: the error reader counts the log's own lines of 2026-12-13 by layer, and counts no other error. Exit 0 or 1.
"""
import os
import re
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "CreatureBehaviors"))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
LAYER_ERROR = re.compile(r"Error drawing (?:planet layer|global) WorldLayer ?(\w*)")


def layer_errors(messages):
    """-> {layer name: count} of the world-layer draw errors among log messages."""
    out = {}
    for m in messages:
        hit = LAYER_ERROR.search(str(m))
        if hit:
            out[hit.group(1) or "global"] = out.get(hit.group(1) or "global", 0) + 1
    return out


SEEN = (  # Logs.a/Player.log of ArchBig, 2026-12-13 20:29:34, and the two other texts WorldRenderer.DrawWorldLayers writes
    "Error drawing planet layer WorldLayer WorldDrawLayer_Clouds: System.NullReferenceException: Object reference not set "
    "to an instance of an object.\r\n[Ref 01D40BF5]\n   at RimWorld.Planet.WorldDrawLayer_Clouds.Render() on layer planet",
    "Error drawing planet layer WorldLayer WorldDrawLayer_Clouds: System.NullReferenceException: Object reference not set",
    "Error drawing global WorldLayer: System.Exception: x",
    "Cannot use Graphic_Random.GetColoredVersion with a non-white colorTwo.",
    "Could not regenerate WorldLayer: System.Exception: y",
)


def selftest():
    got = layer_errors(SEEN)
    want = {"WorldDrawLayer_Clouds": 2, "global": 1}
    print(("PASS" if got == want else "FAIL") + " the reader counts the draw errors by layer and no other error: %s" % got)
    none = layer_errors(SEEN[3:])
    print(("PASS" if none == {} else "FAIL") + " a log with no draw error reads empty: %s" % none)
    return 0 if got == want and none == {} else 1


def main(argv):
    if argv[:1] == ["--selftest"]:
        return selftest()
    seconds = float(argv[0]) if argv else 4.0
    import live_direct_sun_angle as A
    from northstar_driver.session import FastSession
    try:
        with FastSession(strict=False, focus=False) as s:
            if (s.call("rimworld/get_game_info") or {}).get("ticksGame") is None:
                A.start_quicktest(s)
            end = time.time() + 180
            while (s.call("jawa/map_info") or {}).get("mapId") is None:
                if time.time() > end:
                    print("COULD NOT LOOK: no map 180 s after the game started")
                    return 2
                time.sleep(3)
            base = A.log_seq(s)
            shown = s.call("jawa/world_view", show=True, altitude=1100, northUp=True) or {}
            if shown.get("success") is not True:
                print("COULD NOT LOOK: the world view was not shown: %s" % str(shown)[:200])
                return 2
            time.sleep(seconds)
            lg = s.call("rimbridge/list_logs", afterSequence=base, limit=1000, minimumLevel="error") or {}
            s.call("jawa/world_view", show=False)
            logs = lg.get("logs")
            if not isinstance(logs, list):
                print("COULD NOT LOOK: the log journal gave no list: %s" % str(lg)[:200])
                return 2
            bad = layer_errors(x.get("Message", "") for x in logs)
    except A.CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    if bad:
        print("FAIL: %d world-layer draw error(s) in %.0f s of world view (the journal holds at most 1000): %s" % (
            sum(bad.values()), seconds, ", ".join("%s x%d" % kv for kv in sorted(bad.items()))))
        return 1
    print("PASS: no world-layer draw error in %.0f s of world view (%d other error line(s))" % (seconds, len(logs)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

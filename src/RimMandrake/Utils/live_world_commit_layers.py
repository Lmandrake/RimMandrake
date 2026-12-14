#!/usr/bin/env python3
"""Live check of jawa/world_commit: after a commit in a world that was never drawn, a look at the world draws every
planet layer without an error.

The fault it guards (bridge companion, JawaBenchWorldTools.WorldCommit): the commit regenerated the Terrain, Hills,
Landmarks, Roads and Rivers layers only. In a game whose world was never drawn (a quicktest) every layer is dirty and
unbuilt; with the Terrain layer clean the game never regenerates the rest together (WorldRenderer starts that long
event only while a Terrain layer is dirty), and WorldDrawLayer_Clouds.Render() uses its material, which only its
Regenerate() makes, before its base can regenerate it: 'Error drawing planet layer WorldLayer WorldDrawLayer_Clouds:
System.NullReferenceException' at every frame of the world view, and no cloud layer. Measured on ArchBig 2026-12-13,
a quicktest game on DirectSun's small list after a scene's commit: 250 such errors in 4 s of world view, none on the
map view before or after; 444 more during the scenes' map making (item
RIMMANDRAKE_SHOW_DIRECTSUN_REPAIRED_SCENES_BOTH_WAYS_LIVE). A quicktest game on another list with no commit before the
look logged none, which says nothing about the list: two things differed.

    python.exe src\\RimMandrake\\Utils\\live_world_commit_layers.py [seconds] [--no-commit]

Run it under Windows Python from the clone root, with the game's environment (game_instance.py env <game>) and the
game's bridge held, on a game that stands at the main menu: the check starts a quicktest game (a world never drawn),
calls jawa/world_commit, shows the world for [seconds] (default 4), reads the errors logged meanwhile and puts the map
view back. --no-commit leaves the commit out (the control: the game alone must log none).
Exit 0: PASS, no planet or global layer error. 1: FAIL, with the count and the layers named. 2: COULD NOT LOOK (a game
that already plays is one: its world may have been drawn).

    python3 src/RimMandrake/Utils/live_world_commit_layers.py --selftest
Offline: the error reader counts the log's own lines of 2026-12-13 by layer and ignores other errors.
Invalid viewing durations are refused before bridge setup. Exit 0 or 1.
"""
import math
import os
import re
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))  # Utils -> repo root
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
    from unittest.mock import patch

    durations_ok = True
    for seconds in ("0", "-1", "nan", "inf"):
        # Invalid durations must be refused before even importing the bridge helpers.
        with patch.dict(sys.modules, {"live_direct_sun_angle": None}):
            try:
                refused = main([seconds]) == 2
            except ModuleNotFoundError as exc:
                if exc.name != "live_direct_sun_angle":
                    raise
                refused = False
        print(("PASS" if refused else "FAIL") + " refuses duration %s before bridge setup" % seconds)
        durations_ok &= refused
    return 0 if got == want and none == {} and durations_ok else 1


def main(argv):
    if argv[:1] == ["--selftest"]:
        return selftest()
    commit = "--no-commit" not in argv
    nums = [a for a in argv if not a.startswith("--")]
    seconds = float(nums[0]) if nums else 4.0
    if not math.isfinite(seconds) or seconds <= 0:
        print("COULD NOT LOOK: viewing duration must be finite and positive")
        return 2
    import live_direct_sun_angle as A
    from northstar_driver.session import FastSession
    try:
        with FastSession(strict=False, focus=False) as s:
            if (s.call("rimworld/get_game_info") or {}).get("ticksGame") is not None:
                print("COULD NOT LOOK: a game plays already, so its world may have been drawn; start from the main menu")
                return 2
            A.start_quicktest(s)
            end = time.time() + 180
            while (s.call("jawa/map_info") or {}).get("mapId") is None:
                if time.time() > end:
                    print("COULD NOT LOOK: no map 180 s after the game started")
                    return 2
                time.sleep(3)
            base = A.log_seq(s)
            if commit:
                done = s.call("jawa/world_commit") or {}
                if done.get("success") is not True:
                    print("COULD NOT LOOK: jawa/world_commit did not succeed: %s" % (done,))
                    return 2
            shown = s.call("jawa/world_view", show=True, altitude=1100, northUp=True) or {}
            if shown.get("success") is not True:
                print("COULD NOT LOOK: the world view was not shown: %s" % (shown,))
                return 2
            time.sleep(seconds)
            lg = s.call("rimbridge/list_logs", afterSequence=base, limit=1000, minimumLevel="error") or {}
            s.call("jawa/world_view", show=False)
            logs = lg.get("logs")
            if not isinstance(logs, list):
                print("COULD NOT LOOK: the log journal gave no list: %s" % (lg,))
                return 2
            bad = layer_errors(x.get("Message", "") for x in logs)
    except A.CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    except Exception as e:  # noqa: BLE001 - no game, no bridge or a lost call is could-not-look, never the check's FAIL
        print("COULD NOT LOOK: %s: %s" % (type(e).__name__, e))
        return 2
    if bad:
        print("FAIL: %d world-layer draw error(s) in %.0f s of world view %s (the journal holds at most 1000): %s" % (
            sum(bad.values()), seconds, "after a commit" if commit else "with no commit",
            ", ".join("%s x%d" % kv for kv in sorted(bad.items()))))
        return 1
    print("PASS: no world-layer draw error in %.0f s of world view %s (%d other error line(s))" % (
        seconds, "after a commit" if commit else "with no commit", len(logs)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""scene_water_based_damp_stage.py - stage and save the fixture of scene_water_based_damp.py
(RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND).

    eval "$(python3 src/RimMandrake/Utils/game_instance.py env ArchSmall)"
    python3 src/RimMandrake/FlowWorks/northstar/scene_water_based_damp_stage.py [--save-name NAME]

On a fresh debug quicktest map (250 x 250): walk station 98 staged at (X0, Z0) by the walk map's own row (walk_map.row_damp):
three 1 m holes 3 x 3, walk_map.DAMP_PITCH squares apart, each full (brim) of one liquid, west to east water, green slime,
chemfuel, the clock run until the damp film stands, and a colonist south of them. Hostiles killed, clear weather locked, paused, one save. The staging uses raw bridge calls, so the
process that stages is marked EXPLORED: restart the game before `scene.py accept` loads the save. Prints the centre square of
each hole (FIXTURE ...), exit 0 when nothing failed.
"""
import argparse
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import walk_map as WM  # noqa: E402

X0, Z0 = 100, 100
SAVE = "FLOWWORKS_WATER_BASED_DAMP_FIXTURE"


def centres():
    """[(liquid name, fluid defName, (x, z))] the centre square of each hole of walk_map.row_damp staged at (X0, Z0) (pure)."""
    return [(name, fluid, (X0 + WM.DAMP_PITCH * k + 1, Z0 + 3)) for k, (name, fluid) in enumerate(WM.DAMP_FLUIDS)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--save-name", default=SAVE)
    ap.add_argument("--no-fresh-map", action="store_true")
    a = ap.parse_args(argv)
    a.mock = False
    import fw_walk_common as C
    w = C.make_walk(a, os.path.join(C.REPO, "Transient", "water_based_damp_fixture"))
    s = WM.WalkStage(w, False)
    if not a.no_fresh_map:
        w.call("rimworld/go_to_main_menu")
        w.call("rimworld/start_debug_game_ready", readiness="mapData", pauseIfNeeded=True, timeoutMs=280000)
        from await_lifecycle import await_lifecycle  # noqa: E402
        lc = await_lifecycle(w.call, "map_ready", 240, poll_s=0.5)
        if not lc.ok:
            print("COULD NOT LOOK: no fresh map: %s" % lc.reason)
            return 5
        w.call("jawa/clear_ui", all=True)
    s.chk("kill_hostiles", w.call("jawa/kill_hostiles"))
    s.chk("weather_set Clear", w.call("jawa/weather_set", weather="Clear", lockWeather=True))
    w.clear_site((X0 - 3, Z0 - 3, WM.DAMP_PITCH * (len(WM.DAMP_FLUIDS) - 1) + 3 + 6, 11))
    WM.row_damp(s, (X0, Z0))
    s.chk("kill_hostiles (final)", w.call("jawa/kill_hostiles"))
    r = w.call("rimworld/save_game", saveName=a.save_name) or {}
    time.sleep(2.0)
    if not r.get("path") or r.get("success") is False:
        s.notes.append("save_game gave no path or FAILED: %s" % str(r)[:140])
    for name, fluid, (x, z) in centres():
        print("FIXTURE %s (%s) centre %d,%d" % (name, fluid, x, z))
    for n in s.notes:
        print("NOTE:", n)
    bad = [n for n in s.notes if re.search(r"FAILED|NOT |REFUSED", n)]
    print("WATER BASED DAMP FIXTURE %s: %d notes, %d that say a thing was not done" % (a.save_name, len(s.notes), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

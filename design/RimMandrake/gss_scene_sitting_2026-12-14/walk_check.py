#!/usr/bin/env python3
"""walk_check.py - load the walk save of the last arrival, read it back, and take one capture of each station.

Read-only: it saves nothing and stages nothing. python.exe, the game up on the walk tier, the bridge held.
    python.exe -u design/RimMandrake/gss_scene_sitting_2026-12-14/walk_check.py <save name> [--shots]
Prints one line per read and `WALK_CHECK {json}`."""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
import validation_core as VC  # noqa: E402
import stage_keeper as SK  # noqa: E402

STAGE = os.path.join(ROOT, "design", "concepts", "GimmeSomeSlack", "version", "walk_stage.json")


def main():
    name = sys.argv[1]
    t0 = time.time()
    B = VC.Bridge()
    r = B.call("rimworld/load_game_ready", saveName=name)
    print("load_game_ready:", str(r)[:300], flush=True)
    if r.get("success") is not True:
        raise SystemExit("Failed to load walk save %s" % name)
    t_load = round(time.time() - t0, 1)
    mi = B.call("jawa/map_info")
    gi = B.call("rimworld/get_game_info")
    out = {"save": name, "load_s": t_load, "map_info": str(mi)[:400], "game_info": str(gi)[:400], "shots": {}}
    B.call("rimworld/set_time_speed", speed=0)
    if "--shots" in sys.argv:
        st = json.load(open(STAGE))
        for s in st["stations"]:
            p = SK._shot(B, "GSS_SITTING_WALK_%s" % s["name"], s["rect"])
            out["shots"][s["name"]] = p
            print("shot", s["name"], p, flush=True)
    out["wall_s"] = round(time.time() - t0, 1)
    print("WALK_CHECK " + json.dumps(out, default=str))


if __name__ == "__main__":
    main()

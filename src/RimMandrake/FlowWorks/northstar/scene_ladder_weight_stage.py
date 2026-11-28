"""scene_ladder_weight_stage.py - stage and save the fixture of scene_ladder_weight.py (RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH).

    eval "$(python3 src/RimMandrake/Utils/game_instance.py env ArchSmall)"
    python3 src/RimMandrake/FlowWorks/northstar/scene_ladder_weight_stage.py [--save-name NAME]

On a fresh debug quicktest map (250 x 250): three pits 3 x 3 in a row 6 squares apart from (X0, Z0), each with a ladder on its
north wall: A and C 2 m deep with a portable ladder (the walk map's row_ladder_weight pit), B 3 m deep with a wooden wall ladder:
  A: a colonist in plain clothes, a flak vest and a charge rifle (69.35 kg) on the pit floor;
  C: a colonist in full flak armor (jacket, pants, simple helmet) with a charge rifle (77.85 kg) on the ground north of the pit;
  B: a colonist-owned elephant (240 kg) on the ground north of the pit.
Hostiles killed, clear weather locked, paused, one save. The staging uses raw bridge calls, so the process that stages is marked
EXPLORED: restart the game before `scene.py accept` loads the save. Prints the ids the scene takes (FIXTURE ...), exit 0 when
nothing failed.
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

X0, Z0, STEP = 100, 100, 6
SAVE = "FLOWWORKS_LADDER_WEIGHT_FIXTURE"
LADDER = {"A": "RM_LadderPortable", "C": "RM_LadderPortable", "B": "RM_Ladder"}   # the wooden wall ladder reaches 3 m


def pits():
    """{name: south-west corner} of the three pits (pure)."""
    return {"A": (X0, Z0), "C": (X0 + STEP, Z0), "B": (X0 + 2 * STEP, Z0)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--save-name", default=SAVE)
    ap.add_argument("--no-fresh-map", action="store_true")
    a = ap.parse_args(argv)
    a.mock = False
    import fw_walk_common as C
    w = C.make_walk(a, os.path.join(C.REPO, "Transient", "ladder_weight_fixture"))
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
    p = pits()
    w.clear_site((X0 - 3, Z0 - 3, 2 * STEP + 9, 12))
    ids = {}
    for name, (ox, oz) in p.items():
        # B is 3 m deep: an elephant (body size 4) climbs 2 m of wall by itself (RM_PitTrapMath.ClimbLimit: 4 levels), so only a
        # deeper pit makes it use the ladder (live 2026-11-28: in a 2 m pit it walked down the wall beside the ladder)
        s.pit((ox, oz), 3, 6 if name == "B" else 4)
        s.place(LADDER[name], (ox + 1, oz + 2), rot=0)
    ax, az = p["A"]
    cx, cz = p["C"]
    bx, bz = p["B"]
    ids["plain"] = s.kitted((ax, az), "plain clothes, flak vest", WM.PLAIN_KIT, WM.RIFLE)
    ids["heavy"] = s.kitted((cx + 2, cz + 4), "full flak armor and a helmet", WM.HEAVY_KIT, WM.RIFLE)
    ids["elephant"] = s.kitted((bx + 1, bz + 5), "a colony elephant", kind="Elephant")
    ladders = [t for d in set(LADDER.values()) for t in ((w.call("jawa/list_things", defName=d, limit=20) or {}).get("things") or [])]
    for t in ladders:
        for name, (ox, oz) in p.items():
            if (t.get("x"), t.get("z")) == (ox + 1, oz + 2):
                ids["ladder" + name] = t.get("id") or t.get("thingId")
    s.chk("kill_hostiles (final)", w.call("jawa/kill_hostiles"))
    r = w.call("rimworld/save_game", saveName=a.save_name) or {}
    time.sleep(2.0)
    if not r.get("path") or r.get("success") is False:
        s.notes.append("save_game gave no path or FAILED: %s" % str(r)[:140])
    for k in sorted(ids):
        print("FIXTURE %s = %s" % (k, ids[k]))
    for n in s.notes:
        print("NOTE:", n)
    bad = [n for n in s.notes if re.search(r"FAILED|NOT |REFUSED", n)]
    print("LADDER WEIGHT FIXTURE %s: %d notes, %d that say a thing was not done" % (a.save_name, len(s.notes), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

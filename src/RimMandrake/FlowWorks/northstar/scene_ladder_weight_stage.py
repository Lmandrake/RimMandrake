"""scene_ladder_weight_stage.py - stage and save the fixture of scene_ladder_weight.py (RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH).

    eval "$(python3 src/RimMandrake/Utils/game_instance.py env ArchSmall)"
    python3 src/RimMandrake/FlowWorks/northstar/scene_ladder_weight_stage.py [--save-name NAME]

On a fresh debug quicktest map (250 x 250): four pits 3 x 3 in a row 6 squares apart from (X0, Z0), each with a ladder on its
north wall: A and C 2 m deep with a portable ladder (the walk map's row_ladder_weight pit), B 3 m deep with a wooden wall
ladder, D 3 m deep with a steel wall ladder (a colonist climbs no 3 m wall by himself, so B and D are used by ladder only):
  A: a colonist in plain clothes, a flak vest and a charge rifle (about 69 kg) on the pit floor;
  C: a colonist in full flak armor (jacket, pants, simple helmet) with a charge rifle (about 78 kg) on the ground north of the pit;
  B and D: a loaded colonist each, on the ground north of the pit: the same armor and rifle, an archotech arm that raises
     his carrying capacity, and two granite chunks in his pack (about 128 kg). Owner 2026-11-28: "Please do not use an
     elephant as your test animal. ... Just use an extremely heavy and strong colonist of normal size." and "Modify their
     carrying capacity and give them heavy things to achieve this effect".
Every colonist is an adult baseliner (body size 1). Each one's Mass and CarryingCapacity are read off the pawn and printed
(WEIGHT ...).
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
LADDER = {"A": "RM_LadderPortable", "C": "RM_LadderPortable", "B": "RM_Ladder", "D": "RM_LadderSteel"}   # wall ladders reach 3 m
DEEP = ("B", "D")                       # 3 m: a colonist does not climb that wall by himself (2 m pits: 4 notches, 3 m: 6)
LOAD = (("ChunkGranite", 1), ("ChunkGranite", 1))   # 25 kg each, in the pack (a chunk stacks to 1)
ARM = "ArchotechArm"                    # part efficiency 1.5 on one shoulder: Manipulation up, so CarryingCapacity up


def pits():
    """{name: south-west corner} of the four pits (pure)."""
    return {"A": (X0, Z0), "C": (X0 + STEP, Z0), "B": (X0 + 2 * STEP, Z0), "D": (X0 + 3 * STEP, Z0)}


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
    w.clear_site((X0 - 3, Z0 - 3, 3 * STEP + 9, 12))
    ids = {}
    for name, (ox, oz) in p.items():
        s.pit((ox, oz), 3, 6 if name in DEEP else 4)
        s.place(LADDER[name], (ox + 1, oz + 2), rot=0)
    ax, az = p["A"]
    cx, cz = p["C"]
    bx, bz = p["B"]
    dx, dz = p["D"]
    ids["plain"] = s.kitted((ax, az), "plain clothes, flak vest", WM.PLAIN_KIT, WM.RIFLE)
    ids["heavy"] = s.kitted((cx + 2, cz + 4), "full flak armor and a helmet", WM.HEAVY_KIT, WM.RIFLE)
    ids["loaded"] = s.kitted((bx + 1, bz + 5), "armor and two chunks in the pack, at the wooden ladder", WM.HEAVY_KIT, WM.RIFLE,
                             pack=LOAD, arm=ARM)
    ids["steel"] = s.kitted((dx + 1, dz + 5), "armor and two chunks in the pack, at the steel ladder", WM.HEAVY_KIT, WM.RIFLE,
                            pack=LOAD, arm=ARM)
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
    for k in ("plain", "heavy", "loaded", "steel"):
        got = getattr(s, "weights", {}).get(ids.get(k)) or {}
        print("WEIGHT %s %s: Mass %s, CarryingCapacity %s" % (k, ids.get(k), got.get("Mass"), got.get("CarryingCapacity")))
    for n in s.notes:
        print("NOTE:", n)
    bad = [n for n in s.notes if re.search(r"FAILED|NOT |REFUSED", n)]
    print("LADDER WEIGHT FIXTURE %s: %d notes, %d that say a thing was not done" % (a.save_name, len(s.notes), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
